"""Reward-only parameter search on full empty-hand episodes of a trained native SAC actor."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import torch
from stable_baselines3 import SAC

from .env import ROOT
from .evaluate import check_policy_interface, verify_run_sources
from .policy_review import require_learned_actions
from .task import GOAL_XY
from .teacher_physics import TeacherTrainingPhysics
from .train import snapshot_sources
from .train_teacher import METHOD as SAC_METHOD, VALIDATION_START, assess, mean_layer, parent_checkpoint, sha256, write_json
from scripts.continue_teacher import load, record_if_met
from scripts.run_experiment import episode_search_parser, validate_episode_search_args


METHOD = "episodic cross-entropy search on full empty-hand physical returns"


def output_basis(model, replay, rng):
    """Use only unlabeled training observations to span directions of variation in the frozen hidden layer."""
    count = replay.buffer_size if replay.full else replay.pos
    size = min(count * replay.n_envs, 4096)
    indices = rng.choice(count * replay.n_envs, size, replace=False)
    obs = torch.as_tensor(replay.observations.reshape(-1, *replay.obs_shape)[indices], device=model.device)
    with torch.no_grad():
        features = model.actor.extract_features(obs, model.actor.features_extractor)
        hidden = model.actor.latent_pi(features).cpu().numpy().astype(float)
    center = hidden.mean(axis=0)
    _, values, rows = np.linalg.svd(hidden - center, full_matrices=False)
    directions = rows[:3] / np.maximum(values[:3, None] / np.sqrt(size), .15)
    return center, directions


def apply_parameters(model, basis, parameters):
    base_weight, base_bias, center, directions = basis
    offsets = parameters[:, 1:] @ directions
    layer = mean_layer(model)
    with torch.no_grad():
        layer.weight.copy_(torch.as_tensor(base_weight + offsets))
        layer.bias.copy_(torch.as_tensor(base_bias + parameters[:, 0] - offsets @ center))


def setup_worker(policy, expected, config, basis):
    global worker_env, worker_model, worker_basis
    torch.set_num_threads(1)
    if sha256(policy) != expected:
        raise ValueError("The sealed SAC donor changed")
    worker_env = TeacherTrainingPhysics(config=config, reward_variant="improved")
    worker_model = SAC.load(policy, device="cpu")
    require_learned_actions(worker_model)
    check_policy_interface(worker_model, worker_env)
    worker_basis = basis


def score_episode(raw, model, seed, horizon):
    obs, _ = raw.reset(seed=int(seed))
    carried = 0.
    for steps in range(1, horizon + 1):
        action, _ = model.predict(obs, deterministic=True)
        obs, _, terminated, truncated, info = raw.step(action)
        if info["lifted"] and raw._state()["both_jaws_loaded"]:
            distance = np.linalg.norm(np.asarray(info["cube_xyz"][:2]) - GOAL_XY)
            carried = max(carried, float(np.exp(-distance / .04)))
        if terminated or truncated:
            break
    reward = (100. * info["is_success"] + 3. * info["grasped"] + 8. * info["lifted"]
              + 8. * carried + 2. * info["hold_elapsed_s"] - .001 * steps)
    return {"seed": int(seed), "steps": steps, "success": bool(info["is_success"]), "grasped": bool(info["grasped"]),
            "lifted": bool(info["lifted"]), "hold_s": info["hold_elapsed_s"], "score": float(reward),
            "reason": info["termination_reason"] or "training_cutoff"}


def score_candidate(work):
    parameters, seeds, horizon = work
    apply_parameters(worker_model, worker_basis, parameters)
    return [score_episode(worker_env, worker_model, seed, horizon) for seed in seeds]


def rank(rows):
    return sum(row["success"] for row in rows), float(np.mean([row["score"] for row in rows]))


def generation(pool, rng, state, smoke):
    incumbent, mean, spread = (np.array(state[k]) for k in ("incumbent", "mean", "spread"))
    pairs, cases, retest, horizon = (1, 1, 1, 3) if smoke else (5, 6, 10, 240)
    delta = rng.normal(size=(pairs, *mean.shape)) * spread
    population = np.concatenate(([incumbent, mean], mean + delta, mean - delta))
    def evaluate(candidates, count):
        seeds = rng.choice(1000000000, count, replace=False) + 1000000000
        return list(pool.map(score_candidate, [(p, seeds, horizon) for p in candidates]))
    first = evaluate(population, cases)
    order = sorted(range(len(first)), key=lambda i: rank(first[i]), reverse=True)
    elite = population[order[:max(2, len(order) // 3)]]
    proposal = elite.mean(axis=0)
    finalists = np.stack([incumbent, population[order[0]], proposal])
    second = evaluate(finalists, retest)
    winner = max(range(len(second)), key=lambda i: rank(second[i]))
    next_mean = .35 * mean + .35 * proposal + .30 * finalists[winner]
    next_spread = np.clip(.6 * spread + .4 * elite.std(axis=0), .09, .8)
    updated = {"incumbent": finalists[winner].tolist(), "mean": next_mean.tolist(), "spread": next_spread.tolist()}
    return updated, {"population": population.tolist(), "screen": first, "finalists": finalists.tolist(),
                     "retest": second, "winner": winner,
                     "controls": sum(r["steps"] for batch in first + second for r in batch)}


def train(args):
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    manifest = args.parent.resolve()
    parent = manifest.parents[2]
    verify_run_sources(parent)
    cfg = load(parent / "run_config.json")
    config = cfg["config"]
    raw = TeacherTrainingPhysics(config=config, reward_variant="improved")
    try:
        checkpoint = load(manifest)
        method = cfg["effective"]["method"]
        if (method not in (SAC_METHOD, METHOD) or cfg["effective"]["smoke"] != args.smoke
                or cfg.get("supervised_updates") != 0 or cfg.get("demonstrations") != 0
                or cfg["interface_signature"] != raw.interface_signature):
            raise ValueError("Expected a compatible checkpoint trained entirely from physical rewards")
        policy = manifest.parent / "policy.zip"
        if sha256(policy) != checkpoint["sha256"][policy.name]:
            raise ValueError("Parent native actor hash mismatch")
        rng = np.random.default_rng(args.seed)
        start = physical = attempts = 0
        if method == METHOD:
            stored = manifest.parent / "search_state.json"
            if (sha256(stored) != checkpoint["sha256"][stored.name]
                    or sha256(Path(__file__)) != cfg["search_source_sha256"]
                    or sha256(Path(__file__).with_name("teacher_physics.py")) != cfg["physics_source_sha256"]
                    or args.development_seed != cfg["effective"]["development_first_seed"]):
                raise ValueError("Search state, sources or registered development seed series changed")
            saved = load(stored)
            base = Path(cfg["base_policy"])
            if sha256(base) != cfg["base_policy_sha256"]:
                raise ValueError("Original SAC donor changed")
            basis = [np.array(item) for item in saved["basis"]]
            state = saved["distribution"]
            start, physical, attempts = saved["generation"], saved["controls"], saved["development_attempts"]
            rng.bit_generator.state = saved["rng"]
            model = SAC.load(base, device="cpu")
        else:
            parent_checkpoint(manifest, raw, args.smoke)
            base = policy
            model = SAC.load(base, device="cpu")
            if model.num_timesteps != checkpoint["steps"] or model._n_updates != checkpoint["updates"]:
                raise ValueError("Base SAC training counters differ from its checkpoint")
            model.load_replay_buffer(manifest.parent / "replay.pkl")
            center, directions = output_basis(model, model.replay_buffer, rng)
            model.replay_buffer = None
            layer = mean_layer(model)
            basis = [layer.weight.detach().numpy().copy(), layer.bias.detach().numpy().copy(), center, directions]
            shape = (layer.out_features, 1 + len(directions))
            scale = np.full(shape, .28)
            scale[:, 0] = .45
            state = {"incumbent": np.zeros(shape).tolist(), "mean": np.zeros(shape).tolist(), "spread": scale.tolist()}
        if args.generations <= start:
            raise ValueError("The new generation budget must exceed the sealed generation")
        require_learned_actions(model)
        check_policy_interface(model, raw)
        base_sha = sha256(base)
        write_json(run / "run_config.json", {"effective": {"method": METHOD, "controller": "bounded",
                   "reward_variant": "improved", "smoke": args.smoke, "seed": args.seed, "workers": args.workers,
                   "development_first_seed": args.development_seed, "generations": args.generations,
                   "training_horizon_controls": 3 if args.smoke else 240}, "config": config, "interface": raw.interface_spec(),
                   "interface_signature": raw.interface_signature, "simulation_only": True, "demonstrations": 0,
                   "supervised_updates": 0, "action_targets": 0, "base_policy": str(base), "base_policy_sha256": base_sha,
                   "base_sac_steps": model.num_timesteps, "base_sac_gradient_updates": model._n_updates,
                   "parent_manifest": str(manifest), "parent_manifest_sha256": sha256(manifest),
                   "parent_generation": start, "parent_search_controls": physical,
                   "search_source_sha256": sha256(Path(__file__)),
                   "physics_source_sha256": sha256(Path(__file__).with_name("teacher_physics.py")),
                   "training": "Paired original empty resets; candidate output weights ranked by realized episode return"})
        best = None
        met = False
        with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn"), initializer=setup_worker,
                                 initargs=(base, base_sha, config, basis)) as pool:
            for gen in range(start + 1, args.generations + 1):
                state, evidence = generation(pool, rng, state, args.smoke)
                physical += evidence["controls"]
                write_json(run / f"generation_{gen:03d}.json", evidence)
                print(f"Generation {gen}: paired retest {[rank(x)[0] for x in evidence['retest']]}, "
                      f"{physical} physical controls", flush=True)
                if not (args.smoke or gen % 4 == 0 or gen == args.generations):
                    continue
                directory = run / "checkpoints" / str(gen)
                directory.mkdir(parents=True)
                apply_parameters(model, basis, np.array(state["incumbent"]))
                policy = directory / "policy.zip"
                model.save(policy)
                digest = sha256(policy)
                frozen = SAC.load(policy, device="cpu")
                require_learned_actions(frozen)
                score = assess(frozen, raw, VALIDATION_START, 1 if args.smoke else 10, directory / "screening.json", digest)
                candidate = score["successes"], score["lifts"], score["grasps"], -score["mean_final_goal_distance_m"]
                if best is None or candidate > best:
                    best = candidate
                    shutil.copyfile(policy, run / "policy_best.zip")
                challenge = not args.smoke and (candidate[0] >= 8 or gen == args.generations)
                first_seed = args.development_seed + attempts * 50
                attempts += int(challenge)
                stored = directory / "search_state.json"
                write_json(stored, {"distribution": state, "basis": [np.asarray(item).tolist() for item in basis],
                           "generation": gen, "controls": physical, "rng": rng.bit_generator.state,
                           "development_attempts": attempts})
                write_json(directory / "checkpoint.json", {"generation": gen, "physical_search_controls": physical,
                           "base_sac_steps": model.num_timesteps, "development_seed": first_seed if challenge else None,
                           "sha256": {policy.name: digest, stored.name: sha256(stored)}})
                if challenge:
                    report = run / f"development_{first_seed}.json"
                    subprocess.run([sys.executable, "-m", "edl_advanced.evaluate", "--run-dir", str(run),
                                    "--model", "best", "--controller", "bounded", "--device", "cpu", "--episodes", "50",
                                    "--seed-start", str(first_seed), "--output", str(report)], cwd=ROOT, check=True)
                    met = record_if_met(report, run / "policy_best.zip", args.goal, first_seed)
                if met:
                    break
        shutil.copyfile(policy, run / "policy_final.zip")
        write_json(run / "metrics.json", {"generations_completed": gen, "physical_search_controls": physical,
                   "base_sac_steps": model.num_timesteps, "base_sac_gradient_updates": model._n_updates,
                   "best_screen_successes": best[0], "development_target_met": met})
    except BaseException as exc:
        write_json(run / "run_error.json", {"type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        raw.close()


if __name__ == "__main__":
    parser = episode_search_parser()
    args = parser.parse_args()
    validate_episode_search_args(parser, args)
    train(args)
