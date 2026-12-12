import unittest

import numpy as np

from edl_advanced.camera_command_guard import CameraCommandGuard, GuardedCameraEnvironment


class CameraCommandGuardTests(unittest.TestCase):
    def test_only_fresh_commands_start_or_renew_timer(self):
        guard = CameraCommandGuard(timeout_ns=250_000_000)
        self.assertEqual(guard.update(0, False), "observation_hold")
        self.assertEqual(guard.update(800_000_000, False), "observation_hold")
        self.assertEqual(guard.update(850_000_000, True), "actor")
        self.assertEqual(guard.update(900_000_000, False), "observation_hold")
        self.assertEqual(guard.update(1_050_000_000, True), "actor")
        self.assertEqual(guard.update(1_200_000_000, False), "observation_hold")
        self.assertEqual(guard.update(1_300_000_000, True), "latched_hold")
        self.assertEqual(guard.update(1_350_000_000, True), "latched_hold")
        report = guard.report(2.)
        self.assertEqual(report["policy_commands"], 2)
        self.assertEqual(report["hold_controls"], 6)
        self.assertAlmostEqual(report["latched_at_s"], 1.3)
        self.assertAlmostEqual(report["observation_after_latch_s"], .7)

    def test_hold_advances_physics_at_last_issued_six_setpoints(self):
        with GuardedCameraEnvironment() as env:
            env.reset(seed=32980001)
            action = np.array([.3, -.2, -.1, .4, -.3, .2], dtype=np.float32)
            env.step(action)
            command = env.data.ctrl[env.actuators].copy()
            start = env.physics_steps
            env.hold_last_setpoint()
            np.testing.assert_array_equal(env.data.ctrl[env.actuators], command)
            np.testing.assert_array_equal(env.previous_action, action)
            self.assertAlmostEqual((env.physics_steps-start)*env.model.opt.timestep, .05)
            self.assertFalse(env.holding_setpoint)
            env.step(-action)
            self.assertFalse(np.array_equal(env.data.ctrl[env.actuators], command))
