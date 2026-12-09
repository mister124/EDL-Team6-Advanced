"""Read Jetson ROS observations and print policy previews without actuating."""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path

from .policy_inference import policy_preview

NANOSECONDS = 1_000_000_000
MAX_AGE_NS = 250_000_000


def live_record(joint_state, board, cube_name, now_ns, assumed_floor_center_z=None):
    if joint_state is None or board is None:
        raise ValueError("waiting for joint and camera observations")
    stamp = joint_state["header"]["stamp"]
    joint_ns = stamp["sec"] * NANOSECONDS + stamp["nanosec"]
    board_ns = board.get("stamp_ns")
    for label, timestamp in (("joint", joint_ns), ("camera", board_ns)):
        if type(timestamp) is not int or timestamp <= 0 or not 0 <= now_ns - timestamp <= MAX_AGE_NS:
            raise ValueError(f"{label} timestamp missing, stale or future")

    board = deepcopy(board)
    cube = board["cubes"].get(cube_name)
    if not isinstance(cube, dict) or cube.get("yaw_rad") is None:
        raise ValueError("selected cube or yaw unavailable")
    source = "reported_cube_pose"
    if cube.get("center_xy_m") is None or cube.get("z_m") is None:
        if assumed_floor_center_z is None or not math.isfinite(assumed_floor_center_z):
            raise ValueError("cube center XY or Z unavailable")
        if cube.get("center_xy_m") is None:
            cube["center_xy_m"] = cube.get("board_xy_m")
        if cube.get("z_m") is None:
            cube["z_m"] = assumed_floor_center_z
        source = "stationary_floor_assumption"
    return {
        "joint_state": joint_state,
        "board": board,
        "cube_name": cube_name,
        "now_s": now_ns / NANOSECONDS,
        "elapsed_s": 0.0,
        "previous_action": [0.0] * 6,
    }, source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--driver-config", type=Path, required=True)
    parser.add_argument("--cube", choices=("cube1", "cube2"), default="cube1")
    parser.add_argument("--stationary-cube-center-z", type=float,
                        help="Assumed cube center Z in m for a stationary board-top preview")
    args = parser.parse_args()
    if args.stationary_cube_center_z is not None and not math.isfinite(args.stationary_cube_center_z):
        parser.error("stationary cube center Z must be finite")

    import yaml
    try:
        import rclpy
        from rclpy.executors import ExternalShutdownException
        from rclpy.qos import QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import JointState
        from std_msgs.msg import String
    except ImportError as exc:
        parser.error(f"source the ROS 2 Humble environment first: {exc}")

    config = yaml.safe_load(args.driver_config.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        parser.error("expected a Week 9 driver mapping")

    rclpy.init()
    try:
        with policy_preview(args.bundle) as preview:
            node = rclpy.create_node("c_live_policy_preview")
            try:
                joints = board = last_frame = last_block = None

                def receive_joints(msg):
                    nonlocal joints
                    stamp = msg.header.stamp
                    joints = {"header": {"stamp": {"sec": stamp.sec, "nanosec": stamp.nanosec}},
                              "name": list(msg.name), "position": list(msg.position)}

                def receive_board(msg):
                    nonlocal board
                    try:
                        payload = json.loads(msg.data)
                        board = payload if isinstance(payload, dict) else None
                    except ValueError:
                        board = None

                def tick():
                    nonlocal last_frame, last_block
                    now = node.get_clock().now().nanoseconds
                    try:
                        record, source = live_record(joints, board, args.cube, now,
                                                     args.stationary_cube_center_z)
                        frame = record["board"]["stamp_ns"]
                        if frame == last_frame:
                            return
                        result = preview(record, config)
                        live_record(joints, board, args.cube, node.get_clock().now().nanoseconds,
                                    args.stationary_cube_center_z)
                    except (ValueError, KeyError, TypeError, AttributeError) as exc:
                        reason = str(exc)
                        if reason != last_block:
                            print(json.dumps({"status": "blocked", "reason": reason,
                                              "motor_commands_sent": False}), flush=True)
                        last_block = reason
                        return

                    last_frame, last_block = frame, None
                    result["status"] = "preview"
                    result["cube_pose_source"] = source
                    result["camera_stamp_ns"] = frame
                    print(json.dumps(result, allow_nan=False), flush=True)

                qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
                node.create_subscription(JointState, "/real/joint_states", receive_joints, qos)
                node.create_subscription(String, "/project/board_observations", receive_board, qos)
                node.create_timer(0.1, tick)
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
