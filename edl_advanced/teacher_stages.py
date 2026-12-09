"""Online reward-only practice of acquiring, maintaining and releasing a real grasp."""

import mujoco
import numpy as np

from .task import CUBE_HALF
from .teacher_curriculum import TeacherCurriculum, _reset_arm


class TeacherStageCurriculum(TeacherCurriculum):
    milestones = ("sustained_grasp", "sustained_lift", "carried_into_goal", "supported_release")
    required_steps = np.array([3, 3, 2, 3])
    bonuses = np.array([1.5, 4., 6., 6.])

    def __init__(self, config):
        super().__init__(config, "contact")
        self.cube_dof = self.env.model.body_dofadr[self.env.model.geom_bodyid[self.env.cube]]

    def _draw_start(self, draw):
        if draw < .25:
            return "empty"
        if draw < .40:
            return "near"
        if draw < .60:
            return "opposed"
        return "seated" if draw < .80 else "loaded"

    def _sample_start(self, kind):
        if kind not in ("opposed", "seated"):
            return super()._sample_start(kind)
        # The cube stays on the table. Only set up an initial joint configuration,
        # then check what gravity, jaw forces and contacts actually produced.
        env = self.env
        rng = env.np_random
        mujoco.mj_step(env.model, env.data, nstep=40)
        mujoco.mj_forward(env.model, env.data)
        cube = env.data.geom_xpos[env.cube]
        radial = np.arctan2(cube[1], cube[0])
        heading = radial + (env.initial_pose[2] - radial + np.pi / 4.) % (np.pi / 2.) - np.pi / 4.
        heading += rng.uniform(-.06, .06)
        seated = kind == "seated"
        tip = cube.copy()
        gap = rng.uniform(0., .002 if seated else .004)
        tip[:2] -= (CUBE_HALF + .0025 + gap) * np.array([np.cos(heading), np.sin(heading)])
        tip[2] += .005 + rng.uniform(-.001, .002)
        aperture = rng.uniform(0., .06) if seated else rng.uniform(.38, .6)
        if not _reset_arm(env, tip, heading, aperture):
            return False
        mujoco.mj_step(env.model, env.data, nstep=50)
        mujoco.mj_forward(env.model, env.data)
        state = env._state()
        if (not np.all(np.isfinite(env.data.qpos)) or np.any(env.data.warning.number)
                or state["unsafe_collision"] or not state["floor_contact"]):
            return False
        if not (state["both_jaws_loaded"] if seated else not state["robot_contact"]):
            return False
        self._restart_task_at_pose()
        return True

    def _conditions(self):
        env = self.env
        state = env._state()
        speed = np.linalg.norm(env.data.qvel[self.cube_dof:self.cube_dof + 3])
        firm = state["both_jaws_loaded"] and not state["unsafe_collision"] and speed < .20
        raised = firm and not state["floor_contact"] and state["clearance_m"] >= .004
        carried = raised and speed < .07 and env.task_state["entire_supporting_face_in_goal"]
        return np.asarray([firm, raised, carried, state["placement_candidate"]], dtype=bool)

    def reset(self, *, seed=None, options=None):
        obs, info = super().reset(seed=seed, options=options)
        self.streak = np.zeros(4, dtype=int)
        self.earned = self._conditions()
        # A sampled starting grasp or carry cannot pay a one-time achievement.
        self.earned[0] |= self.env.monitor.grasped
        self.earned[1] |= self.env.monitor.lifted
        info.update(zip(self.milestones, self.earned.tolist()))
        return obs, info

    def step(self, action):
        obs, reward, terminated, truncated, info = super().step(action)
        self.streak = np.where(self._conditions(), self.streak + 1, 0)
        new = (self.streak >= self.required_steps) & ~self.earned
        self.earned |= new
        bonus = float(new @ self.bonuses)
        info["milestone_bonus"] = bonus
        info.update(zip(self.milestones, self.earned.tolist()))
        return obs, reward + bonus, terminated, truncated, info
