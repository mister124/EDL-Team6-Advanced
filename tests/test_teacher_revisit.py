import copy
import unittest
from types import SimpleNamespace

import numpy as np
from edl_advanced.teacher_success_replay import empty_successes

from edl_advanced.env import load_config
from edl_advanced.teacher_curriculum import TeacherCurriculum, progress_potential
from edl_advanced.teacher_revisit import RevisitTeacherStates
from edl_advanced.teacher_full_practice import FullTaskPractice
from edl_advanced.teacher_pose_coverage import EmptyPoseCoverage
from edl_advanced.environment_factory import make_environment


class VisitedTeacherStateTests(unittest.TestCase):
    def test_balanced_empty_sampling_uses_training_failures_and_preserves_native_control(self):
        coverage = EmptyPoseCoverage()
        hard, easy = [.32, .03, .43], [.28, -.03, -.43]
        for _ in range(30):
            coverage.observe(hard, False)
            coverage.observe(easy, True)
        probabilities = coverage.probabilities()
        self.assertGreater(probabilities[coverage.cell(hard)], 8. * probabilities[coverage.cell(easy)])
        self.assertEqual(coverage.cell(hard), coverage.cell([*hard[:2], hard[2] + np.pi / 2.]))
        full = FullTaskPractice(self.new_worker(), balance_empty=True)
        full.set_empty_pose_coverage(coverage.saved())
        another = FullTaskPractice(self.new_worker(), balance_empty=True)
        another.set_practice_pool(copy.deepcopy(full.get_practice_pool()))
        np.testing.assert_array_equal(another.coverage.probabilities(), probabilities)
        canonical = make_environment("bounded", config=load_config(), reward_variant="improved")
        self.addCleanup(canonical.close)
        for seed in range(30, 80):
            obs, info = full.reset(seed=seed)
            if info["curriculum_start"] == "empty_balanced":
                break
        self.assertEqual(info["curriculum_start"], "empty_balanced")
        x, y, yaw = info["initial_cube_pose"]
        self.assertTrue(.27 <= x <= .33 and -.06 <= y <= .06 and -np.pi <= yaw <= np.pi)
        other, _ = canonical.reset(seed=seed, options={"cube_pose": [x, y, yaw]})
        np.testing.assert_array_equal(obs, other)
        self.assertFalse(info["grasped"] or info["lifted"] or info["hold_elapsed_s"])
        action = np.linspace(-.40, .55, 6, dtype=np.float32)
        np.testing.assert_array_equal(full.step(action)[0], canonical.step(action)[0])
        invalid = coverage.saved()
        invalid["wins"][0][0][0] = -1
        with self.assertRaises(ValueError):
            another.set_empty_pose_coverage(invalid)

    def test_original_empty_practice_keeps_all_six_actions_and_the_donor_reward(self):
        full = FullTaskPractice(self.new_worker())
        canonical = make_environment("bounded", config=load_config(), reward_variant="improved")
        self.addCleanup(canonical.close)
        pose = {"cube_pose": [.31, -.01, .4]}
        obs, info = full.reset(seed=801, options=pose)
        other, _ = canonical.reset(seed=801, options=pose)
        np.testing.assert_array_equal(obs, other)
        self.assertEqual(info["curriculum_start"], "empty")
        self.assertFalse(info["grasped"] or info["lifted"])
        rng = np.random.default_rng(38)
        old = progress_potential(canonical, canonical._state())
        for _ in range(12):
            action = rng.uniform(-1., 1., 6).astype(np.float32)
            actual = full.step(action)
            expected = canonical.step(action)
            current = progress_potential(canonical, canonical._state())
            np.testing.assert_array_equal(actual[0], expected[0])
            np.testing.assert_array_equal(full.unwrapped.previous_action, action)
            self.assertAlmostEqual(actual[1], expected[1] + current - old, places=10)
            self.assertEqual(actual[2:4], expected[2:4])
            old = current

    def test_neighborhood_uses_only_legal_empty_poses_and_recovers_its_sampling_history(self):
        full = FullTaskPractice(self.new_worker())
        full.initialize_empty_centers([[.27, .06, 2.98]])
        restored = FullTaskPractice(self.new_worker())
        restored.set_practice_pool(copy.deepcopy(full.get_practice_pool()))
        self.assertEqual(restored.get_practice_pool()["empty_starts"], full.get_practice_pool()["empty_starts"])
        found = False
        for seed in range(80):
            obs, info = restored.reset(seed=seed)
            if info["curriculum_start"] == "empty_neighborhood":
                x, y, yaw = info["initial_cube_pose"]
                self.assertTrue(.27 <= x <= .284 and .046 <= y <= .06 and -np.pi <= yaw <= np.pi)
                self.assertFalse(info["grasped"] or info["lifted"] or info["is_success"])
                self.assertEqual(info["hold_elapsed_s"], 0.)
                np.testing.assert_array_equal(obs[19:25], np.zeros(6))
                found = True
                break
        self.assertTrue(found)
    def test_empty_success_ring_mapping_excludes_older_partial_and_disagreeing_episodes(self):
        replay = SimpleNamespace(n_envs=2, buffer_size=6, full=True, pos=2, dones=np.zeros((6, 2)),
                                 timeouts=np.zeros((6, 2)), rewards=np.ones((6, 2)))
        row = {"l": "3", "r": "3", "curriculum_start": "empty", "is_success": "True",
               "lifted": "True", "grasped": "True", "termination_reason": "success"}
        replay.dones[5, 0] = 1.
        # At global step 16 this worker has retained offsets 2..7. Episode 2 spans 3..5.
        chosen = empty_successes([row, row, row], replay, 0, 0, 16)
        self.assertEqual(set(chosen), {2})
        np.testing.assert_array_equal(chosen[2], [3, 4, 5])
        self.assertFalse(empty_successes([row, dict(row, r="12")], replay, 0, 0, 16))
        self.assertFalse(empty_successes([row, dict(row, curriculum_start="loaded")], replay, 0, 0, 16))

    def new_worker(self):
        env = RevisitTeacherStates(TeacherCurriculum(load_config()), progress_potential)
        self.addCleanup(env.close)
        return env

    def test_revisited_state_reproduces_live_dynamics_and_reward_without_granting_a_placement(self):
        original, restored = self.new_worker(), self.new_worker()
        _, initial = original.reset(seed=50000)
        self.assertEqual(initial["curriculum_start"], "loaded")
        raw = original.unwrapped
        low, high = raw.control["gripper_range_rad"]
        hold = np.zeros(6, dtype=np.float32)
        hold[-1] = 2. * (raw.data.ctrl[raw.actuators[-1]] - low) / (high - low) - 1.
        for _ in range(6):
            result = original.step(hold)
            self.assertFalse(result[2] or result[3])
        self.assertEqual(len(original.pool["airborne"]), 1)
        restored.reset(seed=50002)
        restored.set_practice_pool(copy.deepcopy(original.get_practice_pool()))
        obs, info = restored.restore(restored.pool["airborne"][0], "airborne")
        self.assertEqual(info["curriculum_start"], "revisit_airborne")
        self.assertTrue(info["grasped"] and info["lifted"])
        self.assertFalse(info["is_success"] or info["placement_candidate"])
        self.assertEqual(info["hold_elapsed_s"], 0.)
        np.testing.assert_array_equal(obs, result[0])
        rng = np.random.default_rng(71112)
        for _ in range(16):
            action = rng.uniform(-1., 1., 6).astype(np.float32)
            a, b = original.step(action), restored.step(action)
            np.testing.assert_array_equal(a[0], b[0])
            np.testing.assert_array_equal(original.unwrapped.data.ctrl, restored.unwrapped.data.ctrl)
            np.testing.assert_array_equal(original.unwrapped.data.qvel, restored.unwrapped.data.qvel)
            self.assertEqual(a[1:4], b[1:4])
            self.assertEqual(a[4]["termination_reason"], b[4]["termination_reason"])
            if a[2] or a[3]:
                break

    def test_empty_or_already_rewarded_states_cannot_be_claimed_as_visited_grasps(self):
        worker = self.new_worker()
        worker.reset(seed=50002)
        with self.assertRaises(ValueError):
            worker.restore(worker.capture(), "ground_grasp")
        worker.reset(seed=50000)
        invalid = worker.capture()
        invalid["history"]["monitor"].success = True
        with self.assertRaises(ValueError):
            worker.restore(invalid, "airborne")
        saved = copy.deepcopy(worker.get_practice_pool())
        saved["seen"]["before_release"] = 3
        with self.assertRaises(ValueError):
            worker.set_practice_pool(saved)
