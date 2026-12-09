"""Training-only reset distribution and scalar physical rewards for an online RL teacher.

The actor always supplies the six actions. Evaluation uses the ordinary bounded environment.
"""

import gymnasium as gym
import mujoco
import numpy as np

from . import observation
from .environment_factory import make_environment
from .task import CUBE_HALF, GOAL_XY, HOLD_SECONDS, TaskMonitor
from .teacher_physics import TeacherTrainingPhysics


def _reset_arm(env, fixed_tip, heading, aperture):
    """Sample a static starting configuration by IK on scratch data, never during a rollout."""
    data = env.ik_data
    data.qpos[:] = env.data.qpos
    data.qpos[env.qadr[-1]] = aperture
    body = env.model.site_bodyid[env.eef]
    closing_axis = np.array([np.cos(heading), np.sin(heading), 0.])

    jp = np.zeros((3, env.model.nv))
    jr = np.zeros_like(jp)
    joints = env.data.qpos[env.qadr[:5]].copy()
    for _ in range(55):
        data.qpos[env.qadr[:5]] = joints
        mujoco.mj_kinematics(env.model, data)
        mujoco.mj_comPos(env.model, data)
        axis = data.xmat[body].reshape(3, 3)[:, 0]
        offset = fixed_tip - data.site_xpos[env.eef]
        direction = closing_axis - axis
        if np.linalg.norm(offset) <= .0008 and np.linalg.norm(direction) <= .10:
            break
        mujoco.mj_jacSite(env.model, data, jp, jr, env.eef)
        angular = np.cross(jr[:, env.dadr[:5]].T, axis).T
        jac = np.vstack([jp[:, env.dadr[:5]], .045 * angular])
        delta = np.linalg.solve(jac.T @ jac + 1e-5 * np.eye(5), jac.T @ np.r_[offset, .045 * direction])
        joints = np.clip(joints + np.clip(delta, -.15, .15), env.bounds[:5, 0], env.bounds[:5, 1])
    else:
        return False
    joints = np.r_[joints, aperture]
    env.data.qpos[env.qadr] = joints
    env.data.ctrl[env.actuators] = joints
    mujoco.mj_forward(env.model, env.data)
    return True


def _geometry(env, state):
    cube = state["cube_xyz"]
    rotation = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)
    closing = rotation[:, 0]
    heading = np.arctan2(closing[1], closing[0])
    cube_rotation = state["cube_rotation"]
    yaw = np.arctan2(cube_rotation[1, 0], cube_rotation[0, 0])
    # The fixed pad must reach the near face and the closing axis must span opposing faces.
    pad_to_center = (CUBE_HALF + .0025) * np.array([np.cos(heading), np.sin(heading), 0.])
    pad_to_center[2] = -.005
    reach = float(np.linalg.norm(state["eef_xyz"] + pad_to_center - cube))
    alignment = (.5 + .5 * np.cos(4. * (yaw - heading))) * np.exp(-2. * closing[2] ** 2)
    return reach, float(alignment), float(np.linalg.norm(cube[:2] - GOAL_XY))


def _transport_start(env, target):
    """Relocate an already force-closed reset configuration, preserving the pad/cube transform."""
    body = env.model.site_bodyid[env.eef]
    data = env.ik_data
    data.qpos[:] = env.data.qpos
    old_rotation = env.data.xmat[body].reshape(3, 3)
    offset = old_rotation.T @ (env.data.geom_xpos[env.cube] - env.data.xpos[body])
    cube_rotation = old_rotation.T @ env.data.geom_xmat[env.cube].reshape(3, 3)
    jp = np.zeros((3, env.model.nv))
    for _ in range(50):
        mujoco.mj_kinematics(env.model, data)
        mujoco.mj_comPos(env.model, data)
        rotation = data.xmat[body].reshape(3, 3)
        center = data.xpos[body] + rotation @ offset
        error = target - center
        if np.linalg.norm(error) < .001:
            break
        mujoco.mj_jac(env.model, data, jp, None, center, body)
        jac = jp[:, env.dadr[:5]]
        delta = jac.T @ np.linalg.solve(jac @ jac.T + 1e-5 * np.eye(3), error)
        data.qpos[env.qadr[:5]] = np.clip(data.qpos[env.qadr[:5]] + np.clip(delta, -.12, .12),
                                           env.bounds[:5, 0], env.bounds[:5, 1])
    else:
        return False
    env.data.qpos[env.qadr[:5]] = data.qpos[env.qadr[:5]]
    env.data.ctrl[env.actuators[:5]] = data.qpos[env.qadr[:5]]
    env.data.qpos[env.cube_qadr:env.cube_qadr + 3] = center
    orientation = env.data.qpos[env.cube_qadr + 3:env.cube_qadr + 7]
    mujoco.mju_mat2Quat(orientation, (rotation @ cube_rotation).ravel())
    env.data.qvel[:] = 0.
    env.data.qacc_warmstart[:] = 0.
    mujoco.mj_forward(env.model, env.data)
    return True


def progress_potential(env, state):
    reach, alignment, goal = _geometry(env, state)
    near = np.exp(-reach / .04)
    ready = np.exp(-reach / .009) * alignment
    loaded = state["both_jaws_loaded"]
    height = np.clip(state["clearance_m"] / .025, 0., 1.)
    carry = np.exp(-goal / .045)
    supported = env.monitor.lifted and env.task_state.get("entire_supporting_face_in_goal", False)
    return float(12. * near + 6. * near * alignment + 9. * ready
                 + 5. * env.monitor.grasped + 10. * env.monitor.lifted
                 + 7. * loaded + 12. * loaded * height
                 + 24. * env.monitor.lifted * carry
                 + 9. * supported * np.exp(-max(state["clearance_m"], 0.) / .012)
                 + 12. * state["placement_candidate"]
                 + 8. * min(env.monitor.hold_elapsed_s / HOLD_SECONDS, 1.))


def contact_potential(env, state):
    """Score physical pad clearance, opposing faces, stable carriage and supported release."""
    cube = state["cube_xyz"]
    fixed = state["eef_xyz"]
    moving = env.data.site_xpos[env.tip]
    axis = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)[:, 0]
    half_width = CUBE_HALF * np.sum(np.abs(state["cube_rotation"].T @ axis))
    fixed_gap = float((cube - fixed) @ axis)
    moving_gap = float((moving - cube) @ axis)
    room = np.clip((fixed_gap + moving_gap - 2. * half_width) / .022, 0., 1.)
    reach, alignment, goal = _geometry(env, state)
    near = np.exp(-reach / .018)
    opposed = np.exp(-(abs(fixed_gap - half_width) + abs(moving_gap - half_width)) / .013)
    cube_top = cube[2] + CUBE_HALF * np.sum(abs(state["cube_rotation"][2]))
    unobstructed = np.clip((min(fixed[2], moving[2]) - cube_top) / .025, 0., 1.)
    if not env.monitor.lifted:
        return float(-150. * reach + 4. * alignment + (1. - near) * (4. * room + 3. * unobstructed)
                     + near * (7. * alignment + 10. * opposed) + 7. * env.monitor.grasped
                     + 9. * state["both_jaws_loaded"] + 5. * np.clip(state["clearance_m"] / .012, 0., 1.))
    # After a true lift, leaving the object on the table no longer forfeits all the reaching reward.
    near_goal = np.exp(-goal / .020)
    height = max(0., state["clearance_m"])
    landed = near_goal * np.exp(-height / .012)
    grip_range = env.control["gripper_range_rad"]
    opened = np.clip((state["joint_positions"][-1] - grip_range[0]) / (grip_range[1] - grip_range[0]), 0., 1.)
    separation = np.clip((np.linalg.norm(fixed - cube) - CUBE_HALF) / .025, 0., 1.)
    return float(37. + 32. * (1. - min(goal / .20, 1.)) + 10. * near_goal
                 + 5. * (1. - near_goal) * state["both_jaws_loaded"] * np.clip(height / .020, 0., 1.)
                 + landed * (8. + 14. * opened + 6. * separation) + 8. * state["placement_candidate"]
                 + 12. * min(env.monitor.hold_elapsed_s / HOLD_SECONDS, 1.))


class TeacherCurriculum(gym.Wrapper):
    """Practice from empty, near-grasp and physically loaded starts, with the same step dynamics."""

    def __init__(self, config, profile="progress"):
        base = (TeacherTrainingPhysics(config=config, reward_variant="improved") if profile == "contact"
                else make_environment("bounded", config=config, reward_variant="improved"))
        super().__init__(base)
        self.profile = profile
        self.score = {"progress": progress_potential, "contact": contact_potential}[profile]
        self.start_kind = "empty"
        self.potential = 0.

    def _draw_start(self, draw):
        if draw < .35:
            return "empty"
        return "near" if draw < .70 else "loaded"

    def _sample_start(self, kind):
        env = self.env
        rng = env.np_random
        cube = env.data.geom_xpos[env.cube].copy()
        yaw = env.initial_pose[2]
        loaded = kind == "loaded"
        if loaded:
            # Only the reset uses these poses. Gravity, collisions and actuator forces then settle them.
            cube[2] += rng.uniform(.009, .042)
            env.data.qpos[env.cube_qadr:env.cube_qadr + 3] = cube
        radial = np.arctan2(cube[1], cube[0])
        heading = radial + (yaw - radial + np.pi / 4.) % (np.pi / 2.) - np.pi / 4.
        if not loaded:
            heading += rng.uniform(-.4, .4)
        direction = np.array([np.cos(heading), np.sin(heading)])
        tip = cube.copy()
        tip[:2] -= (CUBE_HALF + .0025) * direction
        tip[2] += .005
        if not loaded:
            tip[:2] += rng.uniform(-.014, .014, size=2)
            tip[2] += rng.uniform(.003, .035)
        aperture = rng.uniform(.015, .085) if loaded else rng.uniform(.35, .6)
        if not _reset_arm(env, tip, heading, aperture):
            return False
        if loaded:
            mujoco.mj_step(env.model, env.data, nstep=70)
            mujoco.mj_forward(env.model, env.data)
            if not env._state()["both_jaws_loaded"]:
                return False
            target = cube.copy()
            if self.profile == "contact" and rng.random() < .5:
                target[:2] = GOAL_XY
                target[2] = rng.uniform(.022, .039)
            else:
                target[:2] += rng.uniform(0., 1.) * (GOAL_XY - cube[:2])
            target[:2] += rng.uniform(-.005, .005, size=2)
            if not _transport_start(env, target):
                return False
            mujoco.mj_step(env.model, env.data, nstep=70)
            mujoco.mj_forward(env.model, env.data)
        state = env._state()
        if (not np.all(np.isfinite(env.data.qpos)) or np.any(env.data.warning.number)
                or state["unsafe_collision"]):
            return False
        if loaded:
            if not (state["both_jaws_loaded"] and not state["floor_contact"] and state["clearance_m"] > .003):
                return False
        elif state["robot_contact"]:
            return False
        self._restart_task_at_pose()
        return True

    def _restart_task_at_pose(self):
        # Reset the curriculum clock after passive settling. Only physical observations set task history.
        env = self.env
        env.data.time = 0.
        env.physics_steps = 0
        env.monitor = TaskMonitor()
        env.task_state = {}
        env._observe_task(env._state())
        rotation = env.data.geom_xmat[env.cube].reshape(3, 3)
        xy = env.data.geom_xpos[env.cube, :2]
        env.initial_pose = [*xy.tolist(), float(np.arctan2(rotation[1, 0], rotation[0, 0]))]

    def reset(self, *, seed=None, options=None):
        obs, info = self.env.reset(seed=seed, options=options)
        kind = self._draw_start(self.env.np_random.random())
        self.start_kind = "empty"
        if kind != "empty":
            for _ in range(8):
                if self._sample_start(kind):
                    self.start_kind = kind
                    state = self.env._state()
                    obs = observation.build(state, self.env.bounds, self.env.control, self.env.previous_action)
                    info = self.env._info(state, "", {})
                    break
                obs, info = self.env.reset(options=options)
        self.potential = self.score(self.env, self.env._state())
        self.elapsed_steps = 0
        info["curriculum_start"] = self.start_kind
        return obs, info

    def step(self, action):
        before_xy = self.env.data.geom_xpos[self.env.cube, :2].copy()
        previous = self.env.previous_action
        obs, task_reward, terminated, truncated, info = self.env.step(action)
        state = self.env._state()
        potential = self.score(self.env, state)
        # Reward changes in real pose, contact, carriage and supported release. No action labels.
        shaping = potential - self.potential
        reward = task_reward + shaping
        if self.profile == "contact":
            # A thrown cube must not cash out its retained lift potential on a true failure.
            # Keep the next-state potential at the training-only cutoff, where SAC bootstraps.
            after = 0. if terminated else self.env.config["training"]["gamma"] * potential
            sliding = np.linalg.norm(state["cube_xyz"][:2] - before_xy) if not self.env.monitor.lifted else 0.
            motion_change = np.mean(np.square(action[:5] - previous[:5]))
            reward = .15 * (task_reward + after - self.potential - 220. * sliding - .12 * motion_change)
        self.potential = potential
        info["task_reward"] = task_reward
        info["curriculum_start"] = self.start_kind
        self.elapsed_steps += 1
        if self.elapsed_steps >= 256 and not terminated:
            truncated = True
            info["termination_reason"] = "curriculum_cutoff"
        return obs, float(reward), terminated, truncated, info
