"""Jetson Week 9 driver with a dedicated, expiring policy target stream."""

import math
import time

POLICY_TARGET_TOPIC = "/project/policy_joint_targets"
READY_TOPIC = "/project/policy_driver_ready"
GRIPPER_TRANSITION = "policy_gripper_transition"
TIMEOUT_NS = 250_000_000
TRIAL_NS = 30_000_000_000
TRANSITION_LIMIT_NS = 1_000_000_000


def guarded_driver(base, ready_type, steady_clock=time.monotonic_ns):
    """Extend the course driver without modifying the installed course files."""

    class GuardedArmIo(base):
        def __init__(self, bus, config):
            self._last_stamp = 0
            self._last_received = None
            self._started = None
            self._last_measurement = None
            self._transition_since = None
            self._latched = True
            super().__init__(bus, config)
            self._ready_output = self.create_publisher(ready_type, READY_TOPIC, 1)

        def _read_and_publish(self):
            previous = self._measured
            super()._read_and_publish()
            now = steady_clock()
            if self._measured is not previous:
                self._last_measurement = now
            ready = self._torque_enabled and not self._latched and self._joints_valid(now)
            self._ready_output.publish(ready_type(data=ready))

        def _joints_valid(self, now):
            if (self._last_measurement is None or now - self._last_measurement >= TIMEOUT_NS
                    or self._measured is None or len(self._measured) != len(self._config.joint_names)):
                return False
            return all(self._config.limit_rad[name][0] <= value <= self._config.limit_rad[name][1]
                       for name, value in zip(self._config.joint_names, self._measured))

        def _on_set_torque(self, request, response):
            was_enabled = self._torque_enabled
            response = super()._on_set_torque(request, response)
            if response.success and not request.data:
                self._latched = True
            if response.success and request.data and not was_enabled:
                self._last_stamp = self.get_clock().now().nanoseconds
                self._last_received = self._started = self._transition_since = None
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
            if stamp <= self._last_stamp or not 0 <= age <= TIMEOUT_NS:
                return
            if getattr(message.header, "frame_id", "") == GRIPPER_TRANSITION:
                if not message.name and not message.position and self._started is not None:
                    self._hold_arm_for_transition(arrival, stamp)
                return
            if (len(message.name) != len(self._config.joint_names)
                    or len(message.name) != len(message.position)
                    or set(message.name) != set(self._config.joint_names)):
                return
            for name, value in zip(message.name, message.position):
                low, high = self._config.limit_rad[name]
                if not math.isfinite(value) or not low <= value <= high:
                    return
            super()._on_target(message)
            self._transition_since = None
            if self._started is None:
                self._started = arrival
            self._last_received = arrival
            self._last_stamp = stamp

        def _hold_arm_for_transition(self, arrival, stamp):
            if self._transition_since is None:
                self._transition_since = arrival
                # Hold the arm and keep only the gripper goal of the last actor command.
                for index, name in enumerate(self._config.joint_names):
                    if name != "gripper":
                        self._targets[name] = self._commanded[index]
            self._last_received = arrival
            self._last_stamp = stamp

        def _expire(self, now):
            if self._latched or self._last_received is None:
                return
            transition_expired = (self._transition_since is not None and
                                  now - self._transition_since >= TRANSITION_LIMIT_NS)
            if (now - self._last_received >= TIMEOUT_NS or now - self._started >= TRIAL_NS
                    or transition_expired or not self._joints_valid(now)):
                # Stop advancing toward the old target. Keep torque for gravity support.
                self._targets = dict(zip(self._config.joint_names, self._commanded))
                self._moving_to_target = False
                self._latched = True
                self.get_logger().warning("Policy stream stopped; holding last issued setpoint")

        def _control_step(self):
            self._expire(steady_clock())
            super()._control_step()

    return GuardedArmIo


def main():
    from std_msgs.msg import Bool
    from week09_mujoco_ros import arm_io

    # Reuse the course entry point, including serial cleanup and torque-off on exit.
    arm_io.JOINT_TARGET_TOPIC = POLICY_TARGET_TOPIC
    arm_io.ArmIoNode = guarded_driver(arm_io.ArmIoNode, Bool)
    arm_io.main()


if __name__ == "__main__":
    main()
