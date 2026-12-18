"""Online CUDA SAC from the verified side student. Run via scripts/run_experiment.py."""

import argparse
from datetime import datetime, timezone
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import SubprocVecEnv

from edl_hardware.policy_inference import SIDE_STUDENT_SHA, load_verified_policy
from .env import ROOT, load_config
from .grasp_transfer import TransferPractice
from .policy_review import review_policy
from .vision_sac import CRITIC_LR, prefit_critics


PARENT = ROOT / "runs/releases/side-grasp-yolo-20261212/student_256x224.zip"
DEV_SEED = 53180000
DRIFT_LIMIT = .115
KEYS = ("curriculum_start", "is_success", "early", "stable", "lift8", "reached", "stalls",
        "air_release", "dropped", "back_mm", "pushed_mm", "close_dx_mm", "transition",
        "rejected", "reference_ms", "severity", "termination_reason")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, default=lambda n: n.item())


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(json.loads(encode(obj)), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def worker(i, run):
    torch.set_num_threads(1)
    return Monitor(TransferPractice(registered=i % 4 == 3, worker_id=i),
                   str(run / f"worker_{i}"), info_keywords=KEYS)


class TransferSAC(SAC):
    def _update_learning_rate(self, optimizers):
        super()._update_learning_rate(optimizers)
        for group in self.critic.optimizer.param_groups:
            group["lr"] = CRITIC_LR


@torch.no_grad()
def bound_drift(actor, anchor, obs):
    """Cap drift of the deterministic actions on the initial replay. No inference changes."""
    reference = anchor(obs, deterministic=True)
    for _ in range(8):
        diff = actor(obs, deterministic=True) - reference
        rms = diff.square().mean(0).sqrt().amax().item()
        if not np.isfinite(rms):
            raise FloatingPointError("Nonfinite actor drift")
        if rms <= DRIFT_LIMIT:
            return rms
        for (name, p), initial in zip(actor.named_parameters(), anchor.parameters(), strict=True):
            if name != "log_std":
                p.lerp_(initial, 1. - .95 * DRIFT_LIMIT / rms)
    raise RuntimeError("Could not bound actor drift")


def checkpoint(run, model, probe, anchor, prefit_n):
    steps = model.num_timesteps
    if any(not torch.isfinite(p).all() for p in model.policy.parameters()):
        raise FloatingPointError("Nonfinite SAC parameters")
    for opt, count in ((model.actor.optimizer, model._n_updates),
                       (model.critic.optimizer, model._n_updates + prefit_n)):
        if not opt.state or any(int(s["step"]) != count for s in opt.state.values()):
            raise RuntimeError("Optimizer count mismatch")
    change = (model.actor.mu[0].weight - anchor.mu[0].weight).detach().abs().amax(1)
    if not (change > 0).all():
        raise RuntimeError("Expected all six outputs to receive updates")
    path = run / f"student_{steps:07d}.zip"
    model.save(path)
    check = SAC.load(path, device="cpu", buffer_size=1)
    if (check.num_timesteps != steps or check._n_updates != model._n_updates
            or check.interface_signature != model.interface_signature
            or check.imitation_training != model.imitation_training
            or review_policy(check)["policy_review"]["final_action_gate_passed"]):
        raise RuntimeError("Checkpoint provenance or update mismatch")
    err = float(np.max(np.abs(model.predict(probe, deterministic=True)[0] -
                              check.predict(probe, deterministic=True)[0])))
    if not err < .0001:
        raise RuntimeError("Saved policy prediction mismatch")
    # Reloading SB3 sets global RNGs. This verification runs under saved RNG states.
    replay = run / f"replay_{steps:07d}.pkl"
    model.save_replay_buffer(replay)
    meta = dict(steps=steps, updates=model._n_updates, model=path.name, sha256=sha(path),
                replay=replay.name, max_reload_error=err, max_weight_change_per_axis=change.tolist(),
                parent_sha256=SIDE_STUDENT_SHA, hardware_verified=False, development_only=True)
    write(run / "latest.json", meta)
    print("Verified checkpoint", encode(meta), flush=True)
    return path


def evaluate(run, vector, path, steps):
    rows = vector.env_method("assess", str(path), DEV_SEED)
    report = {"steps": steps, "model": path.name, "sha256": sha(path), "pairs": len(rows)}
    for key in ("physical_placement", "success"):
        report["nominal_" + key] = sum(int(row["nominal"][key]) for row in rows)
    for key in ("is_success", "stable", "lift8", "early", "transition", "stalls", "rejected", "air_release"):
        report["stress_" + key] = sum(int(row["stress"][key]) for row in rows)
    report["stress_verified_proxy"] = sum(
        int(s["is_success"] and s["stable"] and s["lift8"] and s["transition"]
            and not s["rejected"] and not s["early"]) for s in (row["stress"] for row in rows))
    report["stress_back_mm_mean"] = float(np.mean([row["stress"]["back_mm"] for row in rows]))
    write(run / f"evaluation_{steps:07d}.json", dict(summary=report, trials=rows))
    with (run / "evaluations.jsonl").open("a", encoding="utf-8") as f:
        f.write(encode(report) + "\n")
    print("Paired simulation", encode(report), flush=True)
    return report


def rank(r):
    return (r["stress_verified_proxy"], r["stress_is_success"], r["nominal_physical_placement"],
            r["stress_lift8"], -r["stress_early"], -r["stress_stalls"], -r["stress_back_mm_mean"])


def train(args):
    import random
    if not torch.cuda.is_available():
        raise RuntimeError("This training run requires CUDA")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        raise ValueError("Invalid run name")
    if (args.workers not in (2, 4, 8) or (args.smoke and (args.steps,args.workers) != (256,2))
            or (not args.smoke and (args.steps < 4096 or args.steps % 1024))):
        raise ValueError("Unaligned training schedule")
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    parent, review, _, signature = load_verified_policy(PARENT)
    if review["policy_sha256"] != SIDE_STUDENT_SHA or parent._n_updates != 0:
        raise ValueError("Expected the original distilled side student")
    start = time.monotonic()
    warm, prefit = (128, 16) if args.smoke else (2048, 512)
    settings = dict(buffer_size=1024 if args.smoke else 131072, learning_starts=warm,
                    learning_rate=2e-6, train_freq=4, gradient_steps=args.workers, batch_size=256,
                    gamma=.99, tau=.005, ent_coef="auto_0.01", use_sde=True, use_sde_at_warmup=True,
                    sde_sample_freq=4, policy_kwargs=dict(net_arch=dict(pi=[256,224],qf=[256,256]),
                                                         log_std_init=-5.3, clip_mean=2.))
    source = run / "source"
    source.mkdir()
    files = [Path(__file__), ROOT/"edl_advanced/grasp_transfer.py", ROOT/"edl_advanced/vision_sac.py",
             ROOT/"edl_advanced/teacher_physics.py", ROOT/"edl_advanced/side_grasp_precision.py",
             ROOT/"edl_hardware/cube_pose_transition.py", ROOT/"edl_hardware/approach02_calibration.py",
             ROOT/"scripts/run_experiment.py"]
    for file in files:
        shutil.copyfile(file, source/file.name)
    cfg = dict(config=load_config(), effective=dict(method="Distilled side actor + online transfer SAC",
               smoke=args.smoke, device="cuda", seed=args.seed, steps=args.steps, workers=args.workers,
               critic_lr=CRITIC_LR, critic_prefit=prefit, max_action_rms=DRIFT_LIMIT, **settings),
               parent_sha256=SIDE_STUDENT_SHA, parent_path=str(PARENT), interface_signature=signature,
               source_hashes={str(p.relative_to(ROOT)):sha(p) for p in files}, dev_seed_start=DEV_SEED,
               imitation_training=parent.imitation_training, hardware_verified=False, development_only=True,
               eval_note="Paired development seeds. Nominal bounded task and a simulated sensor/lag proxy.",
               gpu=torch.cuda.get_device_name(0), pid=os.getpid())
    write(run / "run_config.json", cfg)
    print("Starting", args.run_name, cfg["gpu"], "parent", SIDE_STUDENT_SHA, flush=True)
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    vector = SubprocVecEnv([partial(worker, i, run) for i in range(args.workers)], start_method="spawn")
    try:
        if any(k != signature for k in vector.get_attr("interface_signature")):
            raise ValueError("Unexpected 26D/6D interface")
        model = TransferSAC("MlpPolicy", vector, device="cuda", seed=args.seed, **settings)
        model.actor.load_state_dict(parent.actor.state_dict(), strict=True)
        anchor = parent.actor.to("cuda").eval()
        with torch.no_grad():
            model.actor.log_std.fill_(-5.3)
        model.actor.reset_noise()
        model.interface_signature = signature
        model.imitation_training = {**parent.imitation_training, "warm_start_sha256": SIDE_STUDENT_SHA}
        model.transfer_training = dict(algorithm="online SAC", fresh_critics=True, development_only=True,
                                       original_actor_sha256=SIDE_STUDENT_SHA, simulated_sensors=True)
        if not all(p.is_cuda for p in model.policy.parameters()) or model.replay_buffer.size():
            raise RuntimeError("Expected CUDA and an empty buffer")
        def progress(stage, **extra):
            row = dict(stage=stage, steps=model.num_timesteps, total=args.steps,
                       updates=model._n_updates, pid=os.getpid(), elapsed_s=round(time.monotonic()-start,2),
                       time_utc=datetime.now(timezone.utc).isoformat(), **extra)
            write(run / "status.json", row)
            with (run / "progress.jsonl").open("a", encoding="utf-8") as f:
                f.write(encode(row) + "\n")
            print(encode(row), flush=True)
        progress("baseline")
        best = evaluate(run, vector, PARENT, 0)
        write(run / "best.json", best)
        progress("collecting")
        model.learn(warm, reset_num_timesteps=False, log_interval=None)
        obs, prefit_report = prefit_critics(model, prefit)
        with torch.no_grad():
            if not torch.equal(anchor(obs, deterministic=True),model.actor(obs, deterministic=True)):
                raise RuntimeError("Initial actor outputs differ")
        progress("critics_ready", **prefit_report)
        while model.num_timesteps < args.steps:
            chunk = min(1024, args.steps - model.num_timesteps)
            model.learn(chunk, reset_num_timesteps=False, log_interval=None)
            drift = bound_drift(model.actor, anchor, obs)
            steps = model.num_timesteps
            losses = {k.split("/")[-1]: float(v) for k,v in model.logger.name_to_value.items()
                      if k in ("train/critic_loss", "train/actor_loss", "train/ent_coef")}
            if not all(np.isfinite(v) for v in losses.values()):
                raise FloatingPointError("Nonfinite SAC loss")
            progress("training", drift=drift, **losses)
            stop = (run / "STOP").exists()
            finished = steps >= args.steps
            if steps == 4096 or steps % 16384 == 0 or stop or finished:
                # SAC.load seeds Python, NumPy and Torch. Keep validation out of the training RNG stream.
                py_rng, np_rng = random.getstate(), np.random.get_state()
                with torch.random.fork_rng():
                    path = checkpoint(run, model, obs[:64].cpu().numpy(), anchor, prefit)
                random.setstate(py_rng)
                np.random.set_state(np_rng)
                if not stop:
                    progress("evaluating")
                    report = evaluate(run, vector, path, steps)
                    if rank(report) > rank(best):
                        best = report
                        write(run / "best.json", best)
                if stop or finished:
                    progress("stopped" if stop else "completed", last=path.name, selected=best["model"])
                    break
    finally:
        vector.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--smoke", action="store_true")
    train(parser.parse_args())
