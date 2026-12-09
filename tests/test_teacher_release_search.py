import pickle
from pathlib import Path
import tempfile
import unittest

import numpy as np

from edl_advanced.env import load_config
from edl_advanced.teacher_carry_states import load_bank
from edl_advanced.teacher_curriculum import TeacherCurriculum
from edl_advanced.teacher_release_search import apply_policy, eligible_seeds
from edl_advanced.teacher_revisit import capture_physics
from edl_advanced.teacher_skill_trials import (SearchActor, actor_description, carry_seeds, carry_trial,
                                             practice_environment, search_spread)
from edl_advanced.train_teacher import sha256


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

    def test_carry_uses_measured_airborne_grasps_away_from_the_goal(self):
        env = practice_environment("carry")
        self.addCleanup(env.close)
        seeds = carry_seeds(env, 8600000, 4)
        description = actor_description("carry", env, seeds)
        spread, _ = search_spread("carry")
        actor = SearchActor(description, np.zeros_like(spread))
        trial = carry_trial(env, actor, seeds[0])
        self.assertGreater(trial["initial_goal_distance_m"], .025)
        self.assertEqual(trial["success"], trial["goal_ready_steps"] >= 4 or env.unwrapped.monitor.success)
        with self.assertRaises(ValueError):
            carry_trial(env, actor, 50002)

    def test_release_from_saved_physics_is_repeatable_and_hash_bound(self):
        env = practice_environment("release")
        self.addCleanup(env.close)
        seed = eligible_seeds(env, 8300000, 1)[0]
        env.reset(seed=seed)
        bank = {seed: {"ready": capture_physics(env.unwrapped)}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "states.pkl"
            path.write_bytes(pickle.dumps(bank))
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_bank(path, "incorrect")
            bank = load_bank(path, sha256(path))
        action = np.linspace(-.9, 1.2, 6)
        expected = apply_policy(env, action, seed, bank)
        env.reset(seed=100)
        self.assertEqual(apply_policy(env, action, seed, bank), expected)
        self.assertEqual(expected["success"], env.unwrapped.monitor.success)
        np.testing.assert_array_equal(env.unwrapped.previous_action, np.tanh(action).astype(np.float32))

    def test_transport_dwell_reward_requires_real_loaded_time_near_the_goal(self):
        env = practice_environment("carry")
        self.addCleanup(env.close)
        seeds = carry_seeds(env, 11125000, 3, (0., .025))
        description = actor_description("carry", env, seeds)
        spread, _ = search_spread("carry", "dwell")
        actor = SearchActor(description, np.random.default_rng(55).normal(0., spread))
        trial = carry_trial(env, actor, seeds[0], dwell=True)
        self.assertLess(trial["initial_goal_distance_m"], .025)
        self.assertGreaterEqual(trial["stable_goal_proximity_integral"], 0.)
        self.assertLessEqual(trial["stable_goal_proximity_integral"], trial["steps"])
        self.assertEqual(trial["success"], trial["goal_ready_steps"] >= 4 or env.unwrapped.monitor.success)
        with self.assertRaises(ValueError):
            carry_trial(env, actor, seeds[0])

    def test_zero_grasp_residual_preserves_each_parent_action(self):
        class Parent:
            def predict(self, obs, deterministic):
                self.called = deterministic
                return np.array([-.96, .31, .74, -.75, .1, .96], dtype=np.float32), None

        env = practice_environment("grasp")
        self.addCleanup(env.close)
        description = actor_description("grasp", env, range(8900000, 8900003))
        spread, _ = search_spread("grasp")
        parent = Parent()
        actor = SearchActor(description, np.zeros_like(spread), parent)
        obs = env.reset(seed=8900000)[0]
        np.testing.assert_allclose(actor(obs), parent.predict(obs, True)[0], atol=1e-7)
        self.assertTrue(parent.called)
