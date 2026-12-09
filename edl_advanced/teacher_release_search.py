"""Reward-only episodic policy search on force-closed release practice starts."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np

from .env import ROOT, load_config
from .task import GOAL_XY
from .teacher_curriculum import TeacherCurriculum
from .train import snapshot_sources
from .train_teacher import sha256, write_json
from scripts.run_experiment import release_search_parser, validate_release_search_args


_worker_env = None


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


def apply_policy(env, parameters, seed):
    _, initial = env.reset(seed=seed)
    raw = env.unwrapped
    if (initial["curriculum_start"] != "loaded" or not initial["lifted"]
            or not raw.task_state["entire_supporting_face_in_goal"] or not raw._state()["both_jaws_loaded"]):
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


def start_worker():
    global _worker_env
    _worker_env = TeacherCurriculum(load_config(), "contact")


def score_candidate(job):
    parameters, seeds = job
    rows = [apply_policy(_worker_env, parameters, seed) for seed in seeds]
    return {"parameters": parameters.tolist(), "trials": rows, "successes": sum(r["success"] for r in rows),
            "mean_score": float(np.mean([r["score"] for r in rows])), "steps": sum(r["steps"] for r in rows)}


def search(args):
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    env = TeacherCurriculum(load_config(), "contact")
    try:
        training = eligible_seeds(env, 8300000, 48)
        validation = eligible_seeds(env, 8400000, 12)
        heldout = eligible_seeds(env, 8500000, 30)
    finally:
        env.close()
    write_json(run / "protocol.json", {"method": "episodic cross-entropy policy search on physical release rewards",
               "policy": "tanh of six shared learned biases", "initialization": "zero means and isotropic random noise",
               "demonstrations": 0, "supervised_updates": 0, "full_task_evaluation": False,
               "seed": args.seed, "training": training, "validation": validation, "heldout": heldout,
               "population": args.population, "generations": args.generations, "training_cases_per_candidate": 3})
    rng = np.random.default_rng(args.seed)
    mean = np.zeros(6)
    spread = np.full(6, 1.8)
    best = None
    training_steps = 0
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn"), initializer=start_worker) as pool:
        for generation in range(1, args.generations + 1):
            seeds = rng.choice(training, 3, replace=False).tolist()
            population = rng.normal(mean, spread, size=(args.population, 6))
            population[0] = mean
            results = list(pool.map(score_candidate, [(p, seeds) for p in population]))
            key = lambda r: (r["successes"], r["mean_score"])
            elite = sorted(results, key=key, reverse=True)[:max(2, args.population // 4)]
            train_params = np.array([r["parameters"] for r in elite])
            mean = .25 * mean + .75 * train_params.mean(axis=0)
            spread = np.maximum(.18, .25 * spread + .75 * train_params.std(axis=0))
            # Freeze the best sample and the updated search mean before validation.
            candidates = [np.asarray(elite[0]["parameters"]), mean]
            validated = list(pool.map(score_candidate, [(p, validation) for p in candidates]))
            selected = max(validated, key=key)
            if best is None or key(selected) > key(best):
                best = selected
            training_steps += sum(r["steps"] for r in results)
            write_json(run / f"generation_{generation:02d}.json", {"training": results, "validation": validated,
                       "cumulative_training_steps": training_steps, "next_mean": mean.tolist(),
                       "next_std": spread.tolist()})
            print(f"Release practice {generation}/{args.generations}: {selected['successes']}/{len(validation)} "
                  f"on validation, {training_steps} training steps", flush=True)
        frozen = run / "frozen.json"
        write_json(frozen, {"parameters": best["parameters"], "validation_successes": best["successes"],
                   "validation_episodes": len(validation), "training_steps": training_steps})
        result = pool.submit(score_candidate, (np.asarray(best["parameters"]), heldout)).result()
        result.update(full_task_evaluation=False, start="physically force-closed above goal",
                      frozen_sha256=sha256(frozen), training_steps=training_steps)
        write_json(run / "release_heldout.json", result)
        print(f"Loaded release practice: {result['successes']}/{len(heldout)}", flush=True)


if __name__ == "__main__":
    parser = release_search_parser()
    args = parser.parse_args()
    validate_release_search_args(parser, args)
    search(args)
