"""Score paired cube-yolo-audit traces with the frozen student's substep setdown criteria."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from .camera_command_guard import GuardedCameraEnvironment
from .camera_student_data import replay_trial
from .cube_camera_audit import MODES, deterministic_inference
from .distill_teacher import read_json
from .environment_factory import make_environment
from .evaluate import verify_run_sources
from .policy_review import review_policy
from .setdown_evaluation import PROTOCOL_SETDOWN
from .side_grasp_evaluation import checked_actor, rollout
from .teacher_setdown import ObserveSetdown
from .train_teacher import sha256, write_json


class CameraSetdown(ObserveSetdown, GuardedCameraEnvironment):
    """Watch load transfer even during an observation hold."""


def check_trace(trace, mode, expected):
    if not trace["frames"] or bool(trace["guard"]) != (mode == "camera_closed_loop"):
        raise ValueError("Expected a guarded camera trial paired with an unguarded state trial")
    first = trace["frames"][0]
    initial = {key: first[key] for key in ("rgb_sha256", "joints_rad")}
    if (trace["mode"] != mode or trace["camera"] != "top_view"
            or not trace["simulated_synchronous_20hz"] or initial != expected["initial_sensor_input"]
            or trace["side_pose"]["success"] != expected["success"]
            or any(trace[key] != expected[key] for key in ("seed", "reason", "elapsed_s", "guard"))):
        raise ValueError("Trace differs from the camera audit")
    return {**initial, "detection": first["detection"], "xyz": first["estimated_xyz_m"]}


def replay_shadow(env, actor, trace):
    frames = iter(trace["frames"])

    def check_frame(current, geometry, info):
        frame = next(frames, None)
        if (frame is None or info["elapsed_s"] != frame["time_s"]
                or not np.array_equal(current.data.qpos[current.qadr], frame["joints_rad"])):
            raise ValueError("State replay diverged from recorded joints or time")

    result = rollout(env, actor, trace["seed"], capture=check_frame)
    if (next(frames, None) is not None or result["physical_reason"] != trace["reason"]
            or result["elapsed_s"] != trace["elapsed_s"]
            or any(result[key] != value for key, value in trace["side_pose"].items())):
        raise ValueError("State replay differs from the recorded episode")


def score_pair(run, env, fk, actor, pair):
    scored = {}
    seed = pair[0]["seed"]
    initial = None
    for mode, expected in zip(MODES, pair, strict=True):
        path = run / f"{mode}_{seed}.json"
        trace = read_json(path)
        start = check_trace(trace, mode, expected)
        if initial is not None and start != initial:
            raise ValueError("Different initial sensor inputs in paired trials")
        initial = start
        if mode == "camera_closed_loop":
            # Rebuild actor inputs from recorded detections and measured joints. The
            # replay checks every pose, command source, timestamp and side-grasp score.
            replay_trial(env, fk, actor, path)
            if env.data.time != trace["elapsed_s"]:
                raise ValueError("Camera replay duration differs from the recorded episode")
        else:
            replay_shadow(env, actor, trace)
        scored[mode] = {**env.trace.report(trace["side_pose"]), "seed": seed,
                        "initial_cube_pose": env.initial_pose, "elapsed_s": trace["elapsed_s"],
                        "physical_reason": trace["reason"], "frames": len(trace["frames"]),
                        "trace_sha256": sha256(path)}
    return scored


def score_batch(job):
    run, protocol, config, pairs = job
    deterministic_inference()
    with CameraSetdown(config=config["config"], reward_variant="improved") as env, \
            make_environment("bounded", config=config["config"]) as fk:
        actor = checked_actor(Path(protocol["policy"]), protocol["policy_sha256"], env, student=True)
        if actor.imitation_training["teacher_sha256"] != config["teacher_sha256"]:
            raise ValueError("Unexpected teacher for this student")
        return review_policy(actor), [score_pair(run, env, fk, actor, pair) for pair in pairs]


def summarize(rows):
    return {"episodes": len(rows), "matched_frames": sum(row["frames"] for row in rows),
            "counts": {k: sum(row[k] for row in rows) for k in (
                "opposing_grasp", "side_lift", "carried_into_goal", "physical_placement",
                "side_success", "correct_roll", "supported_setdown", "success")},
            "air_releases": sum(row["first_release_s"] is not None and not row["supported"] for row in rows),
            "physical_reasons": dict(Counter(row["physical_reason"] for row in rows))}


def score(run, workers):
    if workers < 1:
        raise ValueError("Expected at least one replay worker")
    protocol = read_json(run / "protocol.json")
    audit = run / "camera_evaluation.json"
    results = read_json(audit)["simulation"]
    policy = Path(protocol["policy"])
    verify_run_sources(policy.parent)
    config = read_json(policy.parent / "run_config.json")
    frozen = read_json(policy.parent / "frozen.json")
    if (not protocol["driver_observation_hold"] or protocol["camera"] != "one fixed top_view"
            or config["protocol"] != PROTOCOL_SETDOWN or frozen["student_sha256"] != protocol["policy_sha256"]
            or config["teacher_sha256"] != frozen["policy_sha256"]
            or sha256(Path(protocol["yolo"])) != protocol["yolo_sha256"]):
        raise ValueError("Expected a guarded top-camera audit of a frozen setdown student")
    seeds = list(range(protocol["seed_start"], protocol["seed_start"] + protocol["episodes"]))
    if not seeds or any([row["seed"] for row in results[mode]] != seeds for mode in MODES):
        raise ValueError("Incomplete or unpaired camera audit")
    pairs = list(zip(*(results[mode] for mode in MODES), strict=True))
    workers = min(workers, len(pairs))
    jobs = [(run, protocol, config, pairs[i::workers]) for i in range(workers)]
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        reports = list(pool.map(score_batch, jobs))
    trials = {mode: sorted((pair[mode] for _, batch in reports for pair in batch), key=lambda r: r["seed"])
              for mode in MODES}
    return {"audit_sha256": sha256(audit), "protocol_sha256": sha256(run / "protocol.json"),
            "scorer_sha256": sha256(Path(__file__)), "criteria": PROTOCOL_SETDOWN,
            "policy_sha256": protocol["policy_sha256"], "yolo_sha256": protocol["yolo_sha256"],
            "yaw_method": protocol["yaw_method"], "authority": reports[0][0],
            "simulation": {mode: summarize(rows) for mode, rows in trials.items()}, "trials": trials}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1 or args.output.exists():
        parser.error("Choose a positive worker count and a new output file")
    report = score(args.audit, args.workers)
    write_json(args.output, report)
    for mode, result in report["simulation"].items():
        print(f"{mode} strict {result['counts']['success']}/{result['episodes']}")
