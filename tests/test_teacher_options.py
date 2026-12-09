import unittest

import numpy as np
import torch
from stable_baselines3 import SAC

from edl_advanced.env import load_config
from edl_advanced.teacher_actor_network import combined_action, compile_layers, gate_logits, install_layers
from edl_advanced.teacher_option_learning import capture, fit_gate, restore
from edl_advanced.teacher_physics import TeacherTrainingPhysics
from edl_advanced.teacher_skill_trials import SearchActor


class RewardOptionTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        self.env = TeacherTrainingPhysics(config=load_config(), reward_variant="improved")
        self.addCleanup(self.env.close)

    def test_native_network_matches_learned_actions_and_both_interpolations(self):
        rng = np.random.default_rng(103)
        parent = SAC("MlpPolicy", self.env, seed=31, use_sde=True, buffer_size=10, policy_kwargs={"net_arch": [8, 7]})
        def make_actor(stage, indices):
            description = {"stage": stage, "features": indices, "center": rng.normal(0, .2, len(indices)),
                           "scale": np.full(len(indices), .19), "feature_clip": 3., "parent_log_gain_limit": 1.2}
            parameters = rng.normal(0, 1.4, 6 + 6 * len(indices) + (6 if stage == "grasp" else 0))
            return SearchActor(description, parameters, parent if stage == "grasp" else None)
        actors = [make_actor("grasp", [12, 13, 14, 17, 18]), make_actor("carry", [15, 16, 11, 14, 5]),
                  make_actor("release", [])]
        gate = {"center": np.zeros(26), "scale": np.full(26, .5),
                "first_weight": rng.normal(0, .3, (12, 26)), "first_bias": rng.normal(0, .1, 12),
                "last_weight": rng.normal(0, .4, (2, 12)), "last_bias": [0., 0.]}
        matrices = compile_layers(parent, actors, gate)
        native = SAC("MlpPolicy", self.env, seed=19, buffer_size=10,
                     policy_kwargs={"net_arch": {"pi": [len(m) for m in matrices[:-1]], "qf": [8]}})
        install_layers(native, matrices)
        observations = rng.uniform(-1., 1., (250, 26)).astype(np.float32)
        expected = np.asarray([combined_action(actors, gate, obs) for obs in observations])
        actual, _ = native.predict(observations, deterministic=True)
        np.testing.assert_allclose(actual, expected, atol=3e-5, rtol=0.)
        self.assertEqual(native._n_updates, 0)

    def test_return_optimizer_learns_preferences_from_scalar_outcomes(self):
        rows = []
        for index in range(45):
            obs = np.zeros(26)
            obs[index % 3] = 1.
            scores = np.full(3, -10.)
            scores[index % 3] = 18.
            rows.append({"observation": obs.tolist(), "returns": scores.tolist()})
        gate = fit_gate(rows, 108)
        for i in range(3):
            carry, release = gate_logits(gate, rows[i]["observation"])
            choice = 2 if release > 0 else int(carry > 0)
            self.assertEqual(choice, i)

    def test_post_carry_gate_uses_only_current_pose(self):
        rng = np.random.default_rng(87)
        rows = [{"observation": rng.normal(size=26).tolist(), "returns": rng.normal(size=3).tolist()}
                for _ in range(32)]
        gate = fit_gate(rows, 32, physical_features_only=True)
        obs = np.asarray(rows[0]["observation"])
        prediction = gate_logits(gate, obs)
        obs[19:] += rng.normal(size=7)
        np.testing.assert_array_equal(gate_logits(gate, obs), prediction)
        self.assertTrue(np.any(np.asarray(gate["first_weight"])[:, :19]))

    def test_counterfactual_state_restores_original_physics_and_history(self):
        self.env.reset(seed=58)
        self.env.step(np.full(6, -.18, dtype=np.float32))
        saved = capture(self.env)
        action = np.linspace(-.7, .9, 6, dtype=np.float32)
        expected = self.env.step(action)
        restore(self.env, saved)
        actual = self.env.step(action)
        np.testing.assert_array_equal(actual[0], expected[0])
        self.assertEqual(actual[1:], expected[1:])
