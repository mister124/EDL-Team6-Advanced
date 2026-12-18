"""Jetson Week 9 driver with a dedicated, expiring policy target stream."""

import math
import time

from .runtime_limits import RuntimeLimits

POLICY_TARGET_TOPIC = "/project/policy_joint_targets"
READY_TOPIC = "/project/policy_driver_ready"
CORRECTION_TOPIC = "/project/arm_gravity_friction_enabled"


def driver_mode(node):
    endpoints = node.get_publishers_info_by_topic(CORRECTION_TOPIC)
    if not endpoints:
        return "baseline"
    if len(endpoints) == 1 and (endpoints[0].node_name, endpoints[0].node_namespace) == ("arm_io", "/"):
        return "gravity_friction"
    return "unknown"
GRIPPER_TRANSITION = "policy_gripper_transition"
OBSERVATION_HOLD = "policy_observation_hold"
TIMEOUT_NS = None
TRIAL_NS = 30_000_000_000
TRANSITION_LIMIT_NS = None


def inward_encoder_goal(bus, name, value, low, high, sign):
    """Avoid rounding a legal radian target to an encoder tick outside the limits."""
    tick = bus.rad_to_tick(name, value)
    rounded = bus.tick_to_rad(name, tick)
    if low <= rounded <= high:
        return value
    adjacent = tick + sign if rounded < low else tick - sign
    inward = bus.tick_to_rad(name, adjacent)
    if not low <= inward <= high:
        raise ValueError(f"{name} has no adjacent encoder target inside the limits")
    return inward


def guarded_driver(base, ready_type, steady_clock=time.monotonic_ns, *, runtime_limits=None, correction=None):
    """Extend the course driver without modifying the installed course files."""
    limits = runtime_limits if runtime_limits is not None else RuntimeLimits()

    class GuardedArmIo(base):
        def __init__(self, bus, config):
            self._last_stamp = 0
            self._last_received = None
            self._started = None
            self._last_measurement = None
            self._transition_since = None
            self._actor_gripper_goal = None
            self._latched = True
            self._nominal = None
            if correction is not None:
                from edl_advanced.env import JOINTS
                if (tuple(config.joint_names) != tuple(JOINTS) or config.control_hz != correction.hz
                        or any(config.max_vel_rad_s[n] != v for n, v in zip(JOINTS, correction.velocity))):
                    raise ValueError("correction/driver mismatch")
            super().__init__(bus, config)
            self._ready_output = self.create_publisher(ready_type, READY_TOPIC, 1)
            if correction is not None:
                self._correction_output = self.create_publisher(ready_type, CORRECTION_TOPIC, 1)

        def _read_and_publish(self):
            previous = self._measured
            super()._read_and_publish()
            now = steady_clock()
            if self._measured is not previous:
                self._last_measurement = now
            ready = self._torque_enabled and not self._latched and self._joints_valid(now)
            self._ready_output.publish(ready_type(data=ready))
            if correction is not None:
                self._correction_output.publish(ready_type(data=True))

        def _joints_valid(self, now):
            if (self._last_measurement is None or limits.expired('joint_state_timeout_s', now - self._last_measurement)
                    or self._measured is None or len(self._measured) != len(self._config.joint_names)):
                return False
            return all(self._config.limit_rad[name][0] <= value <= self._config.limit_rad[name][1]
                       for name, value in zip(self._config.joint_names, self._measured))

        def _on_set_torque(self, request, response):
            was_enabled = self._torque_enabled
            response = super()._on_set_torque(request, response)
            if response.success and (not request.data or not was_enabled):
                self._nominal = None
            if response.success and not request.data:
                self._latched = True
            if response.success and request.data and not was_enabled:
                self._last_stamp = self.get_clock().now().nanoseconds
                self._last_received = self._started = self._transition_since = None
                self._actor_gripper_goal = None
                self._latched = False
            return response

        def _on_target(self, message):
            if self._latched or not self._torque_enabled:
                return
            arrival = steady_clock()
            self._expire(arrival)
            if self._latched or not self._joints_valid(arrival):
                return
            time_stamp = message.header.stamp
            stamp = time_stamp.sec * 1_000_000_000 + time_stamp.nanosec
            age = self.get_clock().now().nanoseconds - stamp
            if stamp <= self._last_stamp or not limits.valid_age('command_max_age_s', age):
                return
            notice = getattr(message.header, "frame_id", "")
            if notice in (GRIPPER_TRANSITION, OBSERVATION_HOLD):
                if not message.name and not message.position and self._started is not None:
                    if notice == OBSERVATION_HOLD:
                        self._hold_last_issued()
                        # A missing observation must not renew the target deadline.
                        self._last_stamp = stamp
                    else:
                        self._hold_arm_for_transition(arrival, stamp)
                return
            if (len(message.name) != len(self._config.joint_names)
                    or len(message.name) != len(message.position)
                    or set(message.name) != set(self._config.joint_names)):
                return
            positions = []
            for name, value in zip(message.name, message.position):
                low, high = self._config.limit_rad[name]
                if not math.isfinite(value) or not low <= value <= high:
                    return
                try:
                    positions.append(inward_encoder_goal(
                        self._bus, name, value, low, high, self._config.sign[name]))
                except ValueError:
                    return
            message.position = positions
            super()._on_target(message)
            if correction is not None and self._nominal is None:
                self._nominal = list(self._commanded)
            self._actor_gripper_goal = self._targets.get("gripper")
            self._transition_since = None
            if self._started is None:
                self._started = arrival
            self._last_received = arrival
            self._last_stamp = stamp

        def _hold_arm_for_transition(self, arrival, stamp):
            self._nominal = None
            if self._transition_since is None:
                self._transition_since = arrival
                # Hold the arm and keep only the gripper goal of the last actor command.
                for index, name in enumerate(self._config.joint_names):
                    if name != "gripper":
                        self._targets[name] = self._commanded[index]
            if self._actor_gripper_goal is not None:
                self._targets["gripper"] = self._actor_gripper_goal
                self._moving_to_target = True
            self._last_received = arrival
            self._last_stamp = stamp

        def _hold_last_issued(self):
            self._nominal = None
            self._targets = dict(zip(self._config.joint_names, self._commanded))
            self._moving_to_target = False

        def _expire(self, now):
            if self._latched or self._last_received is None:
                return
            transition_expired = (self._transition_since is not None and
                                  limits.expired('transition_timeout_s', now - self._transition_since))
            if (limits.expired('command_timeout_s', now - self._last_received) or now - self._started >= TRIAL_NS
                    or transition_expired or not self._joints_valid(now)):
                # Stop advancing toward the old target. Keep torque for gravity support.
                self._hold_last_issued()
                self._latched = True
                self.get_logger().warning("Policy stream stopped; holding last issued setpoint")

        def _control_step(self):
            self._expire(steady_clock())
            if (correction is None or self._nominal is None or self._latched
                    or not self._torque_enabled or self._commanded is None):
                return super()._control_step()

            # Retain Week 9's velocity clamp, write, heartbeat and error handling.
            # Advance our independent reference only after a successful write.
            names = self._config.joint_names
            before, original = self._commanded, self._targets
            try:
                goal = [original[name] for name in names]
                ref, candidate, _ = correction.checked_step(self._nominal, goal, before)
                temp = {}
                for i, name in enumerate(names):
                    low, high = self._config.limit_rad[name]
                    value = float(candidate[i])
                    rounded = self._bus.tick_to_rad(name, self._bus.rad_to_tick(name, value))
                    if not low <= rounded <= high:
                        raise ValueError(f"{name}: rounded target outside limits")
                    temp[name] = value
            except Exception as exc:
                self._hold_last_issued()
                self._latched = True
                self.get_logger().warning(f"Arm correction stopped, holding last command: {exc}")
                return
            self._targets = temp
            try:
                super()._control_step()
            finally:
                self._targets = original
            if self._commanded is before:
                return
            moving = any(abs(g - r) > 1e-9 for g, r in zip(goal, ref))
            # One final update removes the velocity-dependent term at rest.
            settling = any(abs(r - p) > 1e-9 for r, p in zip(ref, self._nominal))
            self._nominal = ref.tolist()
            self._moving_to_target = moving or settling

    return GuardedArmIo


def main():
    import argparse
    import json
    import sys
    from .runtime_limits import load_runtime_limits

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-limits', help='JSON hardware timing/calibration profile')
    parser.add_argument("--correction-config", help="Explicit opt-in to experimental gravity/friction correction")
    args, remainder = parser.parse_known_args()
    try:
        limits = load_runtime_limits(args.runtime_limits)
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    sys.argv = [sys.argv[0], *remainder]
    print(json.dumps({'runtime_limits': limits.report(), 'trial_limit_s': 30.}), flush=True)
    from std_msgs.msg import Bool
    from week09_mujoco_ros import arm_io

    # Reuse the course entry point, including serial cleanup and torque-off on exit.
    arm_io.JOINT_TARGET_TOPIC = POLICY_TARGET_TOPIC
    correction = None
    if args.correction_config:
        from pathlib import Path
        import yaml
        from .arm_error_correction import soda_correction
        correction = soda_correction(yaml.safe_load(Path(args.correction_config).read_text(encoding="utf-8-sig")))
    print("driver_mode =", "gravity_friction" if correction else "baseline", flush=True)
    try:
        arm_io.ArmIoNode = guarded_driver(arm_io.ArmIoNode, Bool, runtime_limits=limits, correction=correction)
        arm_io.main()
    finally:
        if correction is not None:
            correction.env.close()


if __name__ == "__main__":
    main()
