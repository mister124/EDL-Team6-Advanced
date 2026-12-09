import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_physical_returns import PhysicalReturnPractice


class PhysicalReturnTests(unittest.TestCase):
    def test_each_actor_action_receives_its_own_physical_return_and_state_is_restored(self):
        env = PhysicalReturnPractice(load_config(), alternatives=3)
        self.addCleanup(env.close)
        initial, _ = env.reset(seed=104)
        action = np.linspace(-.6, .7, 6, dtype=np.float32)
        first = env.step(action)
        self.assertTrue(first[2])
        self.assertFalse(first[3])
        np.testing.assert_array_equal(env.raw.previous_action, action)
        with self.assertRaises(RuntimeError):
            env.step(action)
        sibling, _ = env.reset()
        np.testing.assert_array_equal(initial, sibling)
        second = env.step(action)
        self.assertEqual(first[1:], second[1:])
        np.testing.assert_array_equal(first[0], second[0])
        env.reset()
        env.step(-action)
        self.assertEqual(env.counters()["sampled_actions"], 3)
        self.assertEqual(env.counters()["contexts"], 1)
        self.assertEqual(env.counters()["physical_steps"], 14)
        next_state, _ = env.reset()
        self.assertFalse(np.array_equal(next_state, initial))
