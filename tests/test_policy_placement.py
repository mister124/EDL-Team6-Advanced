import unittest
from unittest.mock import patch

import numpy as np
import torch
from stable_baselines3 import SAC

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.placement_policy import PlacementPolicy
from edl_advanced.task import GOAL_XY
from scripts.check_policy_placement import PlacementMeasurements


class PlacementPolicyTests(unittest.TestCase):
    def test_batched_handoff_and_gripper_intent_use_only_observed_geometry(self):
        env = BoundedControlCandidate()
        self.addCleanup(env.close)
        model = SAC(PlacementPolicy, env, policy_kwargs={"net_arch": [8]}, device="cpu",
                    buffer_size=10, seed=42)
        actor = model.actor
        with torch.no_grad():
            actor.mu.weight.zero_()
            actor.mu.bias.fill_(.25)
            actor.placement_mean[-1].weight.zero_()
            actor.placement_mean[-1].bias.fill_(-.25)
        obs, _ = env.reset(seed=25000)
        batch = np.stack([obs.copy() for _ in range(3)])
        batch[1, 11] = (.040 + .03) / .115 - 1.  # Airborne, far from goal.
        batch[2, 15:17] = [.003 / .25, 0.]       # Lowered at the goal.
        actions, _ = model.predict(batch, deterministic=True)
        np.testing.assert_allclose(actions[0], np.tanh(.25), atol=1e-6)
        np.testing.assert_allclose(actions[1:, :5], np.tanh(-.25), atol=1e-6)
        np.testing.assert_allclose(actions[1:, 5], actor.closed_action, atol=1e-6)
        with torch.no_grad():
            actor.mu.bias[-1] = -.25
            actor.placement_mean[-1].bias[-1] = .25
        actions, _ = model.predict(batch, deterministic=True)
        self.assertAlmostEqual(actions[0, 5], actor.closed_action, places=6)
        np.testing.assert_array_equal(actions[1:, 5], np.ones(2))


class PlacementMeasurementTests(unittest.TestCase):
    def test_first_open_after_lift_and_closed_baseline_projection(self):
        env = PlacementMeasurements(snap_close=True)
        self.addCleanup(env.close)
        env.reset(seed=25000)
        action = np.linspace(-.3, .2, 6, dtype=np.float32)
        with patch.object(BoundedControlCandidate, "step", side_effect=lambda a: a):
            self.assertIs(env.step(action), action)
            self.assertIsNone(env.first_open)
            env.monitor.lifted = True
            close = action.copy()
            close[-1] = env.midpoint - .001
            projected = env.step(close)
            np.testing.assert_array_equal(projected[:5], close[:5])
            self.assertAlmostEqual(projected[-1], 2 * .05 / .65 - 1)
            self.assertNotEqual(projected[-1], close[-1])
            self.assertIsNone(env.first_open)
            env.step(action)
            first = env.first_open
            self.assertEqual(first["cube_xyz_m"], env._state()["cube_xyz"].tolist())
            env.step(action)
            self.assertIs(env.first_open, first)
        env.reset(seed=25001)
        self.assertIsNone(env.first_open)

    def test_contact_gaps_and_floor_height_are_scored_at_physics_steps(self):
        env = PlacementMeasurements()
        self.addCleanup(env.close)
        env.reset(seed=25000)
        state = env._state()
        state.update(cube_xyz=np.r_[GOAL_XY, .04], both_jaws_loaded=True,
                     floor_contact=False, clearance_m=.012)
        dt = env.model.opt.timestep
        half_second = round(.5 / dt)
        for tick in range(1, 2 * half_second + 1):
            state.update(time_s=tick * dt, both_jaws_loaded=tick != half_second)
            env._observe_task(state.copy())
            if tick == 2 * half_second - 1:
                self.assertFalse(env.placement_report()["sustained_lift"])
        self.assertTrue(env.placement_report()["sustained_lift"])
        state.update(time_s=(tick + 1) * dt, cube_xyz=np.r_[GOAL_XY + [.012, 0], .008],
                     both_jaws_loaded=False, floor_contact=True, clearance_m=0.)
        env._observe_task(state.copy())
        report = env.placement_report()
        self.assertAlmostEqual(report["first_floor_without_bilateral_after_lift"]["goal_distance_xy_m"], .012)
        self.assertEqual(report["last_bilateral_airborne"]["goal_distance_xy_m"], 0.)
        self.assertIsNone(report["first_open_after_lift"])
        env.reset(seed=25001)
        self.assertFalse(env.placement_report()["sustained_lift"])
        self.assertIsNone(env.last_loaded)
        self.assertIsNone(env.first_landing)

    def test_passive_rollout_preserves_actions_and_bounded_transitions(self):
        measured, bounded = PlacementMeasurements(), BoundedControlCandidate()
        self.addCleanup(measured.close)
        self.addCleanup(bounded.close)
        measured.reset(seed=25000)
        bounded.reset(seed=25000)
        for action in np.random.default_rng(18).uniform(-1, 1, (5, 6)).astype(np.float32):
            original = action.copy()
            obs, *rest = measured.step(action)
            expected, *expected_rest = bounded.step(action)
            np.testing.assert_array_equal(action, original)
            np.testing.assert_array_equal(obs, expected)
            self.assertEqual(rest, expected_rest)
