from types import SimpleNamespace
import unittest

from edl_hardware.guarded_arm_io import GRIPPER_TRANSITION, TIMEOUT_NS, TRANSITION_LIMIT_NS, TRIAL_NS, guarded_driver


class SimulatedCourseDriver:
    def __init__(self, bus, config):
        self._config = config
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
        cls = guarded_driver(SimulatedCourseDriver, SimpleNamespace, steady_clock=lambda: self.now)
        config = SimpleNamespace(joint_names=["arm", "gripper"],
                                 limit_rad={"arm": (-1, 1), "gripper": (0, 1)})
        self.driver = cls(None, config)
        self.driver.wall = self.now
        self.arm(True)
        self.driver._read_and_publish()

    def arm(self, enable):
        return self.driver._on_set_torque(SimpleNamespace(data=enable), SimpleNamespace())

    def advance(self, interval):
        self.now += interval
        self.driver.wall += interval

    def send(self, *, stamp=None, names=None, positions=None, transition=False):
        seconds, nanoseconds = divmod(self.driver.wall if stamp is None else stamp, 10**9)
        message = SimpleNamespace(
            header=SimpleNamespace(stamp=SimpleNamespace(sec=seconds, nanosec=nanoseconds),
                                   frame_id=GRIPPER_TRANSITION if transition else ""),
            name=[] if transition else (["arm", "gripper"] if names is None else names),
            position=[] if transition else ([0.5, 0.5] if positions is None else positions),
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

    def test_continuous_targets_still_expire_at_trial_deadline(self):
        self.advance(1)
        self.send()
        for _ in range(300):
            self.advance(TRIAL_NS // 300)
            self.driver._read_and_publish()
            self.send()
            self.driver._control_step()
        self.assertTrue(self.driver._latched)
