"""Compare guarded, edge-yaw camera rollouts of two students on identical layouts."""

import argparse
from pathlib import Path

from .camera_command_guard import GuardedCameraEnvironment
from .camera_student_data import replay_trial
from .cube_camera_audit import deterministic_inference
from .distill_teacher import read_json
from .environment_factory import make_environment
from .evaluate import verify_run_sources
from .side_grasp_evaluation import checked_actor
from .train_teacher import sha256, write_json


def audit_result(run):
    protocol = read_json(run/"protocol.json")
    if not protocol["driver_observation_hold"] or protocol["yaw_method"] != "edge_supported":
        raise ValueError("Expected camera control with the 250 ms guard and the improved yaw estimator")
    report = run/"camera_evaluation.json"
    listing = read_json(report)["simulation"]["camera_closed_loop"]
    seeds = list(range(protocol["seed_start"], protocol["seed_start"]+protocol["episodes"]))
    if seeds != [row["seed"] for row in listing]:
        raise ValueError("Incomplete or unordered camera episodes")
    path = Path(protocol["policy"])
    verify_run_sources(path.parent)
    config = read_json(path.parent/"run_config.json")["config"]
    rows = []
    with GuardedCameraEnvironment(config=config, reward_variant="improved") as env, make_environment("bounded", config=config) as fk:
        actor = checked_actor(path, protocol["policy_sha256"], env, student=True)
        for expected in listing:
            trace_path = run/f"camera_closed_loop_{expected['seed']}.json"
            trace = read_json(trace_path)
            pose = trace["side_pose"]
            first = trace["frames"][0]
            if (trace["mode"] != "camera_closed_loop" or not trace["guard"] or trace["seed"] != expected["seed"]
                    or pose["success"] != expected["success"] or trace["guard"] != expected["guard"]
                    or trace["reason"] != expected["reason"] or trace["elapsed_s"] != expected["elapsed_s"]
                    or expected["initial_sensor_input"] != {"rgb_sha256": first["rgb_sha256"], "joints_rad": first["joints_rad"]}):
                raise ValueError("Episode evidence differs from its audit summary")
            violations = pose["first_violation_s"]
            off_tip = "loaded_off_opposing_tips" in violations
            # The full-task monitor records every off-tip event up to release. Replay those
            # episodes to determine whether any occurred after lift and before loaded arrival.
            transport_off_tip = replay_trial(env, fk, actor, trace_path)[1]["transport_off_tip"] if off_tip else False
            rows.append({"seed": trace["seed"], "strict": pose["success"], "physical": pose["physical_placement"],
                         "off_tip": off_tip, "transport_off_tip": transport_off_tip,
                         "lost_before_goal": "lost_grip_before_goal" in violations, "reason": trace["reason"],
                         "first_violation_s": violations, "trace_sha256": sha256(trace_path),
                         "initial": {**expected["initial_sensor_input"], "detection": first["detection"],
                                     "xyz_m": first["estimated_xyz_m"]}})
    totals = {key: sum(row[key] for row in rows) for key in ("strict", "physical", "off_tip", "transport_off_tip", "lost_before_goal")}
    return {"run": run.name, "audit_sha256": sha256(report), "policy_sha256": protocol["policy_sha256"],
            "teacher_sha256": actor.imitation_training["teacher_sha256"], "episodes": len(rows), **totals, "rows": rows}


def compare(original_run, candidate_run):
    deterministic_inference()
    old, new = [read_json(p/"protocol.json") for p in (original_run, candidate_run)]
    for key in ("seed_start", "episodes", "camera", "yolo_sha256", "yaw_method", "driver_observation_hold",
                "software_sha256", "deterministic_torch", "tf32", "fp16", "offscreen_multisamples",
                "cpu_seed_workers", "policy_device", "physics_device", "detector_device"):
        if old[key] != new[key]:
            raise ValueError(f"Unpaired camera protocol: {key}")
    snapshots = [read_json(Path(p["policy"]).parent/"run_config.json") for p in (old, new)]
    if any(snapshots[0][k] != snapshots[1][k] for k in ("config", "interface_signature", "pose_protocol")):
        raise ValueError("Student environment or side-grasp protocol differs")
    original, candidate = audit_result(original_run), audit_result(candidate_run)
    pairs = list(zip(original["rows"], candidate["rows"], strict=True))
    if (original["teacher_sha256"] != candidate["teacher_sha256"]
            or any(a["seed"] != b["seed"] or a["initial"] != b["initial"] for a, b in pairs)):
        raise ValueError("Teacher or paired initial RGB, joints and detected pose differ")
    return {"original": original, "candidate": candidate, "identical_initial_sensor_inputs": len(pairs),
            "gained": [a["seed"] for a, b in pairs if not a["strict"] and b["strict"]],
            "lost": [a["seed"] for a, b in pairs if a["strict"] and not b["strict"]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.original, args.candidate)
    write_json(args.output, result)
    for name in ("original", "candidate"):
        row = result[name]
        print(f"{name}: {row['strict']}/{row['episodes']}; {row['transport_off_tip']} transport off-tip episodes")
