"""A training simulator for actor actions scored by short, counterfactual physical rollouts."""

import gymnasium as gym
import numpy as np

from .task import GOAL_XY
from .teacher_revisit import capture_physics as capture, restore_physics as restore
from .teacher_stages import TeacherStageCurriculum


def grasp_value(env, state):
    cube, fixed = state["cube_xyz"], state["eef_xyz"]
    moving = env.data.site_xpos[env.tip]
    axis = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)[:, 0]
    yaw = np.arctan2(state["cube_rotation"][1, 0], state["cube_rotation"][0, 0])
    radial = np.arctan2(cube[1], cube[0])
    face = radial + (yaw - radial + np.pi / 4.) % (np.pi / 2.) - np.pi / 4.
    direction = np.array([np.cos(face), np.sin(face), 0.])
    error = fixed - cube + .015 * direction
    lateral = np.linalg.norm(error[:2])
    alignment = np.clip(axis @ direction, -1., 1.)
    height = .005 + .025 * np.clip((lateral - .008) / .038, 0., 1.) + .010 * np.clip((1. - alignment) / .30, 0., 1.)
    error[2] -= height
    readiness = np.exp(-(lateral / .014) ** 2 - (error[2] / .012) ** 2 - ((1. - alignment) / .18) ** 2)
    room = np.clip(((moving - fixed) @ direction - .025) / .029, 0., 1.)
    opposite = moving - cube - .013 * direction
    opposite[2] -= .005
    opposing = np.exp(-np.linalg.norm(opposite) / .016)
    displacement = np.linalg.norm(cube[:2] - env.initial_pose[:2])
    value = (-310. * np.linalg.norm(error) - 24. * (1. - alignment) + 7. * room * (1. - readiness)
             + 16. * readiness + 18. * readiness * opposing - 240. * min(displacement, .15))
    if state["both_jaws_loaded"]:
        value += 26. + 1200. * np.clip(state["clearance_m"], 0., .030)
    return float(value - 4. * state["unsafe_collision"])


def physical_value(env):
    """The privileged scalar reward measures pad/cube geometry, loaded motion and actual supported release."""
    state = env._state()
    if not env.monitor.lifted:
        return grasp_value(env, state)
    distance = np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY)
    height = state["clearance_m"]
    inside = env.task_state["entire_supporting_face_in_goal"]
    low, high = env.control["gripper_range_rad"]
    opened = np.clip((state["joint_positions"][-1] - low) / (high - low), 0., 1.)
    near = np.exp(-(distance / .013) ** 2)
    landing = near * np.exp(-max(height, 0.) / .012)
    return float(130. - 440. * distance - 400. * abs(height - .020 * (1. - near))
                 + 19. * state["both_jaws_loaded"] * (1. - landing) + 8. * near
                 + landing * (26. * opened + 8. * (not state["robot_contact"]))
                 + 20. * (inside and state["floor_contact"]) + 30. * state["placement_candidate"]
                 + 22. * min(env.monitor.hold_elapsed_s / 2., 1.) + 90. * env.monitor.success)


def stable_transport_value(env):
    value = physical_value(env)
    if not env.monitor.lifted:
        return value
    state = env._state()
    distance = np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY)
    landing = np.exp(-(distance / .013) ** 2 - max(state["clearance_m"], 0.) / .012)
    normal = min(state["fixed_jaw_force_n"], state["moving_jaw_force_n"])
    dof = env.model.body_dofadr[env.model.geom_bodyid[env.cube]]
    speed = np.linalg.norm(env.data.qvel[dof:dof + 3])
    spin = np.linalg.norm(env.data.qvel[dof + 3:dof + 6])
    upright = max(np.abs(state["cube_rotation"][2]))
    return float(value + (1. - landing) * (10. * np.tanh(normal / 1.8) - 55. * max(speed - .09, 0.)
                                           - 14. * (1. - upright) - 1.5 * min(spin, 7.)))


def weighted_action_return(raw, action, value, horizon=4):
    score = 0.
    weight = horizon * (horizon + 1) / 2.
    for step in range(1, horizon + 1):
        obs, _, done, truncated, info = raw.step(action)
        current = value(raw)
        score += step * current
        if done or truncated:
            score += sum(range(step + 1, horizon + 1)) * current
            score += (70. if info["is_success"] else -150.) * weight
            break
    return score, step, obs


class PhysicalReturnPractice(gym.Env):
    """One actor action receives its own realized return. Repeat a state to compare independent samples."""

    def __init__(self, config, alternatives=12, stable_transport=False):
        super().__init__()
        self.practice = TeacherStageCurriculum(config)
        self.raw = self.practice.unwrapped
        self.observation_space = self.raw.observation_space
        self.action_space = self.raw.action_space
        self.alternatives = alternatives
        self.value = stable_transport_value if stable_transport else physical_value
        self.origin = None
        self.awaiting_reset = True
        self.candidates = []
        self.physical_steps = self.completed_contexts = self.completed_rollouts = 0
        self.planned_successes = self.empty_planned_successes = 0
        self.sampled_actions = 0
        self.visited_pool = None
        self.visited_starts = {}
        self.horizon = 4

    def set_visited_pool(self, pool):
        self.visited_pool = pool

    def _start_rollout(self):
        episode_seed = int(self.np_random.integers(0, 2 ** 31))
        if self.visited_pool is not None and self.np_random.random() < .60:
            from .teacher_lift_practice import sample_start
            kind, _ = sample_start(self.raw, self.visited_pool, self.np_random)
            self.kind = f"visited_{kind}"
            self.visited_starts[kind] = self.visited_starts.get(kind, 0) + 1
        elif self.np_random.random() < .60:
            _, info = self.raw.reset(seed=episode_seed)
            self.kind = "empty"
        else:
            _, info = self.practice.reset(seed=episode_seed)
            self.kind = info["curriculum_start"]
        self.blocks = 0
        self.origin = capture(self.raw)
        self.initial_value = self.value(self.raw)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if seed is not None:
            self.origin = None
            self.candidates.clear()
        if self.origin is None:
            self._start_rollout()
        self.awaiting_reset = False
        obs = restore(self.raw, self.origin)
        self.horizon = 8 if self.visited_pool is not None and self.raw.monitor.grasped else 4
        return obs, {"practice_start": self.kind}

    def _next_context(self):
        # Only state collection uses a sampled action with a high measured return.
        # Every sample receives its own reward, including samples that do not advance the training state.
        explore = self.np_random.random() < .18
        index = (int(self.np_random.integers(self.alternatives)) if explore
                 else int(np.argmax([candidate[0] for candidate in self.candidates])))
        action = self.candidates[index][1]
        self.candidates.clear()
        restore(self.raw, self.origin)
        for _ in range(2):
            _, _, done, truncated, info = self.raw.step(action)
            self.physical_steps += 1
            if done or truncated:
                break
        self.blocks += 1
        self.completed_contexts += 1
        if done or truncated or self.blocks >= 125:
            self.completed_rollouts += 1
            if info["is_success"]:
                self.planned_successes += 1
                self.empty_planned_successes += int(self.kind == "empty")
            self.origin = None
        else:
            self.origin = capture(self.raw)
            self.initial_value = self.value(self.raw)

    def step(self, action):
        # A fresh reset before each one-action practice episode restores the very same integration state.
        if self.awaiting_reset:
            raise RuntimeError("Reset the physical return practice before stepping")
        self.awaiting_reset = True
        self.sampled_actions += 1
        score, steps, obs = weighted_action_return(self.raw, action, self.value, self.horizon)
        self.physical_steps += steps
        change = score / (self.horizon * (self.horizon + 1) / 2.) - self.initial_value
        self.candidates.append((score, np.asarray(action, dtype=np.float32).copy()))
        if len(self.candidates) == self.alternatives:
            self._next_context()
        return obs, float(np.arcsinh(change / 5.)), True, False, {"physical_return_change": float(change)}

    def counters(self):
        return {"physical_steps": self.physical_steps, "sampled_actions": self.sampled_actions,
                "contexts": self.completed_contexts, "planned_rollouts": self.completed_rollouts,
                "planned_successes": self.planned_successes, "empty_planned_successes": self.empty_planned_successes,
                "actor_visited_starts": self.visited_starts.copy()}

    def close(self):
        self.practice.close()
