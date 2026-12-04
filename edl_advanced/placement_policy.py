"""SAC policy class for the bounded simulation's demonstration-trained placement checkpoints."""

from copy import deepcopy
import math

import torch
from torch import nn
from stable_baselines3.sac.policies import Actor, SACPolicy


class PlacementActor(Actor):
    """Keep the grasp mean up to lift, then use a second learned six-axis mean.

    The selector reads the cube center height and goal offset in sim_state26_v1.
    The near-goal region keeps placement active through lowering and retraction.
    Both means receive the current observation. Contact is used only by the evaluator.
    """

    # The two demonstrated gripper targets in the bounded [-0.05, 0.6] rad range.
    closed_action = 2 * .05 / .65 - 1
    intent_threshold = math.atanh((closed_action + 1.) / 2)
    closed_mean = math.atanh(closed_action)
    open_mean = 10.  # tanh(10) is the open endpoint in float32.

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.use_sde or self.observation_space.shape != (26,) or self.action_space.shape != (6,):
            raise ValueError("Placement checkpoints require the sim_state26_v1 bounded SAC interface")
        self.placement_mean = nn.Sequential(deepcopy(self.latent_pi), deepcopy(self.mu))

    def get_action_dist_params(self, obs):
        grasp, log_std, kwargs = super().get_action_dist_params(obs)
        placement = self.placement_mean(self.extract_features(obs, self.features_extractor))
        cube_z_m = (obs[:, 11:12] + 1.) * .115 - .03
        goal_offset_m = obs[:, 15:17] * .25
        near_goal = torch.sum(goal_offset_m.square(), dim=1, keepdim=True) < .025 ** 2
        use_placement = (cube_z_m >= .032) | near_goal
        selected = torch.where(use_placement, placement, grasp)

        # Match the original grasp baseline's continuous open requests. After lift
        # the placement head selects between the two demonstrated gripper commands.
        grip = selected[:, 5:6]
        open_request = torch.where(use_placement, self.open_mean, grip)
        grip = torch.where(grip <= self.intent_threshold, self.closed_mean, open_request)
        return torch.cat((selected[:, :5], grip), dim=1), log_std, kwargs


class PlacementPolicy(SACPolicy):
    """Opt-in policy type embedded in the two development ZIPs."""

    def make_actor(self, features_extractor=None):
        kwargs = self._update_features_extractor(self.actor_kwargs, features_extractor)
        return PlacementActor(**kwargs).to(self.device)
