"""Reward-only episodic policy search on physical grasp, transport and release tasks."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import pickle

import numpy as np

from .env import ROOT
from .task import GOAL_XY
from .teacher_carry_states import build_bank, load_bank
from .teacher_revisit import restore_physics
from .teacher_skill_trials import (SearchActor, actor_description, carry_seeds, carry_trial, grasp_trial,
                                  practice_environment, search_spread)
from .train import snapshot_sources
from .train_teacher import parent_checkpoint, sha256, write_json
from scripts.run_experiment import release_search_parser, validate_release_search_args


_worker_env = None
_worker_description = None
_worker_parent = None
_worker_carried = None


def eligible_seeds(env, start, count):
    selected = []
    for seed in range(start, start + 100 * count):
        _, info = env.reset(seed=seed)
        raw = env.unwrapped
        if (info["curriculum_start"] == "loaded" and raw.task_state["entire_supporting_face_in_goal"]
                and np.linalg.norm(raw.data.geom_xpos[raw.cube, :2] - GOAL_XY) < .009):
            selected.append(seed)
            if len(selected) == count:
                return selected
    raise RuntimeError("Insufficient physically loaded release starts")


def apply_policy(env, parameters, seed, carried=None):
    raw = env.unwrapped
    if carried is None:
        _, initial = env.reset(seed=seed)
        if initial["curriculum_start"] != "loaded":
            raise ValueError("Expected a physically loaded release start")
    else:
        restore_physics(raw, carried[seed]["ready"])
        env = raw
    if (not raw.monitor.lifted or not raw.task_state["entire_supporting_face_in_goal"]
            or not raw._state()["both_jaws_loaded"] or raw.monitor.hold_elapsed_s != 0.):
        raise ValueError("Expected a physically loaded practice start over the goal")
    action = np.tanh(parameters).astype(np.float32)
    best_hold = best_quality = 0.
    for steps in range(1, 129):
        _, _, terminated, truncated, info = env.step(action)
        state = raw._state()
        best_hold = max(best_hold, info["hold_elapsed_s"])
        low, high = raw.control["gripper_range_rad"]
        opened = np.clip((state["joint_positions"][-1] - low) / (high - low), 0., 1.)
        supported = raw.task_state["entire_supporting_face_in_goal"] and state["floor_contact"]
        if supported:
            best_quality = max(best_quality, float(opened) + float(not state["robot_contact"]))
        if terminated or truncated:
            break
    distance = float(np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY))
    # Only realized physical outcomes rank sampled policy parameters.
    score = 100. * info["is_success"] + 12. * min(best_hold, 2.) + 3. * best_quality - 30. * distance - .012 * steps
    return {"seed": seed, "score": float(score), "steps": steps, "success": info["is_success"],
            "best_hold_s": best_hold, "final_goal_distance_m": distance,
            "termination_reason": info["termination_reason"] or "practice_search_cutoff"}


def start_worker(description, parent_policy, expected_hash, bank_path=None):
    global _worker_env, _worker_description, _worker_parent, _worker_carried
    _worker_description = description
    _worker_env = practice_environment(description["stage"])
    _worker_carried = None
    _worker_parent = None
    if bank_path is not None:
        _worker_carried = load_bank(bank_path, description["post_carry_bank_sha256"])
    if parent_policy is not None:
        import torch
        from stable_baselines3 import SAC
        from .evaluate import check_policy_interface
        from .policy_review import require_learned_actions

        if sha256(parent_policy) != expected_hash:
            raise ValueError("Grasp policy parent changed")
        torch.set_num_threads(1)
        _worker_parent = SAC.load(parent_policy, device="cpu")
        require_learned_actions(_worker_parent)
        check_policy_interface(_worker_parent, _worker_env.unwrapped)


def score_candidate(job):
    parameters, seeds = job
    stage = _worker_description["stage"]
    if stage == "release":
        rows = [apply_policy(_worker_env, parameters, seed, _worker_carried) for seed in seeds]
    else:
        actor = SearchActor(_worker_description, parameters, _worker_parent)
        if stage == "carry":
            dwell = _worker_description.get("transport_reward") == "dwell"
            rows = [carry_trial(_worker_env, actor, seed, dwell=dwell) for seed in seeds]
        else:
            rows = [grasp_trial(_worker_env, actor, seed) for seed in seeds]
    return {"parameters": parameters.tolist(), "trials": rows, "successes": sum(r["success"] for r in rows),
            "mean_score": float(np.mean([r["score"] for r in rows])), "steps": sum(r["steps"] for r in rows)}


def search(args):
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    stage = args.stage
    env = practice_environment(stage)
    parent_policy = parent_hash = None
    dwell = args.transport_reward == "dwell"
    nearby = None
    bank_path = arrival_record = None
    try:
        if stage == "grasp":
            _, state = parent_checkpoint(args.parent, env.unwrapped, False)
            parent_policy = args.parent.resolve().parent / "policy.zip"
            parent_hash = state["sha256"]["policy.zip"]
            training = list(range(8900000, 8900048))
            validation = list(range(9000000, 9000012))
            heldout = list(range(9100000, 9100030))
        elif args.after_carry:
            batches = (("training", 18100000, 48), ("validation", 18200000, 12), ("heldout", 18300000, 30))
            bank, selected, arrival_record = build_bank(env, args.after_carry, batches)
            training, validation, heldout = (selected[k] for k in ("training", "validation", "heldout"))
            bank_path = run / "post_carry_states.pkl"
            with bank_path.open("xb") as stream:
                pickle.dump(bank, stream, protocol=pickle.HIGHEST_PROTOCOL)
        else:
            source = eligible_seeds if stage == "release" else carry_seeds
            first = 11100000 if dwell else 8300000 if stage == "release" else 8600000
            training = source(env, first, 48)
            validation = source(env, first + 100000, 12)
            heldout = source(env, first + 200000, 30)
            if dwell:
                nearby = carry_seeds(env, first + 25000, 32, (0., .025))
        description = actor_description(stage, env, training + (nearby or []))
        if dwell:
            description["transport_reward"] = "dwell"
        if bank_path:
            description["post_carry_bank_sha256"] = sha256(bank_path)
    finally:
        env.close()
    cases = 3 if stage == "release" else 4
    write_json(run / "protocol.json", {"method": "episodic cross-entropy policy search on scalar physical rewards",
               "policy": description, "parent_manifest": str(args.parent.resolve()) if args.parent else None,
               "parent_policy_sha256": parent_hash, "initialization": "zero feedback and randomized policy parameters",
               "demonstrations": 0, "supervised_updates": 0, "full_task_evaluation": False,
               "seed": args.seed, "training": training, "nearby_training": nearby, "validation": validation, "heldout": heldout,
               "post_carry_collection": arrival_record,
               "population": args.population, "generations": args.generations, "training_cases_per_candidate": cases})
    rng = np.random.default_rng(args.seed)
    spread, minimum_spread = search_spread(stage, args.transport_reward)
    mean = np.zeros_like(spread)
    covariance = np.diag(spread ** 2) if dwell else None
    best = None
    training_steps = 0
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn"), initializer=start_worker,
                             initargs=(description, parent_policy, parent_hash, bank_path)) as pool:
        for generation in range(1, args.generations + 1):
            seeds = rng.choice(training, cases, replace=False).tolist()
            if dwell:
                near_cases = 2 if generation <= args.generations // 3 else int(generation <= 2 * args.generations // 3)
                if near_cases:
                    seeds[:near_cases] = rng.choice(nearby, near_cases, replace=False).tolist()
                population = rng.multivariate_normal(mean, covariance, size=args.population)
            else:
                population = rng.normal(mean, spread, size=(args.population, mean.size))
            population[0] = mean
            if best is not None and stage != "release":
                population[1] = best["parameters"]
            results = list(pool.map(score_candidate, [(p, seeds) for p in population]))
            key = lambda r: (r["successes"], r["mean_score"])
            elite = sorted(results, key=key, reverse=True)[:max(2, args.population // 4)]
            train_params = np.array([r["parameters"] for r in elite])
            mean = .25 * mean + .75 * train_params.mean(axis=0)
            spread = np.maximum(minimum_spread, .25 * spread + .75 * train_params.std(axis=0))
            if dwell:
                # Correlated perturbations preserve useful combinations of feedback gains and biases.
                sample_cov = np.cov(train_params, rowvar=False, bias=True)
                covariance = .30 * covariance + .70 * (.8 * sample_cov + .2 * np.diag(np.diag(sample_cov)))
                covariance += np.diag(np.maximum(minimum_spread ** 2 - np.diag(covariance), 0.))
                spread = np.sqrt(np.diag(covariance))
            # Freeze the best sample and the updated search mean before validation.
            candidates = [np.asarray(elite[0]["parameters"]), mean]
            validated = list(pool.map(score_candidate, [(p, validation) for p in candidates]))
            selected = max(validated, key=key)
            if best is None or key(selected) > key(best):
                best = selected
            training_steps += sum(r["steps"] for r in results)
            write_json(run / f"generation_{generation:02d}.json", {"training": results, "validation": validated,
                       "cumulative_training_steps": training_steps, "next_mean": mean.tolist(),
                       "next_std": spread.tolist(), "next_covariance": covariance.tolist() if dwell else None})
            print(f"{stage.capitalize()} practice {generation}/{args.generations}: {selected['successes']}/{len(validation)} "
                  f"on validation, {training_steps} training steps", flush=True)
        frozen = run / "frozen.json"
        write_json(frozen, {"parameters": best["parameters"], "policy": description, "parent_policy_sha256": parent_hash,
                   "validation_successes": best["successes"], "validation_episodes": len(validation), "training_steps": training_steps})
        result = pool.submit(score_candidate, (np.asarray(best["parameters"]), heldout)).result()
        result.update(full_task_evaluation=False, practice_stage=stage,
                      frozen_sha256=sha256(frozen), training_steps=training_steps)
        write_json(run / f"{stage}_heldout.json", result)
        print(f"{stage.capitalize()} practice: {result['successes']}/{len(heldout)}", flush=True)


if __name__ == "__main__":
    parser = release_search_parser()
    args = parser.parse_args()
    validate_release_search_args(parser, args)
    search(args)
