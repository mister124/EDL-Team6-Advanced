"""Build one policy observation from a recorded JointState and camera frame."""
import argparse
import json
from pathlib import Path

import numpy as np

from edl_advanced.contract_replay import ContractReplay, simulation_snapshot


def build_input(replay, joint_state, board, *, cube_name, now_s, elapsed_s, previous_action):
    if cube_name not in ("cube1", "cube2"):
        raise ValueError("select cube1 or cube2")
    cube = board["cubes"].get(cube_name)
    if cube is None:
        raise ValueError("selected cube is missing")
    # board_xy_m is a projection onto the board, not a measured cube centre.
    if cube.get("z_m") is None or cube.get("yaw_rad") is None:
        raise ValueError("cube Z or yaw unavailable")
    xy = cube.get("center_xy_m")
    if xy is None or len(xy) != 2:
        raise ValueError("validated cube center_xy_m required")
    stamp = joint_state["header"]["stamp"]
    snapshot = {
        "now_s": now_s, "elapsed_s": elapsed_s, "previous_action": previous_action,
        "joint_state": {"name": list(joint_state["name"]), "position": joint_state["position"],
                        "angle_unit": "rad", "stamp_s": (stamp["sec"] * 1_000_000_000 + stamp["nanosec"]) / 1_000_000_000},
        "cube": {"frame_id": board["frame_id"], "stamp_s": board["stamp_ns"] / 1_000_000_000,
                 "detected": True, "position_unit": "m", "angle_unit": "rad",
                 "xyz_m": [*xy, cube["z_m"]], "yaw_rad": cube["yaw_rad"]},
        # ContractReplay also previews an action. Only its observation is consumed.
        "action": [0.] * 6,
    }
    return np.asarray(replay.inspect(snapshot)["observation"], dtype=np.float32)


def demo_record():
    sample = simulation_snapshot()
    joints, cube = sample["joint_state"], sample["cube"]
    return dict(joint_state=dict(header=dict(stamp=dict(sec=100, nanosec=0)),
                                 name=joints["name"][::-1], position=joints["position"][::-1]),
                board=dict(frame_id="base_link", stamp_ns=100_000_000_000,
                           cubes=dict(cube1=dict(center_xy_m=cube["xyz_m"][:2],
                                                 z_m=cube["xyz_m"][2], yaw_rad=cube["yaw_rad"]))),
                cube_name="cube1", now_s=100., elapsed_s=0., previous_action=sample["previous_action"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--input", type=Path, help="JSON containing one build_input record")
    args = parser.parse_args()
    record = demo_record() if args.demo else json.loads(args.input.read_text(encoding="utf-8"))
    replay = ContractReplay()
    try:
        obs = build_input(replay, **record)
        print(f"{obs.dtype}[{obs.size}] {obs.tolist()}")
    finally:
        replay.close()


if __name__ == "__main__":
    main()
