"""Match privileged SAC actions to synchronous YOLO observations on varied teacher trajectories."""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
from pathlib import Path
import shutil
import sys

import numpy as np
import torch

from scripts.run_experiment import setdown_pairs_args
from .distill_setdown import load_teacher
from .env import ROOT, load_config
from .evaluate import resolve_policy_device
from .setdown_sensor import BLUE, TopCamera, YAW_CODE, YawTracker, detector_evidence
from .side_grasp_evaluation import checked_actor
from .teacher_pose_coverage import EmptyPoseCoverage
from .teacher_setdown import SetdownTraining, arm_offset
from .train import snapshot_sources
from .train_teacher import sha256, write_json


CAP = 120
BATCH = 16
CELLS = list(np.ndindex(EmptyPoseCoverage.shape))


def cases(first, rounds):
    """Each round covers every XY/yaw cell. Hold out whole episodes in every cell."""
    rng = np.random.default_rng(first)
    for rep in range(rounds):
        for i, cell in enumerate(CELLS):
            pose = [float(rng.uniform(e[k], e[k + 1])) for e, k in zip(EmptyPoseCoverage.edges, cell)]
            if rep % 4 == 2:
                for axis, k in enumerate(cell[:2]):
                    if k != 1:
                        pose[axis] = float(EmptyPoseCoverage.edges[axis][0 if k == 0 else -1])
            pose[2] = float((pose[2] + rng.integers(4) * np.pi / 2 + np.pi) % (2 * np.pi) - np.pi)
            options = {"cube_pose": pose}
            if rep % 2:
                options["arm_offset"] = arm_offset(rng)
            blue, arm = list(BLUE), None
            if rep % 3:
                blue = rng.uniform([.02, .12, .55], [.08, .29, .94]).tolist()
                arm = rng.uniform(.48, .83, 3).tolist()
            yield {"seed": first + rep * len(CELLS) + i, "options": options, "cell": list(cell),
                   "check": (rep + i) % min(rounds, 11) == 0, "blue": blue, "arm": arm,
                   "noise_std": [0., .035, .075, 0., .015][rep % 5]}


def init_collector(config, policy, digest, evidence, output):
    global env, teacher, camera, directory
    torch.set_num_threads(1)
    env = SetdownTraining(config=config, reward_variant="improved")
    teacher = checked_actor(policy, digest, env)
    camera = TopCamera(env, evidence)
    directory = output


def collect(case):
    seed = case["seed"]
    rng = np.random.default_rng(seed)
    truth, info = env.reset(seed=seed, options=case["options"])
    tracker = YawTracker()
    frames, samples = [], []
    done = False
    while len(frames) < CAP and not done:
        images, batch = [], []
        # Teacher drives from truth even when no valid student training row is possible.
        for _ in range(min(BATCH, CAP - len(frames))):
            label, _ = teacher.predict(truth, deterministic=True)
            applied = np.clip(label + rng.normal(0., case["noise_std"], 6), -1., 1.).astype(np.float32)
            images.append(camera.render(env, case["blue"], case["arm"]))
            batch.append((truth, label, applied, env.data.qpos[env.qadr].copy(), env.previous_action.copy(),
                          info["elapsed_s"], env._state()["both_jaws_loaded"], info["placement_candidate"]))
            truth, _, terminated, truncated, info = env.step(applied)
            done = terminated or truncated
            if done:
                break
        for row, detection in zip(batch, camera.detect(images), strict=True):
            state, label, applied, q, previous, t, loaded, placed = row
            obs, meta = camera.observe(tracker, detection, q, previous, t)
            if obs is not None:
                samples.append((obs, state, label, applied, len(frames), loaded, placed, meta["yaw_age_ns"]))
            frames.append({"time_s": t, "joints_rad": q.tolist(), **meta})
    if not samples:
        raise ValueError(f"No YOLO observations in episode {seed}")
    fields = ("camera", "truth", "label", "applied", "frame", "loaded", "placed", "yaw_age_ns")
    file = directory / f"{seed}.npz"
    with file.open("xb") as stream:
        np.savez_compressed(stream, **dict(zip(fields, map(np.asarray, zip(*samples)), strict=True)))
    trace = file.with_suffix(".json")
    write_json(trace, frames)
    return {**case, "pairs": len(samples), "frames": len(frames), "reason": info["termination_reason"] or "cap",
            "boxes": sum(f["count"] == 1 for f in frames), "tracked": sum(bool(f["yaw_age_ns"]) for f in frames),
            "sha256": sha256(file), "trace_sha256": sha256(trace)}


def main():
    args = setdown_pairs_args(sys.argv[1:])
    if args.dry_run:
        return
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[name] = "1"
    torch.set_num_threads(1)
    resolve_policy_device("cuda")
    config = load_config()
    with SetdownTraining(config=config, reward_variant="improved") as raw:
        teacher_model, state = load_teacher(args.teacher, raw, "cpu")
        digest = state["sha256"]["policy.zip"]
        signature = teacher_model.interface_signature
    policy = args.teacher.with_name("policy.zip")
    evidence = detector_evidence(args.detector_run)
    plan = list(cases(args.seed, args.rounds))
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    shutil.copy2(YAW_CODE, run / YAW_CODE.name)
    write_json(run / "run_config.json", {"config": config, "interface_signature": signature,
               "teacher": str(args.teacher), "teacher_sha256": digest, "checkpoint_sha256": sha256(args.teacher),
               "camera": evidence, "effective": {"controller": "bounded", "workers": args.workers,
               "seed": args.seed, "rounds": args.rounds, "detector_batch": BATCH, "cap": CAP,
               "gpu": torch.cuda.get_device_name(0), "labels": "deterministic teacher on simultaneous truth",
               "behavior": "teacher with per-episode action noise; previous applied action in both inputs"}})
    write_json(run / "cases.json", plan)
    output = run / "episodes"
    output.mkdir()
    rows = []
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"), initializer=init_collector,
                             initargs=(config, policy, digest, evidence, output)) as pool:
        for row in pool.map(collect, plan):
            rows.append(row)
            if len(rows) == 1 or len(rows) % 12 == 0:
                print(f"YOLO {len(rows)}/{len(plan)} episodes, {sum(r['pairs'] for r in rows)} pairs", flush=True)
    if sha256(policy) != digest or detector_evidence(args.detector_run) != evidence:
        raise ValueError("Teacher or sensor changed during collection")
    totals = {name: sum(row[name] for row in rows) for name in ("pairs", "frames", "boxes", "tracked")}
    totals["check_pairs"] = sum(r["pairs"] for r in rows if r["check"])
    write_json(run / "manifest.json", {"config_sha256": sha256(run / "run_config.json"),
               "cases_sha256": sha256(run / "cases.json"), **totals, "episodes": rows})
    print(totals, flush=True)


if __name__ == "__main__":
    main()
