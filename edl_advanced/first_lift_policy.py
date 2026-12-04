"""Opt-in first-grasp correction for the bounded demonstration-trained placement policies."""

import math

import torch

from .placement_policy import PlacementActor, PlacementPolicy


class FirstLiftActor(PlacementActor):
    """Request closure while the hand is beside a cube face at grasp height."""

    def __init__(self, *args, limit_grasp_yaw=False, align_open_hand=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.limit_grasp_yaw = limit_grasp_yaw
        self.align_open_hand = align_open_hand

    @staticmethod
    def _align_approach(mean, obs, dx, dy, dz, heading):
        # Position error to the same 15 mm face target used for closure.
        xy_error = torch.cat((dx - .015 * heading.cos(), dy - .015 * heading.sin()), dim=1)
        pan = obs[:, :1] * 1.91986
        roll = (obs[:, 4:5] + 1) * ((2.84120631 + 2.7438473) / 2) - 2.7438473
        roll_error = heading + pan + .04 - roll
        wait_above = (dz < -.012) & ((xy_error.square().sum(dim=1, keepdim=True) > .004**2) | (roll_error.abs() > .12))
        # The SAC actor returns pre-tanh means. These bounded requests are in
        # action units (8 mm horizontal travel and 0.10 rad roll per full step).
        xy_mean = (xy_error / .008).clamp(-.55, .55).atanh()
        roll_mean = (roll_error / .10).clamp(-.5, .5).atanh()
        z_mean = torch.where(wait_above, mean[:, 2:3].clamp_min(0.), mean[:, 2:3])
        return torch.cat((xy_mean, z_mean, mean[:, 3:4], roll_mean), dim=1)

    def get_action_dist_params(self, obs):
        goal_offset = obs[:, 15:17] * .25
        cube_z = (obs[:, 11:12] + 1.) * .115 - .03
        # Complement of the original placement selector, including during release.
        grasping = (cube_z < .032) & (goal_offset.square().sum(dim=1, keepdim=True) >= .025**2)
        yaw = torch.atan2(obs[:, 17:18], obs[:, 18:19]) / 4
        radial = torch.atan2(-goal_offset[:, 1:2], .39 - goal_offset[:, :1])
        relative = torch.remainder(yaw - radial + math.pi / 4, math.pi / 2) - math.pi / 4
        query = obs
        if self.limit_grasp_yaw:
            # Around a diagonal the demonstration can choose either adjacent face.
            # Give the grasp network a heading closer to its chosen radial approach.
            limit = math.pi / 6
            cue = 4 * (radial + relative.clamp(-limit, limit))
            yaw_features = torch.cat((cue.sin(), cue.cos()), dim=1)
            query = obs.clone()
            query[:, 17:19] = torch.where(grasping & (relative.abs() > limit), yaw_features, obs[:, 17:19])
        mean, log_std, kwargs = super().get_action_dist_params(query)

        # Use the measured yaw here. In the cube frame the four demonstrated
        # grasp points are (+/-15, 0) and (0, +/-15) mm from the cube center.
        dx, dy, dz = (obs[:, 12:15] * .25).split(1, dim=1)
        c, s = yaw.cos(), yaw.sin()
        u, v = (c * dx + s * dy).abs(), (-s * dx + c * dy).abs()
        face_error_sq = (torch.maximum(u, v) - .015).square() + torch.minimum(u, v).square()
        aligned = (face_error_sq < .0025**2) & (dz >= -.0075) & (dz <= .001)
        distance_sq = dx.square() + dy.square()
        keep_closed = (obs[:, 24:25] < -.8) & (distance_sq < .032**2) & (dz > -.025)
        grip = torch.where(grasping & (aligned | keep_closed), self.closed_mean, mean[:, 5:6])
        motion = mean[:, :5]
        if self.align_open_hand:
            approaching = grasping & (obs[:, 24:25] > .3) & (distance_sq < .035**2)
            aligned_motion = self._align_approach(mean, obs, dx, dy, dz, radial + relative)
            motion = torch.where(approaching, aligned_motion, motion)
        return torch.cat((motion, grip), dim=1), log_std, kwargs


class FirstLiftPolicy(PlacementPolicy):
    def __init__(self, *args, limit_grasp_yaw=False, align_open_hand=False, **kwargs):
        if limit_grasp_yaw and align_open_hand:
            raise ValueError("Choose one open-hand approach correction")
        self.limit_grasp_yaw = limit_grasp_yaw
        self.align_open_hand = align_open_hand
        super().__init__(*args, **kwargs)

    def make_actor(self, features_extractor=None):
        kwargs = self._update_features_extractor(self.actor_kwargs, features_extractor)
        return FirstLiftActor(**kwargs, limit_grasp_yaw=self.limit_grasp_yaw,
                              align_open_hand=self.align_open_hand).to(self.device)

    def _get_constructor_parameters(self):
        return {**super()._get_constructor_parameters(), "limit_grasp_yaw": self.limit_grasp_yaw,
                "align_open_hand": self.align_open_hand}
