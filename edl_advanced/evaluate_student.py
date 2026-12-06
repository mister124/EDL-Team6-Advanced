"""Evaluate a frozen direct-action PPO student in the original unwrapped task."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import sys

import numpy as np

from .environment_factory import make_environment
from .evaluate import evaluate_model, verify_run_sources


def score_seeds(run, policy_file, seeds):
    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.policies import ActorCriticPolicy
    from stable_baselines3.common.torch_layers import FlattenExtractor
    from .control_candidate import BoundedControlCandidate

    torch.set_num_threads(1)
    config = json.loads((run / "run_config.json").read_text(encoding="utf-8"))["config"]
    model = PPO.load(policy_file, device="cpu")
    env = make_environment("bounded", config=config, reward_variant="improved")
    try:
        policy = model.policy
        if (type(env) is not BoundedControlCandidate or type(policy) is not ActorCriticPolicy
                or type(policy.features_extractor) is not FlattenExtractor
                or type(policy.action_net) is not torch.nn.Linear
                or any(type(layer) not in (torch.nn.Linear, torch.nn.ReLU) for layer in policy.mlp_extractor.policy_net)):
            raise ValueError("Expected the plain feed-forward PPO actor and unwrapped bounded environment")
        rows = evaluate_model(model, env, seeds)["trials"]
        if any(name in sys.modules for name in ("edl_advanced.first_lift_policy", "edl_advanced.placement_policy")):
            raise RuntimeError("A teacher or task-specific action policy was imported in the evaluation process")
        return rows
    finally:
        env.close()


def score(run, policy_file, first, count, workers):
    verify_run_sources(run)
    seeds = np.arange(first, first + count)
    chunks = [group.tolist() for group in np.array_split(seeds, min(count, workers))]
    with ProcessPoolExecutor(max_workers=len(chunks), mp_context=get_context("spawn")) as pool:
        futures = [pool.submit(score_seeds, run, policy_file, group) for group in chunks]
        rows = sorted((row for future in futures for row in future.result()), key=lambda row: row["seed"])
    if ([row["seed"] for row in rows] != seeds.tolist()
            or len({tuple(row["initial_cube_pose"]) for row in rows}) != count):
        raise RuntimeError("Missing or duplicate evaluation layout")
    return {"policy_sha256": hashlib.sha256(policy_file.read_bytes()).hexdigest(), "episodes": count,
            "successes": sum(row["success"] for row in rows), "grasps": sum(row["grasped"] for row in rows),
            "lifts": sum(row["lifted"] for row in rows), "mean_return": float(np.mean([row["episode_return"] for row in rows])),
            "termination_counts": dict(Counter(row["termination_reason"] for row in rows)),
            "teacher_loaded": False, "task_action_overrides": False, "device": "cpu", "simulation_state_observation": True,
            "action_path": "plain PPO.predict(observation, deterministic=True) -> bounded env.step(action)", "trials": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.output.exists() or args.workers < 1:
        parser.error("Choose a new output path and positive worker count")
    frozen = json.loads((args.run_dir / "frozen.json").read_text(encoding="utf-8"))
    policy_file = args.run_dir / frozen["file"]
    if hashlib.sha256(policy_file.read_bytes()).hexdigest() != frozen["sha256"]:
        raise ValueError("Frozen checkpoint SHA256 mismatch")
    report = score(args.run_dir, policy_file, *frozen["holdout"], args.workers)
    seen = {tuple(pose) for pose in json.loads((args.run_dir / "seen_poses.json").read_text(encoding="utf-8"))}
    if any(tuple(trial["initial_cube_pose"]) in seen for trial in report["trials"]):
        raise ValueError("A held-out starting pose was used before freezing")
    report["overlap_with_training_or_validation_poses"] = 0
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(f"Student alone: {report['successes']}/{report['episodes']} full placements; {args.output}", flush=True)


if __name__ == "__main__":
    main()
