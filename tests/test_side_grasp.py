import unittest

import mujoco
import numpy as np

from edl_advanced.env import load_config
from edl_advanced.side_grasp import GapLog, PoseTrial, SideGeometry
from edl_advanced.side_grasp_coverage import SideCoveragePractice
from edl_advanced.side_grasp_dwell import SideDwellPractice
from edl_advanced.task import GOAL_HALF, GOAL_XY, HOLD_SECONDS
from edl_advanced.teacher_physics import TeacherTrainingPhysics
from edl_advanced.top_camera import goal_pixels, sim_plane_homography


def good_frame(**changes):
    return {"tiles": 25, "corners": 4, "edge": True, "visible": True, "offset_m": .065,
            "both": True, "opposing_tips": True, "airborne": True, "over_goal": False, **changes}


class SideGraspTests(unittest.TestCase):
    def trial(self, bad=None):
        trial = PoseTrial()
        trial.sample(0., good_frame(both=False, opposing_tips=False, airborne=False), np.array([.3, 0.]),
                     placement=False, floor_contact=True)
        trial.sample(.5, good_frame(), np.array([.3, 0.]), placement=False, floor_contact=False)
        trial.sample(.55, bad or good_frame(), np.array([.34, 0.]), placement=False, floor_contact=False)
        trial.sample(.6, good_frame(over_goal=True), np.array([.39, 0.]), placement=False, floor_contact=False)
        trial.sample(.65, good_frame(both=False, opposing_tips=False, airborne=False, over_goal=True),
                     np.array([.39, 0.]), placement=True, floor_contact=True)
        return trial

    def test_physical_success_and_complete_loaded_side_transport_required(self):
        trial = self.trial()
        self.assertTrue(trial.report({"elapsed_s": 2.65, "is_success": True})["success"])
        self.assertFalse(trial.report({"elapsed_s": 2.60, "is_success": False})["success"])
        for frame in (good_frame(visible=False), good_frame(offset_m=.009), good_frame(opposing_tips=False),
                      good_frame(both=False, opposing_tips=False)):
            self.assertFalse(self.trial(frame).report({"elapsed_s": 2.65, "is_success": True})["success"])

    def test_gap_log_keeps_leading_trailing_and_exact_threshold(self):
        gaps = GapLog()
        for t, valid in [(0., False), (.25, True), (.35, False), (.55, True), (.65, False)]:
            gaps.sample(t, valid)
        result = gaps.report(.95)
        self.assertEqual([r["duration_s"] for r in result["intervals_ge_250ms"]], [.25, .30])
        self.assertEqual(result["longest_s"], .30)
        with self.assertRaises(ValueError):
            gaps.sample(.12, True)

    def test_world_fixed_camera_rays_are_observational(self):
        with TeacherTrainingPhysics() as env:
            env.reset(seed=864012)
            q, ctrl = env.data.qpos.copy(), env.data.ctrl.copy()
            measure = SideGeometry(env)
            frame = measure.measure(env._state())
            self.assertTrue(frame["visible"])
            self.assertFalse(frame["both"])
            self.assertTrue(np.array_equal(q, env.data.qpos))
            self.assertTrue(np.array_equal(ctrl, env.data.ctrl))

    def test_video_goal_marks_the_scored_support_area(self):
        with TeacherTrainingPhysics() as env:
            env.reset(seed=864012)
            pixels = np.column_stack((goal_pixels(env), np.ones(4)))
            floor = env.data.geom_xpos[env.floor, 2] + env.model.geom_size[env.floor, 2]
            projected = pixels @ sim_plane_homography(env, floor).T
            xy = projected[:, :2] / projected[:, 2:3]
            np.testing.assert_allclose(xy.mean(axis=0), GOAL_XY, atol=.001)
            np.testing.assert_allclose(abs(xy-GOAL_XY), GOAL_HALF, atol=.001)

    def test_placing_practice_requires_the_physical_hold(self):
        with SideDwellPractice(load_config()) as practice:
            practice.reset(seed=4371010)
            env = practice.unwrapped
            env.reset(seed=4371010)
            # Isolate the end of placement with a released cube and an empty, distant hand.
            env.data.qpos[env.cube_qadr:env.cube_qadr+2] = GOAL_XY
            mujoco.mj_forward(env.model, env.data)
            env.monitor.grasped = env.monitor.lifted = True
            practice.phase, practice.start_kind = "place", "placing"
            practice.previous_xy = GOAL_XY.copy()
            practice.previous_cost = practice.cost(env._state())
            practice.trial = PoseTrial()
            saw_partial_hold = False
            for _ in range(60):
                _, _, done, truncated, info = practice.step(np.array([0., 0., 0., 0., 0., 1.]))
                self.assertFalse(truncated)
                if done:
                    break
                if info["placement_candidate"]:
                    saw_partial_hold = True
                    self.assertFalse(info["practice_skill_reached"])
            self.assertTrue(saw_partial_hold)
            self.assertTrue(done and info["is_success"] and info["practice_skill_reached"])
            self.assertGreaterEqual(info["hold_elapsed_s"], HOLD_SECONDS - 1e-9)

    def test_balanced_layout_continuation_keeps_identical_dwell_transitions(self):
        config = load_config()
        with SideDwellPractice(config) as original, SideCoveragePractice(config) as balanced:
            for seed in range(818311, 818331):
                obs, info = original.reset(seed=seed)
                if info["curriculum_start"] == "empty":
                    break
            self.assertEqual(info["curriculum_start"], "empty")
            pose = original.unwrapped.initial_pose
            sampled, _ = balanced.reset(seed=seed, options={"cube_pose": pose})
            np.testing.assert_array_equal(obs, sampled)
            actions = np.random.default_rng(66413).uniform(-1., 1., size=(12, 6))
            for action in actions:
                first = original.step(action)
                second = balanced.step(action)
                np.testing.assert_array_equal(first[0], second[0])
                self.assertEqual(first[1:4], second[1:4])
                if first[2] or first[3]:
                    break
            balanced.coverage.observe(pose, True)
            saved = balanced.saved_coverage()
            balanced.coverage.observe(pose, False)
            balanced.restore_coverage(saved)
            self.assertEqual(balanced.saved_coverage(), saved)


if __name__ == "__main__":
    unittest.main()
