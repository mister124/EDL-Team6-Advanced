from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import torch
from stable_baselines3 import SAC

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.first_lift_policy import FirstLiftPolicy
from edl_advanced.placement_policy import PlacementActor, PlacementPolicy
from edl_advanced.task import GOAL_XY
from scripts.check_policy_placement import CORNER_POSES, CornerMeasurements, PlacementMeasurements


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


class FirstLiftPolicyTests(unittest.TestCase):
    def setUp(self):
        self.env = BoundedControlCandidate()
        self.addCleanup(self.env.close)
        self.obs, _ = self.env.reset(seed=42008)

    def model(self, limit_yaw=False):
        return SAC(FirstLiftPolicy, self.env, device="cpu", buffer_size=10, seed=42,
                   policy_kwargs={"net_arch": [8], "limit_grasp_yaw": limit_yaw})

    def test_closure_on_four_faces_and_handoff_back_to_learned_release(self):
        model = self.model()
        with torch.no_grad():
            for head in (model.actor.mu, model.actor.placement_mean[-1]):
                head.weight.zero_()
                head.bias.fill_(.5)
        batch = np.tile(self.obs, (10, 1))
        yaw = .41
        batch[:, 17:19] = [np.sin(4*yaw), np.cos(4*yaw)]
        for i in range(4):
            heading = yaw + i * np.pi / 2
            batch[i, 12:15] = np.array([.015*np.cos(heading), .015*np.sin(heading), -.006]) / .25
        batch[4:] = batch[0]
        batch[4, 17:19] = [np.sin(4*(yaw+.7)), np.cos(4*(yaw+.7))]  # Beside a corner.
        batch[5, 14] = -.020 / .25  # Too high on approach.
        batch[6, 12:15] = [.020/.25, 0., -.014/.25]
        batch[6, 24] = model.actor.closed_action  # Already closing, cube still near the hand.
        batch[7] = batch[6]
        batch[7, 12] = .040/.25  # Cube slipped outside the continuation window.
        batch[8, 11] = (.040+.03)/.115 - 1.
        batch[9, 15:17] = 0.   # Lowered at goal, with previous close.
        batch[8:, 24] = model.actor.closed_action
        original = batch.copy()
        actions, _ = model.predict(batch, deterministic=True)
        np.testing.assert_array_equal(batch, original)
        np.testing.assert_allclose(actions[:, :5], np.tanh(.5), atol=1e-6)
        np.testing.assert_allclose(actions[[0, 1, 2, 3, 6], 5], model.actor.closed_action, atol=1e-6)
        np.testing.assert_allclose(actions[[4, 5, 7], 5], np.tanh(.5), atol=1e-6)
        np.testing.assert_array_equal(actions[8:, 5], np.ones(2))

    def test_yaw_cue_only_affects_grasp_network_and_uses_real_face_for_close(self):
        model = self.model(limit_yaw=True)
        yaw = np.deg2rad(44)
        batch = np.tile(self.obs, (4, 1))
        batch[:, 15:17] = [.09/.25, 0.]  # Radial approach along +x.
        batch[:, 17:19] = [np.sin(4*yaw), np.cos(4*yaw)]
        batch[:, 12:15] = np.array([.015*np.cos(yaw), .015*np.sin(yaw), -.006])/.25
        batch[1, 11] = (.040+.03)/.115 - 1.
        batch[2, 15:17] = 0.
        batch[3, 17:19] = [0., 1.]
        obs = torch.tensor(batch)
        with patch.object(PlacementActor, "get_action_dist_params", autospec=True) as parent:
            parent.return_value = torch.ones(4, 6), torch.zeros(4, 6), {}
            mean, _, _ = model.actor.get_action_dist_params(obs)
            query = parent.call_args.args[1].detach().numpy()
        np.testing.assert_allclose(query[0, 17:19], [np.sin(2*np.pi/3), -.5], atol=1e-6)
        np.testing.assert_array_equal(query[1:], batch[1:])
        np.testing.assert_array_equal(obs.numpy(), batch)
        self.assertAlmostEqual(mean[0, 5].item(), model.actor.closed_mean, places=6)
        self.assertEqual(mean[1:, 5].tolist(), [1., 1., 1.])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.zip"
            model.save(path)
            restored = SAC.load(path, device="cpu")
            self.assertTrue(restored.actor.limit_grasp_yaw)
            np.testing.assert_array_equal(model.predict(batch, deterministic=True)[0],
                                          restored.predict(batch, deterministic=True)[0])

    def test_open_hand_alignment_gates_motion_and_leaves_placement_actions_intact(self):
        model = SAC(FirstLiftPolicy, self.env, device="cpu", buffer_size=10, seed=42,
                    policy_kwargs={"net_arch": [8], "align_open_hand": True})
        batch = np.tile(self.obs, (5, 1))
        batch[:, 15:19] = [.09/.25, 0., 0., 1.]
        batch[:, 12:15] = [.022/.25, -.003/.25, -.020/.25]
        batch[:, 24] = 1.
        batch[1, 12:14] = [.015/.25, 0.]
        batch[1, 0] = 0.
        batch[1, 4] = 2*(.04 + 2.7438473)/(2.84120631+2.7438473) - 1.
        batch[2, 24] = model.actor.closed_action
        batch[3, 15:17] = 0.
        batch[4, 11] = (.040+.03)/.115 - 1.
        base = torch.full((5,6), -.4)
        with patch.object(PlacementActor, "get_action_dist_params", return_value=(base, base, {})):
            mean, _, _ = model.actor.get_action_dist_params(torch.tensor(batch))
        action = mean.tanh().numpy()
        np.testing.assert_allclose(action[0,:3], [.55,-.375,0.], atol=1e-6)
        np.testing.assert_allclose(action[1,:3], [0.,0.,np.tanh(-.4)], atol=1e-6)
        np.testing.assert_array_equal(mean[2:,:5], base[2:,:5])
        np.testing.assert_array_equal(mean[:2,3], base[:2,3])


class PlacementMeasurementTests(unittest.TestCase):
    def test_corner_resets_cover_requested_extrema_and_angles_once(self):
        env = CornerMeasurements()
        self.addCleanup(env.close)
        poses = set()
        for key in CORNER_POSES:
            _, info = env.reset(seed=key)
            x, y, yaw = info["initial_cube_pose"]
            poses.add((x,y,np.rad2deg(yaw)))
            self.assertFalse(env._state()["robot_contact"])
        self.assertEqual(poses, {(x,y,deg) for x in (.270,.330) for y in (-.060,.060) for deg in (0.,22.5,45.)})
        self.assertEqual(len(CORNER_POSES), 12)

    def test_carry_requires_loaded_airborne_cube_with_entire_face_inside(self):
        env = PlacementMeasurements()
        self.addCleanup(env.close)
        env.reset(seed=42008)
        s = dict(env._state(), cube_xyz=np.r_[GOAL_XY, .045], cube_rotation=np.eye(3), clearance_m=.02)
        for i, (dx, loaded, floor) in enumerate([
            (.020, True, False), (.0, True, True), (.0, False, False), (.003, True, False),
        ], start=1):
            env.physics_steps = i
            state = dict(s, time_s=i*.002, cube_xyz=np.r_[GOAL_XY + [dx,0.], .045],
                         both_jaws_loaded=loaded, floor_contact=floor)
            env._observe_task(state)
            if i < 4:
                self.assertIsNone(env.first_carried_in_goal)
        self.assertEqual(env.first_carried_in_goal["time_s"], .008)
        self.assertIsNone(env.first_open)
        self.assertFalse(env.monitor.success)
        env.reset(seed=42011)
        self.assertIsNone(env.first_carried_in_goal)

    def test_load_timing_includes_lift_sample_and_stops_counting_after_lift(self):
        env = PlacementMeasurements()
        self.addCleanup(env.close)
        env.reset(seed=42008)
        state = env._state()
        dt = env.model.opt.timestep
        for tick, (loaded, floor, clearance) in enumerate([
            (True, True, 0.), (False, True, 0.), (True, True, 0.),
            (True, False, .0005), (True, False, .002), (True, False, .004),
        ], start=1):
            env.physics_steps = tick
            state = dict(state, time_s=tick*dt, both_jaws_loaded=loaded, floor_contact=floor, clearance_m=clearance)
            env._observe_task(state)
        report = env.placement_report()
        self.assertEqual(report["first_bilateral"]["time_s"], dt)
        self.assertEqual(report["loaded_on_floor_through_first_lift_s"], 2*dt)
        self.assertEqual(report["loaded_off_floor_through_first_lift_s"], 2*dt)
        self.assertEqual(report["last_bilateral_through_first_lift"]["time_s"], 5*dt)
        self.assertEqual(report["first_lift"]["time_s"], 5*dt)
        env.reset(seed=42011)
        self.assertIsNone(env.placement_report()["first_lift"])
        self.assertIsNone(env.placement_report()["ik_rejections_through_last_prelift_load"])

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
