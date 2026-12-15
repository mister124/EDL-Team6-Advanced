"""Score the same frozen teacher and empty starts under both landing criteria."""

import secrets

import torch

from . import setdown_evaluation as baseline
from .face_landing import FACE_RULES, FaceEvaluation
from .train_teacher import sha256, write_json


PROTOCOL = {**baseline.PROTOCOL_SETDOWN, "face_landing": FACE_RULES}


def init_evaluation(config):
    # The original trial runner owns a process-local environment and a single cached actor.
    torch.set_num_threads(1)
    baseline.evaluation_env = FaceEvaluation(config=config, reward_variant="improved")
    baseline.cached = None


def run_trial(job):
    legacy = baseline.run_trial(job)
    return baseline.evaluation_env.landing.report(legacy)


def summarize(rows, split):
    # Use the original completeness, unique seed and per-region gates on the conjunction.
    for row in rows:
        if row["success"] != row["safe_landing_success"] or (row["success"] and not row["legacy_success"]):
            raise ValueError("Inconsistent face landing and baseline outcomes")
    result = baseline.summarize(rows, split)
    for key in ("legacy_success", "three_point_release", "level_landing", "safe_landing_success"):
        result["counts"][key] = sum(r[key] for r in rows)
    result["legacy_success_rate"] = result["counts"]["legacy_success"] / len(rows) if rows else None
    result["safe_landing_rate"] = result["success_rate"]
    return result


def evaluate(pool, directory, digest, split, cases):
    policy = directory / "policy.zip"
    rows = list(pool.map(run_trial, [(policy, digest, seed, opts) for seed, opts in cases]))
    if [row["seed"] for row in rows] != [case[0] for case in cases] or sha256(policy) != digest:
        raise ValueError("Evaluation seed order or frozen policy changed")
    result = summarize(rows, split)
    write_json(directory / f"{split}.json", {**result, "policy_sha256": digest, "trials": rows})
    print(f"{directory.name} {split}: safe {result['successes']}/{len(rows)}, "
          f"legacy {result['counts']['legacy_success']}/{len(rows)}", flush=True)
    return result["passed"]


def assess(pool, directory, digest, smoke):
    if smoke:
        evaluate(pool, directory, digest, "smoke",
                 [(baseline.DEV_SEED, {}), baseline.grid_cases(baseline.DEV_SEED + 100, True)[0]])
        return False
    if not evaluate(pool, directory, digest, "development", baseline.grid_cases(baseline.DEV_SEED, False)):
        return False
    stress = (1 << 48) + secrets.randbits(46)
    ordinary = (1 << 49) + secrets.randbits(46)
    write_json(directory / "confirmation.json", {"policy_sha256": digest, "stress_seed": stress,
                                                "ordinary_seed": ordinary})
    if not evaluate(pool, directory, digest, "stress", baseline.grid_cases(stress, True)):
        return False
    return evaluate(pool, directory, digest, "ordinary", [(ordinary+i, {}) for i in range(baseline.STANDARD_N)])
