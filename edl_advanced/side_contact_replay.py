"""Give SAC additional samples from its own empty-hand approaches immediately before jaw contact."""

import numpy as np
from stable_baselines3.common.buffers import ReplayBuffer
from stable_baselines3.common.type_aliases import ReplayBufferSamples

from .side_grasp_coverage import SideCoveragePractice


class SideContactPractice(SideCoveragePractice):
    def reset(self, **kwargs):
        self.first_contact_seen = False
        return super().reset(**kwargs)

    def step(self, action):
        obs, reward, done, truncated, info = super().step(action)
        contact = 0
        if self.start_kind == "empty" and not self.first_contact_seen:
            if "loaded_off_opposing_tips" in self.trial.bad:
                contact = -1
            elif self.trial.grasp:
                contact = 1
            self.first_contact_seen = contact != 0
        info["first_side_contact"] = contact
        return obs, reward, done, truncated, info


class SideContactReplay(ReplayBuffer):
    window = 5

    @classmethod
    def resume(cls, previous):
        if isinstance(previous, cls):
            result = previous
        elif type(previous) is ReplayBuffer and not previous.optimize_memory_usage:
            # Retain every SB3 transition, index and normalization setting.
            result = cls.__new__(cls)
            result.__dict__.update(vars(previous))
            result.contact = np.zeros((result.buffer_size, result.n_envs), np.int8)
        else:
            raise ValueError("Expected this experiment's one-step SAC replay with separate next observations")
        if result.contact.shape != (result.buffer_size, result.n_envs):
            raise ValueError("Contact history shape differs from the sealed replay")
        # The interrupted physics episodes restart, including when a ring still has unused slots.
        result.current_episode_steps = np.zeros(result.n_envs, dtype=int)
        return result

    def add(self, obs, next_obs, action, reward, done, infos):
        slot = self.pos
        super().add(obs, next_obs, action, reward, done, infos)
        self.contact[slot] = 0
        self.current_episode_steps += 1
        for worker, info in enumerate(infos):
            outcome = info.get("first_side_contact", 0)
            if outcome:
                length = min(self.window, self.buffer_size, self.current_episode_steps[worker])
                rows = (slot - np.arange(length)) % self.buffer_size
                self.contact[rows, worker] = outcome
        self.current_episode_steps[np.asarray(done, dtype=bool)] = 0

    def sample(self, batch_size, env=None):
        count = self.size() * self.n_envs
        flat = np.random.randint(count, size=batch_size)
        split = 0
        for label in (-1, 1):
            available = np.flatnonzero(self.contact.ravel()[:count] == label)
            # Keep at least 70% uniform samples for transport, placement and the physical hold.
            n = min(15 * batch_size // 100, len(available))
            if n:
                flat[split:split+n] = np.random.choice(available, n, replace=False)
                split += n
        slot, worker = np.divmod(flat, self.n_envs)
        idx = slot, worker
        data = (self._normalize_obs(self.observations[idx], env), self.actions[idx],
                self._normalize_obs(self.next_observations[idx], env),
                (self.dones[idx] * (1 - self.timeouts[idx])).reshape(-1, 1),
                self._normalize_reward(self.rewards[idx].reshape(-1, 1), env))
        return ReplayBufferSamples(*map(self.to_torch, data))
