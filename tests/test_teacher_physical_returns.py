import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_physical_returns import PhysicalReturnPractice, physical_value, stable_transport_value


class PhysicalReturnTests(unittest.TestCase):
    def test_transport_reward_changes_only_after_a_measured_lift(self):
        env = PhysicalReturnPractice(load_config(), stable_transport=True)
        self.addCleanup(env.close)
        env.raw.reset(seed=104)
        self.assertEqual(env.value(env.raw), physical_value(env.raw))
        for seed in range(60400, 60425):
            _, info = env.practice.reset(seed=seed)
            if info["curriculum_start"] == "loaded":
                self.assertTrue(info["lifted"])
                self.assertEqual(env.value(env.raw), stable_transport_value(env.raw))
                self.assertNotEqual(env.value(env.raw), physical_value(env.raw))
                break
        else:
            self.fail("No loaded practice state in the fixed seed range")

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
