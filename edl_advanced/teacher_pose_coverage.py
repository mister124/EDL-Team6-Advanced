"""Training-only empty reset distribution estimated from real episode outcomes."""

import csv

import numpy as np


class EmptyPoseCoverage:
    edges = (np.linspace(.27, .33, 4), np.linspace(-.06, .06, 4), np.linspace(-np.pi / 4., np.pi / 4., 5))
    shape = tuple(len(e) - 1 for e in edges)

    def __init__(self):
        self.trials = np.zeros(self.shape)
        self.wins = np.zeros(self.shape)

    @classmethod
    def cell(cls, pose):
        x, y, yaw = pose
        yaw = (yaw + np.pi / 4.) % (np.pi / 2.) - np.pi / 4.
        return tuple(int(np.searchsorted(edge[1:-1], value)) for edge, value in zip(cls.edges, (x, y, yaw)))

    def observe(self, pose, success):
        index = self.cell(pose)
        self.trials[index] = .98 * self.trials[index] + 1.
        self.wins[index] = .98 * self.wins[index] + float(success)

    def probabilities(self):
        miss = (self.trials - self.wins + 1.) / (self.trials + 2.)
        weights = .05 + miss ** 2
        return weights / weights.sum()

    def sample(self, rng):
        probabilities = self.probabilities().ravel()
        cell = np.unravel_index(rng.choice(len(probabilities), p=probabilities), self.shape)
        x, y, yaw = (rng.uniform(edge[i], edge[i + 1]) for edge, i in zip(self.edges, cell))
        yaw += rng.integers(4) * np.pi / 2.
        return [x, y, (yaw + np.pi) % (2. * np.pi) - np.pi]

    def saved(self):
        return {"trials": self.trials.tolist(), "wins": self.wins.tolist()}

    def restore(self, saved):
        trials, wins = (np.asarray(saved[key], dtype=float) for key in ("trials", "wins"))
        if (trials.shape != self.shape or wins.shape != self.shape or not np.isfinite(trials).all()
                or not np.isfinite(wins).all() or np.any(wins < 0.) or np.any(trials < wins)):
            raise ValueError("Invalid empty pose coverage in the training checkpoint")
        self.trials, self.wins = trials.copy(), wins.copy()


def original_training_coverage(parent, replay, first, last):
    """Read only complete original empty monitor episodes matching the sealed replay ring."""
    end = last // replay.n_envs
    earliest = end - (replay.buffer_size if replay.full else replay.pos)
    episodes = []
    for worker in range(replay.n_envs):
        start = first // replay.n_envs
        with (parent / f"worker_{worker}.monitor.csv").open(encoding="utf-8") as stream:
            next(stream)
            for row in csv.DictReader(stream):
                stop = start + int(row["l"])
                if stop > end:
                    break
                if start >= earliest and row["curriculum_start"] == "empty":
                    ids = (np.arange(start, stop) - end + replay.pos) % replay.buffer_size
                    obs = replay.observations[ids[0], worker]
                    if (np.any(obs[19:25] != 0.) or obs[25] >= -.999 or not replay.dones[ids[-1], worker]
                            or replay.dones[ids[:-1], worker].any()
                            or abs(replay.rewards[ids, worker].sum(dtype=float) - float(row["r"])) >= .003):
                        raise ValueError("Empty reset, terminal or return differs from the sealed training replay")
                    success = row["is_success"] == "True"
                    if success and not (row["grasped"] == row["lifted"] == "True" and row["termination_reason"] == "success"
                                        and not replay.timeouts[ids[-1], worker]):
                        raise ValueError("Incomplete successful training placement")
                    xy = (obs[9:11].astype(float) + 1.) * .18 + [.10, -.18]
                    yaw = float(np.arctan2(obs[17], obs[18])) / 4.
                    episodes.append((stop, worker, [*xy, yaw], success))
                start = stop
    coverage = EmptyPoseCoverage()
    for _, _, pose, success in sorted(episodes):
        coverage.observe(pose, success)
    return coverage.saved(), len(episodes), sum(success for _, _, _, success in episodes)
