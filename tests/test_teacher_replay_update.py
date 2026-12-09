import unittest
from types import SimpleNamespace

import numpy as np
import torch

from edl_advanced.teacher_replay_update import RewardReplay


class RewardReplayTests(unittest.TestCase):
    def test_returns_stop_at_terminal_timeout_and_newest_transition_without_crossing_ring(self):
        data = np.arange(5, dtype=np.float32)[:, None] + np.zeros((5, 2), dtype=np.float32)
        replay = SimpleNamespace(buffer_size=5, full=True, pos=2, n_envs=2, observations=data[:, :, None],
                                 actions=data[:, :, None], next_observations=(data + 10.)[:, :, None],
                                 rewards=data + 1., dones=np.zeros_like(data), timeouts=np.zeros_like(data),
                                 to_torch=torch.as_tensor)
        replay.dones[0, :] = 1.
        replay.timeouts[0, 1] = 1.
        sampler = RewardReplay(replay, {}, 14, .5, horizon=8)
        batch = sampler.transitions(np.array([4, 4, 1]), np.array([0, 1, 0]))
        np.testing.assert_array_equal(batch.rewards.numpy().ravel(), [5.5, 5.5, 2.])
        np.testing.assert_array_equal(batch.discounts.numpy().ravel(), [.25, .25, .5])
        np.testing.assert_array_equal(batch.dones.numpy().ravel(), [1., 0., 0.])
        np.testing.assert_array_equal(batch.next_observations.numpy().ravel(), [10., 10., 11.])
