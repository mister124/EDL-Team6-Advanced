"""Policy gradients from paired six-action samples, each scored in the same physical state."""

import pickle
import shutil
import subprocess
import sys

import numpy as np
import torch
from stable_baselines3 import SAC

from .env import ROOT, load_config
from .evaluate import check_policy_interface, resolve_policy_device, verify_run_sources
from .policy_review import PHYSICAL_SAC, require_learned_actions
from .task import GOAL_XY
from .teacher_actor_network import read_json
from .teacher_physical_returns import stable_transport_value, weighted_action_return
from .teacher_physics import TeacherTrainingPhysics
from .teacher_revisit import capture_physics, restore_physics
from .train import snapshot_sources
from .train_teacher import VALIDATION_START, assess, sha256, write_json
from scripts.continue_teacher import record_if_met
from scripts.run_experiment import group_return_parser, validate_group_return_args


METHOD = "policy gradients on grouped physical action returns"
GROUPS = ("approach", "pickup", "grip", "transport", "near_goal", "release")
SIGMA = np.array([.48, .48, .45, .40, .40, .75], dtype=np.float32)


def remember(raw, bank, rng):
    state = raw._state()
    if raw.monitor.lifted:
        distance = np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY)
        kind = "release" if state["placement_candidate"] else "near_goal" if distance < .022 else "transport"
    elif state["both_jaws_loaded"]:
        kind = "grip"
    else:
        kind = "pickup" if np.linalg.norm(state["cube_xyz"] - state["eef_xyz"]) < .043 else "approach"
    bank["seen"][kind] += 1
    pool = bank["pools"][kind]
    if len(pool) < 192:
        pool.append(capture_physics(raw))
    else:
        index = int(rng.integers(bank["seen"][kind]))
        if index < len(pool):
            pool[index] = capture_physics(raw)


def collect_episode(raw, actor, seed, bank, rng, planning, blocks):
    obs, _ = raw.reset(seed=seed)
    prior = np.zeros(6, dtype=np.float32)
    physical = 0
    for _ in range(blocks):
        remember(raw, bank, rng)
        if planning:
            # Search controls only during training state collection. No candidate becomes an action label.
            origin = capture_physics(raw)
            candidates = np.vstack((np.zeros(6), prior, np.clip(prior + rng.normal(0., .45, (7, 6)), -1, 1),
                                    rng.uniform(-1, 1, (8, 6)))).astype(np.float32)
            returns = []
            for proposal in candidates:
                restore_physics(raw, origin)
                reward, steps, _ = weighted_action_return(raw, proposal, stable_transport_value)
                returns.append(reward)
                physical += steps
            restore_physics(raw, origin)
            prior = candidates[np.argmax(returns)]
        for _ in range(2):
            action = prior if planning else actor.predict(obs, deterministic=True)[0]
            obs, _, done, truncated, info = raw.step(action)
            physical += 1
            if done or truncated:
                break
        if done or truncated:
            break
    return {"seed": seed, "state_collection": "reward_search" if planning else "native_actor",
            "physical_steps": physical, "grasped": info["grasped"], "lifted": info["lifted"],
            "success": info["is_success"], "hold_s": info["hold_elapsed_s"]}


def draw_batch(raw, model, bank, rng, contexts, pairs):
    groups = [kind for kind in GROUPS if bank["pools"][kind]]
    chosen = np.resize(rng.permutation(groups), contexts)
    rng.shuffle(chosen)
    origins = [bank["pools"][kind][int(rng.integers(len(bank["pools"][kind])))] for kind in chosen]
    observations = np.stack([restore_physics(raw, origin) for origin in origins])
    means, _ = model.predict(observations, deterministic=True)
    # Use unbounded Gaussian draws for the likelihood, and the clipped controls for the physics.
    directions = rng.normal(size=(contexts, pairs, 6)).astype(np.float32)
    scales = np.repeat(np.linspace(.65, 1.35, pairs, dtype=np.float32)[None, :, None] * SIGMA,
                       contexts, axis=0)
    scales = np.concatenate((scales, scales), axis=1)
    actions = means[:, None] + np.concatenate((directions, -directions), axis=1) * scales
    scores = np.empty(actions.shape[:2], dtype=np.float32)
    physical = 0
    for i, origin in enumerate(origins):
        for j, proposal in enumerate(actions[i]):
            restore_physics(raw, origin)
            reward, steps, _ = weighted_action_return(raw, np.clip(proposal, -1., 1.), stable_transport_value)
            scores[i, j] = reward / 10.
            physical += steps
    return observations, means, actions, scales, scores, physical


def improve(model, batch, rng, epochs):
    observations, previous, actions, scales, scores, _ = batch
    counts = actions.shape[1]
    advantages = (scores - scores.mean(1, keepdims=True)) / np.maximum(scores.std(1, keepdims=True), .5)
    if np.max(np.abs(advantages)) < 1e-6:
        return 0
    def tensor(values):
        return torch.as_tensor(values, dtype=torch.float32, device=model.device)
    obs = tensor(np.repeat(observations, counts, axis=0))
    old = tensor(np.repeat(previous, counts, axis=0))
    samples = tensor(actions.reshape(-1, 6))
    sigma = tensor(scales.reshape(-1, 6))
    advantages = tensor(advantages.ravel())
    old_distance = ((samples - old) / sigma).square().sum(1)
    optimizer = model.actor.optimizer
    updates = 0
    for _ in range(epochs):
        order = rng.permutation(len(obs))
        for start in range(0, len(obs), 96):
            ids = order[start:start + 96]
            mean = model.actor(obs[ids], deterministic=True)
            distance = ((samples[ids] - mean) / sigma[ids]).square().sum(1)
            ratio = torch.exp((.5 * (old_distance[ids] - distance)).clamp(-15., 15.))
            advantage = advantages[ids]
            loss = -torch.minimum(ratio * advantage, ratio.clamp(.80, 1.20) * advantage).mean()
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.actor.parameters(), .5)
            optimizer.step()
            updates += 1
    return updates


def train(args):
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    parent = args.parent.resolve().parents[2]
    verify_run_sources(parent)
    parent_config = read_json(parent / "run_config.json")
    state = read_json(args.parent)
    effective = parent_config["effective"]
    parent_zip = args.parent.parent / "policy.zip"
    config = load_config()
    raw = TeacherTrainingPhysics(config=config, reward_variant="improved")
    try:
        if (effective["method"] not in (PHYSICAL_SAC, METHOD) or effective["smoke"] != args.smoke
                or parent_config.get("demonstrations") != 0 or parent_config.get("supervised_updates") != 0
                or parent_config["interface_signature"] != raw.interface_signature
                or sha256(parent_zip) != state["sha256"]["policy.zip"]):
            raise ValueError("Expected a sealed compatible physical-return SAC or grouped policy-gradient teacher")
        model = SAC.load(parent_zip, device=resolve_policy_device(args.device))
        require_learned_actions(model)
        check_policy_interface(model, raw)
        if model.num_timesteps != state["steps"] or model._n_updates != state["actor_optimizer_steps"]:
            raise ValueError("Parent decisions or optimizer counter differs from the checkpoint")
        rng = np.random.default_rng(args.seed)
        continuing = effective["method"] == METHOD
        if continuing:
            stored = args.parent.parent / "training_states.pkl"
            if sha256(stored) != state["sha256"][stored.name] or args.development_seed != effective["development_first_seed"]:
                raise ValueError("Training state bank or registered development seed series changed")
            expected_sources = read_json(parent / "source_sha256.json")
            for name in ("teacher_group_returns", "teacher_physical_returns", "teacher_physics", "teacher_revisit"):
                relative = f"edl_advanced/{name}.py"
                if sha256(ROOT / relative) != expected_sources[relative]:
                    raise ValueError(f"Group return training source differs: {name}")
            with stored.open("rb") as stream:
                bank, rng_state = pickle.load(stream)
            rng.bit_generator.state = rng_state
        else:
            bank = {"pools": {kind: [] for kind in GROUPS}, "seen": dict.fromkeys(GROUPS, 0)}
            model.actor.optimizer = torch.optim.Adam(model.actor.parameters(), lr=.00015)
        first = state.get("cycle", 0)
        if args.cycles <= first:
            raise ValueError("Cycle budget must exceed the completed parent cycles")
        physical = state["physical_steps"]
        attempts = state.get("development_attempts", 0) if continuing else 0
        contexts, pairs, batches, epochs, blocks = (4, 2, 1, 2, 2) if args.smoke else (16, 6, 8, 4, 95)
        write_json(run / "run_config.json", {"effective": {"method": METHOD, "controller": "bounded",
                   "reward_variant": "improved", "smoke": args.smoke, "seed": args.seed, "device": str(model.device),
                   "development_first_seed": args.development_seed, "contexts_per_batch": contexts, "antithetic_pairs": pairs,
                   "batches_per_cycle": batches, "epochs": epochs, "action_noise_std": SIGMA.tolist()},
                   "config": config, "interface": raw.interface_spec(), "interface_signature": raw.interface_signature,
                   "simulation_only": True, "demonstrations": 0, "supervised_updates": 0, "action_targets": 0,
                   "initialization": "reward-only native actor; clipped likelihood-ratio objective on its own physical returns",
                   "state_collection": "original empty-hand resets; reward search and native actor; snapshots contain no action labels",
                   "parent": str(args.parent.resolve()), "parent_manifest_sha256": sha256(args.parent),
                   "parent_policy_sha256": sha256(parent_zip), "parent_physical_steps": physical, "parent_cycle": first})
        best = None
        met = False
        for cycle in range(first + 1, args.cycles + 1):
            trajectories = [collect_episode(raw, model, int(rng.integers(50000000, 1200000000)), bank, rng, planning, blocks)
                            for planning in (True, False)]
            physical += sum(row["physical_steps"] for row in trajectories)
            update_count = steps = 0
            for _ in range(batches):
                batch = draw_batch(raw, model, bank, rng, contexts, pairs)
                update_count += improve(model, batch, rng, epochs)
                steps += batch[-1]
                model.num_timesteps += contexts * pairs * 2
            model._n_updates += update_count
            physical += steps
            write_json(run / f"cycle_{cycle:03d}.json", {"collection": trajectories, "group_physical_steps": steps,
                       "optimizer_steps": update_count, "cumulative_physical_steps": physical, "seen_states": bank["seen"]})
            print(f"Cycle {cycle}: {model.num_timesteps} samples, {physical} physical controls, {update_count} policy updates", flush=True)
            if cycle % 4 and cycle != args.cycles and not args.smoke:
                continue
            directory = run / "checkpoints" / str(cycle)
            directory.mkdir(parents=True)
            policy = directory / "policy.zip"
            model.save(policy)
            stored = directory / "training_states.pkl"
            with stored.open("xb") as stream:
                pickle.dump((bank, rng.bit_generator.state), stream, protocol=pickle.HIGHEST_PROTOCOL)
            digest = sha256(policy)
            frozen = SAC.load(policy, device="cpu")
            require_learned_actions(frozen)
            score = assess(frozen, raw, VALIDATION_START, 1 if args.smoke else 10, directory / "screening.json", digest)
            rank = (score["successes"], score["lifts"], score["grasps"], -score["mean_final_goal_distance_m"])
            if best is None or rank > best:
                best = rank
                shutil.copyfile(policy, run / "policy_best.zip")
            challenge = not args.smoke and (rank[0] >= 8 or cycle == args.cycles)
            start = args.development_seed + 50 * attempts
            attempts += int(challenge)
            write_json(directory / "checkpoint.json", {"cycle": cycle, "steps": model.num_timesteps,
                       "physical_steps": physical, "actor_optimizer_steps": model._n_updates, "development_attempts": attempts,
                       "registered_challenge_seed": start if challenge else None,
                       "sha256": {"policy.zip": digest, stored.name: sha256(stored)}})
            if challenge:
                report = run / f"development_{start}.json"
                subprocess.run([sys.executable, "-m", "edl_advanced.evaluate", "--run-dir", str(run), "--model", "best",
                                "--controller", "bounded", "--device", "cpu", "--episodes", "50", "--seed-start", str(start),
                                "--output", str(report)], check=True, cwd=ROOT)
                met = record_if_met(report, run / "policy_best.zip", args.goal, start)
            if met:
                break
        shutil.copyfile(policy, run / "policy_final.zip")
        write_json(run / "metrics.json", {"cycles_completed": cycle, "steps_completed": model.num_timesteps,
                   "actual_physical_steps": physical, "best_screen_successes": best[0], "development_target_met": met})
    except BaseException as exc:
        write_json(run / "run_error.json", {"type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        raw.close()


if __name__ == "__main__":
    parser = group_return_parser()
    args = parser.parse_args()
    validate_group_return_args(parser, args)
    train(args)
