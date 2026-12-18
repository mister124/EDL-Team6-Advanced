"""Conservative, simulation-only SAC experiments from the frozen side student.

Reward geometry is privileged training information, never an inference override.
This does not model YOLO, occlusion, held-pose switching or the real servo driver.
"""

import argparse
import hashlib
import json
import platform
import shutil
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch
from stable_baselines3 import SAC

from edl_hardware.policy_inference import SIDE_STUDENT_SHA, load_verified_policy
from .env import ROOT
from .environment_factory import make_environment
from .side_grasp_evaluation import checked_actor, rollout
from .task import GOAL_XY, GOAL_HALF, supporting_face_vertices
from .side_grasp import SideGeometry
from .teacher_physics import TeacherTrainingPhysics
from .vision_sac import HeadConstraint, prefit_critics


PARENT = ROOT / "runs/releases/side-grasp-yolo-20261212/student_256x224.zip"


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def reward_terms(before, after, action, midpoint, grip_range):
    """Penalize a closing request while far away, loaded retreat and airborne loss.

    Retreat means increasing goal distance, not negative world X: legitimate
    travel can require negative X. No returned value changes an action or target.
    """
    target = grip_range[0] + (float(action[5]) + 1.) * .5 * (grip_range[1] - grip_range[0])
    closing = target < before["joint_positions"][-1] - .01
    far = np.linalg.norm(midpoint - before["cube_xyz"]) > .025
    early = bool(closing and far and not before["both_jaws_loaded"])
    retreat = 0.
    if before["both_jaws_loaded"] and after["both_jaws_loaded"]:
        retreat = max(0., float(np.linalg.norm(after["cube_xyz"][:2] - GOAL_XY)
                               - np.linalg.norm(before["cube_xyz"][:2] - GOAL_XY)))
    loss = bool(before["both_jaws_loaded"] and not before["floor_contact"]
                and not after["both_jaws_loaded"] and not after["floor_contact"])
    return dict(early_close_request=int(early), loaded_retreat_m=retreat, airborne_contact_loss=int(loss))


class Practice(gym.Wrapper):
    def __init__(self, variant):
        super().__init__(TeacherTrainingPhysics(reward_variant="improved"))
        self.variant = variant
        self.geometry = SideGeometry(self.env) if variant == "margins" else None
        self.seen_lift = False
        self.seen_grip = False
        self.seen_landing = False

    def reset(self, **kwargs):
        self.seen_lift = False
        self.seen_grip = False
        self.seen_landing = False
        return self.env.reset(**kwargs)

    def step(self, action):
        e = self.env
        before = e._state()
        midpoint = e.data.site_xpos[[e.eef, e.tip]].mean(axis=0).copy()
        obs, base, terminated, truncated, info = e.step(action)
        after = e._state()
        terms = reward_terms(before, after, action, midpoint, e.control["gripper_range_rad"])
        penalty = (.2 * terms["early_close_request"] if self.variant in ("timing", "combined") else 0.)
        if self.variant in ("transport", "combined"):
            penalty += 100. * terms["loaded_retreat_m"] + 2. * terms["airborne_contact_loss"]
        if self.variant == "margins":
            # Penalize the first bilateral grip with off-face forces, once per episode.
            first_grip = bool(after["both_jaws_loaded"] and not self.seen_grip)
            self.seen_grip |= first_grip
            fraction = self.geometry.measure(after)["side_force_fraction"] if first_grip else None
            grip_penalty = 2. * max(0., .5 - fraction) if first_grip else 0.
            self.seen_lift |= bool(e.monitor.lifted)
            # The first supporting contact after a lift needs a 5 mm face margin.
            first_landing = bool(self.seen_lift and not self.seen_landing and after["floor_contact"] and not before["floor_contact"]
                                 and np.linalg.norm(after["cube_xyz"][:2] - GOAL_XY) < .03)
            self.seen_landing |= first_landing
            vertices = supporting_face_vertices(after["cube_xyz"], after["cube_rotation"]) if first_landing else None
            margin = float(GOAL_HALF - np.max(np.abs(vertices[:, :2] - GOAL_XY))) if first_landing else None
            landing_penalty = 1000. * max(0., .005 - margin) if first_landing else 0.
            penalty += grip_penalty + landing_penalty
            terms.update(first_grip=int(first_grip), first_grip_side_fraction=fraction,
                         first_landing=int(first_landing), first_landing_margin_m=margin,
                         grip_margin_penalty=grip_penalty, landing_margin_penalty=landing_penalty)
        return obs, base - penalty, terminated, truncated, dict(info, tune_terms=terms, tune_penalty=penalty)


class ConservativeSAC(SAC):
    def _update_learning_rate(self, optimizers):
        super()._update_learning_rate(optimizers)
        for group in self.critic.optimizer.param_groups:
            group["lr"] = 3e-4


def evaluate(path, signature, seeds):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    env = make_environment("bounded", reward_variant="improved")
    try:
        actor = checked_actor(path, digest, env, student=True)
        if actor.interface_signature != signature:
            raise ValueError("Interface changed")
        rows = []
        for seed in seeds:
            totals = dict(early_close_request=0, loaded_retreat_m=0., airborne_contact_loss=0)
            previous = None

            def capture(e, frame, info):
                nonlocal previous
                current = e._state()
                if previous is not None:
                    before, midpoint = previous
                    terms = reward_terms(before, current, e.previous_action, midpoint,
                                         e.control["gripper_range_rad"])
                    for key, value in terms.items():
                        totals[key] += value
                previous = current, e.data.site_xpos[[e.eef, e.tip]].mean(axis=0).copy()

            row = rollout(env, actor, seed, capture=capture)
            rows.append(dict(row, tune_diagnostics=totals))
    finally:
        env.close()
    return dict(sha256=digest, seeds=seeds, trials=rows,
                side_successes=sum(r["success"] for r in rows),
                physical_placements=sum(r["physical_placement"] for r in rows))


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-name", required=True)
    p.add_argument("--parent", type=Path, default=PARENT)
    p.add_argument("--variant", choices=("timing", "transport", "combined", "margins"), default="combined")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    p.add_argument("--steps", type=int, default=8192)
    p.add_argument("--seed", type=int, default=619120)
    p.add_argument("--eval-seed", type=int, default=61922000)
    p.add_argument("--episodes", type=int, default=20)
    p.add_argument("--compare", type=Path, help="Evaluate a frozen candidate; perform no training")
    p.add_argument("--candidate-sha256", help="Required exact digest when using --compare")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    return p


def train(args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or "/" in args.run_name or "\\" in args.run_name):
        raise ValueError("Use a new single directory name")
    if args.seed < 10 or args.eval_seed < 10 or args.episodes < 1:
        raise ValueError("Reserve final seeds 0..9; require at least one evaluation episode")
    if args.compare and (not args.candidate_sha256 or
            hashlib.sha256(args.compare.read_bytes()).hexdigest() != args.candidate_sha256):
        raise ValueError("Candidate SHA256 missing or mismatched")
    if args.steps < 256 or args.steps % 256 or (args.smoke and (args.steps != 256 or args.episodes != 2)):
        raise ValueError("Use multiples of 256; smoke requires --steps 256 --episodes 2")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; do not silently change training device")
    parent, review, config, signature = load_verified_policy(args.parent)
    if review["policy_sha256"] != SIDE_STUDENT_SHA or parent._n_updates != 0:
        raise ValueError("Expected the original distilled side student, not a previous candidate")
    if args.dry_run:
        print("Verified parent", SIDE_STUDENT_SHA, "device", args.device, "no training")
        return
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    source = run / "source"
    source.mkdir()
    dependencies = [Path(__file__), ROOT / "edl_advanced/vision_sac.py",
                    ROOT / "edl_advanced/teacher_physics.py", ROOT / "edl_advanced/reward.py",
                    ROOT / "edl_advanced/control_candidate.py", ROOT / "edl_advanced/env.py",
                    ROOT / "scripts/run_experiment.py"]
    for dependency in dependencies:
        shutil.copyfile(dependency, source / dependency.name)
    torch.set_num_threads(1)
    metadata = dict(arguments={k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
                    parent_sha256=SIDE_STUDENT_SHA, interface_signature=signature, config=config,
                    platform=platform.platform(), torch=torch.__version__, device=args.device,
                    method="distilled side actor + head-constrained SAC; fresh critics",
                    imitation_training=parent.imitation_training, hardware_verified=False,
                    camera_observation_verified=False, simulation_state_observation=True,
                    action_override=False, max_warmup_logit_rms=.002,
                    source_hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in dependencies},
                    source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    write(run / "config.json", metadata)
    seeds = list(range(args.eval_seed, args.eval_seed + args.episodes))
    baseline = evaluate(args.parent, signature, seeds)
    write(run / "parent_evaluation.json", baseline)
    if args.compare:
        comparison = evaluate(args.compare, signature, seeds)
        write(run / "candidate_evaluation.json", comparison)
        print("Paired placements", baseline["physical_placements"], comparison["physical_placements"],
              "episodes", args.episodes, "hardware unverified", flush=True)
        return
    env = Practice(args.variant)
    try:
        warm = 128 if args.smoke else 2048
        model = ConservativeSAC("MlpPolicy", env, device=args.device, seed=args.seed,
            buffer_size=max(args.steps, 4096), learning_starts=warm, learning_rate=2e-6,
            train_freq=1, gradient_steps=1, batch_size=128, ent_coef="auto_0.01",
            use_sde=True, use_sde_at_warmup=True, sde_sample_freq=4,
            policy_kwargs=dict(net_arch=dict(pi=[256, 224], qf=[256, 256]), log_std_init=-5.3, clip_mean=2.))
        model.actor.load_state_dict(parent.actor.state_dict(), strict=True)
        for parameter in model.actor.latent_pi.parameters():
            parameter.requires_grad_(False)
        with torch.no_grad():
            model.actor.log_std.fill_(-5.3)
        model.interface_signature = signature
        model.environment_version = parent.environment_version
        model.imitation_training = dict(parent.imitation_training, warm_start_sha256=SIDE_STUDENT_SHA)
        model.side_parent_training = metadata
        model.learn(warm, reset_num_timesteps=False)
        observations, prefit = prefit_critics(model, 4 if args.smoke else 512)
        with torch.no_grad():
            anchor = parent.actor.to(args.device)
            if not torch.equal(anchor(observations, deterministic=True),
                               model.actor(observations, deterministic=True)):
                raise ValueError("Warm-start actor drifted before SAC updates")
        constraint = HeadConstraint(model.actor, observations)
        projections = []
        # Project every update, not merely at checkpoint boundaries.
        for step in range(warm, args.steps):
            model.learn(1, reset_num_timesteps=False)
            projections.append(constraint.project())
            with torch.no_grad():
                model.actor.log_std.clamp_(-6., -4.)
            if (step + 1) % 256 == 0:
                checkpoint = run / f"policy_{step+1:07d}.zip"
                model.save(checkpoint)
                print("Checkpoint", checkpoint.name, "updates", model._n_updates, flush=True)
        candidate = run / f"policy_{args.steps:07d}.zip"
        comparison = evaluate(candidate, signature, seeds)
        write(run / "candidate_evaluation.json", comparison)
        report = dict(parent_sha256=SIDE_STUDENT_SHA, candidate_sha256=comparison["sha256"],
            steps=model.num_timesteps, updates=model._n_updates, smoke=args.smoke,
            episodes=args.episodes, parent_placements=baseline["physical_placements"],
            candidate_placements=comparison["physical_placements"],
            parent_side_successes=baseline["side_successes"], candidate_side_successes=comparison["side_successes"],
            prefit=prefit, max_unconstrained_logit_rms=max(p["unconstrained_max_axis_logit_rms"] for p in projections),
            hardware_verified=False, candidate_selected=False,
            selection_note="Development only. Require independent paired full-task and sensor-stress checks; smoke cannot select a model.")
        write(run / "summary.json", report)
        print(json.dumps(report), flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    train(parser().parse_args())
