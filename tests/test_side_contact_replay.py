import pickle
import unittest

from gymnasium.spaces import Box
import numpy as np
from stable_baselines3.common.buffers import ReplayBuffer

from edl_advanced.side_contact_replay import SideContactReplay


def append(buffer, value, labels, done):
    obs = np.full((2, 1), value, np.float32)
    buffer.add(obs, obs+1, obs/30., np.ones(2), np.array(done), [dict(first_side_contact=x) for x in labels])


class SideContactReplayTests(unittest.TestCase):
    def test_labels_do_not_cross_workers_episodes_or_resume_boundaries(self):
        box = Box(-1., 1., (1,), dtype=np.float32)
        donor = ReplayBuffer(8, box, box, device="cpu", n_envs=2)
        append(donor, 1, [0,0], [False,False])
        buf = SideContactReplay.resume(donor)
        append(buf, 2, [0,0], [False,True])
        append(buf, 3, [-1,1], [False,False])
        self.assertEqual(buf.contact.tolist(), [[0,0],[-1,0],[-1,1],[0,0]])
        append(buf, 4, [0,0], [False,False])
        buf = SideContactReplay.resume(pickle.loads(pickle.dumps(buf)))
        append(buf, 5, [0,-1], [False,False])
        self.assertEqual(buf.contact.tolist(), [[0,-1],[-1,0],[-1,1],[0,0]])
        append(buf, 6, [0,0], [False,False])
        self.assertEqual(buf.contact[1].tolist(), [0,0])
        sample = buf.sample(40)
        np.testing.assert_array_equal(sample.observations.numpy()+1, sample.next_observations.numpy())
        self.assertEqual(sample.observations.shape, (40,1))
