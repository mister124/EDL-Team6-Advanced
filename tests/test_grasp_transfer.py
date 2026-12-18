"""CPU-only regression checks for the separate transfer environment."""
import unittest

import numpy as np

from edl_advanced.grasp_transfer import SensorProxy, TransferPractice, transport_reward
from edl_advanced.teacher_physics import TeacherTrainingPhysics


class TransferTests(unittest.TestCase):
    def test_progress_is_signed_in_mm(self):
        self.assertAlmostEqual(transport_reward(.10, .09), 3.)
        self.assertAlmostEqual(transport_reward(.09, .10), -3.)
        self.assertEqual(transport_reward(.10, .10), 0.)

    def test_nominal_contract_and_no_cross_env_edits(self):
        baseline = TeacherTrainingPhysics(reward_variant="improved")
        env = TransferPractice(evaluation=True)
        self.addCleanup(baseline.close)
        self.addCleanup(env.close)
        self.assertIsNot(env.env.model, baseline.model)
        self.assertEqual(env.env.interface_signature, baseline.interface_signature)
        damping = baseline.model.dof_damping.copy()
        friction = baseline.model.geom_friction.copy()
        env.reset(seed=654, options={"severity": 1.})
        np.testing.assert_array_equal(baseline.model.dof_damping, damping)
        np.testing.assert_array_equal(baseline.model.geom_friction, friction)
        original, _ = baseline.reset(seed=654)
        nominal, _ = env.reset(seed=654, options={"severity": 0.})
        np.testing.assert_array_equal(original, nominal)
        for action in np.random.default_rng(3).uniform(-1., 1., (5, 6)).astype(np.float32):
            obs, reward, term, trunc, info = env.step(action)
            expected = baseline.step(action)
            np.testing.assert_allclose(obs, expected[0], atol=1e-6)
            self.assertEqual((term, trunc), expected[2:4])
            self.assertAlmostEqual(sum(info["reward_terms"].values()), reward)
            np.testing.assert_array_equal(env.env.previous_action, action)

    def test_delay_and_no_repeat_early_bonus(self):
        env = TransferPractice(evaluation=True)
        self.addCleanup(env.close)
        first, _ = env.reset(seed=789, options={"severity": 1.})
        q = env.env._state()["joint_positions"][-1]
        cmd = np.array([0., 0., 0., 0., 0., -1.], dtype=np.float32)
        _, _, _, _, info = env.step(cmd)
        self.assertEqual(info["reward_terms"]["early"], -5.)
        self.assertGreater(env.env.data.ctrl[env.env.actuators[-1]], q - .04)
        self.assertNotIn("early", env.step(cmd)[4]["reward_terms"])
        repeated, _ = env.reset(seed=789, options={"severity": 1.})
        np.testing.assert_array_equal(first, repeated)
        self.assertFalse(env.sensor.held)

    def test_sensor_uses_continuous_angle_evidence(self):
        env = TransferPractice(evaluation=True)
        self.addCleanup(env.close)
        env.reset(seed=331)
        e = env.env
        state = e._state()
        sensor = SensorProxy(1., np.random.default_rng(10))
        sensor.bias[:] = 0.
        sensor.offset[:] = 0.
        state["eef_xyz"] = state["cube_xyz"].copy()
        for i, q in enumerate([.6, .6, .6, .225, .225, .240, .240, .240]):
            state["time_s"] = i * .05
            state["joint_positions"][-1] = q
            sensor.observe(e, state)
            self.assertEqual(sensor.held, i == 7)
        self.assertAlmostEqual(sensor.reference_ms, 250.)
        self.assertFalse(sensor.rejected)

    def test_conflicting_observation_does_not_confirm(self):
        env = TransferPractice(evaluation=True)
        self.addCleanup(env.close)
        env.reset(seed=341)
        e = env.env
        state = e._state()
        sensor = SensorProxy(1., np.random.default_rng(10))
        sensor.bias[:] = 0.
        sensor.offset[:] = 0.
        state["eef_xyz"] = state["cube_xyz"].copy()
        for i, q in enumerate([.6, .6, .6, .225, .225, .225]):
            if i == 3:
                state["cube_xyz"][0] += .022
            state["time_s"] = i * .05
            state["joint_positions"][-1] = q
            sensor.observe(e, state)
        self.assertTrue(sensor.rejected)
        self.assertFalse(sensor.confirmed)
