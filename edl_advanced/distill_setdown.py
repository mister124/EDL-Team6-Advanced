"""Distill one sealed setdown actor from replay, then compare both on identical empty starts."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
import secrets
import sys
from types import SimpleNamespace

import torch
from stable_baselines3 import SAC
from torch import nn

from scripts.run_experiment import setdown_student_args
from . import distill_teacher as kd
from .env import ROOT, load_config
from .evaluate import check_policy_interface, resolve_policy_device
from .policy_review import require_learned_actions, review_policy
from .setdown_evaluation import DEV_SEED, PROTOCOL_SETDOWN, STANDARD_N, grid_cases, summarize
from .side_grasp_evaluation import checked_actor, rollout
from .side_grasp_training import snapshot
from .teacher_setdown import SetdownEvaluation
from .train import snapshot_sources
from .train_face_setdown import verify_parent as verify_face_parent
from .train_setdown import read, verify_parent
from .train_teacher import sha256, write_json


def load_teacher(manifest, env, device, *, face=False):
    # Check the original rollout worker count independently of the evaluation pool size.
    original = read(manifest.parents[2] / "run_config.json")
    settings = SimpleNamespace(smoke=False, workers=original["effective"]["workers"])
    state = (verify_face_parent if face else verify_parent)(manifest, settings, env)
    teacher = SAC.load(manifest.with_name("policy.zip"), device=device)
    require_learned_actions(teacher)
    check_policy_interface(teacher, env)
    if (teacher.num_timesteps != state["steps"] or teacher._n_updates != state["updates"]
            or teacher.actor.net_arch != [256, 256] or not teacher.use_sde
            or list(map(type, teacher.actor.latent_pi)) != [nn.Linear, nn.ReLU, nn.Linear, nn.ReLU]
            or list(map(type, teacher.actor.mu)) != [nn.Linear, nn.Hardtanh]):
        raise ValueError("Expected a matching 256x256 clipped-mean SAC teacher")
    return teacher, state


def distill(args, run, env):
    device = resolve_policy_device("cuda")
    teacher, state = load_teacher(args.teacher, env, device)
    digest = state["sha256"]["policy.zip"]
    replay = args.teacher.with_name("replay.pkl")
    states, check, population = kd.sample_replay(replay, args.seed, device)
    if population != state["replay_transitions"] or not states.is_cuda:
        raise ValueError("Unexpected setdown replay population or device")
    target = teacher.actor.requires_grad_(False).double().eval()
    student = SAC("MlpPolicy", env, device=device, seed=args.seed, use_sde=True, buffer_size=1,
                  policy_kwargs={"net_arch": {"pi": [256, 224], "qf": [16]}, "clip_mean": target.clip_mean})
    student.environment_version = teacher.environment_version
    student.interface_signature = env.interface_signature
    student.imitation_training = {"method": kd.METHOD, "teacher_sha256": digest}
    spec = snapshot(env, kd.METHOD, args.seed, actor_widths=[256, 224], workers=args.workers,
                    gpu=torch.cuda.get_device_name(device), torch=str(torch.__version__),
                    cuda=torch.version.cuda, policy_eval_device="cpu", task_action_overrides=False)
    spec.update(teacher=str(args.teacher.with_name("policy.zip")), teacher_sha256=digest,
                checkpoint_sha256=sha256(args.teacher), teacher_steps=state["steps"],
                teacher_updates=state["updates"], replay=str(replay), replay_sha256=state["sha256"]["replay.pkl"],
                replay_rows=population, fit_rows=len(states), check_rows=len(check),
                box_probes=kd.BOX_PROBES, latent_probes=kd.FEATURE_PROBES, adam_batch_size=kd.BATCH,
                selection="Fixed 256x224, lowest action RMSE on disjoint training replay checks",
                student_reward_updates=0, protocol=PROTOCOL_SETDOWN)
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    write_json(run / "run_config.json", spec)
    print(f"Distilling {state['steps']} steps on {states.device}: {len(states)} fit, {len(check)} check")
    fit = kd.fit_student(target, student, states, check, 224, args.seed)
    fit["teacher_deterministic_actor_parameters"] = sum(
        p.numel() for layer in (target.latent_pi, target.mu) for p in layer.parameters())
    archive = run / "student_256x224.zip"
    student.save(archive)
    student_hash = sha256(archive)
    restored = checked_actor(archive, student_hash, env, student=True)
    if (restored.imitation_training != student.imitation_training or restored.num_timesteps or restored._n_updates):
        raise ValueError("Student distillation provenance or RL counters changed")
    with torch.no_grad():
        predictions = kd.deterministic_mean(restored.actor, check.cpu())
        labels = kd.deterministic_mean(target, check.double()).float().cpu()
        fit["reloaded_check_action_rmse"] = (predictions - labels).square().mean().sqrt().item()
    write_json(run / "distillation.json", fit)
    write_json(run / "action_authority.json", {**review_policy(restored), "policy_sha256": student_hash})
    print(f"Frozen student {student_hash}, reloaded action RMSE {fit['reloaded_check_action_rmse']:.8g}")
    return archive, student_hash, digest


class PairedEvaluation(SetdownEvaluation):
    """Pass the registered reset options through the existing deterministic rollout."""

    case_options = None

    def reset(self, *, seed=None, options=None):
        obs, info = super().reset(seed=seed, options=self.case_options if options is None else options)
        if info["grasped"] or info["lifted"]:
            raise ValueError("Evaluation must start empty-handed")
        return obs, info

    def trial(self, actor, seed, options):
        self.case_options = options
        try:
            row = rollout(self, actor, seed)
        finally:
            self.case_options = None
        return {**self.trace.report(row), "arm_offset": options.get("arm_offset", [0., 0.])}


def init_pair(config, policy, digest, archive, student_hash):
    global evaluation, teacher_actor, student_actor
    torch.set_num_threads(1)
    evaluation = PairedEvaluation(config=config, reward_variant="improved")
    teacher_actor = checked_actor(policy, digest, evaluation)
    student_actor = checked_actor(archive, student_hash, evaluation, student=True)
    if student_actor.imitation_training != {"method": kd.METHOD, "teacher_sha256": digest}:
        raise ValueError("Student belongs to a different teacher")


def run_pair(case):
    return evaluation.trial(teacher_actor, *case), evaluation.trial(student_actor, *case)


def evaluation_cases(confirmation, digest, fresh_seed):
    if confirmation["policy_sha256"] != digest:
        raise ValueError("Confirmation seeds belong to a different policy")
    cases = {"development": grid_cases(DEV_SEED, False),
             "stress": grid_cases(confirmation["stress_seed"], True),
             "ordinary": [(confirmation["ordinary_seed"] + i, {}) for i in range(STANDARD_N)],
             "fresh": [(fresh_seed + i, {}) for i in range(STANDARD_N)]}
    seeds = [seed for batch in cases.values() for seed, _ in batch]
    if len(seeds) != len(set(seeds)):
        raise ValueError("Evaluation seed batches overlap")
    return cases


def compare(cases, teacher, student):
    expected = [(seed, options.get("arm_offset", [0., 0.])) for seed, options in cases]
    for result in (teacher, student):
        if [(row["seed"], row["arm_offset"]) for row in result["trials"]] != expected:
            raise ValueError("Unexpected evaluation seed or arm offset")
        for (_, options), row in zip(cases, result["trials"]):
            if "cube_pose" in options and row["initial_cube_pose"] != options["cube_pose"]:
                raise ValueError("Evaluation cube pose differs from the registered grid")
    return kd.paired(teacher, student)


def evaluate(args, run, env, archive, student_hash, digest):
    policy = args.teacher.with_name("policy.zip")
    receipt = args.teacher.with_name("confirmation.json")
    # Checkpoints without a prior confirmation have no registered comparison seeds.
    confirmation = read(receipt) if receipt.exists() else {
        "policy_sha256": digest, "stress_seed": (1 << 48) + secrets.randbits(46),
        "ordinary_seed": (1 << 49) + secrets.randbits(46)}
    # This domain is disjoint from teacher development, stress and ordinary seed ranges.
    fresh_seed = (1 << 50) + secrets.randbits(46)
    batches = evaluation_cases(confirmation, digest, fresh_seed)
    write_json(run / "frozen.json", {**confirmation, "student_sha256": student_hash,
               "teacher_confirmation_sha256": sha256(receipt) if receipt.exists() else None,
               "fresh_seed": fresh_seed, "interface_signature": env.interface_signature,
               "episodes_per_policy": {name: len(batch) for name, batch in batches.items()}})
    results = {}
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"), initializer=init_pair,
                             initargs=(env.config, policy, digest, archive, student_hash)) as pool:
        for name, cases in batches.items():
            teacher_rows, student_rows = zip(*pool.map(run_pair, cases))
            if sha256(archive) != student_hash or sha256(policy) != digest:
                raise ValueError("Frozen policy changed during evaluation")
            reports = {}
            for role, rows, key in (("teacher", teacher_rows, digest), ("student", student_rows, student_hash)):
                summary = summarize(rows, "ordinary" if name == "fresh" else name)
                reports[role] = {**summary, "trials": rows, "policy_sha256": key, "batch": name,
                                 "interface_signature": env.interface_signature}
                print(f"{name} {role} strict {summary['successes']}/{len(rows)}, air releases {summary['air_releases']}")
            results[name] = compare(cases, **reports)
            for role, report in reports.items():
                write_json(run / f"{role}_{name}.json", report)
                results[name][role] = {k: v for k, v in report.items() if k not in ("trials", "xy_yaw_wins_trials")}
    write_json(run / "comparison.json", results)


def main():
    args = setdown_student_args(sys.argv[1:])
    if args.dry_run:
        return
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    run = ROOT / "runs" / args.run_name
    with SetdownEvaluation(config=load_config(), reward_variant="improved") as env:
        archive, student_hash, digest = distill(args, run, env)
        evaluate(args, run, env, archive, student_hash, digest)


if __name__ == "__main__":
    main()
