"""Paired CUDA validation of a frozen release candidate on new simulation layouts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
from statistics import mean

import torch
from stable_baselines3 import SAC

from .evaluate import check_policy_interface
from .finetune_release import DIGEST, LIMIT, PlacementEnv, episode, load_student, summary


def initialize(path, digest):
    global env, original, candidate
    torch.set_num_threads(1)
    env = PlacementEnv(reward_variant="improved")
    original = load_student(env)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Candidate changed")
    candidate = SAC.load(path, device="cuda")
    check_policy_interface(candidate, env)
    if not all(t.is_cuda and torch.isfinite(t).all() for t in candidate.policy.parameters()):
        raise RuntimeError("Expected a finite CUDA policy")
    if candidate.release_finetuning["parent_sha256"] != DIGEST:
        raise ValueError("Unexpected parent")
    if candidate.imitation_training != original.imitation_training:
        raise ValueError("Missing original distillation provenance")
    params = candidate.policy.state_dict()
    for name, tensor in original.policy.state_dict().items():
        if name == "actor.mu.0.weight":
            if not torch.equal(tensor[[0, 1, 4]], params[name][[0, 1, 4]]):
                raise ValueError("Unexpected movement changes")
        elif not torch.equal(tensor, params[name]):
            raise ValueError(f"Unexpected change in {name}")


def compare(seed):
    return episode(env, original, seed), episode(env, candidate, seed)


def metrics(rows):
    events = [r for r in rows if r["release_m"] is not None]
    return dict(**summary(rows), supported=sum(r["supported"] for r in rows),
                worst_mm=max((1000*r["release_m"] for r in events), default=None),
                low_placement=sum(r["physical_placement"] and r["release_m"] <= LIMIT for r in events),
                mean_landing_m_s=mean(r["landing_m_s"] for r in events) if events else None)


def validate(args):
    path = args.candidate.resolve(strict=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    args.output.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(args.workers, initializer=initialize, initargs=(path, digest)) as pool:
        pairs = list(pool.map(compare, range(args.first, args.first + args.count)))
    report = dict(candidate_path=str(path), sha256=digest, original_sha256=DIGEST,
                  first=args.first, original=metrics([a for a, _ in pairs]),
                  candidate=metrics([b for _, b in pairs]))
    (args.output / "paired.json").write_text(json.dumps(pairs, indent=2))
    (args.output / "comparison.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("candidate", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--first", type=int, default=34500000)
    p.add_argument("--count", type=int, default=32)
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    if args.first < 34000000 or min(args.count, args.workers) < 1:
        p.error("Use new layouts >= 34000000 and positive counts")
    validate(args)
