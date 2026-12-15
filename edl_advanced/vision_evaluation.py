"""Development-only, paired, full-horizon evaluation through the actual YOLO sensor."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
from multiprocessing import get_context
import os
from pathlib import Path
import secrets
import sys

from scripts.run_experiment import vision_eval_args
from .camera_command_guard import CameraCommandGuard
from .env import ROOT, load_config
from .evaluate import resolve_policy_device, verify_run_sources
from .setdown_camera_replay import CameraSetdown
from .setdown_evaluation import DEV_SEED, PROTOCOL_SETDOWN, STANDARD_N, grid_cases, summarize
from .setdown_sensor import TopCamera, YawTracker, detector_evidence
from .side_grasp import PoseTrial, SideGeometry
from .side_grasp_evaluation import checked_actor
from .teacher_setdown import sample_frame
from .train import snapshot_sources
from .train_setdown import read
from .train_teacher import sha256, write_json
from .vision_student import METHOD


def frozen_models(run, baseline=None):
    verify_run_sources(run)
    frozen = read(run / "frozen.json")
    config = read(run / "run_config.json")
    if (sha256(run / "run_config.json") != frozen["config_sha256"]
            or config["effective"]["method"] != METHOD or config["protocol"] != PROTOCOL_SETDOWN
            or config["config"] != load_config() or config["teacher_sha256"] != frozen["teacher_sha256"]
            or detector_evidence(Path(config["camera"]["weights"]).parents[2]) != config["camera"]):
        raise ValueError("Frozen student configuration or camera changed")
    sources = read(run / "source_sha256.json")
    for name in ("setdown_sensor", "train_cube_yolo", "cube_camera_audit", "setdown_camera_replay",
                 "cube_yolo_data", "top_camera", "teacher_setdown", "side_grasp", "camera_command_guard",
                 "setdown_evaluation", "policy_review"):
        path = f"edl_advanced/{name}.py"
        if sha256(ROOT / path) != sources[path]:
            raise ValueError(f"Camera or scoring source changed: {path}")
    models = {name: (run / f"{name}.zip", frozen[name]["sha256"]) for name in ("distilled", "student_sac")}
    if baseline:
        baseline = baseline.resolve()
        verify_run_sources(baseline.parent)
        old = read(baseline.parent / "frozen.json")
        if old["policy_sha256"] != config["teacher_sha256"]:
            raise ValueError("Reference belongs to another teacher")
        models["prior"] = (baseline, old["student_sha256"])
    if any(sha256(p) != d for p, d in models.values()):
        raise ValueError("Candidate policy hash changed")
    return config, models


def init_worker(config, models, output):
    global env, camera, actors, directory
    directory = output
    env = CameraSetdown(config=config["config"], reward_variant="improved")
    camera = TopCamera(env, config["camera"])
    actors = {}
    for name, (path, digest) in models.items():
        actor = checked_actor(path, digest, env, student=True)
        history = actor.imitation_training
        if history["teacher_sha256"] != config["teacher_sha256"]:
            raise ValueError("Student teacher mismatch")
        if name != "prior" and (history["method"] != METHOD or history["yolo_sha256"] != config["camera"]["sha256"]
                                or history["pairs_sha256"] != config["manifest_sha256"]):
            raise ValueError("Student sensor or supervision mismatch")
        if (name == "student_sac" and (actor.num_timesteps != config["effective"]["steps"] or actor._n_updates <= 0)
                or name != "student_sac" and (actor.num_timesteps or actor._n_updates)):
            raise ValueError("Unexpected student SAC counters")
        actors[name] = actor


def trial(env, camera, actor, seed, options):
    _, info = env.reset(seed=seed, options=options)
    if info["grasped"] or info["lifted"]:
        raise ValueError("Expected empty-hand start")
    geometry, pose = SideGeometry(env), PoseTrial()
    tracker, guard = YawTracker(), CameraCommandGuard()
    frames = []
    done = False
    while True:
        # Score every frame, including the terminal frame and all command gaps.
        sample_frame(env, geometry, pose, env._state())
        if done:
            break
        t, q = info["elapsed_s"], env.data.qpos[env.qadr].copy()
        bgr = camera.render(env)
        detection, = camera.detect([bgr])
        obs, meta = camera.observe(tracker, detection, q, env.previous_action, t)
        source = guard.update(round(t * 1e9), obs is not None)
        frame = {"t": t, "q": q.tolist(), "source": source, "sensor": meta, "action": None,
                 "bgr_sha256": hashlib.sha256(bgr).hexdigest()}
        if source == "actor":
            action, _ = actor.predict(obs, deterministic=True)
            frame["action"] = action.tolist()
            _, _, term, trunc, info = env.step(action)
        else:
            _, _, term, trunc, info = env.hold_last_setpoint()
        frames.append(frame)
        done = term or trunc
    result = {**env.trace.report(pose.report(info)), "seed": seed, "initial_cube_pose": info["initial_cube_pose"],
              "arm_offset": options.get("arm_offset", [0., 0.]), "elapsed_s": info["elapsed_s"],
              "physical_reason": info["termination_reason"], "hold_elapsed_s": info["hold_elapsed_s"],
              "frames": len(frames), "guard": guard.report(info["elapsed_s"]),
              "boxes": sum(f["sensor"]["count"] == 1 for f in frames),
              "tracked": sum(bool(f["sensor"]["yaw_age_ns"]) for f in frames),
              "initial_bgr_sha256": frames[0]["bgr_sha256"]}
    return result, frames


def run_pair(case):
    seed, options = case
    rows = {}
    for name, actor in actors.items():
        result, frames = trial(env, camera, actor, seed, options)
        path = directory / f"{name}_{seed}.json"
        write_json(path, frames)
        rows[name] = {**result, "trace_sha256": sha256(path)}
    first = rows["student_sac"]
    if any(row[k] != first[k] for row in rows.values() for k in ("initial_cube_pose", "arm_offset", "initial_bgr_sha256")):
        raise ValueError("Different paired initial conditions")
    return rows


def batches(full, episodes):
    # Separate post-freeze domains, beyond all training, previous evaluation and course seeds.
    fresh = (1 << 52) + (1 << 50) + secrets.randbits(48)
    if not full:
        return {"paired": [(fresh + i, {}) for i in range(episodes)]}
    return {"development": grid_cases(DEV_SEED, False), "stress": grid_cases((1 << 51) + (1 << 50) + secrets.randbits(48), True),
            "ordinary": [(fresh + i, {}) for i in range(STANDARD_N)]}


def main():
    args = vision_eval_args(sys.argv[1:])
    if args.dry_run:
        return
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    resolve_policy_device("cuda")
    config, models = frozen_models(args.student_run, args.baseline)
    cases = batches(args.full, args.episodes)
    output = ROOT / "runs" / args.run_name
    output.mkdir(exist_ok=False)
    snapshot_sources(output)
    write_json(output / "protocol.json", {"student_run": str(args.student_run), "criteria": PROTOCOL_SETDOWN,
               "camera": config["camera"], "simulation_only": True, "development_only": True,
               "action_device": "cpu", "motor_commands_sent": False, "cases": cases,
               "models": {key: {"zip": str(p), "sha256": d} for key, (p, d) in models.items()}})
    traces = output / "traces"
    traces.mkdir()
    results = {}
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"), initializer=init_worker,
                             initargs=(config, models, traces)) as pool:
        for split, batch in cases.items():
            pairs = []
            for pair in pool.map(run_pair, batch):
                pairs.append(pair)
                if len(pairs) % 5 == 0:
                    print(split, len(pairs), {k: sum(p[k]["success"] for p in pairs) for k in models}, flush=True)
            results[split] = {}
            for name in models:
                rows = [pair[name] for pair in pairs]
                report = summarize(rows, split)
                if split == "paired":
                    report["passed"] = None  # This development comparison has no qualification threshold.
                report.update(frames=sum(r["frames"] for r in rows), boxes=sum(r["boxes"] for r in rows),
                              tracked=sum(r["tracked"] for r in rows), holds=sum(r["guard"]["hold_controls"] for r in rows))
                write_json(output / f"{split}_{name}.json", {**report, "trials": rows})
                results[split][name] = report
                print(split, name, report["successes"], "/", len(rows), report["physical_reasons"], flush=True)
    frozen_models(args.student_run, args.baseline)
    write_json(output / "results.json", results)


if __name__ == "__main__":
    main()
