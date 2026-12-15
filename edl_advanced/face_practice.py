"""Training-only face landing rewards for the reward-only setdown SAC teacher."""

import gymnasium as gym
import numpy as np

from .face_landing import MIN_SUPPORT, TILT, FaceTraining
from .side_grasp import SideGeometry
from .task import GOAL_XY, HOLD_SECONDS
from .teacher_pose_coverage import EmptyPoseCoverage
from .teacher_setdown import SetdownPractice, sample_frame


def landing_penalty(landing):
    """Charge peak excursions once, even when an unsafe release eventually settles flat."""
    return (min(12., .36 * landing.rotation)
            + 30. * min(.40, landing.followup)
            + 20. * min(.30, max(0., landing.impact - .06)))


def release_bonus(landing):
    # Preserve partial feedback while a policy learns to transfer load before letting go.
    count = min(landing.before_count, landing.release_count)
    return (9. * landing.supported + 9. * landing.level
            - 3. * max(0, MIN_SUPPORT - count)
            - .25 * max(0., landing.pre_tilt - TILT))


class FacePractice(SetdownPractice):
    """Use the original reset curriculum, approach, lift, carry, hold and failure rules."""

    def __init__(self, config):
        gym.Wrapper.__init__(self, FaceTraining(config=config, reward_variant="improved"))
        self.geometry = SideGeometry(self.env)
        self.coverage = EmptyPoseCoverage()
        self.full_fraction = .35

    def cost(self, state):
        if self.phase not in ("lift", "carry", "place"):
            return super().cost(state)
        landing = self.env.landing
        # Reward leveling already in transport. Leveling by falling after release earns no credit.
        tilt = landing.release_tilt if landing.release is not None else landing.tilt
        if self.phase in ("lift", "carry"):
            return super().cost(state) + (.10 if self.phase == "lift" else .22) * tilt
        grip = state["joint_positions"][-1]
        supported = ((self.env.trace.loaded_on_floor and landing.loaded >= MIN_SUPPORT)
                     if landing.release is None else self.env.trace.supported and landing.supported)
        distance = np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY)
        return (260. * distance + 300. * max(0., state["clearance_m"]) + .30 * tilt
                + (9. * abs(grip - .60) if supported else 8. * abs(grip - .08)))

    def step(self, action):
        env = self.env
        landing = env.landing
        old_penalty = landing_penalty(landing)
        obs, _, done, truncated, info = env.step(action)
        state = env._state()
        frame = sample_frame(env, self.geometry, self.trial, state)
        trace = env.trace
        xy = state["cube_xyz"][:2]
        current = self.cost(state)
        reward = self.previous_cost - current - .015 * max(0., current) - .04
        reward -= max(0., landing_penalty(landing) - old_penalty)
        good = frame["opposing_tips"] and frame["visible"] and trace.correct_roll
        practice = self.start_kind != "empty"
        reached = False
        if self.phase == "approach":
            reward -= 240. * max(0., np.linalg.norm(xy - self.previous_xy) - .0005)
            if good:
                self.phase = "lift"
                reward += 7.
        elif self.phase == "lift" and good and frame["airborne"] and state["clearance_m"] >= .006:
            self.phase = "carry"
            reward += 10.
            reached = self.start_kind == "near"
        elif self.phase == "carry" and good and frame["airborne"] and np.linalg.norm(xy - GOAL_XY) <= .009:
            self.phase = "place"
            reward += 15.
            reached = self.start_kind == "carrying"
        elif self.phase == "place" and trace.gentle:
            # Keep observing a tilted release, including all subsequent impacts.
            self.phase = "hold"
            reward += release_bonus(landing)
        if self.phase in ("lift", "carry") and not good:
            reward -= 1.2
        if self.phase in ("lift", "carry", "place"):
            reward -= .012 * max(0., landing.tilt - TILT)
        if self.phase == "place":
            reward -= 15. * max(0., trace.last_speed - .06)
        supported = ((trace.loaded_on_floor and landing.loaded >= MIN_SUPPORT)
                     if landing.release is None else trace.supported and landing.supported)
        if self.phase in ("place", "hold") and supported and not self.rewarded_support:
            self.rewarded_support = True
            reward += 9.
        if self.phase == "hold":
            hold = min(info["hold_elapsed_s"], HOLD_SECONDS) if landing.safe else 0.
            reward += 8. * (hold - self.previous_hold)
            self.previous_hold = hold
        reward -= .4 * state["unsafe_collision"] + .12 * state["ik_rejected"]
        reward -= 1.5 * (not frame["visible"]) + 1.5 * (frame["both"] and not frame["opposing_tips"])
        valid = info["is_success"] and trace.correct_roll and trace.gentle and landing.safe
        strict = bool(valid and not practice and self.trial.arrived and not self.trial.bad)
        placed = bool(self.start_kind == "placing" and valid
                      and not (self.trial.bad.keys() - {"lost_grip_before_goal"}))
        if trace.release and not trace.gentle:
            reward -= 10. + 550. * min(trace.release[1], .035) + 30. * min(trace.impact, .30)
            done, reached = True, False
            info["termination_reason"] = "unsupported_or_hard_release"
        elif strict or placed:
            reward += 50. if strict else 25.
            reached = placed
        elif reached and not done:
            done = True
            info["termination_reason"] = "practice_skill_reached"
        elif done:
            reward -= 10.
            if info["is_success"] and not landing.safe:
                info["termination_reason"] = "unsafe_face_landing"
        if trace.wrong_way:
            reward -= 1.
        if not practice and self.trial.bad and not done:
            reward -= 10.
            done = True
            info["termination_reason"] = "side_grasp_violation"
        self.elapsed_steps += 1
        if not done and self.elapsed_steps >= (120 if practice else 220):
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        if (done or truncated) and not practice:
            self.coverage.observe(env.initial_pose, strict)
        self.previous_xy = xy.copy()
        self.previous_cost = self.cost(state)
        info.update(curriculum_start=self.start_kind, practice_phase=self.phase, practice_skill_reached=reached,
                    correct_roll=trace.correct_roll, supported=trace.supported, strict_success=strict,
                    level_landing=landing.level, three_point_release=landing.supported,
                    release_tilt_deg=landing.release_tilt, post_release_rotation_deg=landing.rotation,
                    peak_corner_m_s=landing.impact)
        return obs, float(reward), done, truncated, info
