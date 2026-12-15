"""Fresh reward-only SAC until one frozen policy passes all face landing evaluations."""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
import hashlib
import math
from multiprocessing import get_context
import os
import shutil
import sys

import torch
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.utils import FloatSchedule

from scripts.run_experiment import setdown_args
from .env import ROOT, load_config
from .evaluate import resolve_policy_device, verify_run_sources
from .face_evaluation import PROTOCOL, assess, init_evaluation
from .face_landing import FaceEvaluation
from .face_practice import FacePractice
from .policy_review import require_learned_actions
from .setdown_cuda import CudaUpdates
from .train import snapshot_sources
from .train_setdown import FILES, SOURCES, ParallelRollouts, initialize, read
from .train_teacher import Progress, sha256, write_json


METHOD = "positive-roll face landing / online SAC v2"
FACE_SOURCES = SOURCES + ("face_landing", "face_evaluation", "face_practice", "setdown_cuda",
                         "train_face_setdown", "train_teacher", "train", "evaluate")


def worker(config, output):
    torch.set_num_threads(1)
    return Monitor(FacePractice(config), str(output),
                   info_keywords=("curriculum_start", "practice_phase", "practice_skill_reached",
                                  "is_success", "grasped", "lifted", "correct_roll", "supported",
                                  "strict_success", "termination_reason", "level_landing", "three_point_release",
                                  "release_tilt_deg", "post_release_rotation_deg", "peak_corner_m_s"))


def verify_parent(manifest, args, raw):
    run = manifest.parents[2]
    state = read(manifest)
    spec = read(run / "run_config.json")
    effective = spec["effective"]
    if (manifest.name != "checkpoint.json" or state["method"] != METHOD or effective["method"] != METHOD
            or effective["smoke"] != args.smoke or effective["workers"] != args.workers
            or spec["interface_signature"] != raw.interface_signature or spec["config"] != raw.config
            or spec["protocol"] != PROTOCOL or spec["supervised_updates"] != 0
            or spec["demonstrations"] != 0 or spec["origin"] != "random SAC and empty replay"):
        raise ValueError("Resume requires a matching face landing SAC run, workers and smoke mode")
    verify_run_sources(run)
    hashes = read(run / "source_sha256.json")
    for name in FACE_SOURCES:
        key = f"edl_advanced/{name}.py"
        if sha256(ROOT / key) != hashes[key]:
            raise ValueError(f"Face landing source changed: {name}")
    for name in FILES:
        if sha256(manifest.with_name(name)) != state["sha256"][name]:
            raise ValueError(f"Checkpoint hash mismatch: {name}")
    return state


def checkpoint(run, model, vector):
    directory = run / "checkpoints" / str(model.num_timesteps)
    directory.mkdir(parents=True, exist_ok=False)
    for optimizer in (model.actor.optimizer, model.critic.optimizer, model.ent_coef_optimizer):
        if not optimizer.state or any(int(s["step"]) != model._n_updates for s in optimizer.state.values()):
            raise RuntimeError("CUDA Adam steps differ from SAC update count")
    if not all(torch.isfinite(p).all() for p in (*model.policy.parameters(), model.log_ent_coef)):
        raise FloatingPointError("Invalid SAC parameters")
    write_json(directory / "action_authority.json", require_learned_actions(model))
    model.save(directory / "policy.zip")
    model.save_replay_buffer(directory / "replay.pkl")
    write_json(directory / "coverage.json", vector.env_method("saved_coverage"))
    state = {"method": METHOD, "steps": model.num_timesteps, "updates": model._n_updates,
             "cuda_graph_replays_this_run": vector.learner.replays,
             "replay_transitions": model.replay_buffer.size() * vector.num_envs,
             "sha256": {name: sha256(directory / name) for name in FILES}}
    write_json(directory / "checkpoint.json", state)
    print(f"Sealed {directory}: {model._n_updates} SAC updates", flush=True)
    return directory, state["sha256"]["policy.zip"]


def finish(run, directory, digest, total_steps):
    if sha256(directory / "policy.zip") != digest:
        raise ValueError("Qualified checkpoint changed")
    names = ("development.json", "stress.json", "ordinary.json")
    for name in names:
        report = read(directory / name)
        if not report["passed"] or report["policy_sha256"] != digest:
            raise ValueError("All three evaluations must qualify the same policy")
    shutil.copyfile(directory / "policy.zip", run / "policy_final.zip")
    if sha256(run / "policy_final.zip") != digest:
        raise ValueError("Final policy copy changed")
    write_json(run / "goal.json", {"policy_sha256": digest, "qualified_checkpoint": str(directory),
               "steps_including_parallel_work": total_steps, "protocol": PROTOCOL,
               "reports": {name: sha256(directory / name) for name in (*names, "action_authority.json")}})
    print(f"Qualified frozen face landing teacher {directory.name} {digest}", flush=True)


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
        print(f"CUDA graph SAC {first} -> {end}, lr {model.learning_rate}, {vector.num_envs} workers", flush=True)
        while model.num_timesteps < end:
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
    with torch.cuda.stream(torch.cuda.Stream()), FaceEvaluation(config=config, reward_variant="improved") as raw:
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
            "supervised_updates": 0, "protocol": PROTOCOL, "partial_episode_restored": False,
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
                          "optimizer": "CUDA graph, fused Adam, float32",
                          "privileged_inputs": "reset, training reward and scoring only", "task_action_overrides": False}})
        creators = [partial(worker, config, run / f"worker_{i}.monitor.csv") for i in range(args.workers)]
        vector = ParallelRollouts(creators, start_method="spawn")
        try:
            model = initialize(args, vector, raw, seed, parent)
            vector.learner = CudaUpdates(model)
            if not parent and (model.num_timesteps or model._n_updates or model.replay_buffer.size()):
                raise RuntimeError("Expected a new SAC model and empty replay")
            digest = hashlib.sha256()
            for p in model.policy.parameters():
                digest.update(p.detach().cpu().numpy().tobytes())
            write_json(run / "initialization.json", {"policy_parameters_sha256": digest.hexdigest(),
                       "steps": model.num_timesteps, "updates": model._n_updates, "seed": seed,
                       "replay_transitions": model.replay_buffer.size() * args.workers, "resumed": bool(parent)})
            with ProcessPoolExecutor(eval_workers, mp_context=get_context("spawn"),
                                     initializer=init_evaluation, initargs=(config,)) as pool, \
                    ThreadPoolExecutor(1) as scoring:
                learn(run, model, vector, interval, args.smoke, pool, scoring)
        finally:
            vector.close()


if __name__ == "__main__":
    main()
