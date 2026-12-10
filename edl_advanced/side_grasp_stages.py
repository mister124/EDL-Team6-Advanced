"""Short skill practice scored in physical state space. Every transition still uses all six SAC outputs."""

import mujoco
import numpy as np

from .side_grasp_practice import SidePractice, lateral_direction
from .task import CUBE_HALF, GOAL_XY
from .teacher_curriculum import _reset_arm


class SideStagePractice(SidePractice):
    def _draw_start(self, draw):
        if draw < .32:
            return "empty"
        if draw < .59:
            return "near"
        return "carrying" if draw < .82 else "placing"

    def _sample_start(self, kind):
        if kind == "near":
            return super()._sample_start(kind)
        env, rng = self.env, self.env.np_random
        center = env.data.geom_xpos[env.cube].copy()
        distance = np.array([rng.uniform(.002, .010), rng.uniform(-.009, .009)])
        if kind == "placing":
            center[:2] = GOAL_XY - distance
        else:
            center[:2] += rng.uniform(.10, .82) * (GOAL_XY - center[:2])
        center[2] += rng.uniform(.006, .022)
        env.data.qpos[env.cube_qadr:env.cube_qadr+3] = center
        side = lateral_direction(center)
        heading = np.arctan2(side[1], side[0]) + rng.uniform(-.025, .025)
        tip = center - .016 * side
        tip[0] += rng.uniform(.002, .008)
        tip[2] += rng.uniform(-.001, .004)
        if not _reset_arm(env, tip, heading, rng.uniform(.045, .105)):
            return False
        mujoco.mj_step(env.model, env.data, nstep=60)
        mujoco.mj_forward(env.model, env.data)
        state = env._state()
        frame = self.geometry.measure(state)
        if not (frame["opposing_tips"] and frame["airborne"] and frame["visible"] and frame["offset_m"] >= .025):
            return False
        self._restart_task_at_pose()
        return True

    def reset(self, **kwargs):
        obs, info = super().reset(**kwargs)
        self.phase = "approach"
        if self.start_kind in ("carrying", "placing"):
            self.phase = "place" if self.start_kind == "placing" else "carry"
        self.start_distance = np.linalg.norm(self.env.data.geom_xpos[self.env.cube, :2] - GOAL_XY)
        self.previous_cost = self.cost(self.env._state())
        return obs, info

    def cost(self, state):
        env = self.env
        cube, q = state["cube_xyz"], state["joint_positions"]
        fixed = state["eef_xyz"]
        side = lateral_direction(cube)
        outward = np.r_[-side[1], side[0], 0.]
        axes = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)
        # A laterally extended motor and jaw span are specified in the cube frame.
        # The reward never prescribes a wrist joint angle or modifies an action.
        angle_cost = 5. * (1.-axes[:, 0] @ side) + 7. * (1.-axes[:, 2] @ (-.94*outward+[0.,0.,.34]))
        goal_error = np.linalg.norm(cube[:2]-GOAL_XY)
        if self.phase == "approach":
            target = cube + .006 * outward - .016 * side
            xy_error = np.linalg.norm(fixed[:2]-target[:2])
            target[2] += .002 + .027*np.clip(max(xy_error/.030, angle_cost/4.)-.25, 0., 1.)
            distance = np.linalg.norm(fixed-target)
            ready = np.clip(1.-distance/.016, 0., 1.) * np.clip(1.-angle_cost/3., 0., 1.)
            grip = .58 - .51*ready
            return float(180.*distance + angle_cost + 3.5*abs(q[-1]-grip))
        height = max(0., state["clearance_m"])
        if self.phase == "lift":
            return float(250.*max(0., .014-height) + 5.*abs(q[-1]-.078) + .6*angle_cost)
        if self.phase == "carry":
            return float(260.*goal_error + 100.*abs(height-.016) + 5.*abs(q[-1]-.078) + .5*angle_cost)
        opened = np.clip((.008-height)/.006, 0., 1.) * np.clip((.016-goal_error)/.007, 0., 1.)
        return float(220.*goal_error + 160.*height + 9.*abs(q[-1]-(.08+.51*opened)))

    def step(self, action):
        obs, task_reward, done, truncated, info = self.env.step(action)
        state = self.env._state()
        frame = self.geometry.measure(state)
        self.trial.sample(info["elapsed_s"], frame, state["cube_xyz"][:2], placement=info["placement_candidate"],
                          floor_contact=state["floor_contact"])
        current = self.cost(state)
        reward = self.previous_cost-current - .012*current - .035
        distance = np.linalg.norm(state["cube_xyz"][:2]-GOAL_XY)
        good = frame["opposing_tips"] and frame["visible"] and frame["offset_m"] >= .025
        reached = False
        if self.phase == "approach" and good:
            self.phase = "lift"
            reward += 6.
        elif self.phase == "lift" and good and frame["airborne"] and state["clearance_m"] >= .008:
            self.phase = "carry"
            reward += 9.
            reached = self.start_kind == "near"
        elif self.phase == "carry" and good and frame["airborne"] and distance <= .012:
            self.phase = "place"
            reward += 15.
            reached = self.start_kind == "carrying"
        elif self.phase == "place" and info["placement_candidate"] and self.start_kind == "placing":
            reward += 20.
            reached = True
        self.previous_cost = self.cost(state)
        if self.phase in ("lift", "carry") and not good:
            reward -= .48
        if not frame["visible"] or frame["offset_m"] < .025:
            reward -= .5
        success = bool(info["is_success"] and self.trial.arrived and not self.trial.bad)
        reward += .08*task_reward + (45. if success else 0.)
        self.elapsed_steps += 1
        if reached and not done:
            done = True
            info["termination_reason"] = "practice_skill_reached"
        if self.elapsed_steps >= (160 if self.start_kind == "empty" else 70) and not done:
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        info.update(curriculum_start=self.start_kind, side_success=success, carried=self.trial.arrived,
                    practice_phase=self.phase, practice_skill_reached=reached)
        return obs, float(reward), done, truncated, info
