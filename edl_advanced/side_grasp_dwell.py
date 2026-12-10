"""SAC practice with sustained side contact and complete release under the physical task clock."""

import numpy as np

from .side_grasp_stages import SideStagePractice
from .task import GOAL_XY, HOLD_SECONDS


class SideDwellPractice(SideStagePractice):
    def reset(self, **kwargs):
        obs, info = super().reset(**kwargs)
        self.streak = 0
        self.previous_xy = self.env.data.geom_xpos[self.env.cube, :2].copy()
        self.previous_hold = 0.
        return obs, info

    def cost(self, state):
        if self.phase != "hold":
            return super().cost(state)
        cube = state["cube_xyz"]
        robot = self.env
        finger_distance = min(np.linalg.norm(robot.data.site_xpos[site] - cube)
                              for site in (robot.tip, robot.eef))
        return float(200. * np.linalg.norm(cube[:2] - GOAL_XY) +
                     140. * max(.032 - finger_distance, 0.) +
                     6. * abs(state["joint_positions"][-1] - .60))

    def step(self, action):
        obs, task_reward, done, truncated, info = self.env.step(action)
        state = self.env._state()
        frame = self.geometry.measure(state)
        xy = state["cube_xyz"][:2]
        travel = np.linalg.norm(xy - self.previous_xy)
        self.previous_xy = xy.copy()
        old_violations = set(self.trial.bad)
        self.trial.sample(info["elapsed_s"], frame, xy, placement=info["placement_candidate"],
                          floor_contact=state["floor_contact"])
        current = self.cost(state)
        reward = self.previous_cost - current - .013 * current - .04
        good = frame["opposing_tips"] and frame["visible"] and frame["offset_m"] >= .025
        distance = np.linalg.norm(xy - GOAL_XY)
        near = self.start_kind == "near"
        carrying = self.start_kind == "carrying"
        reached = False
        if self.phase == "approach":
            if state["floor_contact"] and not good:
                reward -= 275. * max(0., travel - .0005)
            ready, count, after, bonus = good, 2, "lift", 7.
        elif self.phase == "lift":
            ready = good and frame["airborne"] and state["clearance_m"] >= .007
            count, after, bonus = 3, "carry", 10.
        elif self.phase == "carry":
            ready = good and frame["airborne"] and distance <= .009 and travel <= .002
            count, after, bonus = 3, "place", 17.
        elif self.phase == "place":
            ready, count, after, bonus = info["placement_candidate"], 1, "hold", 10.
        else:
            ready, count, after, bonus = False, 0, "hold", 0.
        self.streak = self.streak + 1 if ready else 0
        if ready and self.streak >= count:
            reached = (near and self.phase == "lift") or (carrying and self.phase == "carry")
            self.phase = after
            self.streak = 0
            reward += bonus

        if self.phase in ("lift", "carry") and not good:
            reward -= 1.15
        if not info["placement_candidate"]:
            reward -= 1.3 * (1. - frame["tiles"] / 25.) + 1.5 * (not frame["visible"])
            reward -= 1.2 * (frame["offset_m"] < .025) + 1.5 * (frame["both"] and not frame["opposing_tips"])
        if self.start_kind == "empty":
            reward -= 5. * len(self.trial.bad.keys() - old_violations)
        if self.phase == "hold":
            # If contact resumes, the physical clock resets and its previous bonus is reversed.
            hold = min(info["hold_elapsed_s"], HOLD_SECONDS)
            reward += 8. * (hold - self.previous_hold)
            self.previous_hold = hold
        success = bool(info["is_success"] and self.trial.arrived and not self.trial.bad)
        placed = self.start_kind == "placing" and info["is_success"]
        reached |= placed
        reward += .05 * task_reward
        if success:
            reward += 50.
        elif placed:
            reward += 20.
        elif info["is_success"]:
            reward -= 12.
        self.previous_cost = self.cost(state)
        self.elapsed_steps += 1
        if reached and not done:
            done = True
            info["termination_reason"] = "practice_skill_reached"
        if self.elapsed_steps >= (260 if self.start_kind == "empty" else 125) and not done:
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        info.update(curriculum_start=self.start_kind, side_success=success, carried=self.trial.arrived,
                    practice_phase=self.phase, practice_skill_reached=reached)
        return obs, float(reward), done, truncated, info
