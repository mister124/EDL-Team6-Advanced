"""Recover physical practice states from a teacher's own sealed, successful empty-start episodes."""

import csv
from pathlib import Path

import numpy as np

from .teacher_revisit import RevisitTeacherStates, archived_progress_environment


def empty_successes(rows, replay, worker, first, last):
    """Map a worker's monitor to the retained ring. Reject incomplete or mismatching returns."""
    origin = first // replay.n_envs
    end = last // replay.n_envs
    earliest = end - (replay.buffer_size if replay.full else replay.pos)
    successes = {}
    for episode, row in enumerate(rows, 1):
        length = int(row["l"])
        stop = origin + length
        if stop > end:
            break
        if (origin >= earliest and row["curriculum_start"] == "empty" and row["is_success"] == "True"
                and row["grasped"] == row["lifted"] == "True" and row["termination_reason"] == "success"):
            indices = (np.arange(origin, stop) - end + replay.pos) % replay.buffer_size
            rewards = replay.rewards[indices, worker]
            if (replay.dones[indices[-1], worker] and not replay.timeouts[indices[-1], worker]
                    and not replay.dones[indices[:-1], worker].any()
                    and abs(rewards.sum(dtype=float) - float(row["r"])) < .003):
                successes[episode] = indices
        origin = stop
    return successes


def verify_trajectory(curriculum, potential, replay, worker, indices, obs):
    visitor = RevisitTeacherStates(curriculum, potential)
    if not np.array_equal(obs, replay.observations[indices[0], worker]):
        raise ValueError("Original empty-reset observation could not be reproduced")
    maximum_reward_error = 0.
    for step, idx in enumerate(indices, 1):
        # SB3 stores the normalized action. Repeat the original unscale operation, including float32 rounding.
        action = curriculum.action_space.low + .5 * (replay.actions[idx, worker] + 1.) * (
            curriculum.action_space.high - curriculum.action_space.low)
        next_obs, reward, done, truncated, info = visitor.step(action)
        maximum_reward_error = max(maximum_reward_error, abs(float(reward) - float(replay.rewards[idx, worker])))
        if (not np.array_equal(next_obs, replay.next_observations[idx, worker])
                or maximum_reward_error > .0001 or bool(done or truncated) != (step == len(indices))):
            raise ValueError(f"Physics, reward or termination diverged at recorded action {step}")
    if not (info["is_success"] and info["grasped"] and info["lifted"] and info["termination_reason"] == "success"
            and info["hold_elapsed_s"] >= 2. - 1e-9 and info["elapsed_s"] <= 30. + 1e-9):
        raise ValueError("Replay did not reproduce a complete physical placement")
    return visitor.get_practice_pool()["pool"], {"steps": step, "hold_s": info["hold_elapsed_s"],
            "elapsed_s": info["elapsed_s"], "max_reward_error": maximum_reward_error, "max_observation_error": 0.}


def recover_empty_successes(manifest, snapshot, state, replay, reward_source):
    parent = Path(manifest).resolve().parents[2]
    rng = np.random.default_rng(snapshot["effective"]["seed"])
    pool = {name: [] for name in RevisitTeacherStates.categories}
    seen = dict.fromkeys(pool, 0)
    accepted, excluded = [], []
    for worker in range(replay.n_envs):
        with (parent / f"worker_{worker}.monitor.csv").open(encoding="utf-8") as stream:
            next(stream)
            chosen = empty_successes(csv.DictReader(stream), replay, worker, snapshot["parent_steps"], state["steps"])
        if not chosen:
            continue
        # Replay only needs the donor's reset RNG. Dynamics consume no random draws between resets.
        wrapper = archived_progress_environment(reward_source, snapshot["config"])
        curriculum = wrapper.env
        try:
            for episode in range(1, max(chosen) + 1):
                obs, info = curriculum.reset(seed=snapshot["effective"]["seed"] + worker if episode == 1 else None)
                if episode not in chosen:
                    continue
                record = {"worker": worker, "monitor_episode": episode}
                try:
                    if info["curriculum_start"] != "empty":
                        raise ValueError("Donor reset did not reproduce an empty start")
                    saved, evidence = verify_trajectory(curriculum, wrapper.reward_potential, replay, worker,
                                                        chosen[episode], obs)
                except ValueError as exc:
                    excluded.append(dict(record, reason=str(exc)))
                    continue
                accepted.append(dict(record, **evidence, counts={k: len(v) for k, v in saved.items()}))
                for name, poses in saved.items():
                    for pose in poses:
                        seen[name] += 1
                        if len(pool[name]) < RevisitTeacherStates.capacity_per_category:
                            pool[name].append(pose)
                        else:
                            index = int(rng.integers(seen[name]))
                            if index < len(pool[name]):
                                pool[name][index] = pose
        finally:
            wrapper.close()
    evidence = {"donor_manifest": str(Path(manifest).resolve()), "donor_replay_sha256": state["sha256"]["replay.pkl"],
                "accepted": accepted, "excluded": excluded, "counts": {k: len(v) for k, v in pool.items()},
                "action_targets": 0}
    return {"pool": pool, "seen": seen}, evidence
