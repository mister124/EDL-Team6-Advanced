"""Preview Jetson observations or explicitly stream guarded policy targets."""

import argparse
from collections import deque
from contextlib import ExitStack, closing
from copy import deepcopy
import json
import math
from pathlib import Path
import time

from edl_advanced.contract_replay import ordered_joint_positions, vector
from edl_advanced.env import JOINTS
from .approach02_calibration import Approach02Calibration, SodaArmXY
from .cube_pose_transition import (BlueCubePoseTransition, CubePosePending, CubeTransitionWaiting,
                                   OBSERVATION_MAX_GAP_NS, OPEN_RAD)
from .guarded_arm_io import GRIPPER_TRANSITION, OBSERVATION_HOLD, POLICY_TARGET_TOPIC, READY_TOPIC, TRIAL_NS
from .held_cube_pose import HeldCubeEstimate
from .policy_inference import policy_preview
from .runtime_limits import load_runtime_limits

NANOSECONDS = 1_000_000_000
MAX_AGE_NS = OBSERVATION_MAX_GAP_NS
BOARD_REFERENCE_X_M = .270


class ObservationUnavailable(ValueError):
    """No current, visible observation is available."""


class ObservationBuffer:
    """Keep recent samples until their source time has passed locally."""

    def __init__(self, *, future_tolerance_ns=None):
        self.samples = deque(maxlen=64)
        self.future_tolerance_ns = future_tolerance_ns

    def add(self, stamp_ns, observation, now_ns):
        if (type(stamp_ns) is not int or stamp_ns <= 0 or
                (self.future_tolerance_ns is not None and stamp_ns > now_ns + self.future_tolerance_ns)):
            self.samples.clear()
            return
        self.samples.append((stamp_ns, observation))

    def clear(self):
        self.samples.clear()

    def current(self, now_ns):
        ready = ((stamp, sample) for stamp, sample in reversed(self.samples) if stamp <= now_ns)
        return max(ready, key=lambda pair: pair[0], default=(None, None))[1]


def check_observation_stamps(joint_state, board, now_ns, *, max_age_ns=None):
    if joint_state is None or board is None:
        raise ObservationUnavailable("waiting for joint and camera observations")
    stamp = joint_state["header"]["stamp"]
    joint_ns = stamp["sec"] * NANOSECONDS + stamp["nanosec"]
    board_ns = board.get("stamp_ns")
    for label, timestamp in (("joint", joint_ns), ("camera", board_ns)):
        if (type(timestamp) is not int or timestamp <= 0 or now_ns < timestamp or
                (max_age_ns is not None and now_ns - timestamp > max_age_ns)):
            raise ObservationUnavailable(f"{label} timestamp missing, stale or future")

    return joint_ns, board_ns


def rotate_legacy_board_xy(cube):
    """Rotate the reversed camera view around the printed board reference."""
    x, y = vector(cube["board_xy_m"], 2, "board_xy_m")
    # Yaw from the legacy detector is already expressed modulo 90 degrees.
    cube["board_xy_m"] = [float(2 * BOARD_REFERENCE_X_M - x), float(-y)]


def live_record(joint_state, board, cube_name, now_ns, assumed_floor_center_z=None, *,
                held_cube=None, pose_transition=None, rotate_board_camera=False, max_age_ns=None):
    joint_ns, board_ns = check_observation_stamps(joint_state, board, now_ns, max_age_ns=max_age_ns)
    board = deepcopy(board)
    cube = board["cubes"].get(cube_name)
    if not isinstance(cube, dict) or cube.get("yaw_rad") is None:
        raise ObservationUnavailable("selected cube or yaw unavailable")
    if rotate_board_camera and "board_xy_m" in cube:
        rotate_legacy_board_xy(cube)
    source = "reported_cube_pose"
    if pose_transition is not None:
        (x, y, z), source = pose_transition.update(joint_state, joint_ns, cube, board_ns)
        cube.update(center_xy_m=[x, y], z_m=z)
    elif held_cube is not None:
        x, y, z = held_cube(joint_state)
        cube.update(center_xy_m=[x, y], z_m=z)
        source = "held_cube_fk_estimate"
    elif cube.get("center_xy_m") is None or cube.get("z_m") is None:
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


def check_transition_start(record, phase):
    joint = record["joint_state"]
    angle = ordered_joint_positions({**joint, "angle_unit": "rad"})[JOINTS.index("gripper")]
    if phase != "on_board" or angle < OPEN_RAD:
        raise ValueError("start the trial with the blue cube on the board and the gripper open")
    x, y = record["board"]["cubes"][record["cube_name"]]["center_xy_m"]
    if not (.270 <= x <= .330 and abs(y) <= .060):
        raise ValueError("blue cube outside the Advanced starting region")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument('--runtime-limits', type=Path, help='JSON timing/calibration profile; default disables custom deadlines')
    parser.add_argument("--driver-config", type=Path, required=True)
    parser.add_argument("--cube", choices=("cube1", "cube2"), default="cube1")
    pose = parser.add_mutually_exclusive_group()
    pose.add_argument("--stationary-cube-center-z", type=float,
                        help="Assumed cube center Z in m for a stationary board-top preview")
    pose.add_argument("--held-blue-cube-preview", action="store_true",
                      help="Manually confirmed blue cube; approximate center by gripper FK")
    pose.add_argument("--blue-cube-transition-preview", type=float, metavar="FLOOR_Z_M",
                      help="Preview automatic board/grasp/release switching for the blue cube")
    pose.add_argument("--blue-cube-transition-trial", type=float, metavar="FLOOR_Z_M",
                      help="Use the estimated blue-cube pose in a supervised guarded trial")
    parser.add_argument("--gripper-to-cube-offset-m", type=float, nargs=3,
                        metavar=("X", "Y", "Z"), default=(0., 0., 0.),
                        help="Held-cube preview offset in local gripperframe coordinates")
    parser.add_argument("--rotate-board-camera-180", action="store_true",
                        help="Correct legacy board projections when the robot is at the top of the image")
    parser.add_argument("--approach02-calibration", action="store_true",
                        help="Apply the Soda 2026-12-18 checkerboard fit and per-grasp Y alignment")
    parser.add_argument("--soda-arm-xy", action="store_true",
                        help="Register the Soda arm FK and IK to the measured checkerboard plane")
    parser.add_argument("--jetson-target-stream", action="store_true",
                        help="Send actual joint commands to the guarded Jetson driver")
    parser.add_argument("--single-target", action="store_true",
                        help="Stop publishing after the first accepted policy target")
    parser.add_argument("--new-session-inputs", action="store_true",
                        help="Ignore source stamps from before this local ROS session")
    parser.add_argument("--compare-arm-correction", action="store_true")
    parser.add_argument("--jaw-calibration", action="store_true",
                        help="Use measured contact registration before the blue cube grasp")
    args = parser.parse_args()
    if args.jaw_calibration and not args.soda_arm_xy:
        parser.error("jaw calibration requires Soda arm registration")
    if args.compare_arm_correction and (args.jetson_target_stream or not args.soda_arm_xy):
        parser.error("arm correction comparison requires Soda preview only")
    try:
        limits = load_runtime_limits(args.runtime_limits)
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    observation_max_age_ns = limits.ns('observation_max_age_s')
    if args.single_target and not args.jetson_target_stream:
        parser.error("--single-target requires --jetson-target-stream")
    experimental = args.blue_cube_transition_trial is not None
    floor_z = args.blue_cube_transition_trial if experimental else args.blue_cube_transition_preview
    switching = floor_z is not None
    if args.approach02_calibration and not (switching and args.rotate_board_camera_180):
        parser.error("approach02 calibration requires rotated blue-cube transition input")
    if args.soda_arm_xy and not args.approach02_calibration:
        parser.error("Soda arm XY requires the matching approach02 camera calibration")
    uses_held_estimate = args.held_blue_cube_preview or switching
    if switching and not math.isfinite(floor_z):
        parser.error("blue cube floor Z must be finite")
    if experimental and not args.jetson_target_stream:
        parser.error("the supervised transition trial requires --jetson-target-stream")
    if uses_held_estimate and args.cube != "cube1":
        parser.error("the held-cube preview is only configured for cube1 (blue)")
    if not all(math.isfinite(value) for value in args.gripper_to_cube_offset_m):
        parser.error("gripper-to-cube offset must be finite")
    if any(args.gripper_to_cube_offset_m) and not uses_held_estimate:
        parser.error("gripper-to-cube offset requires a held-cube or transition preview")
    if args.jetson_target_stream and not experimental and (
            args.stationary_cube_center_z is not None or uses_held_estimate):
        parser.error("the target stream requires measured cube center XYZ and yaw")
    if args.stationary_cube_center_z is not None and not math.isfinite(args.stationary_cube_center_z):
        parser.error("stationary cube center Z must be finite")

    import yaml
    try:
        import rclpy
        from rclpy.executors import ExternalShutdownException
        from rclpy.qos import QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import JointState
        from std_msgs.msg import Bool, String
    except ImportError as exc:
        parser.error(f"source the ROS 2 Humble environment first: {exc}")

    config = yaml.safe_load(args.driver_config.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        parser.error("expected a Week 9 driver mapping")

    rclpy.init()
    try:
        with ExitStack() as resources:
            arm_xy = SodaArmXY() if args.soda_arm_xy else None
            preview = resources.enter_context(policy_preview(args.bundle, runtime_limits=limits, arm_xy=arm_xy))
            comparison = None
            if args.compare_arm_correction:
                from .arm_error_correction import soda_correction
                comparison = soda_correction(config)
                resources.callback(comparison.env.close)
            held_cube = None
            pose_transition = None
            calibration = Approach02Calibration(arm_xy=arm_xy) if args.approach02_calibration else None
            if uses_held_estimate:
                held_cube = resources.enter_context(closing(HeldCubeEstimate(
                    args.gripper_to_cube_offset_m, gripper_window_rad=limits.gripper_window)))
                if arm_xy is not None:
                    arm_xy.apply(held_cube.env)
                    import mujoco
                    from .jaw_center import jaw_report, jaw_policy_record
                    jaw_env = held_cube.env
                    jaw_data = mujoco.MjData(jaw_env.model)
            if switching:
                pose_transition = BlueCubePoseTransition(held_cube, floor_z,
                    calibration=calibration,
                    observation_max_gap_ns=observation_max_age_ns, gripper_window_rad=limits.gripper_window)
                held_cube = None
            node = rclpy.create_node("c_live_policy_preview")
            session_ns = node.get_clock().now().nanoseconds if args.new_session_inputs else 0
            print(json.dumps({'runtime_limits': limits.report(), 'trial_limit_s': 30.}), flush=True)
            try:
                joints = ObservationBuffer()
                boards = ObservationBuffer()
                last_frame = last_pause_frame = last_block = started = None
                previous_action = [0.0] * 6
                halted = False
                last_valid_observation = None
                holding_for_observation = False
                target_output = None
                ready_at = None

                def receive_ready(msg):
                    nonlocal ready_at
                    ready_at = time.monotonic_ns() if msg.data else None

                if args.jetson_target_stream:
                    target_output = node.create_publisher(JointState, POLICY_TARGET_TOPIC, 1)
                    node.create_subscription(Bool, READY_TOPIC, receive_ready, 1)

                def receive_joints(msg):
                    stamp = msg.header.stamp
                    sample = {"header": {"stamp": {"sec": stamp.sec, "nanosec": stamp.nanosec}},
                              "name": list(msg.name), "position": list(msg.position)}
                    joints.add(stamp.sec * NANOSECONDS + stamp.nanosec, sample,
                               node.get_clock().now().nanoseconds)

                def receive_board(msg):
                    try:
                        payload = json.loads(msg.data)
                        cube = payload["cubes"].get(args.cube)
                    except (ValueError, KeyError, TypeError, AttributeError):
                        boards.clear()
                        if pose_transition is not None:
                            pose_transition.observation_unavailable(node.get_clock().now().nanoseconds)
                        return
                    if not isinstance(cube, dict) or cube.get("yaw_rad") is None:
                        boards.clear()
                        if pose_transition is not None:
                            pose_transition.observation_unavailable(node.get_clock().now().nanoseconds)
                    boards.add(payload.get("stamp_ns"), payload, node.get_clock().now().nanoseconds)

                def check_driver():
                    if ready_at is None or limits.expired('ready_timeout_s', time.monotonic_ns() - ready_at):
                        raise ValueError("guarded Jetson driver not armed or readiness expired")
                    if (target_output.get_subscription_count() != 1 or
                            node.count_publishers(POLICY_TARGET_TOPIC) != 1):
                        raise ValueError("expected one guarded driver and one target publisher")
                    if started is not None and time.monotonic_ns() - started >= TRIAL_NS:
                        raise ValueError("policy trial reached the 30 second limit")

                def send_notice(kind, clock):
                    message = JointState()
                    message.header.stamp = clock.now().to_msg()
                    message.header.frame_id = kind
                    target_output.publish(message)

                def tick():
                    nonlocal last_frame, last_pause_frame, last_block, started, previous_action, halted
                    nonlocal last_valid_observation, holding_for_observation
                    if halted:
                        return
                    clock = node.get_clock()
                    now = clock.now().nanoseconds
                    joint, board = joints.current(now), boards.current(now)
                    sent = False
                    try:
                        if target_output is not None:
                            check_driver()
                        if session_ns and min(check_observation_stamps(joint, board, now)) <= session_ns:
                            raise ObservationUnavailable("waiting for inputs captured after session start")
                        record, source = live_record(joint, board, args.cube, now,
                                                     args.stationary_cube_center_z, held_cube=held_cube,
                                                     pose_transition=pose_transition,
                                                     rotate_board_camera=args.rotate_board_camera_180,
                                                     max_age_ns=observation_max_age_ns)
                        last_valid_observation = min(check_observation_stamps(joint, board, now,
                            max_age_ns=observation_max_age_ns))
                        if target_output is not None:
                            if started is not None:
                                record["elapsed_s"] = (time.monotonic_ns() - started) / NANOSECONDS
                            elif experimental:
                                check_transition_start(record, pose_transition.phase)
                            record["previous_action"] = previous_action
                        frame = record["board"]["stamp_ns"]
                        if last_frame is not None and frame <= last_frame:
                            return
                        actor_record = record
                        if arm_xy is not None:
                            cube_xy = record["board"]["cubes"][args.cube]["center_xy_m"]
                            q = ordered_joint_positions({**joint, "angle_unit": "rad"})
                            jaw = jaw_report(jaw_env, q, cube_xy, scratch=jaw_data)
                            if args.jaw_calibration:
                                actor_record = jaw_policy_record(record, source, jaw, q)
                        result = preview(actor_record, config)
                        if comparison is not None:
                            from .guarded_arm_io import driver_mode
                            result["driver_mode"] = driver_mode(node)
                            result["arm_correction"] = comparison.compare(joint, result["joint_target_preview"])
                        if arm_xy is not None:
                            result["jaw_center"] = jaw
                        check_observation_stamps(joint, board, clock.now().nanoseconds,
                                                 max_age_ns=observation_max_age_ns)
                        if target_output is not None:
                            target = result["joint_target_preview"]
                            if not target["accepted"]:
                                raise ValueError(target["reason"])
                            message = JointState()
                            message.header.stamp = clock.now().to_msg()
                            message.name = target["message"]["name"]
                            message.position = target["message"]["position"]
                            target_output.publish(message)
                            # Only publication ends here. The driver may keep pursuing this goal.
                            halted = args.single_target
                            holding_for_observation = False
                            sent = True
                            if started is None:
                                started = time.monotonic_ns()
                            previous_action = list(result["action"].values())
                    except CubeTransitionWaiting as exc:
                        transition_notice_sent = False
                        if experimental and started is not None:
                            frame = board["stamp_ns"]
                            if last_pause_frame is None or frame > last_pause_frame:
                                send_notice(GRIPPER_TRANSITION, clock)
                                last_valid_observation = min(check_observation_stamps(joint, board, now,
                                    max_age_ns=observation_max_age_ns))
                                transition_notice_sent = True
                                last_pause_frame = frame
                        reason = str(exc)
                        if reason != last_block:
                            print(json.dumps({"status": "transition_wait", "reason": reason,
                                              "transition_notice_sent": transition_notice_sent,
                                              "motor_commands_sent": False}), flush=True)
                        last_block = reason
                        return
                    except ObservationUnavailable as exc:
                        now = clock.now().nanoseconds
                        if pose_transition is not None:
                            pose_transition.observation_unavailable(now)
                        if started is not None and not holding_for_observation:
                            send_notice(OBSERVATION_HOLD, clock)
                            holding_for_observation = True
                        halted = (started is not None and
                                  (last_valid_observation is None or
                                   limits.expired('observation_max_age_s', now - last_valid_observation) or
                                   (pose_transition is not None and pose_transition.phase == "lost")))
                        reason = str(exc)
                        if reason != last_block or halted:
                            status = "halted" if halted else "observation_wait" if started is not None else "blocked"
                            print(json.dumps({"status": status, "reason": reason,
                                              "motor_commands_sent": False}), flush=True)
                        last_block = reason
                        return
                    except (ValueError, KeyError, TypeError, AttributeError) as exc:
                        if pose_transition is not None and not isinstance(exc, CubePosePending):
                            pose_transition.observation_lost()
                        reason = str(exc)
                        halted = started is not None
                        if reason != last_block or halted:
                            event = {"status": "halted" if halted else "blocked",
                                     "reason": reason, "motor_commands_sent": False}
                            if isinstance(exc, CubePosePending) and hasattr(exc, "diagnostics"):
                                event["grasp_check"] = dict(exc.diagnostics,
                                                            rotate_board_camera_180=args.rotate_board_camera_180)
                            print(json.dumps(event), flush=True)
                        last_block = reason
                        return

                    last_frame, last_block = frame, None
                    result["status"] = "target_sent" if sent else "preview"
                    result["motor_commands_sent"] = sent
                    if sent and args.single_target:
                        result["single_target_complete"] = True
                    if experimental:
                        result["target_topic"] = POLICY_TARGET_TOPIC
                    result["cube_pose_source"] = source
                    if pose_transition is not None:
                        result["cube_pose_phase"] = pose_transition.phase
                        if calibration is not None:
                            result["calibration"] = calibration.report(pose_transition.phase)
                    if held_cube is not None or pose_transition is not None:
                        cube = record["board"]["cubes"][args.cube]
                        result["cube_center_xyz_m"] = [*cube["center_xy_m"], cube["z_m"]]
                    result["camera_stamp_ns"] = frame
                    print(json.dumps(result, allow_nan=False), flush=True)

                qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
                node.create_subscription(JointState, "/real/joint_states", receive_joints, qos)
                node.create_subscription(String, "/project/board_observations", receive_board, qos)
                node.create_timer(0.05 if target_output is not None else 0.1, tick)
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
