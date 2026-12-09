"""SAC Bellman updates on the teacher's own recorded reward transitions, including rare successes."""

import csv
import shutil
import subprocess
import sys

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.logger import configure
from stable_baselines3.common.type_aliases import ReplayBufferSamples
from stable_baselines3.common.utils import FloatSchedule

from .env import ROOT, load_config
from .evaluate import check_policy_interface, resolve_policy_device
from .policy_review import require_learned_actions
from .teacher_physics import TeacherTrainingPhysics
from .train import snapshot_sources
from .train_teacher import VALIDATION_START, assess, parent_checkpoint, sha256, write_json
from scripts.continue_teacher import record_if_met
from scripts.run_experiment import replay_update_parser, validate_replay_update_args


def episode_pools(parent, replay, first, last):
    pools = {"empty_success": [], "practice_success": [], "empty_lift": []}
    counts = dict.fromkeys(pools, 0)
    stop = last // replay.n_envs
    earliest = stop - (replay.buffer_size if replay.full else replay.pos)
    for worker in range(replay.n_envs):
        origin = first // replay.n_envs
        with (parent / f"worker_{worker}.monitor.csv").open(encoding="utf-8") as stream:
            next(stream)
            for row in csv.DictReader(stream):
                end = origin + int(row["l"])
                if end > stop:
                    break
                if origin >= earliest:
                    indices = (np.arange(origin, end) - stop + replay.pos) % replay.buffer_size
                    done = replay.dones[indices, worker]
                    rewards = replay.rewards[indices, worker]
                    if not done[-1] or done[:-1].any() or abs(rewards.sum(dtype=float) - float(row["r"])) >= .003:
                        raise ValueError("Monitor and replay disagree inside a complete retained episode")
                    key = None
                    if row["is_success"] == "True":
                        if not (row["grasped"] == row["lifted"] == "True" and row["termination_reason"] == "success"
                                and not replay.timeouts[indices[-1], worker]):
                            raise ValueError("Invalid physical success in parent monitor")
                        key = "empty_success" if row["curriculum_start"] == "empty" else "practice_success"
                    elif row["curriculum_start"] == "empty" and row["lifted"] == "True":
                        key = "empty_lift"
                    if key is not None:
                        pools[key].extend((int(idx), worker) for idx in indices)
                        counts[key] += 1
                origin = end
    return {key: np.asarray(rows, dtype=np.int64).reshape(-1, 2) for key, rows in pools.items()}, counts


class RewardReplay:
    def __init__(self, original, pools, seed, gamma, horizon=8):
        self.original = original
        self.pools = pools
        self.rng = np.random.default_rng(seed)
        self.gamma = gamma
        self.horizon = horizon

    def transitions(self, indices, workers):
        replay = self.original
        stop = replay.buffer_size if replay.full else replay.pos
        newest = (replay.pos - 1) % stop
        current = indices.copy()
        returns = np.zeros(len(current), dtype=np.float32)
        discounts = np.ones_like(returns)
        terminal = np.zeros_like(returns)
        active = np.ones(len(current), dtype=bool)
        for offset in range(self.horizon):
            returns[active] += discounts[active] * replay.rewards[current[active], workers[active]]
            discounts[active] *= self.gamma
            done = replay.dones[current, workers].astype(bool)
            terminal[active] = done[active] * (1. - replay.timeouts[current[active], workers[active]])
            active &= ~done & (current != newest)
            if not active.any() or offset + 1 == self.horizon:
                break
            current[active] = (current[active] + 1) % stop
        return ReplayBufferSamples(
            replay.to_torch(replay.observations[indices, workers]), replay.to_torch(replay.actions[indices, workers]),
            replay.to_torch(replay.next_observations[current, workers]), replay.to_torch(terminal[:, None]),
            replay.to_torch(returns[:, None]), replay.to_torch(discounts[:, None]))

    def sample(self, batch_size, env=None):
        if env is not None:
            raise ValueError("Expected the parent's original unnormalized observation and reward interface")
        replay = self.original
        size = replay.buffer_size if replay.full else replay.pos
        indices = self.rng.integers(size, size=batch_size)
        workers = self.rng.integers(replay.n_envs, size=batch_size)
        start = 0
        for key, fraction in (("empty_success", .10), ("practice_success", .10), ("empty_lift", .15)):
            pool = self.pools[key]
            if len(pool):
                count = int(batch_size * fraction)
                chosen = pool[self.rng.integers(len(pool), size=count)]
                indices[start:start + count], workers[start:start + count] = chosen.T
                start += count
        return self.transitions(indices, workers)


def train(args):
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    env = TeacherTrainingPhysics(config=load_config(), reward_variant="improved")
    try:
        donor, state = parent_checkpoint(args.parent, env, False)
        model = SAC.load(args.parent.parent / "policy.zip", device=resolve_policy_device(args.device))
        check_policy_interface(model, env)
        require_learned_actions(model)
        if state["steps"] != model.num_timesteps or state["updates"] != model._n_updates:
            raise ValueError("Parent training counters differ from the sealed policy")
        model.load_replay_buffer(args.parent.parent / "replay.pkl")
        replay = model.replay_buffer
        pools, counts = episode_pools(args.parent.resolve().parents[2], replay, donor["parent_steps"], state["steps"])
        sampler = RewardReplay(replay, pools, args.seed, model.gamma)
        model.set_random_seed(args.seed)
        model.learning_rate = .00003
        model.lr_schedule = FloatSchedule(model.learning_rate)
        model.set_logger(configure(format_strings=[]))
        effective = {"method": "SAC Bellman updates on the teacher's own reward replay", "controller": "bounded",
                     "reward_variant": "improved", "smoke": False, "device": args.device, "seed": args.seed,
                     "updates": args.updates, "learning_rate": model.learning_rate, "n_step_return": sampler.horizon,
                     "development_first_seed": args.development_seed}
        write_json(run / "run_config.json", {"config": donor["config"], "effective": effective,
                   "interface": env.interface_spec(), "interface_signature": env.interface_signature, "simulation_only": True,
                   "parent_steps": state["steps"], "parent_updates": state["updates"], "new_training_environment_steps": 0,
                   "demonstrations": 0, "supervised_updates": 0, "parent_manifest": str(args.parent.resolve()),
                   "parent_sha256": state["sha256"], "matched_episodes": counts,
                   "matched_transitions": {k: len(v) for k, v in pools.items()},
                   "sampling_fractions": {"empty_success": .10, "practice_success": .10, "empty_lift": .15,
                                          "uniform": .65}, "validation_environment": "same bounded task, accelerated physics"})
        completed = 0
        best = None
        for budget in args.updates:
            model.replay_buffer = sampler
            try:
                model.train(gradient_steps=budget - completed, batch_size=256)
            finally:
                model.replay_buffer = replay
            completed = budget
            if model.num_timesteps != state["steps"] or model._n_updates != state["updates"] + completed:
                raise ValueError("Offline updates changed an environment counter or an optimizer count disagrees")
            directory = run / "checkpoints" / str(completed)
            directory.mkdir(parents=True)
            policy = directory / "policy.zip"
            model.save(policy)
            frozen = SAC.load(policy, device="cpu")
            require_learned_actions(frozen)
            digest = sha256(policy)
            print(f"SAC reward replay: {completed} additional updates, zero new training control steps", flush=True)
            report = assess(frozen, env, VALIDATION_START, 10, directory / "screening.json", digest)
            rank = (report["successes"], report["lifts"], report["grasps"], -report["mean_final_goal_distance_m"])
            if best is None or rank > best:
                best = rank
                shutil.copyfile(policy, run / "policy_best.zip")
            write_json(directory / "checkpoint.json", {"steps": state["steps"], "updates": model._n_updates,
                       "new_offline_updates": completed, "sha256": {"policy.zip": digest}})
        shutil.copyfile(policy, run / "policy_final.zip")
        if best[0] >= 8:
            output = run / f"development_{args.development_seed}.json"
            subprocess.run([sys.executable, "-m", "edl_advanced.evaluate", "--run-dir", str(run), "--model", "best",
                            "--controller", "bounded", "--device", "cpu", "--episodes", "50", "--seed-start",
                            str(args.development_seed), "--output", str(output)], cwd=ROOT, check=True)
            record_if_met(output, run / "policy_best.zip", args.goal, args.development_seed)
        write_json(run / "metrics.json", {"parent_environment_steps": state["steps"], "new_environment_steps": 0,
                   "additional_sac_updates": completed, "best_screen_successes": best[0], "screen_episodes": 10,
                   "best_policy_sha256": sha256(run / "policy_best.zip")})
    finally:
        env.close()


if __name__ == "__main__":
    parser = replay_update_parser()
    args = parser.parse_args()
    validate_replay_update_args(parser, args)
    train(args)
