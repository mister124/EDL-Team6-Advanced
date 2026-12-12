from math import pi
from types import SimpleNamespace
import unittest

from edl_hardware.guarded_arm_io import (GRIPPER_TRANSITION, OBSERVATION_HOLD,
                                         TRIAL_NS, guarded_driver, inward_encoder_goal)


from edl_hardware.runtime_limits import RuntimeLimits

# Frozen 250ms protocol regression; runtime defaults now disable these deadlines.
TIMEOUT_NS = 250_000_000
TRANSITION_LIMIT_NS = 1_000_000_000


class Encoder:
    def __init__(self, sign=1):
        self.sign = sign

    def rad_to_tick(self, _name, value):
        return round(2048 + self.sign * value * 4096 / (2 * pi))

    def tick_to_rad(self, _name, tick):
        return self.sign * (tick - 2048) * (2 * pi) / 4096


class SimulatedCourseDriver:
    def __init__(self, bus, config):
        self._config = config
        self._bus = bus
        self._measured = None
        self._commanded = [0.1, 0.2]
        self._targets = {}
        self._torque_enabled = False
        self._moving_to_target = False

    def create_publisher(self, _type, _topic, _depth):
        return SimpleNamespace(publish=lambda msg: setattr(self, "ready", msg.data))

    def get_clock(self):
        return SimpleNamespace(now=lambda: SimpleNamespace(nanoseconds=self.wall))

    def get_logger(self):
        return SimpleNamespace(warning=lambda _: None)

    def _read_and_publish(self):
        self._measured = self._commanded.copy()

    def _on_set_torque(self, request, response):
        self._torque_enabled = request.data
        response.success = True
        return response

    def _on_target(self, message):
        self._targets.update(zip(message.name, message.position))
        self._moving_to_target = True

    def _control_step(self):
        if self._moving_to_target:
            self._commanded[0] += 0.01


class GuardedDriverTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000_000
        cls = guarded_driver(SimulatedCourseDriver, SimpleNamespace, steady_clock=lambda: self.now, runtime_limits=RuntimeLimits(
            observation_max_age_s=.25, command_timeout_s=.25, joint_state_timeout_s=.25,
            command_max_age_s=.25, ready_timeout_s=.25, transition_timeout_s=1.))
        config = SimpleNamespace(joint_names=["arm", "gripper"],
                                 limit_rad={"arm": (-1, 1), "gripper": (0, 1)},
                                 sign={"arm": 1, "gripper": 1})
        self.driver = cls(Encoder(), config)
        self.driver.wall = self.now
        self.arm(True)
        self.driver._read_and_publish()

    def arm(self, enable):
        return self.driver._on_set_torque(SimpleNamespace(data=enable), SimpleNamespace())

    def advance(self, interval):
        self.now += interval
        self.driver.wall += interval

    def send(self, *, stamp=None, names=None, positions=None, transition=False, hold=False):
        seconds, nanoseconds = divmod(self.driver.wall if stamp is None else stamp, 10**9)
        message = SimpleNamespace(
            header=SimpleNamespace(stamp=SimpleNamespace(sec=seconds, nanosec=nanoseconds),
                                   frame_id=GRIPPER_TRANSITION if transition else OBSERVATION_HOLD if hold else ""),
            name=[] if transition or hold else (["arm", "gripper"] if names is None else names),
            position=[] if transition or hold else ([0.5, 0.5] if positions is None else positions),
        )
        self.driver._on_target(message)

    def test_loss_holds_last_setpoint_and_requires_rearming(self):
        self.advance(1)
        self.send()
        self.driver._control_step()
        issued = self.driver._commanded.copy()
        self.advance(TIMEOUT_NS)
        self.driver._read_and_publish()
        self.driver._control_step()
        self.assertEqual(self.driver._targets, dict(zip(self.driver._config.joint_names, issued)))
        self.assertTrue(self.driver._torque_enabled)
        self.advance(1)
        self.arm(True)
        self.send()
        self.driver._control_step()
        self.assertEqual(self.driver._commanded, issued)
        self.arm(False)
        self.arm(True)
        self.advance(1)
        self.send()
        self.driver._control_step()
        self.assertNotEqual(self.driver._commanded, issued)

    def test_old_duplicate_and_partial_targets_do_not_refresh_timeout(self):
        self.advance(1)
        self.send()
        original = self.now
        self.advance(TIMEOUT_NS - 1)
        self.driver._read_and_publish()
        self.send(stamp=original)
        self.send(names=["gripper"], positions=[0.5])
        self.send(positions=[2.0, 0.5])
        self.advance(1)
        self.driver._control_step()
        self.assertTrue(self.driver._latched)

    def test_out_of_range_measurement_blocks_and_measured_loss_latches(self):
        self.driver._commanded = [1.1, 0.2]
        self.driver._read_and_publish()
        self.assertFalse(self.driver.ready)
        self.advance(1)
        self.send()
        self.assertEqual(self.driver._targets, {})
        self.driver._commanded[0] = 0.1
        self.driver._read_and_publish()
        self.send()
        self.advance(TIMEOUT_NS - 1)
        self.send()
        self.advance(1)
        self.driver._control_step()
        self.assertTrue(self.driver._latched)

    def test_transition_preserves_only_actor_gripper_goal_and_expires(self):
        self.advance(1)
        self.send(transition=True)
        self.assertEqual(self.driver._targets, {})
        self.advance(1)
        self.send(positions=[.8, .55])
        issued = self.driver._commanded.copy()
        self.advance(50_000_000)
        self.send(transition=True)
        self.assertEqual(self.driver._targets, {"arm": issued[0], "gripper": .55})
        for _ in range(10):
            self.advance(TRANSITION_LIMIT_NS // 10)
            self.driver._read_and_publish()
            self.send(transition=True)
            self.driver._control_step()
        self.assertTrue(self.driver._latched)
        self.assertEqual(self.driver._targets["gripper"], issued[1])

    def test_actor_target_can_resume_before_transition_timeout(self):
        self.advance(1)
        self.send()
        self.advance(50_000_000)
        self.send(transition=True)
        self.advance(50_000_000)
        self.send(positions=[.4, .1])
        self.assertIsNone(self.driver._transition_since)
        self.assertEqual(self.driver._targets, {"arm": .4, "gripper": .1})

    def test_observation_hold_stops_all_joints_without_renewing_deadline(self):
        self.advance(1)
        self.send(positions=[.8, .55])
        self.driver._control_step()
        issued = self.driver._commanded.copy()
        original = self.driver._last_received
        self.advance(50_000_000)
        self.send(hold=True)
        self.driver._control_step()
        self.assertEqual(self.driver._commanded, issued)
        self.assertEqual(self.driver._targets, dict(zip(self.driver._config.joint_names, issued)))
        self.assertEqual(self.driver._last_received, original)
        self.advance(TIMEOUT_NS - 50_000_000)
        self.driver._read_and_publish()
        self.driver._control_step()
        self.assertTrue(self.driver._latched)

    def test_only_fresh_transition_can_resume_prior_gripper_goal_after_hold(self):
        self.advance(1)
        self.send(positions=[.8, .55])
        self.advance(50_000_000)
        self.send(hold=True)
        self.advance(50_000_000)
        self.send(transition=True)
        self.assertEqual(self.driver._targets, {"arm": .1, "gripper": .55})

    def test_continuous_targets_still_expire_at_trial_deadline(self):
        self.advance(1)
        self.send()
        for _ in range(300):
            self.advance(TRIAL_NS // 300)
            self.driver._read_and_publish()
            self.send()
            self.driver._control_step()
        self.assertTrue(self.driver._latched)


class EncoderGoalTests(unittest.TestCase):
    def test_wrist_limit_maps_inward_for_both_signs(self):
        for sign in (1, -1):
            for goal in (-1.65806, 1.65806):
                with self.subTest(sign=sign, goal=goal):
                    encoder = Encoder(sign)
                    original = encoder.tick_to_rad("wrist", encoder.rad_to_tick("wrist", goal))
                    self.assertGreater(abs(original), 1.65806)
                    adjusted = inward_encoder_goal(encoder, "wrist", goal, -1.65806, 1.65806, sign)
                    self.assertLessEqual(abs(adjusted), 1.65806)
                    self.assertLess(abs(goal - adjusted), 2*pi/4096)
