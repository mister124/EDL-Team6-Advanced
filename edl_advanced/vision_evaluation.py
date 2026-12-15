"""Development-only, paired, full-horizon evaluation through the actual YOLO sensor."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
import hashlib
from multiprocessing import get_context
import os
from pathlib import Path
import secrets
import sys

import numpy as np

from scripts.run_experiment import vision_eval_args
from . import face_evaluation
from .camera_command_guard import CameraCommandGuard
from .env import ROOT, load_config
from .evaluate import resolve_policy_device, verify_run_sources
from .face_landing import ObserveFace
from .setdown_camera_replay import CameraSetdown
from .setdown_evaluation import DEV_SEED, PROTOCOL_SETDOWN, STANDARD_N, grid_cases, summarize
from .setdown_sensor import TopCamera, YawTracker, detector_evidence
from .side_grasp import PoseTrial, SideGeometry
from .side_grasp_evaluation import checked_actor
from .teacher_setdown import sample_frame
from .train import snapshot_sources
from .train_setdown import read
from .train_teacher import sha256, write_json
from .vision_student import FACE_METHOD, METHOD


class FaceCameraSetdown(ObserveFace, CameraSetdown):
    """Measure the same face criteria during both commands and observation holds."""


TARGET_MARGIN_RAD = {"elbow_flex_upper": .002, "wrist_flex_lower": .065}


@contextmanager
def tighter_targets(controller):
    """Restrict IK targets only. Preserve measurement limits, FK, model and observation normalization."""
    original = controller.bounds
    try:
        controller.bounds = original.copy()
        controller.bounds[2, 1] -= TARGET_MARGIN_RAD["elbow_flex_upper"]
        controller.bounds[3, 0] += TARGET_MARGIN_RAD["wrist_flex_lower"]
        yield
    finally:
        controller.bounds = original


class MarginProbe(FaceCameraSetdown):
    """Separate diagnostic on a frozen SAC. No change to the default evaluation or driver."""

    tighter = False

    def _command(self, action):
        if not self.tighter or self.holding_setpoint:
            return super()._command(action)
        with tighter_targets(self):
            return super()._command(action)

    def _observe_task(self, state):
        super()._observe_task(state)
        if self.physics_steps == 0:
            self.peak_excess = 0.
        q = state["joint_positions"]
        self.peak_excess = max(self.peak_excess, float(np.max(self.bounds[:, 0] - q)),
                               float(np.max(q - self.bounds[:, 1])))


def frozen_models(run, baseline=None):
    verify_run_sources(run)
    frozen = read(run / "frozen.json")
    config = read(run / "run_config.json")
    face = config["effective"]["method"] == FACE_METHOD
    if (sha256(run / "run_config.json") != frozen["config_sha256"]
            or config["effective"]["method"] not in (METHOD, FACE_METHOD)
            or config["protocol"] != (face_evaluation.PROTOCOL if face else PROTOCOL_SETDOWN)
            or config["config"] != load_config() or config["teacher_sha256"] != frozen["teacher_sha256"]
            or detector_evidence(Path(config["camera"]["weights"]).parents[2]) != config["camera"]):
        raise ValueError("Frozen student configuration or camera changed")
    sources = read(run / "source_sha256.json")
    modules = ("setdown_sensor", "train_cube_yolo", "cube_camera_audit", "setdown_camera_replay",
               "cube_yolo_data", "top_camera", "teacher_setdown", "side_grasp", "camera_command_guard",
               "setdown_evaluation", "policy_review")
    if face:
        modules += ("face_landing", "face_evaluation", "finetune_release")
    for name in modules:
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


def candidates(run, baseline, reference, margin=False):
    config, models = frozen_models(run, baseline)
    if margin:
        if config["effective"]["method"] != FACE_METHOD or baseline or reference:
            raise ValueError("Margin preview requires one frozen face landing SAC student")
        models = {key: models["student_sac"] for key in ("student_sac", "margin_preview")}
    previous = None
    if reference:
        previous, old_models = frozen_models(reference)
        if any(previous[k] != config[k] for k in ("camera", "interface_signature", "config")):
            raise ValueError("Reference camera or environment differs")
        models["prior_camera"] = old_models["distilled"]
    return config, models, previous


def init_worker(config, models, output, previous):
    global env, camera, actors, directory
    directory = output
    task = FaceCameraSetdown if config["effective"]["method"] == FACE_METHOD else CameraSetdown
    if "margin_preview" in models:
        task = MarginProbe
    env = task(config=config["config"], reward_variant="improved")
    camera = TopCamera(env, config["camera"])
    actors = {}
    for name, (path, digest) in models.items():
        actor = checked_actor(path, digest, env, student=True)
        history = actor.imitation_training
        origin = previous if name == "prior_camera" else config
        if history["teacher_sha256"] != origin["teacher_sha256"]:
            raise ValueError("Student teacher mismatch")
        if name != "prior" and (history["method"] != origin["effective"]["method"]
                                or history["yolo_sha256"] != config["camera"]["sha256"]
                                or history["pairs_sha256"] != origin["manifest_sha256"]):
            raise ValueError("Student sensor or supervision mismatch")
        sac = name in ("student_sac", "margin_preview")
        if (sac and (actor.num_timesteps != config["effective"]["steps"] or actor._n_updates <= 0)
                or not sac and (actor.num_timesteps or actor._n_updates)):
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
    if isinstance(env, FaceCameraSetdown):
        result = env.landing.report(result)
    if isinstance(env, MarginProbe):
        q = np.asarray([f["q"] for f in frames if f["source"] == "actor"]).reshape(-1, 6)
        result.update(peak_excess_rad=env.peak_excess,
                      rejected_inputs=int(((q < env.bounds[:, 0]) | (q > env.bounds[:, 1])).any(1).sum()))
    return result, frames


def run_pair(case):
    seed, options = case
    rows = {}
    for name, actor in actors.items():
        if isinstance(env, MarginProbe):
            env.tighter = name == "margin_preview"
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
    selection = (args.student_run, args.baseline, args.reference_run, args.margin_preview)
    config, models, previous = candidates(*selection)
    score = face_evaluation.summarize if config["effective"]["method"] == FACE_METHOD else summarize
    cases = batches(args.full, args.episodes)
    output = ROOT / "runs" / args.run_name
    output.mkdir(exist_ok=False)
    snapshot_sources(output)
    write_json(output / "protocol.json", {"student_run": str(args.student_run), "criteria": config["protocol"],
               "reference_run": str(args.reference_run) if previous else None,
               "margin_preview_rad": TARGET_MARGIN_RAD if args.margin_preview else None,
               "camera": config["camera"], "simulation_only": True, "development_only": True,
               "action_device": "cpu", "motor_commands_sent": False, "cases": cases,
               "models": {key: {"zip": str(p), "sha256": d} for key, (p, d) in models.items()}})
    traces = output / "traces"
    traces.mkdir()
    results = {}
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"), initializer=init_worker,
                             initargs=(config, models, traces, previous)) as pool:
        for split, batch in cases.items():
            pairs = []
            for pair in pool.map(run_pair, batch):
                pairs.append(pair)
                if len(pairs) % 5 == 0:
                    print(split, len(pairs), {k: sum(p[k]["success"] for p in pairs) for k in models}, flush=True)
            results[split] = {}
            for name in models:
                rows = [pair[name] for pair in pairs]
                report = score(rows, split)
                if split == "paired":
                    report["passed"] = None  # This development comparison has no qualification threshold.
                if args.margin_preview:
                    report.update(rejected_inputs=sum(r["rejected_inputs"] for r in rows),
                                  episodes_with_rejections=sum(r["rejected_inputs"] > 0 for r in rows),
                                  peak_excess_rad=max(r["peak_excess_rad"] for r in rows))
                report.update(frames=sum(r["frames"] for r in rows), boxes=sum(r["boxes"] for r in rows),
                              tracked=sum(r["tracked"] for r in rows), holds=sum(r["guard"]["hold_controls"] for r in rows))
                write_json(output / f"{split}_{name}.json", {**report, "trials": rows})
                results[split][name] = report
                print(split, name, report["successes"], "/", len(rows), report["physical_reasons"], flush=True)
    if candidates(*selection) != (config, models, previous):
        raise ValueError("Candidate set changed during evaluation")
    write_json(output / "results.json", results)


if __name__ == "__main__":
    main()
