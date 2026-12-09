"""Learn policy preferences from counterfactual physical returns, before native six-action SAC."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .env import ROOT, load_config
from .task import GOAL_XY
from .teacher_actor_network import combined_action, load_skills, read_json, read_skill
from .teacher_carry_states import load_bank
from .teacher_curriculum import TeacherCurriculum, _geometry
from .teacher_release_search import eligible_seeds
from .teacher_revisit import capture_physics as capture, restore_physics as restore
from .teacher_skill_trials import carry_seeds
from .train import snapshot_sources
from .train_teacher import sha256, write_json
from scripts.run_experiment import option_parser, validate_option_args


_env = _actors = _carried = None


def setup(records):
    global _env, _actors, _carried
    torch.set_num_threads(1)
    _env = TeacherCurriculum(load_config(), "contact")
    _, _actors = load_skills(records, _env.unwrapped)
    release = records["release"]
    bank_hash = release["description"].get("post_carry_bank_sha256")
    _carried = None
    if bank_hash:
        directory = Path(release["directory"])
        bank = load_bank(directory / "post_carry_states.pkl", bank_hash)
        _carried = {seed: bank[seed] for seed in read_json(directory / "protocol.json")["training"]}


def utility(raw):
    state = raw._state()
    reach, alignment, distance = _geometry(raw, state)
    firm = state["both_jaws_loaded"] and not state["unsafe_collision"]
    if not raw.monitor.lifted:
        return float(18. * np.exp(-reach / .035) * (.45 + .55 * alignment)
                     + 14. * firm + 4. * raw.monitor.grasped)
    near = np.exp(-distance / .04)
    supported = state["floor_contact"] and raw.task_state["entire_supporting_face_in_goal"]
    lifted = firm and not state["floor_contact"]
    return float(15. + 20. * lifted + 45. * near + 20. * lifted * near
                 + 35. * supported + 16. * state["placement_candidate"]
                 + 32. * min(raw.monitor.hold_elapsed_s / 2., 1.) + 100. * raw.monitor.success)


def branch(raw, actor, state, horizon):
    obs = restore(raw, state)
    initial = utility(raw)
    area = peak = 0.
    for steps in range(1, horizon + 1):
        obs, _, done, truncated, info = raw.step(actor(obs))
        change = utility(raw) - initial
        if done and not info["is_success"]:
            change -= 30.
        peak = max(peak, change)
        area += change
        if done or truncated:
            # A physical terminal outcome is absorbing for the rest of this comparison.
            area += (horizon - steps) * change
            break
    score = .45 * area / horizon + .35 * change + .20 * peak
    return float(score), steps


def collect(job):
    group, seed, gate, round_number = job
    rng = np.random.default_rng([seed, round_number])
    raw = _env.unwrapped
    if group.startswith("post_carry_"):
        phase = group.removeprefix("post_carry_")
        if phase not in _carried[seed]:
            return [], 0
        obs = restore(raw, _carried[seed][phase])
        choice = 2 if phase == "ready" else 1
    elif group == "empty":
        obs, _ = raw.reset(seed=seed)
        choice = 0
    else:
        obs, info = _env.reset(seed=seed)
        if info["curriculum_start"] != "loaded" or not info["lifted"]:
            raise ValueError("Lost the registered physical practice start")
        choice = 1 if group == "loaded_away" else 2
    # This sampling policy only chooses which physical training states to visit.
    # At every sampled state all three reward-trained alternatives face identical physics.
    if rng.random() < .25:
        choice = int(rng.integers(3))
    on_policy = gate is not None and rng.random() < .75
    sample_times = {0, int(rng.integers(3, 10)), int(rng.integers(11, 23)),
                    int(rng.integers(24, 43)), int(rng.integers(44, 78))}
    rows = []
    rollout_steps = 0
    for step in range(max(sample_times) + 1):
        if step in sample_times:
            state = capture(raw)
            horizon = 88 if group.startswith("post_carry_") else 56
            branch_results = [branch(raw, actor, state, horizon) for actor in _actors]
            obs = restore(raw, state)
            rows.append({"group": group, "seed": seed, "rollout_step": step, "observation": obs.tolist(),
                         "returns": [r[0] for r in branch_results], "branch_steps": [r[1] for r in branch_results]})
        if step == max(sample_times):
            break
        action = combined_action(_actors, gate, obs) if on_policy else _actors[choice](obs)
        obs, _, done, truncated, _ = raw.step(action)
        rollout_steps += 1
        if done or truncated:
            break
    return rows, rollout_steps


def fit_gate(rows, seed, physical_features_only=False):
    """Maximize the expected observed return under a trainable hierarchical categorical policy."""
    torch.manual_seed(seed)
    obs = torch.tensor([row["observation"] for row in rows], dtype=torch.float32)
    center = obs.mean(0)
    scale = obs.std(0, unbiased=False).clamp_min(.04)
    dimensions = 19 if physical_features_only else obs.shape[1]
    x = ((obs - center) / scale)[:, :dimensions]
    rewards = torch.tensor([row["returns"] for row in rows], dtype=torch.float32)
    advantage = (rewards - rewards.mean(1, keepdim=True)) / rewards.std(1, unbiased=False, keepdim=True).clamp_min(5.)
    policy = nn.Sequential(nn.Linear(dimensions, 48), nn.ReLU(), nn.Linear(48, 2))
    optimizer = torch.optim.Adam(policy.parameters(), lr=.003, weight_decay=.00008)
    batch = min(len(rows), 192)
    for _ in range(650):
        idx = torch.randint(len(rows), (batch,))
        carry, release = policy(x[idx]).sigmoid().unbind(1)
        probs = torch.stack(((1. - release) * (1. - carry), (1. - release) * carry, release), dim=1)
        entropy = -(probs * probs.clamp_min(1e-8).log()).sum(1)
        objective = (probs * advantage[idx]).sum(1) + .025 * entropy
        optimizer.zero_grad()
        (-objective.mean()).backward()
        optimizer.step()
    weight = torch.nn.functional.pad(policy[0].weight.detach(), (0, obs.shape[1] - dimensions))
    return {"center": center.tolist(), "scale": scale.tolist(),
            "first_weight": weight.tolist(), "first_bias": policy[0].bias.detach().tolist(),
            "last_weight": policy[2].weight.detach().tolist(), "last_bias": policy[2].bias.detach().tolist()}


def run_search(args):
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    records = {name: read_skill(getattr(args, name), name) for name in ("grasp", "carry", "release")}
    post_carry = records["release"]["description"].get("post_carry_bank_sha256")
    if post_carry:
        release_dir = Path(records["release"]["directory"])
        release_protocol = read_json(release_dir / "protocol.json")
        training_seeds = release_protocol["training"]
        if records["carry"]["sha256"] != release_protocol["post_carry_collection"]["carry_frozen"]:
            raise ValueError("Post-carry release must use the matching frozen carry policy")
    env = TeacherCurriculum(load_config(), "contact")
    try:
        load_skills(records, env.unwrapped)
        banks = []
        for i in range(args.rounds):
            start = args.training_seed_start + i * 30000
            banks.append({"empty": list(range(start, start + args.cases)),
                          "loaded_away": carry_seeds(env, start + 10000, args.cases),
                          "loaded_over_goal": eligible_seeds(env, start + 20000, args.cases)})
            if post_carry:
                chosen = np.random.default_rng([args.seed, i]).choice(
                    training_seeds, min(args.cases, len(training_seeds)), replace=False).tolist()
                banks[-1].update(post_carry_approach=chosen, post_carry_ready=chosen)
    finally:
        env.close()
    write_json(run / "protocol.json", {"method": "policy gradient on counterfactual physical returns",
               "skills": records, "seed": args.seed, "rounds": banks, "branch_horizon": 56,
               "post_carry_branch_horizon": 88 if post_carry else None,
               "gate_observation_indices": list(range(19 if post_carry else 26)),
               "demonstrations": 0, "supervised_updates": 0, "full_task_evaluation": False})
    rows, gate = [], None
    total_steps = 0
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn"),
                             initializer=setup, initargs=(records,)) as pool:
        for i, bank in enumerate(banks):
            jobs = [(group, seeds[index], gate, i) for index in range(max(map(len, bank.values())))
                    for group, seeds in bank.items() if index < len(seeds)]
            new_rows = []
            for examples, rollout_steps in pool.map(collect, jobs):
                new_rows.extend(examples)
                total_steps += rollout_steps + sum(sum(r["branch_steps"]) for r in examples)
            rows.extend(new_rows)
            gate = fit_gate(rows, args.seed + i, physical_features_only=bool(post_carry))
            write_json(run / f"round_{i+1}_returns.json", new_rows)
            write_json(run / f"round_{i+1}_policy.json", {"gate": gate, "physical_steps": total_steps})
            print(f"Reward-trained options round {i+1}: {len(rows)} states, {total_steps} physical steps", flush=True)
    frozen = run / "frozen.json"
    write_json(frozen, {"skills": records, "gate": gate, "training_steps": total_steps,
                        "rounds": args.rounds, "contexts": len(rows), "demonstrations": 0, "supervised_updates": 0})
    write_json(run / "result.json", {"frozen_sha256": sha256(frozen), "training_steps": total_steps})


if __name__ == "__main__":
    parser = option_parser()
    args = parser.parse_args()
    validate_option_args(parser, args)
    run_search(args)
