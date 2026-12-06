"""Distill candidate 42 into a single ordinary PPO MLP, then train it on student-only task rewards."""

import argparse
from functools import partial
import json
from pathlib import Path
import shutil

import gymnasium as gym
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from stable_baselines3 import PPO, SAC
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from .env import ENVIRONMENT_VERSION
from .environment_factory import make_environment
from .evaluate import resolve_policy_device, verify_run_sources
from .evaluate_student import score
from .student_data import PLAN, TEACHER_SHA, collect, sha256, write_json


FIT_SEED = 742


class TrainingLayouts(gym.Wrapper):
    """Record and seed resets. Actions pass through the inherited step unchanged."""

    def __init__(self, config, index, stride):
        super().__init__(make_environment("bounded", config=config, reward_variant="improved"))
        self.next_seed = PLAN["rl_seed_start"] + index
        self.stride = stride
        self.used_poses = []

    def reset(self, *, seed=None, options=None):
        obs, info = self.env.reset(seed=self.next_seed, options=options)
        self.next_seed += self.stride
        self.used_poses.append(info["initial_cube_pose"])
        return obs, info


def read_examples(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    observations, actions, events, poses = [], [], [], []
    for shard in manifest["shards"]:
        path = directory / shard["file"]
        if sha256(path) != shard["sha256"]:
            raise ValueError(f"Demonstration shard hash mismatch: {path}")
        with np.load(path) as saved:
            x, y, lengths = saved["observations"], saved["targets"], saved["lengths"]
        start = 0
        interest = np.zeros(len(x), bool)
        for length in lengths:
            end = start + int(length)
            grip_change = np.abs(y[start:end, 5] - x[start:end, 24]) > .35
            # Copy additional frames around a commanded grip change into the training minibatches.
            changes = np.flatnonzero(grip_change) + start
            for offset in range(-3, 4):
                interest[np.clip(changes + offset, start, end - 1)] = True
            start = end
        if start != len(x) or len(x) != len(y):
            raise ValueError("Inconsistent trajectory lengths")
        observations.append(x)
        actions.append(y)
        events.append(interest)
        poses.extend(trial["initial_cube_pose"] for trial in shard["trials"])
    return np.concatenate(observations), np.concatenate(actions), np.concatenate(events), poses


def training_neighbours(x, teacher, rng, config):
    """Query the teacher on local pose perturbations of training observations only."""
    z = x.copy()
    noise = rng.uniform(.0004, .004, (len(z), 1))
    cube = (rng.normal(size=(len(z), 3)) * noise).astype(np.float32)
    hand = (rng.normal(size=(len(z), 3)) * noise).astype(np.float32)
    control = config["control"]
    span = np.subtract(control["eef_high_m"], control["eef_low_m"])
    z[:, 6:9] += 2 * hand / span
    z[:, 9:12] += cube / [.18, .18, .115]
    z[:, 12:15] += (cube - hand) / .25
    z[:, 15:17] -= cube[:, :2] / .25
    angle = np.arctan2(z[:, 17], z[:, 18]) + rng.normal(0, .12, len(z))
    z[:, 17], z[:, 18] = np.sin(angle), np.cos(angle)
    z[:, 19:25] += rng.normal(0, .035, (len(z), 6))
    np.clip(z, -1, 1, out=z)
    labels = np.concatenate([teacher.predict(batch, deterministic=True)[0] for batch in np.array_split(z, max(1, len(z) // 1024))])
    return z, labels


def fit_actor(model, examples, rng, updates, first_fit):
    x, y, events = (np.concatenate([item[i] for item in examples]) for i in range(3))
    device = model.device
    tx, ty = torch.from_numpy(x).to(device), torch.from_numpy(y).to(device)
    center, scale = tx.mean(0), tx.std(0).clamp_min(.025)
    tx = (tx - center) / scale
    net, head = model.policy.mlp_extractor.policy_net, model.policy.action_net
    first = net[0]
    if not first_fit:
        with torch.no_grad():
            first.bias.add_(first.weight @ center)
            first.weight.mul_(scale)
    params = [*net.parameters(), *head.parameters()]
    lr = .0009 if first_fit else .00045
    optimizer = torch.optim.Adam(params, lr=lr)
    active = np.flatnonzero(np.max(np.abs(y[:, :5]), axis=1) > .08)
    switches = np.flatnonzero(events)
    if not len(switches) or not len(active):
        raise ValueError("Missing grip transitions or arm movement in demonstration data")
    axis_weight = torch.tensor([1., 1., 1.4, .9, 1., 1.6], device=device)
    for update in range(updates):
        if update in (int(updates * .6), int(updates * .85)):
            optimizer.param_groups[0]["lr"] *= .35
        ids = np.concatenate((rng.integers(len(x), size=256), rng.choice(active, 128), rng.choice(switches, 128)))
        indices = torch.as_tensor(ids, dtype=torch.long, device=device)
        estimate = head(net(tx[indices]))
        loss = (axis_weight * F.smooth_l1_loss(estimate, ty[indices], beta=.07, reduction="none")).mean()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(params, 3.)
        optimizer.step()
    # Fold the affine normalization into the first learned layer for plain 26D inference.
    with torch.no_grad():
        sample = head(net(tx[:128]))
        first.weight.div_(scale)
        first.bias.sub_(first.weight @ center)
        raw_sample = head(net(torch.as_tensor(x[:128], device=device)))
        torch.testing.assert_close(sample, raw_sample, atol=2e-4, rtol=2e-4)
    return {"updates": updates, "labelled_examples_including_neighbours": len(x), "last_batch_loss": loss.item()}


def run_training(args):
    torch.set_num_threads(1)
    rng = np.random.default_rng(FIT_SEED)
    run, data = args.run_dir, args.dataset
    protocol = json.loads((data / "protocol.json").read_text(encoding="utf-8"))
    if protocol["plan"] != PLAN or protocol["teacher_sha256"] != TEACHER_SHA:
        raise ValueError("Unexpected demonstration protocol or teacher")
    teacher_dir = Path(protocol["teacher_dir"])
    archive = teacher_dir / "policy_first_lift.zip"
    if sha256(archive) != TEACHER_SHA:
        raise ValueError("Expected candidate 42's frozen SHA")
    verify_run_sources(data)
    device = resolve_policy_device(args.device)
    run.mkdir(parents=True)
    snapshot = json.loads((data / "run_config.json").read_text(encoding="utf-8"))
    config = snapshot["config"]
    snapshot["effective"] = {"controller": "bounded", "reward_variant": "improved", "method": "distillation, DAgger, PPO",
                             "seed": FIT_SEED, "device": str(device)}
    write_json(run / "run_config.json", snapshot)
    for name in ("source_sha256.json", "model_sha256.json"):
        shutil.copyfile(data / name, run / name)
    write_json(run / "protocol.json", {**protocol, "dataset": str(data.resolve()), "workers": args.workers,
               "fit_seed": FIT_SEED, "imitation_updates": [6500, 4500, 4500],
               "dagger_teacher_probabilities": [.25, .05], "ppo_rollouts_per_candidate": 4, "ppo_candidates": 3,
               "training_sources": {name: sha256(Path(__file__).with_name(name))
                                    for name in ("student_data.py", "train_student.py", "evaluate_student.py")}})
    teacher = SAC.load(archive, device="cpu")
    n_envs = min(args.workers, 4)
    setup = DummyVecEnv([partial(make_environment, "bounded", config=config, reward_variant="improved") for _ in range(n_envs)])
    model = PPO("MlpPolicy", setup, seed=FIT_SEED, device=device, n_steps=256, batch_size=256, n_epochs=5,
                learning_rate=1e-5, gamma=config["training"]["gamma"], clip_range=.12, ent_coef=0.,
                policy_kwargs={"net_arch": {"pi": [256, 256, 128], "vf": [128, 128]},
                               "activation_fn": nn.ReLU, "log_std_init": -3.8})
    model.environment_version, model.interface_signature = ENVIRONMENT_VERSION, setup.envs[0].interface_signature
    examples, seen, stages = [], [], []
    previous = None
    try:
        for index, (split, updates, mixture) in enumerate((("demonstrations", 6500, 1.), ("dagger_1", 4500, .25),
                                                           ("dagger_2", 4500, .05))):
            directory = data / split if index == 0 else run / split
            if index:
                collect(teacher_dir, directory, split, args.workers, previous, mixture)
            x, y, switch, poses = read_examples(directory)
            seen.extend(poses)
            examples.append((x, y, switch))
            z, labels = training_neighbours(x, teacher, rng, config)
            examples.append((z, labels, switch | (np.abs(labels[:, 5] - z[:, 24]) > .35)))
            print(f"Fitting {split}: {len(x)} new real-state labels, {updates} updates", flush=True)
            stage = fit_actor(model, examples, rng, updates, index == 0)
            previous = run / f"student_{split}.zip"
            model.save(previous)
            metric = score(run, previous, *PLAN["validation"], args.workers)
            write_json(run / f"validation_{split}.json", metric)
            seen.extend(row["initial_cube_pose"] for row in metric["trials"])
            stages.append({"split": split, **stage, "validation_successes": metric["successes"]})
            print(f"{split} validation: {metric['successes']}/{metric['episodes']} placements, {metric['lifts']} lifts", flush=True)
    finally:
        setup.close()
    del teacher, examples
    env = SubprocVecEnv([partial(TrainingLayouts, config, index, n_envs) for index in range(n_envs)], start_method="spawn")
    candidates = []
    try:
        model.set_env(env)
        before = torch.cat([p.detach().flatten() for p in [*model.policy.mlp_extractor.policy_net.parameters(),
                                                            *model.policy.action_net.parameters()]]).clone()
        for checkpoint in range(1, 4):
            model.learn(total_timesteps=n_envs * model.n_steps * 4, reset_num_timesteps=False)
            path = run / f"student_ppo_{model.num_timesteps}.zip"
            model.save(path)
            metric = score(run, path, *PLAN["validation"], args.workers)
            write_json(run / f"validation_ppo_{model.num_timesteps}.json", metric)
            after = torch.cat([p.detach().flatten() for p in [*model.policy.mlp_extractor.policy_net.parameters(),
                                                               *model.policy.action_net.parameters()]])
            delta = float(torch.linalg.vector_norm(after - before))
            optimizer_steps = int(model.policy.optimizer.state[model.policy.action_net.weight]["step"].item())
            if not delta > 0 or optimizer_steps <= 0:
                raise RuntimeError("Reward-based training did not update the actor")
            candidates.append({"file": path.name, "sha256": sha256(path), "rl_steps": model.num_timesteps,
                               "ppo_optimizer_steps": optimizer_steps, "actor_weight_change_l2": delta,
                               "successes": metric["successes"], "lifts": metric["lifts"], "mean_return": metric["mean_return"]})
            print(f"PPO {model.num_timesteps}: validation {metric['successes']}/{metric['episodes']}, {metric['lifts']} lifts", flush=True)
        for poses in env.get_attr("used_poses"):
            seen.extend(poses)
    finally:
        env.close()
    selected = max(candidates, key=lambda item: (item["successes"], item["lifts"], item["mean_return"]))
    write_json(run / "seen_poses.json", sorted({tuple(pose) for pose in seen}))
    write_json(run / "training.json", {"imitation": stages, "ppo": candidates, "selected": selected})
    write_json(run / "frozen.json", {**selected, "holdout": PLAN["holdout"], "selection": PLAN["selection"]})
    print(f"Frozen {selected['file']}, SHA256 {selected['sha256']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    run_training(args)


if __name__ == "__main__":
    main()
