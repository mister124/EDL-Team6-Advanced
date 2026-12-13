"""Online SAC from random initialization, with parallel simulation and frozen evaluations."""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
import json
import math
from multiprocessing import get_context
import os
import shutil
import sys

import torch
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.utils import FloatSchedule
from stable_baselines3.common.vec_env import SubprocVecEnv

from scripts.run_experiment import setdown_args
from .env import ENVIRONMENT_VERSION, ROOT, load_config
from .evaluate import check_policy_interface, resolve_policy_device, verify_run_sources
from .policy_review import require_learned_actions
from .setdown_evaluation import PROTOCOL_SETDOWN, assess, init_evaluation
from .teacher_setdown import SetdownEvaluation, SetdownPractice
from .train import snapshot_sources
from .train_teacher import Progress, sha256, write_json


METHOD = "positive-roll supported setdown / online SAC v1"
FILES = ("policy.zip", "replay.pkl", "coverage.json", "action_authority.json")
SOURCES = ("train_setdown", "teacher_setdown", "setdown_evaluation", "teacher_curriculum",
           "teacher_physics", "teacher_pose_coverage", "side_grasp", "side_grasp_evaluation",
           "side_grasp_precision", "side_grasp_practice", "finetune_release", "policy_review")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def worker(config, output):
    torch.set_num_threads(1)
    return Monitor(SetdownPractice(config), str(output),
                   info_keywords=("curriculum_start", "practice_phase", "practice_skill_reached",
                                  "is_success", "grasped", "lifted", "correct_roll", "supported",
                                  "strict_success", "termination_reason"))


class ParallelRollouts(SubprocVecEnv):
    """Run SAC updates on *previous* replay rows while CPU workers integrate the submitted actions."""

    learner = None

    def step_wait(self):
        model = self.learner
        if model is not None and model.num_timesteps >= model.learning_starts:
            # One update per two transitions, including odd worker counts. SB3's own
            # post-rollout gradient_steps is zero to avoid doing the same updates twice.
            updates = (model.num_timesteps % 2 + self.num_envs) // 2
            if updates:
                # SAC.train draws its own noise for the minibatch. Restore the independent
                # per-worker gSDE samples for the remainder of this exploration interval.
                dist = model.actor.action_dist
                saved = dist.exploration_mat, dist.exploration_matrices
                try:
                    model.train(gradient_steps=updates, batch_size=model.batch_size)
                finally:
                    dist.exploration_mat, dist.exploration_matrices = saved
        return super().step_wait()


def verify_parent(manifest, args, raw):
    run = manifest.parents[2]
    state = read(manifest)
    spec = read(run / "run_config.json")
    effective = spec["effective"]
    if (state["method"] != METHOD or effective["method"] != METHOD
            or effective["smoke"] != args.smoke or effective["workers"] != args.workers
            or spec["interface_signature"] != raw.interface_signature or spec["config"] != raw.config
            or spec["protocol"] != PROTOCOL_SETDOWN or spec["supervised_updates"] != 0
            or spec["demonstrations"] != 0 or spec["origin"] != "random SAC and empty replay"):
        raise ValueError("Resume requires a matching reward-only setdown run, workers and smoke mode")
    verify_run_sources(run)
    hashes = read(run / "source_sha256.json")
    for name in SOURCES:
        key = f"edl_advanced/{name}.py"
        if sha256(ROOT / key) != hashes[key]:
            raise ValueError(f"Setdown source changed: {name}")
    for name in FILES:
        if sha256(manifest.with_name(name)) != state["sha256"][name]:
            raise ValueError(f"Checkpoint hash mismatch: {name}")
    return state


def initialize(args, vector, raw, seed, parent):
    if parent is None:
        model = SAC("MlpPolicy", vector, device="cuda", seed=seed, use_sde=True,
                    use_sde_at_warmup=True, sde_sample_freq=8, train_freq=8, gradient_steps=0,
                    learning_starts=8 * args.workers if args.smoke else 3072, learning_rate=.00025,
                    buffer_size=2048 if args.smoke else 180000, batch_size=256,
                    policy_kwargs={"net_arch": [256, 256]}, ent_coef="auto_0.08", gamma=.99, tau=.005)
        model.environment_version = ENVIRONMENT_VERSION
        model.interface_signature = raw.interface_signature
    else:
        manifest = args.resume_from
        model = SAC.load(manifest.with_name("policy.zip"), env=vector, device="cuda", force_reset=True)
        require_learned_actions(model)
        model.load_replay_buffer(manifest.with_name("replay.pkl"))
        coverage = read(manifest.with_name("coverage.json"))
        if ((model.num_timesteps, model._n_updates, model.replay_buffer.size() * args.workers)
                != (parent["steps"], parent["updates"], parent["replay_transitions"])
                or model.replay_buffer.n_envs != args.workers or len(coverage) != args.workers
                or model.gradient_steps != 0 or not model.use_sde):
            raise ValueError("Restored SAC counters, replay or worker configuration differs")
        model.set_random_seed(seed)
        for i, saved in enumerate(coverage):
            vector.env_method("configure_practice", model.num_timesteps, saved, indices=i)
    check_policy_interface(model, raw)
    if model.device.type != "cuda" or not all(p.is_cuda for p in model.policy.parameters()):
        raise RuntimeError("Expected CUDA for the actor, critics and target networks")
    vector.learner = model
    return model


def checkpoint(run, model, vector):
    directory = run / "checkpoints" / str(model.num_timesteps)
    directory.mkdir(parents=True, exist_ok=False)
    write_json(directory / "action_authority.json", require_learned_actions(model))
    model.save(directory / "policy.zip")
    model.save_replay_buffer(directory / "replay.pkl")
    write_json(directory / "coverage.json", vector.env_method("saved_coverage"))
    state = {"method": METHOD, "steps": model.num_timesteps, "updates": model._n_updates,
             "replay_transitions": model.replay_buffer.size() * vector.num_envs,
             "sha256": {name: sha256(directory / name) for name in FILES}}
    write_json(directory / "checkpoint.json", state)
    print(f"Sealed {directory}: {model._n_updates} SAC updates", flush=True)
    return directory, state["sha256"]["policy.zip"]


def finish(run, directory, digest, total_steps):
    if sha256(directory / "policy.zip") != digest:
        raise ValueError("Qualified checkpoint changed")
    shutil.copyfile(directory / "policy.zip", run / "policy_final.zip")
    if sha256(run / "policy_final.zip") != digest:
        raise ValueError("Final policy copy changed")
    write_json(run / "goal.json", {"policy_sha256": digest, "qualified_checkpoint": str(directory),
               "steps_including_parallel_work": total_steps, "protocol": PROTOCOL_SETDOWN,
               "reports": {name: sha256(directory / name) for name in
                           ("development.json", "stress.json", "ordinary.json", "action_authority.json")}})
    print(f"Qualified frozen teacher {directory.name} {digest}", flush=True)


def learn(run, model, vector, interval, smoke, pool, scoring):
    pending = None
    block = 8 * vector.num_envs
    while True:
        first = model.num_timesteps
        vector.env_method("configure_practice", first)
        model.learning_rate = .00025 if first < 400_000 else .00012 if first < 800_000 else .00006
        model.lr_schedule = FloatSchedule(model.learning_rate)
        end = first + interval
        progress = Progress(run, end, first)
        print(f"CUDA SAC {first} -> {end}, lr {model.learning_rate}, {vector.num_envs} workers", flush=True)
        while model.num_timesteps < end:
            # Leave contiguous episodes intact across budget extensions. Poll between short blocks.
            model.learn(total_timesteps=min(64 * block, end - model.num_timesteps),
                        reset_num_timesteps=False, callback=progress, log_interval=None)
            if pending is not None and pending.done():
                if pending.result():
                    return finish(run, directory, digest, model.num_timesteps)
                pending = None
            if (run / "STOP").exists():
                if not model._n_updates:
                    print("Stopped during warmup. No trained checkpoint.", flush=True)
                    return
                break
        if pending is not None and pending.result():
            return finish(run, directory, digest, model.num_timesteps)
        directory, digest = checkpoint(run, model, vector)
        if (run / "STOP").exists() or shutil.disk_usage(run).free < 5 * 1024**3:
            print("Paused after checkpoint (STOP or less than 5 GiB free).", flush=True)
            return
        if smoke:
            assess(pool, directory, digest, smoke=True)
            print("Smoke completed. No performance claim.", flush=True)
            return
        # Only the immutable ZIP under evaluation can qualify, even as the next interval trains.
        pending = scoring.submit(assess, pool, directory, digest, False)


def main():
    args = setdown_args(sys.argv[1:])
    if args.dry_run:
        return
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    torch.set_num_threads(1)
    device = resolve_policy_device("cuda")
    run = ROOT / "runs" / args.run_name
    config = load_config()
    with SetdownEvaluation(config=config, reward_variant="improved") as raw:
        parent = None
        if args.resume_from:
            args.resume_from = args.resume_from.resolve()
            parent = verify_parent(args.resume_from, args, raw)
        seed = args.seed if parent is None else 10 + (args.seed + parent["steps"]) % 39_999_990
        block = 8 * args.workers
        interval = 4 * block if args.smoke else math.ceil(args.interval / block) * block
        eval_workers = min(2 if args.smoke else 4, max(1, (os.cpu_count() or 1) - args.workers))
        run.mkdir(parents=True, exist_ok=False)
        snapshot_sources(run)
        write_json(run / "run_config.json", {
            "config": config, "interface": raw.interface_spec(), "interface_signature": raw.interface_signature,
            "simulation_only": True, "origin": "random SAC and empty replay", "demonstrations": 0,
            "supervised_updates": 0, "protocol": PROTOCOL_SETDOWN, "partial_episode_restored": False,
            "resume": None if parent is None else {"manifest": str(args.resume_from),
                     "sha256": sha256(args.resume_from), "interrupted_episode": "reset with new worker seeds"},
            "effective": {"method": METHOD, "reward_variant": "improved", "controller": "bounded",
                          "smoke": args.smoke, "workers": args.workers, "eval_workers": eval_workers,
                          "seed": seed, "interval": interval, "device": "cuda", "gpu": torch.cuda.get_device_name(device),
                          "torch": str(torch.__version__), "cuda": torch.version.cuda, "policy_eval_device": "cpu",
                          "updates_per_transition_after_warmup": .5, "net_arch": [256, 256],
                          "batch_size": 256, "replay_capacity": 2048 if args.smoke else 180000,
                          "warmup": block if args.smoke else 3072, "sde_sample_freq": 8,
                          "full_start_fraction": "0.35 to 0.85 linearly through 500k at interval boundaries",
                          "learning_rates": {"0": .00025, "400000": .00012, "800000": .00006},
                          "privileged_inputs": "reset, training reward and scoring only", "task_action_overrides": False}})
        creators = [partial(worker, config, run / f"worker_{i}.monitor.csv") for i in range(args.workers)]
        vector = ParallelRollouts(creators, start_method="spawn")
        try:
            model = initialize(args, vector, raw, seed, parent)
            with ProcessPoolExecutor(eval_workers, mp_context=get_context("spawn"),
                                     initializer=init_evaluation, initargs=(config,)) as pool, \
                    ThreadPoolExecutor(1) as scoring:
                learn(run, model, vector, interval, args.smoke, pool, scoring)
        finally:
            vector.close()


if __name__ == "__main__":
    main()
