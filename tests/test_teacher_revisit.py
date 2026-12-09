import copy
import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_curriculum import TeacherCurriculum, progress_potential
from edl_advanced.teacher_revisit import RevisitTeacherStates


class VisitedTeacherStateTests(unittest.TestCase):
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
