"""Apply the same frozen overhead detector and unseen layouts to a development-qualified policy pair."""

from argparse import Namespace
import json
from pathlib import Path
from time import sleep

from .cube_camera_audit import audit
from .distill_teacher import read_json
from .env import ROOT
from .side_grasp_evaluation import DEV_START
from .train_teacher import sha256, write_json
from scripts.run_experiment import sensor_pair_parser


def published(path):
    # The experiment creates each JSON exclusively. A reader can see it while it is being written.
    try:
        return read_json(path)
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        return None


def all_exited(campaigns):
    records = [published(ROOT/"runs/process_logs"/(p.name+".json")) for p in campaigns]
    return all(row is not None and row["exit_code"] is not None for row in records)


def wait_for_teacher(campaigns):
    while True:
        available = []
        for i, campaign in enumerate(campaigns):
            path = campaign/"teacher_frozen.json"
            row = published(path)
            if row:
                available.append((path.stat().st_mtime_ns, i, campaign, row))
        if available:
            return min(available)[2:]
        if all_exited(campaigns):
            raise RuntimeError("All registered SAC campaigns ended before a teacher qualified")
        sleep(5)


def wait_for_file(campaign, name):
    while True:
        row = published(campaign/name)
        if row:
            return row
        if all_exited([campaign]):
            raise RuntimeError(f"Selected campaign ended before publishing {name}")
        sleep(5)


def check_development(path, digest):
    report = read_json(Path(path))
    rows = report["trials"]
    if (report["policy_sha256"] != digest or [r["seed"] for r in rows] != list(range(DEV_START, DEV_START+50))
            or report["successes"] != sum(r["success"] for r in rows) or report["successes"] < 45):
        raise ValueError("Expected a complete passing development evaluation of the frozen policy")
    return report


def metrics(rows, seeds):
    if [r["seed"] for r in rows] != seeds:
        raise ValueError("Camera evaluation does not match the sealed layout batch")
    gaps = [r["between_fresh_observations"]["position_xyz_and_yaw"] for r in rows]
    intervals = [{"seed": row["seed"], **gap} for row, result in zip(rows, gaps)
                 for gap in result["intervals_ge_250ms"]]
    return {"successes": sum(r["success"] for r in rows), "episodes": len(rows),
            "longest_between_fresh_xyz_yaw_s": max(g["longest_s"] for g in gaps),
            "intervals_ge_250ms": intervals,
            "guard_latched_trials": sum(bool(r.get("guard")) and r["guard"]["latched_at_s"] is not None for r in rows),
            "gaps_right_censored_at_stop": sum(r["gap_right_censored_at_stop"] for r in rows)}


def main(args):
    runs = ROOT/"runs"
    group = runs/args.run_name
    if group.parent != runs or group.name in ("", ".", ".."):
        raise ValueError("Choose a new single-directory run name")
    campaigns = [p.resolve() for p in args.campaign]
    if (not campaigns or len(set(campaigns)) != len(campaigns) or
            any(p.parent != runs or not (p/"campaign.json").is_file() for p in campaigns)):
        raise ValueError("Register distinct existing SAC campaign roots")
    detector = args.detector_run.resolve()
    frozen = read_json(detector/"frozen.json")
    if sha256(detector/"fit/weights/best.pt") != frozen["sha256"]:
        raise ValueError("Detector hash differs at registration")
    group.mkdir(exist_ok=False)
    write_json(group/"protocol.json", {"selection": "First teacher to pass and reproduce all development trials. "
               "Tie order is the listed campaign order. Selection precedes access to holdout outcomes.",
               "campaigns": [str(p) for p in campaigns], "detector": str(detector), "detector_sha256": frozen["sha256"],
               "driver_guard": "Hold issued setpoints on missing measurements, latch at 250 ms, observe until the episode ends.",
               "guard_sha256": sha256(Path(__file__).with_name("camera_command_guard.py")),
               "camera": "one fixed top_view", "measured_arm_joints": 6, "physical_robot_available": False})
    campaign, teacher = wait_for_teacher(campaigns)
    dev = check_development(teacher["development"], teacher["policy_sha256"])
    if check_development(teacher["reproduction"], teacher["policy_sha256"])["trials"] != dev["trials"]:
        raise ValueError("The selected teacher did not reproduce all 50 development trials")
    write_json(group/"selected_teacher.json", {"campaign": str(campaign), **teacher})
    student = wait_for_file(campaign, "student_frozen.json")
    check_development(student["development"], student["sha256"])
    student_path = Path(student["policy"])
    fit = read_json(student_path.parent/"run_config.json")
    if (student["widths"] != [256, 224] or fit["teacher_sha256"] != teacher["policy_sha256"]
            or fit["replay_sha256"] != teacher["replay_sha256"]):
        raise ValueError("Expected the compact student fitted from this teacher and its sealed replay")
    sealed = wait_for_file(campaign, "holdout_seeds.json")
    seeds = sealed["seeds"]
    if (len(seeds) != 50 or seeds[0] < 2**48 or seeds != list(range(seeds[0], seeds[0]+50))
            or sealed["teacher"] != teacher["policy_sha256"] or sealed["student"] != student["sha256"]):
        raise ValueError("Holdout seeds and paired policy hashes must match the sealed batch")
    records = {}
    initial_inputs = {}
    workers = read_json(campaign/"campaign.json")["evaluation_workers"]
    for name, policy, digest in (("teacher", Path(teacher["checkpoint"]).with_name("policy.zip"), teacher["policy_sha256"]),
                                 ("student", student_path, student["sha256"])):
        output = group.with_name(group.name+"_"+name)
        audit(Namespace(run_name=output.name, policy=policy, policy_sha256=digest, student=name=="student", driver_guard=True,
                        detector_run=detector, seed_start=seeds[0], episodes=len(seeds), workers=workers))
        report = read_json(output/"camera_evaluation.json")
        initial_inputs[name] = [r["initial_sensor_input"] for r in report["simulation"]["camera_closed_loop"]]
        records[name] = {"policy": str(policy), "sha256": digest, "evidence": str(output/"camera_evaluation.json"),
                         "sensor_video": str(output/f"camera_closed_loop_{seeds[0]}_top.mp4"),
                         "modes": {mode: metrics(rows, seeds) for mode, rows in report["simulation"].items()}}
    differing = [s for s, a, b in zip(seeds, initial_inputs["teacher"], initial_inputs["student"], strict=True) if a != b]
    write_json(group/"camera_comparison.json", {"seeds": seeds, "detector_sha256": frozen["sha256"],
               "same_initial_rgb_and_joints": len(seeds) - len(differing), "different_initial_sensor_input_seeds": differing,
               "simulation_state_comparison": str(campaign/"comparison.json"),
               "policies": records, "physical_robot_success_rate": None, "synchronized_physical_pose_gaps": None})


if __name__ == "__main__":
    main(sensor_pair_parser().parse_args())
