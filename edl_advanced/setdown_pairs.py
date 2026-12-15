"""Match privileged SAC actions to synchronous YOLO observations on varied teacher trajectories."""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
from pathlib import Path
import shutil
import sys

import cv2
import numpy as np
import torch

from scripts.run_experiment import setdown_pairs_args
from .distill_setdown import load_teacher
from .env import ROOT, load_config
from .evaluate import resolve_policy_device
from .face_landing import FaceTraining
from .setdown_sensor import BLUE, TopCamera, YAW_CODE, YawTracker, detector_evidence
from .side_grasp_evaluation import checked_actor
from .teacher_pose_coverage import EmptyPoseCoverage
from .teacher_setdown import SetdownTraining, arm_offset
from .train import snapshot_sources
from .train_face_setdown import METHOD as FACE_TEACHER
from .train_setdown import read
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


def face_cases(first, rounds, teachers):
    """Rotate drivers independently of the 11-round holdout cycle. Only index 0 labels."""
    rng = np.random.default_rng(first + 1)
    cycle = [0] * max(1, teachers - 1) + list(range(1, teachers))
    for index, case in enumerate(cases(first, rounds)):
        rep, cell = divmod(index, len(CELLS))
        driver = cycle[(rep + cell) % len(cycle)]
        # Vary the rendered input before YOLO. Never perturb measured joints or the label.
        gain, offset, blur = 1., 0., 0.
        if rng.random() < .5:
            gain, offset = rng.uniform(.72, 1.05), rng.uniform(0., 28.)
            if rng.random() < .5:
                blur = rng.uniform(.35, .8)
        yield {**case, "driver": driver, "gain": gain, "offset": offset, "blur_sigma": blur}


def teacher_record(path, raw, face):
    _, state = load_teacher(path, raw, "cpu", face=face)
    return {"teacher": str(path), "teacher_sha256": state["sha256"]["policy.zip"],
            "checkpoint_sha256": sha256(path), "steps": state["steps"], "updates": state["updates"]}


def check_files(teachers):
    for entry in teachers:
        path = Path(entry["teacher"])
        if (sha256(path) != entry["checkpoint_sha256"]
                or sha256(path.with_name("policy.zip")) != entry["teacher_sha256"]):
            raise ValueError("Teacher checkpoint or policy changed")


def init_collector(config, records, face, evidence, output):
    global env, teachers, camera, directory
    torch.set_num_threads(1)
    env = (FaceTraining if face else SetdownTraining)(config=config, reward_variant="improved")
    teachers = [checked_actor(Path(r["teacher"]).with_name("policy.zip"), r["teacher_sha256"], env)
                for r in records]
    camera = TopCamera(env, evidence)
    directory = output


def collect(case):
    seed = case["seed"]
    rng = np.random.default_rng(seed)
    truth, info = env.reset(seed=seed, options=case["options"])
    tracker = YawTracker()
    teacher, driver = teachers[0], teachers[case.get("driver", 0)]
    frames, samples = [], []
    done = False
    while len(frames) < CAP and not done:
        images, batch = [], []
        # Teacher drives from truth even when no valid student training row is possible.
        for _ in range(min(BATCH, CAP - len(frames))):
            label, _ = teacher.predict(truth, deterministic=True)
            behavior = label if driver is teacher else driver.predict(truth, deterministic=True)[0]
            applied = np.clip(behavior + rng.normal(0., case["noise_std"], 6), -1., 1.).astype(np.float32)
            image = camera.render(env, case["blue"], case["arm"])
            if case.get("gain", 1.) != 1. or case.get("offset", 0.):
                image = cv2.convertScaleAbs(image, alpha=case["gain"], beta=case["offset"])
            if case.get("blur_sigma", 0.):
                image = cv2.GaussianBlur(image, (3, 3), case["blur_sigma"])
            images.append(image)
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
    landing = {"face_conditions": bool(env.landing.safe)} if isinstance(env, FaceTraining) else {}
    return {**case, **landing, "pairs": len(samples), "frames": len(frames), "reason": info["termination_reason"] or "cap",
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
    face = read(args.teacher)["method"] == FACE_TEACHER
    if args.behavior_teachers and not face:
        raise ValueError("Multiple drivers require a face landing teacher")
    with SetdownTraining(config=config, reward_variant="improved") as raw:
        records = [teacher_record(path, raw, face) for path in [args.teacher, *args.behavior_teachers]]
        if len({r["teacher_sha256"] for r in records}) != len(records):
            raise ValueError("Expected distinct teacher policies")
        signature = raw.interface_signature
    evidence = detector_evidence(args.detector_run)
    plan = list(face_cases(args.seed, args.rounds, len(records)) if face else cases(args.seed, args.rounds))
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    shutil.copy2(YAW_CODE, run / YAW_CODE.name)
    write_json(run / "run_config.json", {"config": config, "interface_signature": signature,
               **records[0], "face_teachers": records if face else [],
               "camera": evidence, "effective": {"controller": "bounded", "workers": args.workers,
               "seed": args.seed, "rounds": args.rounds, "detector_batch": BATCH, "cap": CAP,
               "gpu": torch.cuda.get_device_name(0), "labels": "deterministic teacher on simultaneous truth",
               "behavior": "specified driver with per-episode action noise; previous applied action in both inputs"}})
    write_json(run / "cases.json", plan)
    output = run / "episodes"
    output.mkdir()
    rows = []
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"), initializer=init_collector,
                             initargs=(config, records, face, evidence, output)) as pool:
        for row in pool.map(collect, plan):
            rows.append(row)
            if len(rows) == 1 or len(rows) % 12 == 0:
                print(f"YOLO {len(rows)}/{len(plan)} episodes, {sum(r['pairs'] for r in rows)} pairs", flush=True)
    check_files(records)
    if detector_evidence(args.detector_run) != evidence:
        raise ValueError("Sensor changed during collection")
    totals = {name: sum(row[name] for row in rows) for name in ("pairs", "frames", "boxes", "tracked")}
    totals["check_pairs"] = sum(r["pairs"] for r in rows if r["check"])
    write_json(run / "manifest.json", {"config_sha256": sha256(run / "run_config.json"),
               "cases_sha256": sha256(run / "cases.json"), **totals, "episodes": rows})
    print(totals, flush=True)


if __name__ == "__main__":
    main()
