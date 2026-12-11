"""Supervise a camera student on its own guarded grasp and transport trajectories."""

from pathlib import Path

import numpy as np
import torch
from stable_baselines3 import SAC
from torch.nn import functional as F

from .camera_student_data import training_data
from .cube_camera_audit import deterministic_inference
from .distill_teacher import deterministic_mean, read_json, sample_replay
from .env import ROOT
from .environment_factory import make_environment
from .evaluate import resolve_policy_device, verify_run_sources
from .policy_review import review_policy
from .side_grasp_evaluation import checked_actor
from .train import snapshot_sources
from .train_teacher import sha256, write_json
from scripts.run_experiment import camera_distill_parser


METHOD = "supervised distillation on guarded camera-student trajectories"
STRENGTHS = (.50, .25, 1.)
UPDATES = 1536


@torch.no_grad()
def errors(actor, camera, labels, focus, risk, anchors, anchor_labels, retained=None, behavior=None):
    predicted = deterministic_mean(actor, camera)
    squared = (predicted-labels).square()
    result = {"camera_rmse": squared.mean().sqrt().item(), "focus_rmse": squared[focus].mean().sqrt().item(),
              "risk_rmse": squared[risk].mean().sqrt().item() if risk.any() else None,
              "anchor_rmse": (deterministic_mean(actor, anchors)-anchor_labels).square().mean().sqrt().item()}
    if retained is not None:
        result["successful_behavior_rmse"] = (predicted[retained]-behavior[retained]).square().mean().sqrt().item()
    return result


def train_actor(student, teacher, data, replay, seed, device):
    actor = student.actor
    camera = torch.as_tensor(data["camera"], device=device)
    target = torch.as_tensor(data["teacher_action"], device=device)
    check = torch.as_tensor(data["check"], device=device)
    focus = torch.as_tensor(data["focus"], device=device)
    risk = torch.as_tensor(data["risk"], device=device)
    ids = torch.arange(len(camera), device=device)
    general_ids, focus_ids, risk_ids = ids[~check], ids[~check & focus], ids[~check & risk]
    retain_successes = "retain_success" in data
    general_targets = target
    retention_check = ()
    if retain_successes:
        retained = torch.as_tensor(data["retain_success"], device=device)
        general_ids = ids[~check & retained]
        if not len(general_ids) or not (check & retained).any():
            raise ValueError("Need original-student successes in both training and action validation")
        general_targets = torch.as_tensor(data["behavior_action"], device=device)
        retention_check = (retained[check], general_targets[check])
    anchors, anchor_check, population = sample_replay(replay, seed, device, fit_rows=12288, check_rows=1536)
    with torch.no_grad():
        anchor_targets = deterministic_mean(teacher, anchors)
        check_targets = deterministic_mean(teacher, anchor_check)
    rng = torch.Generator(device=device).manual_seed(seed)

    def batch_indices(size, count):
        return torch.randint(size, (count,), generator=rng, device=device)

    check_args = (camera[check], target[check], focus[check], risk[check], anchor_check, check_targets, *retention_check)
    layers = torch.nn.ModuleList([actor.latent_pi, actor.mu])
    optimizer = torch.optim.Adam(layers.parameters(), lr=4e-5)
    original = {k: v.detach().clone() for k, v in layers.state_dict().items()}
    history = [dict(updates=0, **errors(actor, *check_args))]
    best_score, best_step, best = float("inf"), None, None
    for step in range(1, UPDATES+1):
        if step == 1025:
            optimizer.param_groups[0]["lr"] *= .25
        rare = risk_ids if len(risk_ids) else focus_ids
        general = general_ids[batch_indices(len(general_ids), 64)]
        physical = torch.cat((focus_ids[batch_indices(len(focus_ids), 96)], rare[batch_indices(len(rare), 32)]))
        clean = batch_indices(len(anchors), 64)
        inputs = torch.cat((camera[general], camera[physical], anchors[clean]))
        labels = torch.cat((general_targets[general], target[physical], anchor_targets[clean]))
        prediction = deterministic_mean(actor, inputs)
        loss = F.smooth_l1_loss(prediction, labels, beta=.1)
        if retain_successes:
            loss = loss + .25*F.smooth_l1_loss(prediction[:len(general)], labels[:len(general)], beta=.1)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        if step % 128 == 0:
            metrics = errors(actor, *check_args)
            history.append(dict(updates=step, **metrics))
            score = metrics["focus_rmse"] + .25*(metrics["camera_rmse"] + metrics["anchor_rmse"])
            score += metrics.get("successful_behavior_rmse", 0.)
            if score < best_score:
                best_score, best_step = score, step
                best = {k: v.detach().clone() for k, v in layers.state_dict().items()}
    if best is None or not np.isfinite(best_score):
        raise ValueError("No finite validation checkpoint")
    return layers, original, best, check_args, {"updates_executed": UPDATES, "selected_update": best_step,
            "validation": history, "replay_population": population, "clean_anchor_fit": len(anchors),
            "clean_anchor_check": len(anchor_check), "action_loss": "smooth L1, beta 0.1"}


def train(args):
    group = args.registration.resolve().parent
    plan = read_json(args.registration)
    parent, teacher_path, replay = (Path(plan[k]) for k in ("student", "teacher", "replay"))
    weights = Path(plan["detector_run"])/"fit/weights/best.pt"
    sources = {ROOT/path: digest for path, digest in plan["scoring_sources_sha256"].items()}
    sources.update({ROOT/"scripts/hardware/estimate_cube_yaw.py": plan["yaw_sha256"], parent: plan["student_sha256"],
                    teacher_path: plan["teacher_sha256"], replay: plan["replay_sha256"], weights: plan["detector_sha256"]})
    if any(sha256(path) != digest for path, digest in sources.items()):
        raise ValueError("Frozen policy, replay, detector, yaw or scoring source differs")
    verify_run_sources(parent.parent)
    verify_run_sources(teacher_path.parents[2])
    base = read_json(parent.parent / "run_config.json")
    if base["teacher_sha256"] != plan["teacher_sha256"] or base["replay_sha256"] != plan["replay_sha256"]:
        raise ValueError("Teacher/replay do not match the original student provenance")
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or args.workers < 1 or args.round not in (1, 2)):
        raise ValueError("Choose a new run name, positive workers and round 1 or 2")
    device = resolve_policy_device("cuda")
    deterministic_inference()
    run = ROOT/"runs"/args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    seed = 123701 + args.round
    protocol = {"registration_sha256": sha256(args.registration), "round": args.round, "seed": seed,
                "source_student_sha256": plan["student_sha256"], "teacher_sha256": plan["teacher_sha256"],
                "detector_sha256": plan["detector_sha256"], "yaw_sha256": plan["yaw_sha256"],
                "collection": "Camera student executes every issued 6D action; stale frames have no target row.",
                "labels": "Frozen SAC on simultaneous simulator state with the executed student's action history",
                "batch": {"all_camera": 64, "grasp_transport": 96, "near_risk_onset": 32, "teacher_replay": 64},
                "fit_steps": UPDATES, "learning_rate": [4e-5, 1e-5], "steps_at_first_rate": 1024,
                "selection": "lowest validation focus RMSE + 0.25 * (camera RMSE + clean anchor RMSE) every 128 updates",
                "parameter_fractions_in_order": STRENGTHS, "gpu": torch.cuda.get_device_name(device),
                "torch": str(torch.__version__), "cuda": torch.version.cuda, "reward_updates": 0}
    if args.round == 2:
        protocol["batch"]["original_success_camera"] = protocol["batch"].pop("all_camera")
        protocol["preservation_labels"] = "Original student's executed commands from its own strict-success training episodes"
        protocol["successful_behavior_row_weight"] = 2.
        protocol["selection"] += "; add validation RMSE against the original student's own successful actions"
    write_json(run/"protocol.json", protocol)
    data, episodes, manifests = training_data(plan, group, args.round, args.workers)
    if args.round == 2:
        original_end = plan["training_seed_start"] + len(plan["rounds"][0])*plan["episodes_per_batch"]
        safe_seeds = [e["seed"] for e in episodes if e["strict"] and e["seed"] < original_end]
        data["retain_success"] = np.isin(data["seed"], safe_seeds)
    write_json(run/"trajectory_replay.json", {"audits": manifests, "episodes": episodes})
    with make_environment("bounded", config=base["config"]) as env:
        checked_actor(parent, plan["student_sha256"], env, student=True)
        teacher_model = checked_actor(teacher_path, plan["teacher_sha256"], env)
        cpu_labels = teacher_model.predict(data["state"][:64], deterministic=True)[0]
        teacher = teacher_model.actor.to(device).requires_grad_(False).eval()
        with torch.no_grad():
            states = torch.as_tensor(data["state"], device=device)
            data["teacher_action"] = torch.cat([deterministic_mean(teacher, part)
                                               for part in states.split(4096)]).cpu().numpy()
        np.testing.assert_allclose(data["teacher_action"][:64], cpu_labels, atol=2e-5, rtol=1e-5)
        dataset = run/"camera_teacher_pairs.npz"
        with dataset.open("xb") as stream:
            np.savez_compressed(stream, **data)
        dataset_sha = sha256(dataset)
        student = SAC.load(parent, device=device)
        write_json(run/"run_config.json", {k: base[k] for k in ("config", "interface", "interface_signature", "pose_protocol")}
                   | {"effective": {**base["effective"], "method": METHOD, "seed": seed}, "simulation_only": True,
                      "teacher_sha256": plan["teacher_sha256"], "source_student_sha256": plan["student_sha256"],
                      "replay_sha256": plan["replay_sha256"], "pair_data_sha256": dataset_sha, "student_reward_updates": 0})
        layers, original, best, check_args, fit = train_actor(student, teacher, data, replay, seed, device)
        candidates = []
        for fraction in STRENGTHS:
            layers.load_state_dict({k: torch.lerp(original[k], best[k], fraction) for k in original})
            student.imitation_training = {**student.imitation_training, "method": METHOD, "dataset_sha256": dataset_sha,
                                          "source_student_sha256": plan["student_sha256"], "parameter_fraction": fraction}
            path = run/f"student_{round(100*fraction):03d}.zip"
            student.save(path)
            digest = sha256(path)
            saved = checked_actor(path, digest, env, student=True)
            review = review_policy(saved)
            candidates.append({"policy": str(path), "sha256": digest, "fraction": fraction,
                               "action_authority": review["policy_action_authority"],
                               "task_rule_assistance": review["policy_review"]["task_rule_assistance"],
                               "check": errors(student.actor, *check_args)})
    check_episodes = sum((e["seed"]-plan["training_seed_start"]) % 8 == 7 for e in episodes)
    counts = {}
    for name, mask, episode_count in (("fit", ~data["check"], len(episodes)-check_episodes),
                                      ("check", data["check"], check_episodes)):
        counts[name] = {"episodes": episode_count, "commands": int(mask.sum())}
        for field in ("focus", "risk", "loaded", "transport"):
            counts[name][field] = int((mask & data[field]).sum())
        if "retain_success" in data:
            counts[name]["retain_success"] = int((mask & data["retain_success"]).sum())
    write_json(run/"distillation.json", {"dataset_sha256": dataset_sha, "counts": counts, "fit": fit,
                                        "candidates": candidates, "student_reward_updates": 0})
    print(f"Matched {len(episodes)} student rollouts, {len(data['seed'])} authorized commands; {len(candidates)} saved actors.", flush=True)


if __name__ == "__main__":
    arguments = camera_distill_parser().parse_args()
    if arguments.dry_run:
        print("Dry run. No trajectories read or student trained.")
    else:
        train(arguments)
