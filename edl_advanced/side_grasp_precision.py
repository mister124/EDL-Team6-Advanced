"""Reward a two-tip approach margin and practice again after an irreversible training failure."""

import mujoco
import numpy as np

from .side_grasp_coverage import SideCoveragePractice
from .task import CUBE_HALF


def opposing_face_distance(local_tips, vertical_axis):
    """Smallest worst tip distance to opposite lateral faces, allowing either jaw assignment."""
    limit = .9 * CUBE_HALF
    clamped = np.clip(local_tips, -limit, limit)
    best = np.inf
    for axis in range(3):
        if axis == vertical_axis:
            continue
        for sign in (-1., 1.):
            faces = clamped.copy()
            faces[:, axis] = (sign * CUBE_HALF, -sign * CUBE_HALF)
            best = min(best, np.linalg.norm(local_tips - faces, axis=1).max())
    return float(best)


class SidePrecisionPractice(SideCoveragePractice):
    def approach_potential(self):
        if self.phase != "approach":
            return 0.
        env = self.env
        center = env.data.geom_xpos[env.cube]
        tips = env.data.site_xpos[[env.eef, env.tip]] - center
        if np.linalg.norm(tips, axis=1).max() > .09:
            return 0.
        rot = env.data.geom_xmat[env.cube].reshape(3,3)
        distance = opposing_face_distance(tips @ rot, int(np.argmax(np.abs(rot[2]))))
        return 8. * max(0., 1. - distance/.055)

    def contact_margin(self):
        env = self.env
        force = np.zeros(2)
        squared = np.zeros(2)
        wrench = np.empty(6)
        for i,c in enumerate(env.data.contact):
            if env.cube not in (c.geom1,c.geom2):
                continue
            other = c.geom2 if c.geom1 == env.cube else c.geom1
            if other in env.fixed:
                jaw, tip = 0, env.eef
            elif other in env.moving:
                jaw, tip = 1, env.tip
            else:
                continue
            mujoco.mj_contactForce(env.model, env.data, i, wrench)
            load = max(0., wrench[0])
            delta = c.pos - env.data.site_xpos[tip]
            squared[jaw] += load * (delta @ delta)
            force[jaw] += load
        if np.any(force <= 1e-5):
            return 0.
        worst_radius = np.sqrt(squared/force).max()
        return float(np.clip((.018-worst_radius)/.009, 0., 1.))

    def reset(self, **kwargs):
        result = super().reset(**kwargs)
        self.previous_face_potential = self.approach_potential()
        return result

    def step(self, action):
        had_grasp = self.trial.grasp
        obs, reward, done, truncated, info = super().step(action)
        if not had_grasp and self.trial.grasp and not self.trial.bad:
            reward += 6. + 8. * self.contact_margin()
        if self.start_kind == "empty" and self.trial.bad:
            if not (done or truncated):
                self.coverage.observe(self.env.initial_pose, False)
            done, truncated = True, False
            info["termination_reason"] = "training_pose_violation"
            reward -= 35.
        value = 0. if done else self.approach_potential()
        reward += .99 * value - self.previous_face_potential
        self.previous_face_potential = value
        return obs, reward, done, truncated, info
