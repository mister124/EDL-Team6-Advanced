import unittest
from types import SimpleNamespace

import torch

from edl_advanced.side_grasp_refinement import ActorAverage


class SideActorAverageTests(unittest.TestCase):
    def test_averages_completed_updates_and_includes_last_update_at_seal(self):
        actor = torch.nn.Linear(1, 1, bias=False)
        with torch.no_grad():
            actor.weight.fill_(2.)
        callback = ActorAverage()
        callback.model = SimpleNamespace(actor=actor, num_timesteps=12345)
        callback._on_training_start()
        with torch.no_grad():
            actor.weight.fill_(4.)
        callback.model.num_timesteps += callback.half_life
        callback._on_rollout_start()
        self.assertEqual(actor.weight.item(), 4.)
        self.assertEqual(callback.average[0].item(), 3.)
        with torch.no_grad():
            actor.weight.fill_(7.)
        callback.model.num_timesteps += callback.half_life
        callback._on_training_end()
        self.assertEqual(callback.samples, 2)
        self.assertEqual(actor.weight.item(), 5.)
        self.assertEqual(callback.previous_step, callback.model.num_timesteps)
