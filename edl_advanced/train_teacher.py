"""Train a standard SAC teacher on online transitions and score it on the original full task."""

from functools import partial
import hashlib
import json
import os
from pathlib import Path
import pickle
import shutil
import time

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from .env import ENVIRONMENT_VERSION, ROOT, load_config
from .environment_factory import make_environment
from .evaluate import check_policy_interface, evaluate_model, resolve_policy_device, verify_run_sources
from .policy_review import require_learned_actions
from .teacher_curriculum import TeacherCurriculum
from .teacher_revisit import archived_progress_environment
from .teacher_stages import TeacherStageCurriculum
from .train import snapshot_sources
from scripts.run_experiment import teacher_parser, validate_teacher_args


METHOD = "online SAC, physical reward and reset curriculum"
VALIDATION_START = 970000
DEVELOPMENT_START = {"progress": 1980000, "contact": 2980000, "stages": 5980000}


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)


def training_worker(config, monitor_file, profile, reward_source=None, full_task_practice=False, balance_empty=False):
    keywords = ("is_success", "grasped", "lifted", "termination_reason", "curriculum_start")
    if reward_source is not None:
        env = archived_progress_environment(reward_source, config, full_task_practice, balance_empty)
    elif profile == "stages":
        env = TeacherStageCurriculum(config)
        keywords += env.milestones
    else:
        env = TeacherCurriculum(config, profile)
    return Monitor(env, str(monitor_file), info_keywords=keywords)


class Progress(BaseCallback):
    def __init__(self, run, budget, initial):
        super().__init__()
        self.run = run
        self.budget = budget
        self.initial = initial
        self.started = time.monotonic()
        self.last_report = initial

    def _on_step(self):
        if self.num_timesteps - self.last_report >= 1000:
            self.last_report = self.num_timesteps
            elapsed = time.monotonic() - self.started
            progress = {"pid": os.getpid(), "phase": "training", "timesteps": self.num_timesteps,
                        "requested_steps": self.budget,
                        "observed_steps_per_second": (self.num_timesteps - self.initial) / elapsed}
            tmp = self.run / "progress.tmp"
            tmp.write_text(json.dumps(progress), encoding="utf-8")
            tmp.replace(self.run / "progress.json")
            print(f"SAC teacher {self.num_timesteps}/{self.budget}", flush=True)
        return True


def parent_checkpoint(manifest, raw, smoke, *, same_training_sources=False):
    parent = manifest.resolve().parents[2]
    verify_run_sources(parent)
    snapshot = json.loads((parent / "run_config.json").read_text(encoding="utf-8"))
    effective = snapshot["effective"]
    if (effective.get("method") != METHOD or effective["smoke"] != smoke
            or snapshot.get("demonstrations") != 0 or snapshot.get("supervised_updates") != 0
            or snapshot["interface_signature"] != raw.interface_signature):
        raise ValueError("Expected a compatible reward-only teacher checkpoint with matching smoke/full mode")
    sources = json.loads((parent / "source_sha256.json").read_text(encoding="utf-8"))
    training_files = ["teacher_curriculum.py", "train_teacher.py"]
    if effective.get("profile") in ("contact", "stages"):
        training_files.append("teacher_physics.py")
    if effective.get("profile") == "stages":
        training_files.append("teacher_stages.py")
    if effective.get("revisit_states"):
        training_files.append("teacher_revisit.py")
        if effective.get("verify_successful_parent_resets"):
            training_files.append("teacher_success_replay.py")
        if sha256(parent / "revisit_reward_source.py") != snapshot["visited_state_curriculum"]["reward_source_sha256"]:
            raise ValueError("Archived donor reward hash mismatch")
    if effective.get("full_task_practice"):
        training_files += ["teacher_full_practice.py", "teacher_physics.py"]
    if effective.get("balance_empty"):
        training_files.append("teacher_pose_coverage.py")
    for filename in training_files:
        expected = sources[f"edl_advanced/{filename}"]
        if sha256(parent / "source_snapshot" / filename) != expected:
            raise ValueError(f"Archived teacher source hash mismatch: {filename}")
        if same_training_sources and sha256(Path(__file__).with_name(filename)) != expected:
            raise ValueError(f"Teacher training source changed: {filename}")
    state = json.loads(manifest.read_text(encoding="utf-8"))
    files = ["policy.zip", "replay.pkl"]
    if effective.get("revisit_states"):
        files.append("practice_pool.pkl")
    for name in files:
        if sha256(manifest.parent / name) != state["sha256"][name]:
            raise ValueError(f"Checkpoint hash mismatch: {name}")
    return snapshot, state


def restore_checkpoint(manifest, vector, raw, device, args, verified_parent=None):
    snapshot, state = verified_parent or parent_checkpoint(manifest, raw, args.smoke, same_training_sources=True)
    effective = snapshot["effective"]
    if effective["workers"] != args.workers or effective.get("profile", "progress") != args.profile:
        raise ValueError("Resume requires the same worker count and reward profile")
    if effective.get("revisit_states") and not args.revisit_states:
        raise ValueError("Resume the teacher with its visited-state practice pool")
    if effective.get("full_task_practice") and not args.full_task_practice:
        raise ValueError("Resume the teacher with its full-task reset curriculum")
    if effective.get("balance_empty") and not args.balance_empty:
        raise ValueError("Resume the teacher with its saved empty pose coverage")
    model = SAC.load(manifest.parent / "policy.zip", env=vector, device=device, force_reset=True)
    require_learned_actions(model)
    check_policy_interface(model, raw)
    model.load_replay_buffer(manifest.parent / "replay.pkl")
    if model.num_timesteps != state["steps"] or model._n_updates != state["updates"]:
        raise ValueError("Checkpoint counters do not match")
    if model.n_steps > 1:
        # Resuming starts new physical episodes. An n-step return must stop at the
        # last stored next observation of each interrupted worker and bootstrap there.
        replay = model.replay_buffer
        last = replay.pos - 1
        replay.timeouts[last, replay.dones[last] == 0] = 1.
    if effective.get("revisit_states"):
        with (manifest.parent / "practice_pool.pkl").open("rb") as stream:
            pools = pickle.load(stream)
        if len(pools) != vector.num_envs:
            raise ValueError("Expected one saved practice pool per training worker")
        for worker, pool in enumerate(pools):
            if effective.get("balance_empty") and "empty_pose_coverage" not in pool:
                raise ValueError("Missing empty pose coverage in a balanced teacher checkpoint")
            vector.env_method("set_practice_pool", pool, indices=worker)
    return model, snapshot, state


def prepare_visited_practice(run, manifest, raw, smoke, full_task_practice=False, balance_empty=False):
    parent = manifest.resolve().parents[2]
    donor = json.loads((parent / "run_config.json").read_text(encoding="utf-8"))
    continuing = bool(donor["effective"].get("revisit_states"))
    adopting_full = full_task_practice and not donor["effective"].get("full_task_practice")
    if adopting_full and not continuing:
        raise ValueError("The full-task curriculum needs a parent already practicing its own visited states")
    adopting_balance = balance_empty and not donor["effective"].get("balance_empty")
    if adopting_balance and not donor["effective"].get("full_task_practice"):
        raise ValueError("Balanced empty poses require a parent already training on the full-task curriculum")
    if adopting_balance and sha256(parent / "source_snapshot/teacher_physics.py") != sha256(Path(__file__).with_name("teacher_physics.py")):
        raise ValueError("Balancing reset poses must preserve the parent's training physics")
    verified = parent_checkpoint(manifest, raw, smoke,
                                 same_training_sources=continuing and not (adopting_full or adopting_balance))
    if donor["effective"].get("profile", "progress") != "progress":
        raise ValueError("Visited-state practice requires a progress-reward parent")
    # The first curriculum change retains the original reward implementation, all
    # networks, optimizers and replay. Later resumes also require exact trainer sources.
    if continuing:
        source = parent / "revisit_reward_source.py"
        expected = donor["visited_state_curriculum"]["reward_source_sha256"]
    else:
        source = parent / "source_snapshot/teacher_curriculum.py"
        expected = json.loads((parent / "source_sha256.json").read_text(encoding="utf-8"))["edl_advanced/teacher_curriculum.py"]
    destination = run / "revisit_reward_source.py"
    shutil.copyfile(source, destination)
    if sha256(destination) != expected:
        raise ValueError("Copied training reward differs from the donor's verified source")
    return destination, verified


def mean_layer(model):
    layer = model.actor.mu
    return layer[0] if isinstance(layer, torch.nn.Sequential) else layer


def assess(model, env, start, count, path, digest):
    scores = evaluate_model(model, env, range(start, start + count))
    scores.update(policy_sha256=digest, timesteps=int(model.num_timesteps), device="cpu",
                  grasps=sum(row["grasped"] for row in scores["trials"]),
                  lifts=sum(row["lifted"] for row in scores["trials"]))
    write_json(path, scores)
    print(f"{path.stem}: {scores['successes']}/{count} placements, {scores['lifts']} lifts, "
          f"{scores['grasps']} grasps", flush=True)
    return scores


def prepare_options(frozen, raw, seed):
    from .teacher_actor_network import combined_action, compile_layers, load_skills, read_json

    record = read_json(frozen)
    result = read_json(frozen.parent / "result.json")
    protocol = read_json(frozen.parent / "protocol.json")
    if (sha256(frozen) != result["frozen_sha256"] or record["training_steps"] != result["training_steps"]
            or record["training_steps"] < 1 or record["demonstrations"] != 0 or record["supervised_updates"] != 0
            or protocol["method"] != "policy gradient on counterfactual physical returns"
            or protocol["skills"] != record["skills"] or protocol["full_task_evaluation"]):
        raise ValueError("Expected the sealed reward-trained option policy")
    parent, actors = load_skills(record["skills"], raw)
    layers = compile_layers(parent, actors, record["gate"])
    rng = np.random.default_rng(seed)
    inputs = list(rng.uniform(-1., 1., (320, 26)).astype(np.float32))
    for i in range(1, record["rounds"] + 1):
        rows = read_json(frozen.parent / f"round_{i}_returns.json")
        inputs.extend(np.asarray(r["observation"], dtype=np.float32) for r in rows[::max(1, len(rows) // 60)])
    inputs = np.asarray(inputs)
    expected = np.asarray([combined_action(actors, record["gate"], obs) for obs in inputs])
    history = {"frozen": str(frozen.resolve()), "sha256": result["frozen_sha256"], "physical_steps": record["training_steps"],
               "skills": {k: {s: v[s] for s in ("directory", "sha256", "training_steps", "parent_manifest", "parent_sha256")}
                          for k, v in record["skills"].items()},
               "comparison_cases": len(inputs), "parent_sac_steps": parent.num_timesteps}
    return layers, inputs, expected, history


def train(run, args):
    torch.set_num_threads(1)
    config = load_config()
    device = resolve_policy_device(args.device)
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    raw = make_environment("bounded", config=config, reward_variant="improved")
    vector = None
    try:
        reward_source = verified_parent = None
        if args.revisit_states:
            reward_source, verified_parent = prepare_visited_practice(run, args.resume_from, raw, args.smoke,
                                                                    args.full_task_practice, args.balance_empty)
        workers = [partial(training_worker, config, run / f"worker_{i}.monitor.csv", args.profile, reward_source,
                           args.full_task_practice, args.balance_empty)
                   for i in range(args.workers)]
        vector = DummyVecEnv(workers) if len(workers) == 1 else SubprocVecEnv(workers, start_method="spawn")
        previous_attempts = 0
        prior_actor_steps = 0
        options_history = None
        restored_successes = None
        center_evidence = None
        warm_steps = 0
        if args.resume_from:
            model, parent, state = restore_checkpoint(args.resume_from, vector, raw, device, args, verified_parent)
            previous_attempts = state["development_attempts"]
            prior_actor_steps = parent.get("actor_prior_rl_steps", 0)
            options_history = parent.get("reward_trained_options")
            # The checkpoint has the networks, optimizers and replay. Start fresh episodes on new streams.
            model.set_random_seed(args.seed)
            if args.balance_empty and not parent["effective"].get("balance_empty"):
                from .teacher_pose_coverage import original_training_coverage
                coverage, episodes, wins = original_training_coverage(args.resume_from.resolve().parents[2],
                    model.replay_buffer, parent["parent_steps"], state["steps"])
                vector.env_method("set_empty_pose_coverage", coverage)
                write_json(run / "parent_empty_pose_coverage.json", {"source_replay_sha256": state["sha256"]["replay.pkl"],
                           "training_only": True, "action_targets": 0, "episodes": episodes, "successes": wins,
                           "coverage": coverage})
            if args.full_task_practice and not parent["effective"].get("full_task_practice"):
                from .teacher_full_practice import successful_reset_centers
                center_evidence = successful_reset_centers(args.resume_from.resolve().parents[2], model.replay_buffer,
                                                           parent["parent_steps"], state["steps"])
                centers = [[*entry["initial_xy_m"], entry["yaw_mod_quarter_turn_rad"]] for entry in center_evidence]
                for worker in range(vector.num_envs):
                    vector.env_method("initialize_empty_centers", centers, args.seed + worker, indices=worker)
                write_json(run / "parent_empty_start_centers.json", {"source_replay_sha256": state["sha256"]["replay.pkl"],
                           "training_only": True, "action_targets": 0, "rows": center_evidence})
            if args.revisit_states and not parent["effective"].get("revisit_states"):
                from .teacher_success_replay import recover_empty_successes
                pool, restored_successes = recover_empty_successes(args.resume_from, parent, state,
                                                                   model.replay_buffer, reward_source)
                write_json(run / "verified_empty_episodes.json", restored_successes)
                if restored_successes["accepted"]:
                    with (run / "initial_visited_pool.pkl").open("xb") as stream:
                        pickle.dump(pool, stream, protocol=pickle.HIGHEST_PROTOCOL)
                    for i in range(vector.num_envs):
                        vector.env_method("set_practice_pool", pool, indices=i)
        else:
            rollout_steps = 1 if args.smoke else 8
            physical = args.profile in ("contact", "stages")
            stages = args.profile == "stages"
            hidden = [256, 256]
            learning_rate = .00015 if physical else .0003
            learning_starts = 8 if args.smoke else 3000
            if args.init_options:
                layers, comparison, expected, options_history = prepare_options(args.init_options, raw, args.seed)
                hidden = {"pi": [len(row) for row in layers[:-1]], "qf": [256, 256]}
                learning_rate = .000012
                learning_starts = 0
                batch_steps = args.workers * rollout_steps
                warm_steps = min(2048, args.interval // 3) // batch_steps * batch_steps
            model = SAC("MlpPolicy", vector, learning_rate=learning_rate,
                        buffer_size=1000 if args.smoke else 240000,
                        learning_starts=learning_starts, batch_size=16 if args.smoke else 256,
                        gamma=config["training"]["gamma"], tau=.005, train_freq=rollout_steps,
                        gradient_steps=max(1, rollout_steps * args.workers // 2), ent_coef="auto_0.05",
                        use_sde=not stages, sde_sample_freq=8, n_steps=5 if stages else 1,
                        policy_kwargs={"net_arch": hidden, "log_std_init": -1.6 if physical else -3.},
                        device=device, seed=args.seed, verbose=0)
            if stages:
                with torch.no_grad():
                    model.actor.log_std.weight.zero_()
                    model.actor.log_std.bias.fill_(-2.8 if args.init_options else -.65)
            model.environment_version = ENVIRONMENT_VERSION
            model.interface_signature = raw.interface_signature
            if args.init_options:
                from .teacher_actor_network import install_layers
                install_layers(model, layers)
                actions, _ = model.predict(comparison, deterministic=True)
                error = float(np.max(abs(actions - expected)))
                if not np.isfinite(error) or error > .0001:
                    raise ValueError(f"Native actor differs from the learned option policy: {error}")
                options_history["max_initial_action_difference"] = error
                options_history["actor_rollout_warmup_steps"] = warm_steps
                prior_actor_steps = options_history["parent_sac_steps"]
            if args.init_actor_from:
                parent, state = parent_checkpoint(args.init_actor_from, raw, args.smoke)
                previous = SAC.load(args.init_actor_from.parent / "policy.zip", device="cpu")
                check_policy_interface(previous, raw)
                require_learned_actions(previous)
                if previous.num_timesteps != state["steps"] or previous._n_updates != state["updates"]:
                    raise ValueError("Actor parent counters do not match the sealed checkpoint")
                model.actor.latent_pi.load_state_dict(previous.actor.latent_pi.state_dict())
                layer = mean_layer(model)
                layer.load_state_dict(mean_layer(previous).state_dict())
                # Retrain saturated gSDE means under the new reward. This is one initialization
                # operation on every output, with no state-dependent action postprocessing.
                if physical:
                    with torch.no_grad():
                        layer.weight.mul_(.35)
                        layer.bias.mul_(.35)
                prior_actor_steps = int(previous.num_timesteps) + parent.get("actor_prior_rl_steps", 0)
                previous_attempts = state["development_attempts"]
                del previous
        first = int(model.num_timesteps)
        if args.steps <= first:
            raise ValueError("Total budget must exceed the parent checkpoint")
        development_start = 11980000 if options_history else DEVELOPMENT_START[args.profile]
        if args.resume_from:
            development_start = parent["effective"]["development_first_seed"]
            if args.development_seed is not None and development_start != args.development_seed:
                if not (args.full_task_practice and not parent["effective"].get("full_task_practice")):
                    raise ValueError("Continuations must retain the registered development seed series")
                development_start = args.development_seed
                previous_attempts = 0
        elif args.development_seed is not None:
            development_start = args.development_seed
        training_reward = {
            "progress": "improved plus change in physical progress potential",
            "contact": "scaled task reward and physical contact/placement progress, sliding and motion costs",
            "stages": "contact reward plus one-time measured sustained grip, lift, carriage and release bonuses",
        }
        effective = {"method": METHOD, "controller": "bounded", "reward_variant": "improved",
                     "profile": args.profile, "learning_rate": model.learning_rate,
                     "training_reward": training_reward[args.profile],
                     "seed": args.seed, "steps": args.steps, "smoke": args.smoke,
                     "workers": args.workers, "device": device.type, "interval": args.interval,
                     "rollout_steps_per_worker": model.train_freq.frequency, "gradient_steps_per_rollout": model.gradient_steps,
                     "learning_starts": model.learning_starts, "batch_size": model.batch_size,
                     "actor_hidden_layers": [m.out_features for m in model.actor.latent_pi if isinstance(m, torch.nn.Linear)],
                     "state_dependent_exploration": model.use_sde,
                     "n_step_return": model.n_steps,
                     "revisit_states": args.revisit_states,
                     "full_task_practice": args.full_task_practice,
                     "balance_empty": args.balance_empty,
                     "verify_successful_parent_resets": args.revisit_states,
                     "validation_first_seed": VALIDATION_START, "development_first_seed": development_start,
                     "target_successes": 45, "target_episodes": 50}
        snapshot = {"config": config, "effective": effective, "interface": raw.interface_spec(),
                    "interface_signature": raw.interface_signature, "simulation_only": True,
                    "training_inputs": "online actor/environment transitions only",
                    "initialization": "restored reward-only SAC checkpoint" if args.resume_from else "random",
                    "demonstrations": 0, "supervised_updates": 0, "parent_steps": first,
                    "actor_prior_rl_steps": prior_actor_steps}
        if args.init_actor_from:
            snapshot.update(initialization="reward-only SAC actor mean; fresh critics, exploration, optimizers and replay",
                            actor_parent={"manifest": str(args.init_actor_from.resolve()),
                                          "sha256": sha256(args.init_actor_from), "policy_sha256": state["sha256"]["policy.zip"],
                                          "mean_output_layer_init_scale": .35 if args.profile in ("contact", "stages") else 1.})
        if options_history:
            snapshot["reward_trained_options"] = options_history
            if args.init_options:
                snapshot["initialization"] = "reward-trained skills and learned preferences folded into a native SAC actor"
        if args.resume_from:
            snapshot["resume"] = {"manifest": str(args.resume_from.resolve()), "sha256": sha256(args.resume_from),
                                  "partial_episode_restored": False, "new_rollout_seed": args.seed}
        if args.revisit_states:
            snapshot["visited_state_curriculum"] = {"reward_source_sha256": sha256(reward_source),
                    "newly_enabled": not parent["effective"].get("revisit_states", False),
                    "reset_probability_when_available": .06 if args.balance_empty else (.12 if args.full_task_practice else .40),
                    "max_states_per_category_per_worker": 96,
                    "source": "physical states reached during this reward-only actor's rollouts",
                    "action_targets": 0}
            if restored_successes is not None:
                snapshot["visited_state_curriculum"]["verified_empty_parent_episodes"] = len(restored_successes["accepted"])
                snapshot["visited_state_curriculum"]["verified_initial_counts"] = restored_successes["counts"]
                if restored_successes["accepted"]:
                    snapshot["visited_state_curriculum"]["initial_pool_sha256"] = sha256(run / "initial_visited_pool.pkl")
        if args.full_task_practice:
            snapshot["full_task_practice"] = {"uniform_empty_probability": .55, "successful_neighborhood_probability": .15,
                    "inherited_curriculum_probability": .30, "fallback_without_successes": "uniform original empty reset",
                    "initial_centers_from_parent": None if center_evidence is None else len(center_evidence),
                    "xy_radius_m": [.003, .014], "yaw_half_width_rad_per_m": 15., "training_physics": "TeacherTrainingPhysics",
                    "unchanged_archived_reward_sha256": sha256(reward_source), "action_targets": 0}
            if args.balance_empty:
                snapshot["full_task_practice"].update(uniform_empty_probability=.40, balanced_empty_probability=.35,
                    successful_neighborhood_probability=.10, inherited_curriculum_probability=.15,
                    grid_shape=[3, 3, 4], cell_observation_decay=.98,
                    cell_sampling="0.05 plus squared smoothed failure probability on training episodes",
                    parent_coverage_file="parent_empty_pose_coverage.json" if not parent["effective"].get("balance_empty") else None)
        write_json(run / "run_config.json", snapshot)
        verify_run_sources(run)
        callback = Progress(run, args.steps, first)
        best = None
        target_met = False
        while model.num_timesteps < args.steps and not target_met:
            budget = min(args.interval, args.steps - model.num_timesteps)
            if warm_steps:
                # Collect fresh transitions using the actual initialized actor and its Gaussian exploration.
                updates = model.gradient_steps
                model.gradient_steps = 0
                model.learn(warm_steps, callback=callback, reset_num_timesteps=False, progress_bar=False)
                model.gradient_steps = updates
                budget -= warm_steps
                warm_steps = 0
            model.learn(budget, callback=callback,
                        reset_num_timesteps=False, progress_bar=False)
            directory = run / "checkpoints" / str(model.num_timesteps)
            directory.mkdir(parents=True)
            model.save(directory / "policy.zip")
            model.save_replay_buffer(directory / "replay.pkl")
            hashes = {name: sha256(directory / name) for name in ("policy.zip", "replay.pkl")}
            practice_counts = None
            if args.revisit_states:
                pools = vector.env_method("get_practice_pool")
                practice_counts = [{key: len(rows) for key, rows in pool["pool"].items()} for pool in pools]
                pool_file = directory / "practice_pool.pkl"
                with pool_file.open("xb") as stream:
                    pickle.dump(pools, stream, protocol=pickle.HIGHEST_PROTOCOL)
                hashes[pool_file.name] = sha256(pool_file)
            frozen = SAC.load(directory / "policy.zip", device="cpu")
            require_learned_actions(frozen)
            check_policy_interface(frozen, raw)
            validation = assess(frozen, raw, VALIDATION_START, 1 if args.smoke else 10,
                                directory / "validation.json", hashes["policy.zip"])
            rank = (validation["successes"], validation["lifts"], validation["grasps"],
                    -validation["mean_final_goal_distance_m"])
            if best is None or rank > best:
                best = rank
                shutil.copyfile(directory / "policy.zip", run / "policy_best.zip")
            if not args.smoke and validation["successes"] >= 8:
                # Each challenge batch is opened only after freezing this candidate.
                start = development_start + 50 * previous_attempts
                previous_attempts += 1
                result = assess(frozen, raw, start, 50, directory / "development.json", hashes["policy.zip"])
                target_met = result["successes"] >= 45
            checkpoint = {"steps": int(model.num_timesteps), "updates": int(model._n_updates), "sha256": hashes,
                          "development_attempts": previous_attempts}
            if practice_counts is not None:
                checkpoint["visited_state_counts"] = practice_counts
                if args.full_task_practice:
                    checkpoint["empty_start_counts"] = [len(pool["empty_starts"]["centers"]) for pool in pools]
            write_json(directory / "checkpoint.json", checkpoint)
        shutil.copyfile(directory / "policy.zip", run / "policy_final.zip")
        write_json(run / "metrics.json", {"requested_steps": args.steps, "steps_completed": int(model.num_timesteps),
                   "parent_steps": first, "new_steps": int(model.num_timesteps) - first,
                   "actor_prior_rl_steps": prior_actor_steps,
                   "gradient_updates": int(model._n_updates), "checkpoint": str(directory.relative_to(run)),
                   "policy_sha256": hashes["policy.zip"], "policy_saved_and_reloaded": True,
                   "development_target_met": target_met})
    except BaseException as exc:
        write_json(run / "run_error.json", {"type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        if vector is not None:
            vector.close()
        raw.close()


def main():
    parser = teacher_parser()
    args = parser.parse_args()
    validate_teacher_args(parser, args)
    train(ROOT / "runs" / args.run_name, args)


if __name__ == "__main__":
    main()
