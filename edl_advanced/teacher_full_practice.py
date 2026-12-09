"""Continue an established SAC teacher with more complete empty-hand episodes."""

import csv
import gymnasium as gym
import numpy as np

from .teacher_success_replay import empty_successes


def successful_reset_centers(parent, replay, first, last):
    rows = []
    for worker in range(replay.n_envs):
        with (parent / f"worker_{worker}.monitor.csv").open(encoding="utf-8") as stream:
            next(stream)
            episodes = empty_successes(csv.DictReader(stream), replay, worker, first, last)
        for episode, indices in episodes.items():
            obs = replay.observations[indices[0], worker]
            if np.any(obs[19:25] != 0.) or obs[25] >= -.999:
                raise ValueError("Expected the reset observation of a complete empty-hand success")
            xy = (obs[9:11].astype(float) + 1.) * .18 + [.10, -.18]
            yaw = .25 * np.arctan2(float(obs[17]), float(obs[18]))
            rows.append({"worker": worker, "monitor_episode": episode, "control_steps": len(indices),
                         "initial_xy_m": xy.tolist(), "yaw_mod_quarter_turn_rad": float(yaw)})
    return rows


class FullTaskPractice(gym.Wrapper):
    def __init__(self, visited, balance_empty=False):
        super().__init__(visited)
        self.centers = []
        self.successes_seen = 0
        self.coverage = None
        if balance_empty:
            from .teacher_pose_coverage import EmptyPoseCoverage
            self.coverage = EmptyPoseCoverage()

    def add_empty_center(self, pose):
        xy = np.asarray(pose[:2], dtype=float)
        yaw = float(pose[2])
        if (not np.isfinite(yaw) or not np.isfinite(xy).all()
                or np.any(xy < [.27 - 1e-6, -.06 - 1e-6]) or np.any(xy > [.33 + 1e-6, .06 + 1e-6])):
            raise ValueError("Successful empty reset is outside the original cube distribution")
        pose = [*np.clip(xy, [.27, -.06], [.33, .06]).tolist(), (yaw + np.pi / 4.) % (np.pi / 2.) - np.pi / 4.]
        self.successes_seen += 1
        if len(self.centers) < 192:
            self.centers.append(pose)
        else:
            index = self.unwrapped.np_random.integers(self.successes_seen)
            if index < len(self.centers):
                self.centers[index] = pose

    def initialize_empty_centers(self, centers, sampling_seed=None):
        count = len(centers)
        if sampling_seed is not None and count > 192:
            indices = np.random.default_rng(sampling_seed).choice(count, 192, replace=False)
            centers = [centers[index] for index in indices]
        for pose in centers:
            self.add_empty_center(pose)
        if sampling_seed is not None:
            self.successes_seen = count

    def get_practice_pool(self):
        saved = self.env.get_practice_pool()
        saved["empty_starts"] = {"centers": self.centers.copy(), "successes_seen": self.successes_seen}
        if self.coverage is not None:
            saved["empty_pose_coverage"] = self.coverage.saved()
        return saved

    def set_practice_pool(self, saved):
        self.env.set_practice_pool(saved)
        if "empty_starts" in saved:
            state = saved["empty_starts"]
            if len(state["centers"]) != min(192, state["successes_seen"]):
                raise ValueError("Empty-start curriculum recovery counts differ")
            self.centers = []
            self.successes_seen = 0
            self.initialize_empty_centers(state["centers"])
            self.successes_seen = state["successes_seen"]
        if "empty_pose_coverage" in saved:
            self.set_empty_pose_coverage(saved["empty_pose_coverage"])

    def set_empty_pose_coverage(self, saved):
        if self.coverage is None:
            raise ValueError("The worker does not use balanced empty reset poses")
        self.coverage.restore(saved)

    def reset(self, *, seed=None, options=None):
        raw = self.unwrapped
        obs, info = raw.reset(seed=seed, options=options)
        rng = raw.np_random
        draw = rng.random()
        balanced = self.coverage is not None
        if not options and draw >= (.85 if balanced else .70):
            return self.env.reset()
        kind = "empty"
        if not options and balanced and draw < .35:
            obs, info = raw.reset(options={"cube_pose": self.coverage.sample(rng)})
            kind = "empty_balanced"
        elif not options and draw >= (.75 if balanced else .55) and self.centers:
            center = np.asarray(self.centers[int(rng.integers(len(self.centers)))])
            radius = rng.uniform(.003, .014)
            xy = rng.uniform(np.maximum(center[:2] - radius, [.27, -.06]), np.minimum(center[:2] + radius, [.33, .06]))
            yaw = center[2] + rng.integers(4) * np.pi / 2. + rng.uniform(-15. * radius, 15. * radius)
            obs, info = raw.reset(options={"cube_pose": [*xy, (yaw + np.pi) % (2. * np.pi) - np.pi]})
            kind = "empty_neighborhood"
        self.env.recent.clear()
        self.env.firm_steps = 0
        curriculum = self.env.env
        curriculum.start_kind = kind
        curriculum.elapsed_steps = 0
        curriculum.potential = self.env.reward_potential(raw, raw._state())
        info["curriculum_start"] = kind
        return obs, info

    def step(self, action):
        result = self.env.step(action)
        _, _, terminated, truncated, info = result
        if terminated or truncated:
            kind = info["curriculum_start"]
            if self.coverage is not None and kind in ("empty", "empty_balanced"):
                self.coverage.observe(self.unwrapped.initial_pose, info["is_success"])
            if info["is_success"] and kind in ("empty", "empty_neighborhood", "empty_balanced"):
                self.add_empty_center(self.unwrapped.initial_pose)
        return result
