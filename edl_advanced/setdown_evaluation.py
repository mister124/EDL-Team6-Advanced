"""Deterministic scoring of sealed SAC checkpoints on empty-hand trials only."""

from collections import Counter
import secrets

import numpy as np
import torch

from .side_grasp import PoseTrial, SideGeometry, PROTOCOL
from .side_grasp_evaluation import checked_actor
from .teacher_pose_coverage import EmptyPoseCoverage
from .teacher_setdown import (MAX_REVERSE, MIN_ROLL, PAN_RANGE, LIFT_RANGE, SPEED,
                              SetdownEvaluation, arm_offset, sample_frame)
from .train_teacher import sha256, write_json


TARGET = 95
DEV_SEED = 41_300_000
STANDARD_N = 200
PER_CELL = 5
PROTOCOL_SETDOWN = {
    "side_grasp": PROTOCOL, "min_loaded_wrist_roll_rad": MIN_ROLL,
    "max_negative_approach_rad": MAX_REVERSE, "max_downward_m_s": SPEED,
    "release": "First unloading after lift. Floor contact in goal while loaded and at release. No re-lift.",
    "development": "One fixed empty start per (X, Y, yaw) cell, standard robot start",
    "development_seed": DEV_SEED, "ordinary_full_task_trials": STANDARD_N,
    "stress_trials_per_xy_yaw_cell": PER_CELL, "arm_pan_lift_offsets_rad": [PAN_RANGE, LIFT_RANGE],
    "required_percent": TARGET, "gates": "development, each stress XY region and fresh ordinary full-task trials",
}


def grid_cases(seed, stress):
    """One balanced grid for selection and a separate grid including workspace edges and arm jitter."""
    rng = np.random.default_rng(seed)
    cases = []
    for cell in np.ndindex(EmptyPoseCoverage.shape):
        for rep in range(PER_CELL if stress else 1):
            pose = [float(rng.uniform(edge[i], edge[i + 1]))
                    for edge, i in zip(EmptyPoseCoverage.edges, cell)]
            if stress and rep == 0:
                for axis in range(2):
                    if cell[axis] in (0, 2):
                        pose[axis] = float(EmptyPoseCoverage.edges[axis][0 if cell[axis] == 0 else -1])
            pose[2] = float((pose[2] + rng.integers(4) * np.pi / 2 + np.pi) % (2 * np.pi) - np.pi)
            options = {"cube_pose": pose}
            if stress:
                options["arm_offset"] = arm_offset(rng)
            cases.append((seed + len(cases), options))
    return cases


def init_evaluation(config):
    global evaluation_env, cached
    torch.set_num_threads(1)
    evaluation_env = SetdownEvaluation(config=config, reward_variant="improved")
    cached = None


def run_trial(job):
    global cached
    policy, digest, seed, options = job
    env = evaluation_env
    if cached is None or cached[0] != digest:
        cached = digest, checked_actor(policy, digest, env)
    actor = cached[1]
    geometry, trial = SideGeometry(env), PoseTrial()
    obs, info = env.reset(seed=seed, options=options)
    if info["grasped"] or info["lifted"]:
        raise ValueError("Evaluation must start empty-handed")
    sample_frame(env, geometry, trial, env._state())
    steps = 0
    while True:
        action, _ = actor.predict(obs, deterministic=True)
        obs, _, done, truncated, info = env.step(action)
        sample_frame(env, geometry, trial, env._state())
        steps += 1
        if done or truncated:
            break
    return {"seed": seed, "initial_cube_pose": info["initial_cube_pose"], "steps": steps,
            "arm_offset": options.get("arm_offset", [0., 0.]), "elapsed_s": info["elapsed_s"],
            "hold_elapsed_s": info["hold_elapsed_s"], "physical_reason": info["termination_reason"],
            "final_cube_xyz": info["cube_xyz"], **env.trace.report(trial.report(info))}


def summarize(rows, split):
    cells = np.zeros((*EmptyPoseCoverage.shape, 2), dtype=int)
    for row in rows:
        cells[EmptyPoseCoverage.cell(row["initial_cube_pose"])] += [int(row["success"]), 1]
    regions = cells.sum(axis=2)
    wins = int(regions[:, :, 0].sum())
    count = len(rows)
    sizes = {"development": 1, "stress": PER_CELL}
    complete = (count == STANDARD_N if split == "ordinary"
                else split in sizes and bool((cells[..., 1] == sizes[split]).all()))
    complete &= len({row["seed"] for row in rows}) == count
    passed = complete and 100 * wins >= TARGET * count
    if split == "stress":
        passed &= bool((100 * regions[..., 0] >= TARGET * regions[..., 1]).all())
    return {"split": split, "episodes": count, "successes": wins, "passed": passed,
            "success_rate": wins / count if count else None,
            "xy_wins_trials": regions.tolist(), "xy_yaw_wins_trials": cells.tolist(),
            "counts": {key: sum(bool(row[key]) for row in rows)
                       for key in ("opposing_grasp", "side_lift", "carried_into_goal", "correct_roll",
                                   "supported_setdown", "physical_placement", "side_success")},
            "air_releases": sum(r["first_release_s"] is not None and not r["supported"] for r in rows),
            "physical_reasons": dict(Counter(r["physical_reason"] for r in rows))}


def assess(pool, directory, digest, smoke):
    policy = directory / "policy.zip"

    def evaluate(split, cases):
        jobs = [(policy, digest, seed, options) for seed, options in cases]
        rows = list(pool.map(run_trial, jobs))
        if [row["seed"] for row in rows] != [case[0] for case in cases] or sha256(policy) != digest:
            raise ValueError("Evaluation seed order or frozen policy changed")
        result = summarize(rows, split)
        write_json(directory / f"{split}.json", {**result, "policy_sha256": digest, "trials": rows})
        print(f"{directory.name} {split} strict {result['successes']}/{len(rows)} "
              f"air releases {result['air_releases']}", flush=True)
        return result["passed"]

    if smoke:
        evaluate("smoke", [(DEV_SEED, {}), grid_cases(DEV_SEED + 100, True)[0]])
        return False
    if not evaluate("development", grid_cases(DEV_SEED, False)):
        return False
    # Draw disjoint, fresh seed domains only after this candidate has been sealed.
    # Preserve every attempt, including failed confirmations. Never feed these trials to SAC.
    stress_seed = (1 << 48) + secrets.randbits(46)
    ordinary_seed = (1 << 49) + secrets.randbits(46)
    write_json(directory / "confirmation.json", {"policy_sha256": digest, "stress_seed": stress_seed,
                                                "ordinary_seed": ordinary_seed})
    if not evaluate("stress", grid_cases(stress_seed, True)):
        return False
    return evaluate("ordinary", [(ordinary_seed + i, {}) for i in range(STANDARD_N)])
