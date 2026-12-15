"""Export a deterministic CPU actor and verify recorded camera commands through the offline robot input path."""
import argparse
from collections import Counter
from pathlib import Path
import shutil

import mujoco
import numpy as np
import torch

from edl_hardware.bounded_ik import HardwareBoundedIK
from edl_hardware.policy_inference import check_interface, predict_action
from edl_hardware.policy_input import build_input
from .contract_replay import ContractReplay
from .env import JOINTS
from .policy_review import review_policy
from .setdown_sensor import MAX_AGE_NS
from .side_grasp_evaluation import checked_actor
from .train_setdown import read
from .train_teacher import sha256, write_json
from .vision_evaluation import frozen_models


def bridge_record(frame, previous):
    """Package only the measured arm and camera estimate, using the synchronous simulation clock."""
    sensor = frame["sensor"]
    if (frame["source"] != "actor" or sensor["count"] != 1 or sensor["xyz_m"] is None
            or sensor["used_yaw_rad"] is None or sensor["yaw_age_ns"] is None
            or not 0 <= sensor["yaw_age_ns"] <= MAX_AGE_NS):
        raise ValueError("Incomplete camera observation")
    stamp = round(frame["t"] * 1e9)
    sec, nsec = divmod(stamp, 1_000_000_000)
    cube = {"center_xy_m": sensor["xyz_m"][:2], "z_m": sensor["xyz_m"][2], "yaw_rad": sensor["used_yaw_rad"]}
    return {"joint_state": {"header": {"stamp": {"sec": sec, "nanosec": nsec}},
                            "name": list(JOINTS), "position": frame["q"]},
            "board": {"frame_id": "base_link", "stamp_ns": stamp, "cubes": {"cube1": cube}},
            "cube_name": "cube1", "now_s": stamp / 1e9, "elapsed_s": frame["t"], "previous_action": previous}


@torch.no_grad()
def verify_frames(frames, model, actor, replay, ik, counts, errors):
    previous = [0.] * 6
    for frame in frames:
        if frame["source"] == "observation_hold" and frame["action"] is None:
            counts["holds"] += 1
            continue
        record = bridge_record(frame, previous)
        previous = frame["action"]
        try:
            observation = build_input(replay, **record)
        except ValueError as exc:
            counts[f"input rejected: {exc}"] += 1
            continue
        action = predict_action(model, observation)
        exported = actor(torch.from_numpy(observation).unsqueeze(0))[0].numpy()
        np.testing.assert_allclose(action, previous, atol=2e-5, rtol=0.)
        np.testing.assert_allclose(exported, action, atol=2e-5, rtol=0.)
        errors.append(float(np.max(np.abs(exported - action))))
        # Preview only. No driver, ROS connection, serial port or message publication.
        mujoco.mj_resetData(ik.model, ik.data)
        ik.data.qpos[ik.qadr] = frame["q"]
        mujoco.mj_forward(ik.model, ik.data)
        ik._command(action)
        counts["ik_rejected" if ik.ik_rejected else "ik_accepted"] += 1


def export(evaluation, stage, output):
    torch.set_num_threads(1)
    protocol = read(evaluation / "protocol.json")
    run = Path(protocol["student_run"])
    config, models = frozen_models(run)
    path, digest = models[stage]
    if (protocol["models"][stage]["sha256"] != digest or protocol["camera"] != config["camera"]
            or not protocol["simulation_only"] or protocol["motor_commands_sent"]):
        raise ValueError("Expected matching simulation-only camera trials")
    output.mkdir(parents=True, exist_ok=False)
    replay = ContractReplay()
    try:
        with HardwareBoundedIK(config=config["config"], reward_variant="improved") as ik:
            check_interface(replay, ik, config["interface_signature"])
            model = checked_actor(path, digest, ik, student=True)
            # gSDE deterministic prediction is tanh(clipped mean). The action box is [-1,1].
            module = torch.nn.Sequential(model.actor.latent_pi, model.actor.mu, torch.nn.Tanh()).eval()
            archive = output / "actor.pt"
            torch.jit.script(module).save(str(archive))
            loaded = torch.jit.load(str(archive), map_location="cpu").eval()
            counts, errors = Counter(), []
            for split, cases in protocol["cases"].items():
                trials = read(evaluation / f"{split}_{stage}.json")["trials"]
                if [row["seed"] for row in trials] != [case[0] for case in cases]:
                    raise ValueError("Wrong evaluation seed batch")
                for row in trials:
                    trace = evaluation / "traces" / f"{stage}_{row['seed']}.json"
                    if sha256(trace) != row["trace_sha256"]:
                        raise ValueError("Recorded input trace changed")
                    frames = read(trace)
                    if len(frames) != row["frames"]:
                        raise ValueError("Incomplete recorded trial")
                    verify_frames(frames, model, loaded, replay, ik, counts, errors)
    finally:
        replay.close()
    if not errors:
        raise ValueError("No accepted camera observation for the actor")
    yolo = output / "blue_cube.pt"
    shutil.copyfile(config["camera"]["weights"], yolo)
    if sha256(yolo) != config["camera"]["sha256"]:
        raise ValueError("YOLO export mismatch")
    report = {"stage": stage, "policy_sha256": digest, "torchscript_sha256": sha256(archive),
              "input": "float32 [N,26] camera observation", "output": "float32 [N,6] normalized action",
              "signature": config["interface_signature"], "interface_layout": config["interface"],
              "camera": config["camera"], "evaluation": str(evaluation), "checked_actions": len(errors),
              "max_export_action_error": max(errors), "counts": dict(counts), "source": "simulated camera and joints",
              "authority": review_policy(model), "development_only": True, "hardware_verified": False,
              "motor_commands_sent": False, "driver_limits_verified": False}
    write_json(output / "preview.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, required=True, help="Trusted vision-eval directory")
    parser.add_argument("--stage", choices=("distilled", "student_sac"), default="student_sac")
    parser.add_argument("--output", type=Path, required=True, help="New offline preview directory")
    args = parser.parse_args()
    result = export(args.evaluation.resolve(), args.stage, args.output.resolve())
    print(result["checked_actions"], "actions", result["counts"], "max export error", result["max_export_action_error"])
