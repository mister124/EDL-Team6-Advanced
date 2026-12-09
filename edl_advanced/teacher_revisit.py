"""Practice from physical states reached by the reward-only actor during its own rollouts."""

from collections import deque
from copy import deepcopy
import importlib.util
from pathlib import Path

import gymnasium as gym
import mujoco
import numpy as np

from . import observation
from .task import GOAL_XY


def capture_physics(raw):
    spec = RevisitTeacherStates.integration
    integration = np.empty(mujoco.mj_stateSize(raw.model, spec))
    mujoco.mj_getState(raw.model, raw.data, integration, spec)
    return integration, {name: deepcopy(getattr(raw, name)) for name in RevisitTeacherStates.history_fields}


def restore_physics(raw, saved):
    integration, history = saved
    mujoco.mj_setState(raw.model, raw.data, integration, RevisitTeacherStates.integration)
    mujoco.mj_forward(raw.model, raw.data)
    for name, value in history.items():
        setattr(raw, name, deepcopy(value))
    raw._done = False
    return observation.build(raw._state(), raw.bounds, raw.control, raw.previous_action)


def archived_progress_environment(source, config, full_task_practice=False, balance_empty=False):
    """Use the donor's actual scalar reward and reset implementation when extending its curriculum."""
    spec = importlib.util.spec_from_file_location("edl_advanced._teacher_progress_donor", Path(source))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    curriculum = module.TeacherCurriculum(config)
    if full_task_practice:
        from .teacher_physics import TeacherTrainingPhysics
        from .teacher_full_practice import FullTaskPractice

        original = curriculum.env
        curriculum.env = TeacherTrainingPhysics(config=config, reward_variant=original.reward_variant)
        original.close()
        return FullTaskPractice(RevisitTeacherStates(curriculum, module.progress_potential), balance_empty)
    return RevisitTeacherStates(curriculum, module.progress_potential)


class RevisitTeacherStates(gym.Wrapper):
    categories = ("ground_grasp", "airborne", "near_goal", "before_release")
    capacity_per_category = 96
    integration = mujoco.mjtState.mjSTATE_INTEGRATION
    history_fields = ("previous_action", "monitor", "physics_steps", "task_state", "initial_pose",
                      "ik_rejected", "last_ik_error")

    def __init__(self, curriculum, reward_potential):
        super().__init__(curriculum)
        self.reward_potential = reward_potential
        self.pool = {kind: [] for kind in self.categories}
        self.seen = dict.fromkeys(self.categories, 0)
        self.recent = deque(maxlen=12)
        self.firm_steps = 0

    def capture(self):
        state, history = capture_physics(self.unwrapped)
        return {"integration": state, "history": history}

    def restore(self, snapshot, kind):
        raw = self.unwrapped
        mujoco.mj_setState(raw.model, raw.data, snapshot["integration"], self.integration)
        mujoco.mj_forward(raw.model, raw.data)
        for name in self.history_fields:
            setattr(raw, name, deepcopy(snapshot["history"][name]))
        raw._done = False
        state = raw._state()
        if (not state["both_jaws_loaded"] or raw.monitor.success or state["placement_candidate"]
                or raw.monitor.hold_elapsed_s != 0. or raw.data.time > 24.):
            raise ValueError("Visited start must have actual opposing jaw forces and no credited release or hold")
        self.env.start_kind = f"revisit_{kind}"
        self.env.elapsed_steps = 0
        self.env.potential = self.reward_potential(raw, state)
        obs = observation.build(state, raw.bounds, raw.control, raw.previous_action)
        info = raw._info(state, "", {})
        info["curriculum_start"] = self.env.start_kind
        return obs, info

    def _add(self, kind, snapshot):
        # Reservoir sampling keeps early and late grasps as the actor changes.
        choices = self.pool[kind]
        self.seen[kind] += 1
        if len(choices) < self.capacity_per_category:
            choices.append(snapshot)
        else:
            index = self.unwrapped.np_random.integers(self.seen[kind])
            if index < len(choices):
                choices[index] = snapshot

    def get_practice_pool(self):
        return {"pool": self.pool, "seen": self.seen}

    def set_practice_pool(self, saved):
        pool, seen = saved["pool"], saved["seen"]
        if (set(pool) != set(self.categories) or set(seen) != set(pool)
                or any(len(rows) != min(self.capacity_per_category, seen[kind]) for kind, rows in pool.items())):
            raise ValueError("Visited-state recovery counts disagree")
        self.pool, self.seen = pool, seen

    def reset(self, *, seed=None, options=None):
        self.recent.clear()
        self.firm_steps = 0
        obs, info = self.env.reset(seed=seed, options=options)
        available = [kind for kind, values in self.pool.items() if values]
        rng = self.unwrapped.np_random
        if available and rng.random() < .40:
            weights = np.array([3. if kind == "before_release" else 2. if kind == "near_goal" else 1.
                                for kind in available])
            kind = str(rng.choice(available, p=weights / weights.sum()))
            values = self.pool[kind]
            return self.restore(values[rng.integers(len(values))], kind)
        return obs, info

    def step(self, action):
        result = self.env.step(action)
        _, _, terminated, truncated, info = result
        if terminated or truncated:
            if info["is_success"]:
                # These were real loaded states before releasing. No reference action or
                # successful terminal state is saved as a training target.
                for snapshot in list(self.recent)[-8:]:
                    self._add("before_release", snapshot)
            return result
        raw = self.unwrapped
        state = raw._state()
        self.firm_steps = self.firm_steps + 1 if state["both_jaws_loaded"] else 0
        if self.firm_steps < 3 or self.env.elapsed_steps % 6 or state["time_s"] > 24. or state["unsafe_collision"]:
            return result
        kind = "ground_grasp"
        if raw.monitor.lifted and not state["floor_contact"] and state["clearance_m"] >= .003:
            distance = np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY)
            kind = "near_goal" if distance < .04 else "airborne"
        snapshot = self.capture()
        self._add(kind, snapshot)
        self.recent.append(snapshot)
        return result
