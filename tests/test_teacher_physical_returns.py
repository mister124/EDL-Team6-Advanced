import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_lift_practice import KINDS, collect_starts, sample_start
from edl_advanced.teacher_physical_returns import PhysicalReturnPractice, physical_value, stable_transport_value
from edl_advanced.teacher_revisit import capture_physics


class PhysicalReturnTests(unittest.TestCase):
    def test_visited_airborne_start_preserves_force_closure_and_credits_only_actor_steps(self):
        env = PhysicalReturnPractice(load_config(), alternatives=12, stable_transport=True)
        self.addCleanup(env.close)
        for seed in range(60400, 60450):
            _, info = env.practice.reset(seed=seed)
            if info["curriculum_start"] == "loaded" and not env.raw._state()["floor_contact"]:
                break
        else:
            self.fail("Expected a physical airborne reset")
        pool = {kind: [] for kind in KINDS}
        pool["first_lift"].append((seed, capture_physics(env.raw)))
        env.set_visited_pool(pool)
        for draw in range(20):
            _, details = env.reset(seed=draw)
            if details["practice_start"] == "visited_first_lift":
                break
        self.assertEqual(details["practice_start"], "visited_first_lift")
        self.assertEqual(env.raw.monitor.hold_elapsed_s, 0.)
        self.assertEqual(env.horizon, 8)
        self.assertEqual(env.counters()["physical_steps"], 0)
        self.assertTrue(env.raw._state()["both_jaws_loaded"])
        env.step(np.array([0., 0., 0., 0., 0., -.9], dtype=np.float32))
        self.assertGreater(env.counters()["physical_steps"], 0)
        self.assertLessEqual(env.counters()["physical_steps"], 8)
        self.assertEqual(env.counters()["sampled_actions"], 1)
        env.raw.reset(seed=101)
        pool["first_lift"] = [(101, capture_physics(env.raw))]
        with self.assertRaisesRegex(ValueError, "jaw loads"):
            sample_start(env.raw, pool, np.random.default_rng(20))

    def test_empty_hand_collection_records_only_the_outcomes_the_actor_reached(self):
        class Stationary:
            def predict(self, obs, deterministic):
                return np.zeros(6, dtype=np.float32), None

        env = PhysicalReturnPractice(load_config())
        self.addCleanup(env.close)
        pool, trials = collect_starts(env.raw, Stationary(), 180, 2, horizon=4)
        self.assertEqual([trial["seed"] for trial in trials], [180, 181])
        self.assertEqual(sum(r["control_steps"] for r in trials), 8)
        self.assertEqual(pool["first_lift"], [])
        self.assertFalse(any(r["lifted"] for r in trials))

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
