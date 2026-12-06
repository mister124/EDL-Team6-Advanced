"""Collect candidate 42's final actions on teacher and student trajectories in bounded simulation."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import shutil

import numpy as np

from .environment_factory import make_environment
from .evaluate import check_policy_interface, verify_run_sources


TEACHER_SHA = "20d8eb3cc2420260f4d3f3408231f422246f20138c97e4ed8814d6506480f032"
# Each range is [first seed, number of layouts]. Reserve the test before generating any data.
PLAN = {"demonstrations": [811000, 192], "dagger_1": [813000, 64], "dagger_2": [814000, 64],
        "rl_seed_start": 830000, "validation": [820000, 12], "holdout": [924200, 50],
        "selection": "PPO checkpoints only: validation successes, lifts, then mean return"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)


def copy_environment(source, target):
    for name in ("run_config.json", "source_sha256.json", "model_sha256.json"):
        shutil.copyfile(source / name, target / name)


def collect_shard(teacher_dir, seeds, shard, student_path, teacher_fraction):
    import torch
    from stable_baselines3 import PPO, SAC

    torch.set_num_threads(1)
    teacher = SAC.load(teacher_dir / "policy_first_lift.zip", device="cpu")
    student = PPO.load(student_path, device="cpu") if student_path is not None else None
    snapshot = json.loads((teacher_dir / "run_config.json").read_text(encoding="utf-8"))
    env = make_environment("bounded", config=snapshot["config"], reward_variant="improved")
    observations, labels, lengths, rows = [], [], [], []
    teacher_steps = 0
    try:
        check_policy_interface(teacher, env)
        if student is not None:
            check_policy_interface(student, env)
        for seed in seeds:
            rng = np.random.default_rng(seed + 1000000)
            obs, initial = env.reset(seed=seed)
            start = len(labels)
            while True:
                target, _ = teacher.predict(obs, deterministic=True)
                observations.append(obs.copy())
                labels.append(target.copy())
                if student is None or rng.random() < teacher_fraction:
                    applied = target
                    teacher_steps += 1
                else:
                    applied, _ = student.predict(obs, deterministic=True)
                obs, _, terminated, truncated, info = env.step(applied)
                # DAgger needs recoverable mistakes, including failed attempts. Limit duplicate late states.
                if terminated or truncated or (student is not None and len(labels) - start >= 260):
                    break
            lengths.append(len(labels) - start)
            rows.append({"seed": seed, "initial_cube_pose": initial["initial_cube_pose"],
                         "success": info["is_success"], "steps": lengths[-1]})
    finally:
        env.close()
    with shard.open("xb") as stream:
        np.savez_compressed(stream, observations=np.array(observations, np.float32),
                            targets=np.array(labels, np.float32), lengths=np.array(lengths, np.int32))
    return {"file": shard.name, "sha256": sha256(shard), "pairs": len(labels), "teacher_steps": teacher_steps,
            "student_steps": len(labels) - teacher_steps, "trials": rows}


def collect(teacher_dir, output, split, workers, student_path=None, teacher_fraction=1.):
    archive = teacher_dir / "policy_first_lift.zip"
    if sha256(archive) != TEACHER_SHA:
        raise ValueError("Expected the delivered first-lift candidate 42")
    verify_run_sources(teacher_dir)
    first, count = PLAN[split]
    output.mkdir()
    # Small durable shards also let an interrupted collection retain its completed evidence.
    tasks = []
    with ProcessPoolExecutor(max_workers=min(workers, count), mp_context=get_context("spawn")) as pool:
        for start in range(first, first + count, 8):
            seeds = list(range(start, min(start + 8, first + count)))
            tasks.append(pool.submit(collect_shard, teacher_dir, seeds, output / f"pairs_{start}.npz",
                                     student_path, teacher_fraction))
        shards = []
        for task in as_completed(tasks):
            shards.append(task.result())
            if len(shards) % 4 == 0 or len(shards) == len(tasks):
                print(f"{split}: {len(shards)}/{len(tasks)} shards", flush=True)
    report = {"split": split, "teacher_sha256": TEACHER_SHA,
              "student_sha256": sha256(student_path) if student_path else None,
              "teacher_action_probability": teacher_fraction, "shards": sorted(shards, key=lambda item: item["file"])}
    write_json(output / "manifest.json", report)
    print(f"{split}: {sum(x['pairs'] for x in shards)} labelled steps", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teacher-dir", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    args.run_dir.mkdir(parents=True)
    verify_run_sources(args.teacher_dir)
    write_json(args.run_dir / "protocol.json", {"plan": PLAN, "teacher_dir": str(args.teacher_dir.resolve()),
               "teacher_sha256": TEACHER_SHA})
    copy_environment(args.teacher_dir, args.run_dir)
    collect(args.teacher_dir, args.run_dir / "demonstrations", "demonstrations", args.workers)


if __name__ == "__main__":
    main()
