import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_curriculum import TeacherCurriculum
from edl_advanced.teacher_release_search import apply_policy, eligible_seeds


class ReleaseSearchTests(unittest.TestCase):
    def test_sampled_parameters_use_deterministic_real_release_starts_and_physical_returns(self):
        env = TeacherCurriculum(load_config(), "contact")
        self.addCleanup(env.close)
        seeds = eligible_seeds(env, 8300000, 3)
        self.assertEqual(seeds, [8300006, 8300009, 8300017])
        parameters = np.random.default_rng(8300006).normal(0., 1.8, 6)
        trial = apply_policy(env, parameters, seeds[0])
        self.assertEqual(trial, apply_policy(env, parameters, seeds[0]))
        np.testing.assert_array_equal(env.unwrapped.previous_action, np.tanh(parameters).astype(np.float32))
        self.assertEqual(trial["success"], env.unwrapped.monitor.success)
        with self.assertRaises(ValueError):
            apply_policy(env, parameters, 50002)
