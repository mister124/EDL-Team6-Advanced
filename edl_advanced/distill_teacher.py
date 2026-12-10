"""Distill a frozen full-task SAC mean policy on CUDA using the teacher's training replay."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.save_util import load_from_pkl
from torch import nn

from .env import ROOT
from .environment_factory import controller_from_snapshot, make_environment
from .evaluate import check_policy_interface, resolve_policy_device, verify_run_sources
from .policy_review import require_learned_actions
from .student_data import sha256, write_json
from .train import snapshot_sources
from scripts.run_experiment import distillation_parser


METHOD = "supervised SAC actor feature and action distillation"
FIT_ROWS, CHECK_ROWS, BOX_PROBES, FEATURE_PROBES = 49152, 4096, 4096, 512
UPDATES, BATCH = 3072, 512
SECOND_WIDTHS = (128, 224, 256)
HOLDOUT_START = 52980000


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def teacher_inputs(policy):
    run = policy.parent
    verify_run_sources(run)
    snapshot = read_json(run / "run_config.json")
    metrics = read_json(run / "metrics.json")
    directory = run / metrics["checkpoint"].replace("\\", "/")
    sealed = read_json(directory / "checkpoint.json")
    digest = sha256(policy)
    if (policy.name != "policy_final.zip" or digest != metrics["policy_sha256"]
            or digest != sealed["sha256"]["policy.zip"] or metrics["steps_completed"] != sealed["steps"]
            or snapshot["effective"]["smoke"] or controller_from_snapshot(snapshot) != "bounded"):
        raise ValueError("Expected the final policy of a sealed, full bounded training run")
    replay = directory / "replay.pkl"
    if sha256(replay) != sealed["sha256"][replay.name]:
        raise ValueError("Teacher replay hash differs from the sealed checkpoint")
    reference = read_json(directory / "development.json")
    seeds = [row["seed"] for row in reference["trials"]]
    if (reference["policy_sha256"] != digest or reference["episodes"] != 50 or len(seeds) != 50
            or seeds != list(range(seeds[0], seeds[0] + 50)) or seeds[0] < 10
            or sum(row["success"] for row in reference["trials"]) != reference["successes"]
            or set(seeds).intersection(range(HOLDOUT_START, HOLDOUT_START + 50))):
        raise ValueError("Expected a distinct 50-seed development reference for the supplied teacher")
    return snapshot, sealed, replay, reference


def sample_replay(path, seed, device, *, fit_rows=None, check_rows=None):
    fit_rows = FIT_ROWS if fit_rows is None else fit_rows
    check_rows = CHECK_ROWS if check_rows is None else check_rows
    replay = load_from_pkl(path)
    rows = replay.observations[:replay.size()].reshape(-1, 26)
    if min(fit_rows, check_rows) < 1 or len(rows) < fit_rows + check_rows:
        raise ValueError("Insufficient training replay for disjoint fit and action-check samples")
    indices = np.random.default_rng(seed).choice(len(rows), fit_rows + check_rows, replace=False)
    sampled = torch.as_tensor(rows[indices], device=device)
    return sampled[:fit_rows], sampled[fit_rows:], len(rows)


@torch.no_grad()
def fit_affine(layer, inputs, targets, weights=None):
    """Solve the layer's supervised least-squares objective in float64 on the input device."""
    inputs = inputs.double()
    design = torch.cat((inputs, torch.ones_like(inputs[:, :1])), dim=1)
    residual = targets - layer.double()(inputs)
    initial = residual.square().mean().sqrt().item()
    if weights is not None:
        design = weights * design
        residual = weights * residual
    # Independent calibration probes span columns that are inactive in the replay.
    delta = torch.linalg.lstsq(design, residual).solution
    layer.weight.add_(delta[:-1].T)
    layer.bias.add_(delta[-1])
    fitted = (targets - layer(inputs)).square().mean().sqrt().item()
    layer.float()
    return {"initial_rmse": initial, "fitted_rmse_float64": fitted}


@torch.no_grad()
def fit_features(teacher, student, states, width, rng):
    """Match two hidden preactivations and the teacher's pre-clipping action logits."""
    device = states.device
    box = torch.rand((BOX_PROBES, states.shape[1]), device=device, generator=rng) * 2 - 1
    x = torch.cat((states, box)).double()
    first, second = teacher.latent_pi[0], teacher.latent_pi[2]
    z1 = first(x)
    layer1 = fit_affine(student.latent_pi[0], x, z1)
    h1 = z1.relu()
    z2 = second(h1)
    h2 = z2.relu()
    # Rank features on physical training observations only. Keep their original order.
    importance = h2[:len(states)].square().mean(0) * teacher.mu[0].weight.square().sum(0)
    kept = importance.topk(width).indices.sort().values
    student_h1 = student.latent_pi[:2].double()(x)
    layer2 = fit_affine(student.latent_pi[2], student_h1, z2[:, kept])
    student_h2 = student.latent_pi[2:].double()(student_h1)
    teacher_logits = teacher.mu[0](h2)
    # Some ReLUs never fire in replay. Small positive latent probes make their
    # coefficients identifiable without giving a student any teacher weights.
    probes = torch.rand((FEATURE_PROBES, width), device=device, dtype=x.dtype, generator=rng)
    teacher_probes = x.new_zeros((FEATURE_PROBES, h2.shape[1]))
    teacher_probes[:, kept] = probes
    # Give physical behavior priority over synthetic inputs when compressing the head.
    weights = torch.ones_like(student_h2[:, :1])
    weights[len(states):] = .05
    inputs = torch.cat((student_h2, probes))
    labels = torch.cat((teacher_logits, teacher.mu[0](teacher_probes)))
    weights = torch.cat((weights, weights.new_full((FEATURE_PROBES, 1), .05)))
    head = fit_affine(student.mu[0], inputs, labels, weights)
    student.float()
    return {"first_hidden": layer1, "second_hidden": layer2, "retained_second_features": kept.tolist(),
            "action_logits": head}


def deterministic_mean(actor, x):
    return actor.mu(actor.latent_pi(x)).tanh()


def fit_student(teacher, student, states, check, width, seed):
    actor = student.actor
    rng = torch.Generator(device=states.device).manual_seed(seed)
    with torch.no_grad():
        targets = deterministic_mean(teacher, states.double()).float()
        check_targets = deterministic_mean(teacher, check.double()).float()
        initial = (deterministic_mean(actor, check) - check_targets).square().mean().sqrt().item()
        fits = fit_features(teacher, actor, states, width, rng)
    layers = nn.ModuleList([actor.latent_pi, actor.mu])
    optimizer = torch.optim.Adam(layers.parameters(), lr=0.00015)
    updates = UPDATES if width < teacher.latent_pi[2].out_features else 0
    best_error, best_state = float("inf"), None
    history = []
    for step in range(updates + 1):
        if step % 512 == 0:
            with torch.no_grad():
                error = (deterministic_mean(actor, check) - check_targets).abs()
                rmse = error.square().mean().sqrt().item()
                history.append({"adam_updates": step, "check_action_rmse": rmse, "check_action_max_abs": error.max().item()})
                if rmse < best_error:
                    best_error, best_step = rmse, step
                    best_state = {k: v.detach().clone() for k, v in layers.state_dict().items()}
        if step == updates:
            break
        if step in (1536, 2560):
            optimizer.param_groups[0]["lr"] *= .25
        ids = torch.randint(len(states), (BATCH,), device=states.device, generator=rng)
        loss = (deterministic_mean(actor, states[ids]) - targets[ids]).square().mean()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
    layers.load_state_dict(best_state)
    return {"device": str(next(actor.parameters()).device), "initial_check_action_rmse": initial,
            "supervised_affine_fits": 3, "features": fits, "adam_updates_executed": updates,
            "selected_adam_update": best_step, "action_checks": history,
            "deterministic_actor_parameters": sum(p.numel() for p in layers.parameters())}


def score(run, checkpoint, start, output):
    # Reload one policy in a fresh CPU process, using the project's ordinary unwrapped evaluator.
    subprocess.run([sys.executable, "-m", "edl_advanced.evaluate", "--run-dir", str(run),
                    "--policy", str(checkpoint), "--controller", "bounded", "--device", "cpu",
                    "--episodes", "50", "--seed-start", str(start), "--output", str(output)], cwd=ROOT, check=True)
    report = read_json(output)
    if (report["policy_sha256"] != sha256(checkpoint) or report["policy_device"] != "cpu"
            or report["policy_action_authority"] != "learned_actor" or report["episodes"] != 50
            or [r["seed"] for r in report["trials"]] != list(range(start, start + 50))):
        raise ValueError("Evaluation policy, device, action source or seeds changed")
    return report


def paired(teacher, student):
    left, right = teacher["trials"], student["trials"]
    layouts = lambda rows: [(r["seed"], r["initial_cube_pose"]) for r in rows]
    if layouts(left) != layouts(right) or teacher["interface_signature"] != student["interface_signature"]:
        raise ValueError("Paired evaluation requires identical starting layouts and interface")
    lost = [a["seed"] for a, b in zip(left, right) if a["success"] and not b["success"]]
    gained = [a["seed"] for a, b in zip(left, right) if not a["success"] and b["success"]]
    return {"seed_start": left[0]["seed"], "episodes": len(left), "teacher_successes": teacher["successes"],
            "student_successes": student["successes"], "same_success_outcome": len(left) - len(lost) - len(gained),
            "teacher_only_success_seeds": lost, "student_only_success_seeds": gained,
            "identical_trial_records": sum(a == b for a, b in zip(left, right)),
            "teacher_sha256": teacher["policy_sha256"], "student_sha256": student["policy_sha256"]}


def train(args):
    device = resolve_policy_device("cuda")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    policy = args.teacher.resolve()
    snapshot, sealed, replay, reference = teacher_inputs(policy)
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    first = reference["trials"][0]["seed"]
    protocol = {"teacher": str(policy), "teacher_sha256": sha256(policy), "teacher_steps": sealed["steps"],
                "replay": str(replay), "replay_sha256": sealed["sha256"]["replay.pkl"],
                "source_development_sha256": sha256(replay.with_name("development.json")),
                "seed": args.seed, "fit_replay_rows": FIT_ROWS, "action_check_replay_rows": CHECK_ROWS,
                "box_probes": BOX_PROBES, "latent_probes": FEATURE_PROBES, "second_widths": SECOND_WIDTHS,
                "adam_batch_size": BATCH, "compact_adam_updates": UPDATES,
                "selection": "First width retaining all teacher successes on the known development batch; otherwise most retained, then total successes.",
                "development_seeds": [first, first + 49], "teacher_reference_successes": reference["successes"],
                "paired_holdout_seeds_after_freeze": [HOLDOUT_START, HOLDOUT_START + 49],
                "gpu": torch.cuda.get_device_name(device), "torch": str(torch.__version__), "cuda": torch.version.cuda}
    write_json(run / "protocol.json", protocol)
    effective = {"method": METHOD, "device": str(device), "seed": args.seed, "controller": "bounded",
                 "reward_variant": snapshot["effective"]["reward_variant"], "smoke": False}
    write_json(run / "run_config.json", {k: snapshot[k] for k in ("config", "interface", "interface_signature")}
               | {"effective": effective, "simulation_only": True, "student_rl_steps": 0})
    env = make_environment("bounded", config=snapshot["config"], reward_variant=effective["reward_variant"])
    try:
        teacher = SAC.load(policy, device=device)
        require_learned_actions(teacher)
        check_policy_interface(teacher, env)
        if (env.interface_signature != snapshot["interface_signature"] or teacher.num_timesteps != sealed["steps"]
                or teacher._n_updates != sealed["updates"] or not teacher.use_sde
                or list(map(type, teacher.actor.latent_pi)) != [nn.Linear, nn.ReLU, nn.Linear, nn.ReLU]
                or teacher.actor.net_arch != [256, 256] or list(map(type, teacher.actor.mu)) != [nn.Linear, nn.Hardtanh]):
            raise ValueError("Expected the sealed 256x256 clipped-mean, direct-action SAC teacher")
        states, check, population = sample_replay(replay, args.seed, device)
        target = teacher.actor.requires_grad_(False).double().eval()
        print(f"Fitting on {states.device} ({protocol['gpu']}); {len(states)} of {population} training observations.", flush=True)
        original = score(policy.parent, policy, first, run / "teacher_development.json")
        if original["trials"] != reference["trials"]:
            raise ValueError("Teacher's per-seed CPU results differ from its registered development reference")
        candidates = []
        for width in SECOND_WIDTHS:
            student = SAC("MlpPolicy", env, device=device, seed=args.seed, use_sde=True, buffer_size=1,
                          policy_kwargs={"net_arch": {"pi": [256, width], "qf": [16]},
                                         "clip_mean": target.clip_mean})
            student.environment_version, student.interface_signature = teacher.environment_version, env.interface_signature
            student.imitation_training = {"method": METHOD, "teacher_sha256": protocol["teacher_sha256"]}
            fit = fit_student(target, student, states, check, width, args.seed)
            archive = run / f"student_256x{width}.zip"
            student.save(archive)
            write_json(run / f"fit_256x{width}.json", fit)
            print(f"Distilled 256x{width} on {fit['device']}; evaluating the saved student.", flush=True)
            result = score(run, archive, first, run / f"development_256x{width}.json")
            comparison = paired(original, result)
            candidates.append({"file": archive.name, "width": width, **comparison})
            if not comparison["teacher_only_success_seeds"]:
                break
        selected = max(candidates, key=lambda c: (-len(c["teacher_only_success_seeds"]), c["student_successes"]))
        final = run / "policy_final.zip"
        shutil.copyfile(run / selected["file"], final)
        if sha256(final) != selected["student_sha256"]:
            raise ValueError("Frozen student digest changed")
        write_json(run / "frozen.json", {"file": final.name, "sha256": selected["student_sha256"],
                   "selected": selected, "development_candidates": candidates, "student_reward_updates": 0})
        holdout_teacher = score(policy.parent, policy, HOLDOUT_START, run / "teacher_holdout.json")
        holdout_student = score(run, final, HOLDOUT_START, run / "student_holdout.json")
        holdout = paired(holdout_teacher, holdout_student)
        write_json(run / "comparison.json", {"development": selected, "fresh_holdout": holdout,
                   "gpu": protocol["gpu"], "teacher_zip_bytes": policy.stat().st_size, "student_zip_bytes": final.stat().st_size})
        print(f"Frozen student {final.name}: development {selected['student_successes']}/50; "
              f"fresh paired batch {holdout['student_successes']}/50 (teacher {holdout['teacher_successes']}/50).", flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    parser = distillation_parser()
    args = parser.parse_args()
    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..") or args.seed < 0:
        parser.error("Choose a new run directory name and a nonnegative random seed")
    train(args)
