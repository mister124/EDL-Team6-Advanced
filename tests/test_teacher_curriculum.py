import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.environment_factory import make_environment
from edl_advanced.teacher_curriculum import TeacherCurriculum, progress_potential


class TeacherCurriculumTests(unittest.TestCase):
    def setUp(self):
        self.env = TeacherCurriculum(load_config())
        self.addCleanup(self.env.close)

    def test_empty_start_and_actor_action_match_the_evaluation_physics(self):
        ordinary = make_environment("bounded", reward_variant="improved")
        self.addCleanup(ordinary.close)
        obs, info = self.env.reset(seed=50002)
        np.testing.assert_array_equal(obs, ordinary.reset(seed=50002)[0])
        self.assertEqual(info["curriculum_start"], "empty")
        action = np.array([.6, -.4, .1, .2, -.3, -.7], dtype=np.float32)
        before = self.env.potential
        step = self.env.step(action)
        original = ordinary.step(action)
        np.testing.assert_array_equal(step[0], original[0])
        np.testing.assert_array_equal(self.env.unwrapped.previous_action, action)
        self.assertEqual(step[2:4], original[2:4])
        self.assertEqual(step[4]["task_reward"], original[1])
        self.assertAlmostEqual(step[1] - original[1], self.env.potential - before)

    def test_practice_starts_are_measured_and_actions_pass_through(self):
        reference = TeacherCurriculum(load_config())
        self.addCleanup(reference.close)
        action = np.array([-.3, .4, .2, -.1, .1, 1.], dtype=np.float32)
        for seed, kind in ((50006, "near"), (50000, "loaded")):
            with self.subTest(kind=kind):
                _, info = self.env.reset(seed=seed)
                reference.reset(seed=seed)
                self.assertEqual(info["curriculum_start"], kind)
                self.assertFalse(info["is_success"])
                state = self.env.unwrapped._state()
                if kind == "loaded":
                    self.assertTrue(state["both_jaws_loaded"] and info["lifted"])
                    self.assertFalse(state["floor_contact"])
                    self.assertGreater(state["clearance_m"], .003)
                else:
                    self.assertFalse(state["robot_contact"] or info["grasped"])
                self.assertEqual(self.env.potential, progress_potential(self.env.unwrapped, state))
                actual = self.env.step(action)
                expected = reference.unwrapped.step(action)
                np.testing.assert_array_equal(actual[0], expected[0])
                np.testing.assert_array_equal(self.env.unwrapped.data.ctrl, reference.unwrapped.data.ctrl)
                self.assertEqual(actual[4]["task_reward"], expected[1])

    def test_curriculum_cutoff_bootstraps_and_cannot_score_success(self):
        self.env.reset(seed=50002)
        self.env.elapsed_steps = 255
        _, _, terminated, truncated, info = self.env.step(np.zeros(6, dtype=np.float32))
        self.assertFalse(terminated or info["is_success"])
        self.assertTrue(truncated)
        self.assertEqual(info["termination_reason"], "curriculum_cutoff")
