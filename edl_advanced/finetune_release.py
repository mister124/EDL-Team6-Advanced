"""CUDA-only cross-entropy policy search for the released side student."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import itertools
import shutil
from pathlib import Path

import torch
from stable_baselines3 import SAC

from .control_candidate import BoundedControlCandidate
from .env import ROOT
from .evaluate import check_policy_interface
from .side_grasp_evaluation import rollout

PARENT = ROOT / "runs/releases/side-grasp-yolo-20261212/student_256x224.zip"
DIGEST = "4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705"
LIMIT = .001
SPEED = .10


class ReleaseTrace:
    """Latch first sustained unloading after lift, including losses within a control frame."""
    def __init__(self):
        self.pending = self.release = None
        self.previous = None
        self.impact = self.last_speed = 0.
        self.landed = False

    def sample(self, state, task):
        h = max(0., state["clearance_m"])
        t = state["time_s"]
        speed = 0.
        if self.previous:
            last_t, last_h = self.previous
            if t > last_t:
                speed = max(0., (last_h - h) / (t - last_t))
        self.previous = t, h
        if not task["lifted_history"]:
            return
        floor = state["floor_contact"]
        if floor and not self.landed:
            self.landed = True
            self.impact = max(speed, self.last_speed)
        self.last_speed = speed
        if self.release is not None:
            return
        if state["both_jaws_loaded"]:
            self.pending = None
            return
        if self.pending is None:
            self.pending = (t, h, speed, task["entire_supporting_face_in_goal"], floor)
        if floor or not state["robot_contact"] or t - self.pending[0] >= .006 - 1e-9:
            self.release = self.pending

    def score(self, trial):
        event = self.release
        _, h, v, inside, supported = event or (None, None, 0., False, False)
        speed = max(v, self.impact)
        soft = bool(event and inside and h <= LIMIT and self.landed and speed <= SPEED)
        success = trial["success"] and soft
        # An eventual two-second hold cannot recover the bonus after a drop.
        reward = (5. * trial["side_lift"] + 10. * trial["loaded_carry"]
                  + 20. * trial["carried_into_goal"] + 24. * success + 40. * trial["physical_placement"] + 4. * trial["success"])
        if not event and trial["carried_into_goal"]:
            reward -= 25.
        if event:
            reward += (15. if inside else -20.) + 10. * (supported and inside and trial["physical_placement"])
            reward -= 50. * min(h / .010, 1.) + 25. * speed / (.18 + speed)
        return dict(release_m=h, supported=supported, release_inside=inside,
                    downward_m_s=v, landing_m_s=self.impact, soft_success=success, reward=reward)


class PlacementEnv(BoundedControlCandidate):
    def reset(self, **kwargs):
        self.trace = ReleaseTrace()
        return super().reset(**kwargs)

    def _observe_task(self, state):
        super()._observe_task(state)
        self.trace.sample(state, self.task_state)


def episode(env, model, seed):
    trial = rollout(env, model, seed)
    return {**trial, **env.trace.score(trial)}


def load_student(env):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required, CPU fallback disabled")
    if hashlib.sha256(PARENT.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected student checkpoint")
    model = SAC.load(PARENT, device="cuda")
    if model.device.type != "cuda" or not all(p.is_cuda for p in model.policy.parameters()):
        raise RuntimeError("Expected all policy parameters on CUDA")
    check_policy_interface(model, env)
    return model


@torch.no_grad()
def exploration_basis(env, model, seed, extra_seeds=()):
    # Whiten late actor features against earlier on-policy activity.
    early, late, last, grasp, transit = [], [], [], [], []
    for layout in [*range(seed, seed + 6), *extra_seeds]:
        obs, _ = env.reset(seed=layout)
        while True:
            x = torch.as_tensor(obs, device=model.device).unsqueeze(0)
            latent = model.actor.latent_pi(x)[0]
            before_grasp = not env.monitor.grasped
            if not env.monitor.lifted or env._state()["cube_xyz"][0] < .355:
                early.append(latent)
            elif env.task_state["entire_supporting_face_in_goal"]:
                late.append(latent)
            else:
                transit.append(latent)
            action, _ = model.predict(obs, deterministic=True)
            obs, _, done, truncated, _ = env.step(action)
            if before_grasp and env.monitor.grasped:
                grasp.extend(early[-3:])
            if env.trace.release:
                last.append(latent)
            if done or truncated or env.trace.release:
                break
    X = torch.stack(early).double()
    mu = torch.stack([torch.stack(a).mean(0) for a in (late, last)]).double()
    axes = torch.linalg.solve(X.T @ X + .1 * torch.eye(X.shape[1], device=X.device), mu.T)
    gram = mu @ axes
    basis = (axes @ torch.linalg.inv(gram + .01 * torch.diag(gram.diag()))).T
    on_grasp = torch.stack(grasp).double().mean(0)
    extra = torch.linalg.solve(mu.T @ mu + torch.eye(len(on_grasp), device=X.device), on_grasp)
    mid = torch.stack(transit).double().mean(0)
    cov = X.T @ X + 20 * mu.T @ mu + .1 * torch.eye(len(mid), device=X.device)
    transport = torch.linalg.solve(cov, mid)
    return torch.vstack([basis, extra / (extra @ on_grasp), transport / (transport @ mid)]).float()


class Search:
    def __init__(self, basis=None, seed=None, extra_seeds=()):
        self.env = PlacementEnv(reward_variant="improved")
        self.model = load_student(self.env)
        self.head = self.model.actor.mu[0]
        self.base = self.head.weight[[2, 3, 5]].detach().clone()
        self.basis = (exploration_basis(self.env, self.model, seed, extra_seeds) if basis is None
                      else torch.tensor(basis, device="cuda"))

    @torch.no_grad()
    def apply(self, theta):
        self.head.weight[[2, 3, 5]] = self.base + theta[:6].reshape(3, 2) @ self.basis[:2]
        self.head.weight[2] += theta[6] * self.basis[2]
        self.head.weight[3] += theta[7] * self.basis[2]
        self.head.weight[[2, 3, 5]] += theta[8:11, None] * self.basis[3]


def initialize(basis):
    global worker
    torch.set_num_threads(1)
    worker = Search(basis)


def evaluate(job):
    theta, seed = job
    worker.apply(torch.tensor(theta, device="cuda"))
    return episode(worker.env, worker.model, seed)


def summary(rows):
    releases = [r["release_m"] for r in rows if r["release_m"] is not None]
    return dict(episodes=len(rows), physical=sum(r["physical_placement"] for r in rows),
                side=sum(r["success"] for r in rows), soft=sum(r["soft_success"] for r in rows),
                releases=len(releases), above_1mm=sum(h > LIMIT for h in releases),
                mean_mm=1000 * sum(releases) / len(releases) if releases else None)


def goal_met(original, candidate):
    """Require complete low placement on the test batch and preserve side success."""
    return (len(candidate) >= 100 and len(original) == len(candidate)
            and all(r["physical_placement"] and r["release_m"] is not None
                    and r["release_m"] <= LIMIT for r in candidate)
            and sum(r["success"] for r in candidate) >= sum(r["success"] for r in original))


def train(args):
    initial = None
    if args.initial:
        initial = json.loads(args.initial.read_text())
        if initial["parent_sha256"] != DIGEST or len(initial["theta"]) not in (6, 8, 11):
            raise ValueError("Expected release search parameters from this student")
    basis_seed = initial.get("basis_seed", initial["seed"]) if initial else args.seed
    extra_seeds = args.feature_seeds or (initial or {}).get("feature_seeds", [])
    search = Search(seed=basis_seed, extra_seeds=extra_seeds)
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    with (output / "source.py").open("xb") as source:
        source.write(Path(__file__).read_bytes())
    spec = dict(until_placed=args.until_placed, method="Cross-entropy policy search, full episodes", parent_sha256=DIGEST,
                basis_seed=basis_seed, feature_seeds=extra_seeds, initial=initial, gpu=torch.cuda.get_device_name(), seed=args.seed, generations=args.generations,
                practice_seeds=args.practice_seeds, layouts=args.layouts, population=args.population, eval_count=args.eval_count, clearance_m=LIMIT,
                speed_m_s=SPEED, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (output / "config.json").write_text(json.dumps(spec, indent=2))
    print(spec, flush=True)
    rng = torch.Generator(device="cuda").manual_seed(args.seed)
    mean = torch.zeros(11, device="cuda")
    std = torch.tensor([.55, .6, .4, .5, .35, .85, .12, .05, .3, .3, .25], device="cuda")
    if initial:
        std[:6] = .095
        if len(initial["theta"]) >= 8:
            std *= .5
    scale = std.clone()
    with ProcessPoolExecutor(args.workers, initializer=initialize,
                             initargs=(search.basis.tolist(),)) as pool:
        def batch(stage, population, seeds):
            jobs = [(p, seed) for p in population.tolist() for seed in seeds]
            rows = list(pool.map(evaluate, jobs))
            with (output / "episodes.jsonl").open("a") as log:
                for (p, _), row in zip(jobs, rows):
                    logged = row
                    if args.until_placed and isinstance(stage, int):
                        logged = {k: v for k, v in row.items() if k not in ("phases", "sim_visibility_gaps")}
                    print(json.dumps(dict(stage=stage, theta=p, **logged)), file=log)
            return rows

        validation = range(32980000, 32980000 + args.eval_count)
        baseline = batch("original", mean[None], validation)
        if initial:
            params = torch.tensor(initial["theta"], device="cuda")
            mean[:len(params)] = params
        best = (-1, -1, -float("inf"))
        champion = mean.clone()
        target = None
        improved_at = 0
        steps = itertools.count() if args.until_placed else range(args.generations)
        for step in steps:
            if args.until_placed and ((output / "STOP").exists() or shutil.disk_usage(output).free < 5 * 1024**3):
                print("STOP requested or low disk space", flush=True)
                if best[0] < 0:
                    return
                break
            if args.until_placed and step and step % args.generations == 0:
                mean = best_params.clone()
                std = scale.clone()
            pop = mean + std * torch.randn(args.population, 11, generator=rng, device="cuda")
            pop[0], pop[1] = champion, mean
            pop[-2:] = champion + .65 * scale * torch.randn(2, 11, generator=rng, device="cuda")
            start = args.seed + (step * args.layouts) % (31000000 - args.seed - args.layouts)
            seeds = list(range(start, start + args.layouts))
            if args.practice_seeds:
                for j in range(min(2, len(args.practice_seeds))):
                    seeds.append(args.practice_seeds[(step * 2 + j) % len(args.practice_seeds)])
            rows = batch(step, pop, seeds)
            scores = torch.tensor([r["reward"] for r in rows], device="cuda")
            scores = scores.reshape(args.population, len(seeds))
            scores = .65 * scores.mean(1) + .35 * scores.amin(1)
            elite = pop[scores.topk(args.population // 4).indices]
            mean = .25 * mean + .75 * elite.mean(0)
            std = torch.maximum(.45 * std + .55 * elite.std(0), .12 * scale)
            champion = elite[0].clone()
            print(step, "risk-adjusted return", scores.max().item(), champion.tolist(), flush=True)
            if step % 4 == 3 or step == args.generations - 1:
                check_seeds = list(range(31000000, 31000004)) + args.practice_seeds
                n = len(check_seeds)
                checks = batch(f"dev-{step}", torch.stack([champion, mean]), check_seeds)
                for i, params in enumerate((champion, mean)):
                    group = checks[n*i:n*i+n]
                    score = (sum(r["physical_placement"] and r["release_m"] is not None
                                 and r["release_m"] <= LIMIT for r in group),
                             sum(r["physical_placement"] for r in group), sum(r["reward"] for r in group) / n)
                    search.apply(params)
                    search.model.release_finetuning = dict(spec, step=step, theta=params.tolist())
                    path = output / f"candidate-{step}-{i}.zip"
                    search.model.save(path)
                    path.with_suffix(".json").write_text(json.dumps(search.model.release_finetuning, indent=2))
                    if score <= best:
                        continue
                    best = score
                    improved_at = step
                    print("best", path, best, flush=True)
                    best_params = params.clone()
                    best_path = path
                (output / "best.txt").write_text(best_path.name)
                champion = best_params.clone()
                if args.until_placed:
                    # Use independent samples for confirmation. Each checkpoint is frozen
                    # before any confirmation seeds are evaluated.
                    if step % args.generations == args.generations - 1:
                        first = 40000000 + step * args.eval_count
                        seeds = range(first, first + args.eval_count)
                        trial = batch(f"confirm-{step}", champion[None], seeds)
                        original = batch(f"reference-{step}", torch.zeros_like(champion)[None], seeds)
                        result = dict(checkpoint=best_path.name, first=first, original=summary(original),
                                      candidate=summary(trial), passed=goal_met(original, trial))
                        (output / f"confirmation-{step}.json").write_text(json.dumps(result, indent=2))
                        print("confirmation", result, flush=True)
                        if result["passed"]:
                            target = result
                            break
                        if step - improved_at >= 10 * args.generations:
                            print("No improvement across 10 blocks, retaining best candidate", flush=True)
                            break
                elif all(r["soft_success"] for r in checks[:n]) or all(r["soft_success"] for r in checks[n:]):
                    break
        candidate = batch("candidate", best_params[None], validation)
        report = dict(confirmation=target, checkpoint=best_path.name, sha256=hashlib.sha256(best_path.read_bytes()).hexdigest(),
                      original=summary(baseline), candidate=summary(candidate))
        (output / "comparison.json").write_text(json.dumps(report, indent=2))
        print(report, flush=True)


def parser():
    p = argparse.ArgumentParser()
    p.add_argument("--until-placed", action="store_true",
                   help="Continue across generations until a fresh 100+ episode confirmation passes")
    p.add_argument("--initial", type=Path)
    p.add_argument("--feature-seeds", type=int, nargs="+", default=[])
    p.add_argument("--practice-seeds", type=int, nargs="+", default=[])
    p.add_argument("--layouts", type=int, default=2)
    p.add_argument("--run-name", required=True)
    p.add_argument("--seed", type=int, default=15000000)
    p.add_argument("--generations", type=int, default=60)
    p.add_argument("--population", type=int, default=12)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--eval-count", type=int, default=12)
    p.add_argument("--dry-run", action="store_true")
    return p


if __name__ == "__main__":
    args = parser().parse_args()
    if args.until_placed and (args.eval_count < 100 or args.generations % 4):
        raise ValueError("Use at least 100 confirmation layouts and blocks divisible by four")
    if args.population < 8 or min(args.layouts, args.generations, args.workers, args.eval_count) < 1:
        raise ValueError("Need population >= 8 and positive counts")
    if args.seed < 0 or args.seed + max(6, args.generations * args.layouts) >= 31000000:
        raise ValueError("Training seeds must precede validation")
    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        raise ValueError("Expected a run name")
    args.output = ROOT / "runs" / args.run_name
    if not args.dry_run:
        train(args)
