"""Continue the dwell reward with more full empty-hand trials on difficult training layouts."""

import numpy as np

from .side_grasp_dwell import SideDwellPractice
from .teacher_pose_coverage import EmptyPoseCoverage


class SideCoveragePractice(SideDwellPractice):
    def __init__(self, config):
        super().__init__(config)
        self.coverage = EmptyPoseCoverage()
        self.layout_rng = None

    def _draw_start(self, draw):
        return self.requested_start

    def reset(self, *, seed=None, options=None):
        if seed is not None or self.layout_rng is None:
            self.layout_rng = np.random.default_rng(seed)
        draw = self.layout_rng.random()
        self.balanced = options is None and draw < .36
        self.requested_start = "empty"
        if self.balanced:
            options = {"cube_pose": self.coverage.sample(self.layout_rng)}
        elif options is None and draw >= .78:
            if draw < .86:
                self.requested_start = "near"
            elif draw < .94:
                self.requested_start = "carrying"
            else:
                self.requested_start = "placing"
        obs, info = super().reset(seed=seed, options=options)
        info["balanced_training_layout"] = self.balanced
        return obs, info

    def step(self, action):
        obs, reward, done, truncated, info = super().step(action)
        if (done or truncated) and self.start_kind == "empty":
            self.coverage.observe(self.env.initial_pose, info["side_success"])
        info["balanced_training_layout"] = self.balanced
        return obs, reward, done, truncated, info

    def saved_coverage(self):
        return self.coverage.saved()

    def restore_coverage(self, saved):
        self.coverage.restore(saved)
