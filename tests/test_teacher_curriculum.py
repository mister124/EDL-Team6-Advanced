import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.environment_factory import make_environment
from edl_advanced.teacher_curriculum import TeacherCurriculum, progress_potential
from edl_advanced.teacher_stages import TeacherStageCurriculum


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

    def test_floor_practice_starts_require_true_contact_and_use_the_actor_action(self):
        first = TeacherStageCurriculum(load_config())
        second = TeacherStageCurriculum(load_config())
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        action = np.array([-.4, .2, .5, -.3, .6, -.65], dtype=np.float32)
        for seed, kind, firm in ((75202, "opposed", False), (75207, "seated", True)):
            with self.subTest(kind=kind):
                obs, info = first.reset(seed=seed)
                np.testing.assert_array_equal(obs, second.reset(seed=seed)[0])
                state = first.unwrapped._state()
                self.assertEqual(info["curriculum_start"], kind)
                self.assertTrue(state["floor_contact"])
                self.assertEqual(state["both_jaws_loaded"], firm)
                self.assertEqual(state["robot_contact"], firm)
                self.assertEqual(first.earned.tolist(), [firm, False, False, False])
                self.assertFalse(info["is_success"] or info["lifted"])
                actual = first.step(action)
                expected = second.unwrapped.step(action)
                np.testing.assert_array_equal(actual[0], expected[0])
                np.testing.assert_array_equal(first.unwrapped.data.ctrl, second.unwrapped.data.ctrl)
                self.assertEqual(actual[4]["task_reward"], expected[1])

    def test_milestone_bonus_requires_sustained_state_and_pays_only_once(self):
        worker = TeacherStageCurriculum(load_config())
        self.addCleanup(worker.close)
        worker.reset(seed=75201)
        self.assertFalse(any(worker.earned))
        firm = np.array([True, False, False, False])
        clear = np.zeros(4, dtype=bool)
        conditions = [firm, firm, clear, firm, firm, firm, clear, firm, firm, firm]
        with patch.object(worker, "_conditions", side_effect=conditions):
            bonuses = [worker.step(np.zeros(6, dtype=np.float32))[4]["milestone_bonus"] for _ in conditions]
        self.assertEqual(bonuses, [0., 0., 0., 0., 0., 1.5, 0., 0., 0., 0.])
        self.assertFalse(worker.unwrapped.monitor.success)

    def test_contact_profile_preserves_original_substep_physics_and_task_history(self):
        fast = TeacherCurriculum(load_config(), "contact")
        self.addCleanup(fast.close)
        with patch("edl_advanced.teacher_curriculum.TeacherTrainingPhysics", BoundedControlCandidate):
            original = TeacherCurriculum(load_config(), "contact")
        self.addCleanup(original.close)
        rng = np.random.default_rng(72001)
        for seed in (50000, 50002, 50006):
            obs, info = fast.reset(seed=seed)
            expected, initial = original.reset(seed=seed)
            np.testing.assert_array_equal(obs, expected)
            self.assertEqual(info["curriculum_start"], initial["curriculum_start"])
            if seed == 50000:
                self.assertTrue(info["lifted"] and not info["is_success"])
                self.assertLess(np.linalg.norm(np.array(info["cube_xyz"][:2]) - [.39, 0.]), .01)
            for _ in range(48):
                action = rng.uniform(-1., 1., 6).astype(np.float32)
                actual = fast.step(action)
                expected = original.step(action)
                np.testing.assert_array_equal(actual[0], expected[0])
                np.testing.assert_array_equal(fast.unwrapped.data.qvel, original.unwrapped.data.qvel)
                np.testing.assert_array_equal(fast.unwrapped.data.ctrl, original.unwrapped.data.ctrl)
                self.assertEqual(actual[1:], expected[1:])
                self.assertEqual(fast.unwrapped.task_state, original.unwrapped.task_state)
                if actual[2] or actual[3]:
                    break

    def test_contact_reward_zeroes_terminal_potential_and_bootstraps_at_practice_cutoff(self):
        for deadline in (True, False):
            with self.subTest(deadline=deadline):
                worker = TeacherCurriculum(load_config(), "contact")
                self.addCleanup(worker.close)
                worker.reset(seed=50000)
                raw = worker.unwrapped
                before = worker.potential
                if deadline:
                    raw.physics_steps = raw.max_physics_steps - 1
                    raw.data.time = raw.physics_steps * raw.model.opt.timestep
                else:
                    worker.elapsed_steps = 255
                _, reward, terminated, truncated, info = worker.step(np.zeros(6, dtype=np.float32))
                self.assertEqual((terminated, truncated), (deadline, not deadline))
                after = 0. if deadline else raw.config["training"]["gamma"] * worker.potential
                self.assertAlmostEqual(reward, .15 * (info["task_reward"] + after - before))
