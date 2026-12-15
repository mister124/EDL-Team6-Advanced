"""CUDA privileged distillation and online camera SAC for supported setdown. Simulation only."""
from functools import partial
import os
from pathlib import Path
import shutil
import sys

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import SubprocVecEnv

from scripts.run_experiment import vision_student_args
from .distill_setdown import load_teacher
from .distill_teacher import deterministic_mean
from .env import ROOT, load_config
from .evaluate import check_policy_interface, resolve_policy_device
from .face_evaluation import PROTOCOL as FACE_PROTOCOL
from .policy_review import review_policy
from .setdown_evaluation import PROTOCOL_SETDOWN
from .setdown_sensor import YAW_CODE, detector_evidence
from .side_grasp_evaluation import checked_actor
from .side_grasp_training import snapshot
from .teacher_setdown import SetdownEvaluation
from .train import snapshot_sources
from .train_teacher import sha256, write_json
from .vision_distill import UPDATES, distill, load_data, verify_pairs
from .vision_practice import EXTRA_REWARD, FACE_REWARD, FaceVisionPractice, VisionPractice
from .vision_sac import CRITIC_LR, MAX_LOGIT_RMS, PREFIT_UPDATES, HeadConstraint, prefit_critics, warmup_steps


METHOD = "random-init YOLO privileged distillation, DAgger and online setdown SAC v1"
FACE_METHOD = "random-init YOLO privileged distillation, DAgger and face landing SAC v2"
QUERIES_PER_WORKER = 16
SAC_SETTINGS = {"learning_rate": 3e-7, "learning_starts": 256, "train_freq": 8, "batch_size": 256,
                "buffer_size": 100000, "gamma": .99, "tau": .005, "ent_coef": "auto_0.01",
                "use_sde": True, "use_sde_at_warmup": True, "sde_sample_freq": 8,
                "policy_kwargs": {"net_arch": {"pi": [256, 224], "qf": [256, 256]}, "log_std_init": -5.3}}


class CameraSAC(SAC):
    """Fit fresh critics faster than the already distilled actor. Standard SB3 policy and SAC losses."""

    def _update_learning_rate(self, optimizers):
        super()._update_learning_rate(optimizers)
        for group in self.critic.optimizer.param_groups:
            group["lr"] = CRITIC_LR


def worker(config, evidence, path, index, face):
    practice = FaceVisionPractice if face else VisionPractice
    return Monitor(practice(config, evidence, index), str(path),
                   info_keywords=("strict_success", "termination_reason", "practice_phase",
                                  "drop", "slip", "stable", "tracked", "missing") + (("peak_slip",) if face else ()))


def dagger(vector, teacher, run, stage, start, data):
    path = run / stage["file"]
    episodes = [episode for group in vector.env_method("student_trajectories", path, stage["sha256"],
                start, QUERIES_PER_WORKER) for episode in group]
    seeds = list(range(start, start + vector.num_envs * QUERIES_PER_WORKER))
    if [e["seed"] for e in episodes] != seeds or sha256(path) != stage["sha256"]:
        raise ValueError("Student trajectories or behavior checkpoint changed")
    arrays = {k: np.concatenate([e["queries"][k] for e in episodes]) for k in episodes[0]["queries"]}
    lengths = [len(e["queries"]["camera"]) for e in episodes]
    arrays["seed"] = np.repeat(seeds, lengths)
    arrays["check"] = np.repeat([e["check"] for e in episodes], lengths)
    arrays["student"] = np.ones(len(arrays["seed"]), bool)
    with torch.no_grad():
        truth = torch.as_tensor(arrays["truth"], device=teacher.device)
        arrays["label"] = deterministic_mean(teacher.actor, truth).cpu().numpy()
    archive = path.with_suffix(".npz")
    with archive.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    for key, values in data.items():
        data[key] = torch.cat((values, torch.as_tensor(arrays[key], device=teacher.device)))
    return {"behavior_sha256": stage["sha256"], "queries_sha256": sha256(archive), "episodes": len(episodes),
            "first_seed": start, "pairs": len(truth), "check_pairs": int(arrays["check"].sum()),
            "reasons": [e["reason"] for e in episodes]}


def save_stage(run, name, model, raw, steps):
    path = run / f"{name}.zip"
    if path.exists():
        raise FileExistsError(path)
    model.save(path)
    digest = sha256(path)
    saved = checked_actor(path, digest, raw, student=True)
    review = review_policy(saved)
    if (saved.imitation_training != model.imitation_training or saved.num_timesteps != steps
            or saved._n_updates != model._n_updates or bool(steps) != bool(saved._n_updates)
            or review["policy_review"]["final_action_gate_passed"]
            or any(not torch.isfinite(p).all() for p in saved.policy.parameters())):
        raise ValueError("Invalid camera student provenance, weights or SAC counters")
    report = {"file": path.name, "sha256": digest, "steps": steps, "sac_updates": saved._n_updates,
              "authority": review}
    write_json(run / f"{name}.json", report)
    return report


def fine_tune(student, args, face):
    # The actor learns all six means and exploration. No teacher, labels or
    # simulator object coordinates enter the SAC replay or the head constraint.
    student.actor.latent_pi.requires_grad_(False)
    before = [p.detach().clone() for p in student.actor.mu.parameters()]
    block = 8 * args.workers
    interval = max(1, 1024 // block) * block
    report = {}
    if face:
        student.learn(student.learning_starts, reset_num_timesteps=False, log_interval=None)
        obs, prefit = prefit_critics(student, PREFIT_UPDATES)
        report["critic_prefit"] = prefit
        print(f"Camera critic prefit {prefit}", flush=True)
        constraint = HeadConstraint(student.actor, obs)
        report["projections"] = []
        interval = 4 * block
    while student.num_timesteps < args.steps:
        student.learn(min(interval, args.steps - student.num_timesteps), reset_num_timesteps=False,
                      log_interval=None)
        if face:
            report["projections"].append({"steps": student.num_timesteps, **constraint.project()})
        print(f"Camera SAC {student.num_timesteps}/{args.steps}, {student._n_updates} updates", flush=True)
    if face:
        for optimizer, count in ((student.critic.optimizer, student._n_updates + PREFIT_UPDATES),
                                 (student.actor.optimizer, student._n_updates)):
            if not optimizer.state or any(int(s["step"]) != count for s in optimizer.state.values()):
                raise ValueError("Unexpected camera SAC optimizer step count")
    after = list(student.actor.mu.parameters())
    report["max_actor_parameter_change"] = max(
        (x - y.detach()).abs().max().item() for x, y in zip(before, after, strict=True))
    return report


def train(args, raw):
    device = resolve_policy_device("cuda")
    starts = [args.seed + 1000 * (i + 1) for i in range(args.rounds)]
    seeds = list(range(args.seed, args.seed + args.workers))
    for start in starts:
        seeds.extend(range(start, start + args.workers * QUERIES_PER_WORKER))
    spec, manifest = verify_pairs(args.pairs, raw, seeds)
    face = bool(spec.get("face_teachers"))
    method = FACE_METHOD if face else METHOD
    teacher, state = load_teacher(Path(spec["teacher"]), raw, device, face=face)
    digest = state["sha256"]["policy.zip"]
    if digest != spec["teacher_sha256"]:
        raise ValueError("Training labels belong to a different teacher")
    data = load_data(args.pairs, manifest, teacher)
    data["student"] = torch.zeros_like(data["check"])
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    shutil.copy2(YAW_CODE, run / YAW_CODE.name)
    settings = dict(SAC_SETTINGS, gradient_steps=args.workers)
    if face:
        settings["learning_starts"] = warmup_steps(args.steps, args.workers)
    config = snapshot(raw, method, args.seed, workers=args.workers, steps=args.steps, sac=settings,
                      critic_lr=CRITIC_LR, dagger_starts=starts, queries_per_worker=QUERIES_PER_WORKER,
                      sac_actor_parameters=["mu", "log_std"], sac_frozen_features="actor.latent_pi",
                      gpu=torch.cuda.get_device_name(device), torch=str(torch.__version__), cuda=torch.version.cuda,
                      task_action_overrides=False, student_input="top_view YOLO, joint FK, previous action and time",
                      privileged_inputs="teacher supervision, physics rewards, resets and scoring only")
    if face:
        config.update(face_teachers=spec["face_teachers"], critic_only_updates=PREFIT_UPDATES,
                      max_axis_logit_rms=MAX_LOGIT_RMS, projection_interval=32 * args.workers)
    config.update(teacher_sha256=digest, teacher=spec["teacher"], camera=spec["camera"],
                  protocol=FACE_PROTOCOL if face else PROTOCOL_SETDOWN,
                  extra_reward=FACE_REWARD if face else EXTRA_REWARD, pairs=str(args.pairs),
                  manifest_sha256=sha256(args.pairs / "manifest.json"), actor_origin="random initialization",
                  critic_origin="random twin critics and their targets", replay_origin="empty, camera only")
    write_json(run / "run_config.json", config)
    workers = [partial(worker, raw.config, spec["camera"], run / f"worker_{i}.monitor.csv", i, face)
               for i in range(args.workers)]
    vector = SubprocVecEnv(workers, start_method="spawn")
    try:
        student = CameraSAC("MlpPolicy", vector, seed=args.seed, device=device, **settings)
        student.environment_version = teacher.environment_version
        student.interface_signature = raw.interface_signature
        student.save(run / "random_init.zip")
        student.imitation_training = {"method": method, "teacher_sha256": digest,
                                      "random_init_sha256": sha256(run / "random_init.zip"),
                                      "pairs_sha256": config["manifest_sha256"], "yolo_sha256": spec["camera"]["sha256"]}
        check_policy_interface(student, raw)
        if not all(p.is_cuda for p in student.policy.parameters()):
            raise RuntimeError("Expected CUDA policy and critics")
        print(f"Verified {manifest['pairs']} teacher labels. Starting CUDA distillation.", flush=True)
        fit = distill(student.actor, data, args.seed, updates=2 * UPDATES if face else UPDATES)
        fit["rounds"] = []
        for i, start in enumerate(starts):
            behavior = save_stage(run, f"before_dagger_{i+1}", student, raw, 0)
            print(f"Collecting student trajectories, round {i+1}", flush=True)
            result = dagger(vector, teacher, run, behavior, start, data)
            result["fit"] = distill(student.actor, data, args.seed + i + 1, updates=3072, refine=True)
            fit["rounds"].append(result)
            print(f"DAgger {i+1}: {result['pairs']} pairs, {result['fit']['selected']}", flush=True)
        write_json(run / "distillation.json", fit)
        distilled = save_stage(run, "distilled", student, raw, 0)
        print(f"Distilled {distilled['sha256']}", flush=True)
        del teacher, data
        tuning = fine_tune(student, args, face)
        if (not tuning["max_actor_parameter_change"] > 0
                or detector_evidence(Path(spec["camera"]["weights"]).parents[2]) != spec["camera"]):
            raise ValueError("No mean actor change or detector changed during training")
        sac = save_stage(run, "student_sac", student, raw, args.steps)
        student.save_replay_buffer(run / "replay.pkl")
        write_json(run / "frozen.json", {"teacher_sha256": digest, "distilled": distilled, "student_sac": sac,
                   "replay_sha256": sha256(run / "replay.pkl"), "replay_rows": student.replay_buffer.size() * args.workers,
                   **tuning, "config_sha256": sha256(run / "run_config.json"), "physical_trials": 0})
        print(f"Frozen camera student {sac['sha256']}", flush=True)
    finally:
        vector.close()


def main():
    args = vision_student_args(sys.argv[1:])
    if args.dry_run:
        return
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    with SetdownEvaluation(config=load_config(), reward_variant="improved") as raw:
        train(args, raw)


if __name__ == "__main__":
    main()
