"""Late SAC training on empty layouts with an exponential average of its own actor iterates."""

import torch
from stable_baselines3.common.callbacks import BaseCallback

from .side_grasp_stages import SideStagePractice


class SideRefinementPractice(SideStagePractice):
    def _draw_start(self, draw):
        if draw < .65:
            return "empty"
        if draw < .80:
            return "near"
        return "carrying" if draw < .90 else "placing"


class ActorAverage(BaseCallback):
    """Seal one native actor averaged on the training clock, without scoring intermediate policies."""
    interval = 384
    half_life = 2048

    def _on_training_start(self):
        self.previous_step = self.model.num_timesteps
        self.average = [p.detach().clone() for p in self.model.actor.parameters()]
        self.samples = 0

    @torch.no_grad()
    def _accumulate(self):
        step = self.model.num_timesteps
        elapsed = step - self.previous_step
        if elapsed <= 0:
            return
        weight = 1. - .5 ** (elapsed / self.half_life)
        for average, online in zip(self.average, self.model.actor.parameters(), strict=True):
            average.lerp_(online, weight)
        self.previous_step = step
        self.samples += 1

    def _on_rollout_start(self):
        # At rollout start, all updates for the preceding collection have completed.
        if self.model.num_timesteps - self.previous_step >= self.interval:
            self._accumulate()

    def _on_step(self):
        return True

    @torch.no_grad()
    def _on_training_end(self):
        self._accumulate()
        if not self.samples:
            raise RuntimeError("No training iterates were averaged")
        for online, average in zip(self.model.actor.parameters(), self.average, strict=True):
            online.copy_(average)
