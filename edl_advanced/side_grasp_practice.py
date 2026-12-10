"""SAC practice using camera geometry as scalar reward and physical side-grasp reset states."""

import mujoco
import numpy as np

from .side_grasp import PROTOCOL, PoseTrial, SideGeometry
from .task import CUBE_HALF, GOAL_XY
from .teacher_curriculum import TeacherCurriculum, _reset_arm


def lateral_direction(cube):
    # One accessible approach side is sampled in practice. Evaluation accepts either side.
    return np.array([cube[1], -cube[0], 0.]) / np.linalg.norm(cube[:2])


class SidePractice(TeacherCurriculum):
    def __init__(self, config):
        super().__init__(config, profile="contact")
        self.geometry = SideGeometry(self.env)
        self.score = self.potential_at

    def _draw_start(self, draw):
        return "empty" if draw < .45 else "near" if draw < .73 else "loaded"

    def _sample_start(self, kind):
        env, rng = self.env, self.env.np_random
        center = env.data.geom_xpos[env.cube].copy()
        loaded = kind == "loaded"
        if loaded:
            proportion = 1. if rng.random() < .30 else rng.random()
            center[:2] += proportion * (GOAL_XY - center[:2]) + rng.uniform(-.003, .003, 2)
            center[2] += rng.uniform(.009, .032)
            env.data.qpos[env.cube_qadr:env.cube_qadr+3] = center
        side = lateral_direction(center)
        heading = np.arctan2(side[1], side[0]) + rng.uniform(-.055, .055)
        fixed = center - (CUBE_HALF + .0025) * side
        fixed[2] += .005
        if not loaded:
            fixed[:2] += rng.uniform(-.013, .013, 2)
            fixed[2] += rng.uniform(.001, .032)
        if not _reset_arm(env, fixed, heading, rng.uniform(.015, .065) if loaded else rng.uniform(.38, .60)):
            return False
        if loaded:
            mujoco.mj_step(env.model, env.data, nstep=70)
            mujoco.mj_forward(env.model, env.data)
        state = env._state()
        frame = self.geometry.measure(state)
        if (state["unsafe_collision"] or not frame["visible"] or frame["offset_m"] < .025
                or (loaded and not (frame["airborne"] and frame["opposing_tips"]))
                or (not loaded and state["robot_contact"])):
            return False
        self._restart_task_at_pose()
        return True

    def potential_at(self, env, state, frame=None):
        frame = self.geometry.measure(state) if frame is None else frame
        center = state["cube_xyz"]
        fixed = state["eef_xyz"]
        direction = lateral_direction(center)
        rotation = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)
        alignment = float(rotation[:, 0] @ direction)
        extension = np.clip(np.linalg.norm(fixed[:2] - env.data.geom_xpos[self.geometry.palm, :2]) / .075, 0., 1.)
        target = center - (CUBE_HALF + .0025) * direction
        target[2] += .005
        dx = np.linalg.norm(fixed[:2] - target[:2])
        target[2] += .022 * np.clip((dx - .012) / .045, 0., 1.)
        reach = np.linalg.norm(target - fixed)
        ready = np.exp(-reach / .016)
        room = np.clip((state["joint_positions"][-1] - .12) / .40, 0., 1.)
        sight = frame["tiles"] / 25.
        align_value = 14. * alignment + 10. * extension
        approach = -190. * reach + 10. * ready + 5. * room * (1. - ready)
        grip = 10. * frame["side_force_fraction"] + 6. * frame["both"]
        distance = np.linalg.norm(center[:2] - GOAL_XY)
        if not env.monitor.lifted:
            return float(align_value + approach + 7. * sight + grip)
        near_goal = np.exp(-distance / .023)
        height = np.clip(state["clearance_m"] / .016, 0., 1.)
        place = 22. * near_goal + 9. * near_goal * (1.-height) + 10. * state["placement_candidate"]
        return float(32. + align_value + 7. * sight + grip * (1.-near_goal)
                     - 200. * distance + 10. * height * (1.-near_goal) + place
                     + 8. * min(env.monitor.hold_elapsed_s / 2., 1.))

    def reset(self, **kwargs):
        obs, info = super().reset(**kwargs)
        self.trial = PoseTrial()
        state = self.env._state()
        frame = self.geometry.measure(state)
        self.trial.sample(0., frame, state["cube_xyz"][:2], placement=False, floor_contact=state["floor_contact"])
        return obs, info

    def step(self, action):
        obs, reward, terminated, truncated, info = self.env.step(action)
        state = self.env._state()
        frame = self.geometry.measure(state)
        self.trial.sample(info["elapsed_s"], frame, state["cube_xyz"][:2], placement=info["placement_candidate"],
                          floor_contact=state["floor_contact"])
        potential = self.potential_at(self.env, state, frame)
        shaped = potential - self.potential
        self.potential = potential
        # Penalize a blocked view throughout the maneuver. Only a full side carry
        # can earn the large mission bonus. Ordinary physical progress is still informative.
        violation = (2. * (1. - frame["tiles"] / 25.) + float(not frame["visible"])
                     + float(frame["offset_m"] < PROTOCOL["min_motor_center_offset_m"])
                     + float(frame["both"] and not frame["opposing_tips"]))
        success = bool(info["is_success"] and self.trial.arrived and not self.trial.bad)
        reward = .20 * (reward + shaped - violation - .12 + (180. if success else 0.)
                        - (85. if info["is_success"] and not success else 0.))
        self.elapsed_steps += 1
        if self.elapsed_steps >= 180 and not terminated:
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        info.update(curriculum_start=self.start_kind, side_success=success, visible=frame["visible"],
                    opposing_tips=frame["opposing_tips"], carried=self.trial.arrived)
        return obs, float(reward), terminated, truncated, info
