import unittest

import numpy as np
import torch
from stable_baselines3 import SAC

from edl_advanced.env import load_config
from edl_advanced.teacher_group_returns import GROUPS, collect_episode, draw_batch, improve
from edl_advanced.teacher_physics import TeacherTrainingPhysics


class GroupReturnTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        self.raw = TeacherTrainingPhysics(config=load_config(), reward_variant="improved")
        self.addCleanup(self.raw.close)
        self.model = SAC("MlpPolicy", self.raw, seed=31, buffer_size=16, policy_kwargs={"net_arch": [16, 16]})

    def test_paired_samples_share_the_same_physical_state_and_have_real_return_counts(self):
        rng = np.random.default_rng(123)
        bank = {"pools": {kind: [] for kind in GROUPS}, "seen": dict.fromkeys(GROUPS, 0)}
        entry = collect_episode(self.raw, self.model, 5623, bank, rng, False, 2)
        self.assertEqual(entry["physical_steps"], 4)
        self.assertEqual(sum(bank["seen"].values()), 2)
        batch = draw_batch(self.raw, self.model, bank, rng, 3, 2)
        _, means, actions, scales, scores, steps = batch
        self.assertEqual(steps, 3 * 2 * 2 * 4)
        self.assertTrue(np.isfinite(scores).all())
        self.assertGreater(np.ptp(scores), 0.)
        np.testing.assert_allclose(actions[:, :2] - means[:, None], means[:, None] - actions[:, 2:], atol=1e-7)
        np.testing.assert_array_equal(scales[:, :2], scales[:, 2:])

    def test_return_gradient_changes_the_native_mean_only_with_an_advantage(self):
        rng = np.random.default_rng(39)
        obs = self.raw.reset(seed=83)[0][None]
        means, _ = self.model.predict(obs, deterministic=True)
        directions = np.vstack((np.eye(6), -np.eye(6))).astype(np.float32)[None]
        actions = means[:, None] + .5 * directions
        scales = np.full_like(actions, .5)
        batch = (obs, means, actions, scales, np.zeros((1, 12)), 0)
        self.assertEqual(improve(self.model, batch, rng, 4), 0)
        self.model.actor.optimizer = torch.optim.Adam(self.model.actor.parameters(), lr=.005)
        batch = (obs, means, actions, scales, actions[:, :, 0], 0)
        self.assertEqual(improve(self.model, batch, rng, 4), 4)
        after, _ = self.model.predict(obs, deterministic=True)
        self.assertGreater(after[0, 0], means[0, 0])
