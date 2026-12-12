"""Reward-only search of the CEM06 gripper head. No execution-time action edits."""
import argparse
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
from stable_baselines3 import SAC

from edl_hardware.cube_pose_transition import ACQUIRE_DISTANCE_M, NEAR_BOARD_M, OPEN_RAD
from edl_hardware.held_cube_pose import GRIPPER_WINDOW_RAD
from .evaluate import check_policy_interface
from .finetune_release import ROOT, PlacementEnv, episode

PARENT = ROOT / "runs/release-cem06/candidate-27-1.zip"
SHA = "6d754c595f985e1452efcafd030c04813f94191008190b70a97c9211e77985a1"
OFFSET = np.array([-.00259878, .00414439, .00011615])


class ApproachEnv(PlacementEnv):
    def reset(self, **kwargs):
        self.early = self.early_target = False
        self.min_far_target = self.min_far_angle = .6
        self.first_target = None
        self.approach_min = .6
        return super().reset(**kwargs)

    def far(self, state, distance=ACQUIRE_DISTANCE_M):
        center = state["eef_xyz"] + self.data.site_xmat[self.eef].reshape(3, 3) @ OFFSET
        return (np.linalg.norm(center[:2] - state["cube_xyz"][:2]) > distance
                or abs(center[2] - self.board_z) > NEAR_BOARD_M)

    def _observe_task(self, state):
        if not self.physics_steps:
            self.board_z = float(state["cube_xyz"][2])
        if not self.monitor.grasped and self.far(state):
            angle = float(state["joint_positions"][-1])
            self.min_far_angle = min(self.min_far_angle, angle)
            self.early |= GRIPPER_WINDOW_RAD[0] <= angle <= GRIPPER_WINDOW_RAD[1]
        super()._observe_task(state)

    def _command(self, action):
        target = super()._command(action)
        if self.first_target is None:
            self.first_target = float(target[-1])
        if not self.monitor.grasped and self.far(self._state(), .04):
            self.approach_min = min(self.approach_min, float(target[-1]))
        if not self.monitor.grasped and self.far(self._state()):
            self.min_far_target = min(self.min_far_target, float(target[-1]))
            self.early_target |= float(target[-1]) <= GRIPPER_WINDOW_RAD[1]
        return target


def approach_cost(early, early_target, far_target, far_angle):
    return (100. * early + 60. * early_target +
            230. * (max(0., OPEN_RAD - far_target) + max(0., OPEN_RAD - far_angle)))


def setup():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    if hashlib.sha256(PARENT.read_bytes()).hexdigest() != SHA:
        raise ValueError("Expected CEM06 candidate 27-1")
    model = SAC.load(PARENT, device="cuda")
    env = ApproachEnv(reward_variant="improved")
    check_policy_interface(model, env)
    if not all(p.is_cuda for p in model.policy.parameters()):
        raise RuntimeError("CPU fallback disabled")
    return env, model


@torch.no_grad()
def directions(env, model):
    # Estimate policy exploration directions from hidden-state covariance.
    # The coefficients, including sign, are selected only by episode return.
    far, rest = [], []
    for seed in range(16700000, 16700010):
        obs, _ = env.reset(seed=seed)
        for _ in range(85):
            h = model.actor.latent_pi(torch.as_tensor(obs, device="cuda")[None])[0]
            (far if not env.monitor.grasped and env.far(env._state(), .04) else rest).append(h)
            action, _ = model.predict(obs, deterministic=True)
            obs, _, done, truncated, _ = env.step(action)
            if done or truncated:
                break
    X = torch.stack(rest).double()
    mu = torch.stack(far).double().mean(0)
    eye = torch.eye(len(mu), device="cuda")
    axes = []
    for ridge in (.1, 10.):
        axis = torch.linalg.solve(X.T @ X + ridge * eye, mu)
        axes.append(axis / (axis @ mu))
    return torch.stack(axes).float()


def initialize(basis):
    global env, model, base, axes
    torch.set_num_threads(1)
    env, model = setup()
    base = model.actor.mu[0].weight[5].detach().clone()
    axes = torch.tensor(basis, device="cuda")


@torch.no_grad()
def trial(job):
    params, seed = job
    model.actor.mu[0].weight[5] = base + torch.tensor(params, device="cuda") @ axes
    r = episode(env, model, seed)
    cost = approach_cost(env.early, env.early_target, env.min_far_target, env.min_far_angle)
    cost += 180. * max(0., .46 - env.approach_min)
    return dict(seed=seed, approach_min=env.approach_min, first=env.first_target, min_target=env.min_far_target,
                min_angle=env.min_far_angle, early=env.early, early_target=env.early_target,
                placed=r["physical_placement"], side=r["success"], release_m=r["release_m"],
                soft=r["soft_success"], reward=r["reward"] - cost)


def stats(rows):
    return dict(n=len(rows), **{key: sum(r[key] for r in rows)
                                for key in ("early", "early_target", "placed", "side", "soft")},
                open_far=sum(min(r["min_target"], r["min_angle"]) >= OPEN_RAD for r in rows),
                low=sum(r["placed"] and r["release_m"] is not None and r["release_m"] <= .001 for r in rows),
                mean_first_rad=float(np.mean([r["first"] for r in rows])))


@torch.no_grad()
def train(args):
    output = ROOT / "runs" / args.run_name
    output.mkdir(exist_ok=False)
    (output / "train_source.py").write_bytes(Path(__file__).read_bytes())
    env, model = setup()
    basis = directions(env, model)
    env.close()
    source = Path(__file__).read_bytes()
    (output / "source.py").write_bytes(source)
    gen = torch.Generator(device="cuda").manual_seed(16700000)
    avg = torch.zeros(2, device="cuda")
    std = torch.ones_like(avg) * 1.3
    best = -float("inf")
    with ProcessPoolExecutor(args.workers, initializer=initialize, initargs=(basis.tolist(),)) as pool:
        def batch(name, params, seeds):
            jobs = [(p, seed) for p in params.tolist() for seed in seeds]
            rows = list(pool.map(trial, jobs))
            with (output / "episodes.jsonl").open("a") as log:
                for (p, _), row in zip(jobs, rows):
                    print(json.dumps(dict(stage=name, theta=p, **row)), file=log)
            print(name, stats(rows), flush=True)
            return rows

        original = batch("original", avg[None], range(38000000, 38000000 + args.count))
        for step in range(args.generations):
            pop = avg + std * torch.randn(8, 2, generator=gen, device="cuda")
            pop[0] = avg
            rows = batch(step, pop, range(16800000 + 2*step, 16800002 + 2*step))
            scores = torch.tensor([r["reward"] for r in rows], device="cuda").reshape(8, 2).mean(1)
            elite = pop[scores.topk(3).indices]
            avg = elite.mean(0)
            std = elite.std(0).clamp(.12, 1.5)
            if step % 2 == 1 or step + 1 == args.generations:
                dev = batch(f"dev-{step}", avg[None], range(17100000, 17100016))
                score = sum(r["reward"] for r in dev)
                if score > best:
                    best, winner = score, avg.clone()
                    print("best", winner.tolist(), flush=True)
        model.actor.mu[0].weight[5] += winner @ basis
        model.approach_training = dict(method="CEM full episodes", parent_sha256=SHA,
                                       source_sha256=hashlib.sha256(source).hexdigest(),
                                       theta=winner.tolist(), generations=args.generations)
        model.save(output / "student.zip")
        candidate = batch("candidate", winner[None], range(38000000, 38000000 + args.count))
        report = dict(original=stats(original), candidate=stats(candidate),
                      sha256=hashlib.sha256((output / "student.zip").read_bytes()).hexdigest())
        (output / "comparison.json").write_text(json.dumps(report, indent=2))
        print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run-name", required=True)
    p.add_argument("--generations", type=int, default=6)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--count", type=int, default=50)
    args = p.parse_args()
    if not args.run_name.replace("-", "").isalnum() or min(args.generations, args.workers, args.count) < 1:
        p.error("Expected new run name and positive counts")
    train(args)
