"""Train and assess direct-action PPO or SAC teachers using only physical action returns."""

from functools import partial
import json
from pathlib import Path
import shutil

import numpy as np
import torch
from stable_baselines3 import PPO, SAC
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from .env import ENVIRONMENT_VERSION, ROOT, load_config
from .environment_factory import make_environment
from .evaluate import check_policy_interface, resolve_policy_device, verify_run_sources
from .policy_review import PHYSICAL_PPO, PHYSICAL_SAC, gradient_updates, require_learned_actions
from .teacher_actor_network import read_json
from .teacher_physical_returns import PhysicalReturnPractice
from .teacher_stages import TeacherStageCurriculum
from .train import snapshot_sources
from .train_teacher import VALIDATION_START, assess, sha256, write_json
from scripts.run_experiment import physical_ppo_parser, validate_physical_ppo_args


class DecisionProgress(BaseCallback):
    def __init__(self, run, previous_physical):
        super().__init__()
        self.run = run
        self.previous_physical = previous_physical

    def _on_step(self):
        if self.num_timesteps % 1024 == 0:
            counts = self.training_env.env_method("counters")
            physical = self.previous_physical + sum(c["physical_steps"] for c in counts)
            temporary = self.run / "progress.tmp"
            temporary.write_text(json.dumps({"decisions": self.num_timesteps, "physical_steps": physical,
                                             "workers": counts}), encoding="utf-8")
            temporary.replace(self.run / "progress.json")
            print(f"{type(self.model).__name__} {self.num_timesteps} action samples, {physical} physical control steps", flush=True)
        return True


def initialize_input(model, config, seed, smoke):
    """Fold moments from unlabeled training resets into the stock input and value layers."""
    env = TeacherStageCurriculum(config)
    try:
        sample = np.asarray([env.reset(seed=seed + i)[0] for i in range(16 if smoke else 256)])
    finally:
        env.close()
    center = sample.mean(0)
    scale = np.maximum(sample.std(0), .10)
    # Reset previous actions contain only zero. Their normal operating range is the policy action space.
    scale[19:25] = 1.
    scale[25] = 1.
    with torch.no_grad():
        if isinstance(model, SAC):
            networks = [model.actor.latent_pi, *model.critic.q_networks]
        else:
            networks = (model.policy.mlp_extractor.policy_net, model.policy.mlp_extractor.value_net)
        for net in networks:
            layer = net[0]
            obs_weight = layer.weight[:, :len(center)]
            obs_weight.div_(torch.as_tensor(scale, device=layer.weight.device))
            layer.bias.sub_(obs_weight @ torch.as_tensor(center, device=layer.weight.device))
        if isinstance(model, SAC):
            model.critic_target.load_state_dict(model.critic.state_dict())
    return {"reset_count": len(sample), "center": center.tolist(), "scale": scale.tolist()}


def resume(manifest, raw, vector, args, device):
    previous = manifest.resolve().parents[2]
    verify_run_sources(previous)
    snapshot = read_json(previous / "run_config.json")
    state = read_json(manifest)
    effective = snapshot["effective"]
    sac = args.algorithm == "sac"
    method = PHYSICAL_SAC if sac else PHYSICAL_PPO
    if (effective["method"] != method or effective["workers"] != args.workers
            or effective["smoke"] != args.smoke or snapshot["demonstrations"] or snapshot["supervised_updates"]
            or snapshot["interface_signature"] != raw.interface_signature
            or sha256(manifest.parent / "policy.zip") != state["sha256"]["policy.zip"]):
        raise ValueError("Incompatible physical-return teacher checkpoint")
    hashes = read_json(previous / "source_sha256.json")
    for name in ("teacher_physical_returns", "teacher_option_learning", "teacher_physics", "teacher_stages",
                 "teacher_curriculum", "train_physical_ppo"):
        source = Path(__file__).with_name(f"{name}.py")
        expected = hashes[f"edl_advanced/{name}.py"]
        if sha256(source) != expected or sha256(previous / "source_snapshot" / source.name) != expected:
            raise ValueError(f"Physical teacher source differs: {source.name}")
    algorithm = SAC if sac else PPO
    model = algorithm.load(manifest.parent / "policy.zip", env=vector, device=device, force_reset=True)
    if sac:
        replay = manifest.parent / "replay.pkl"
        if sha256(replay) != state["sha256"]["replay.pkl"]:
            raise ValueError("Physical-return SAC replay differs")
        model.load_replay_buffer(replay)
    require_learned_actions(model)
    check_policy_interface(model, raw)
    if model.num_timesteps != state["steps"] or gradient_updates(model) != state["actor_optimizer_steps"]:
        raise ValueError("Saved optimizer or decision counter differs")
    model.set_random_seed(args.seed)
    return model, state, snapshot["input_initialization"]


def train(args):
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    snapshot_sources(run)
    config = load_config()
    device = resolve_policy_device(args.device)
    raw = make_environment("bounded", config=config, reward_variant="improved")
    vector = None
    try:
        sac = args.algorithm == "sac"
        algorithm = SAC if sac else PPO
        alternatives = 4 if args.smoke else 12
        envs = [partial(PhysicalReturnPractice, config, alternatives, stable_transport=sac) for _ in range(args.workers)]
        vector = DummyVecEnv(envs) if args.workers == 1 else SubprocVecEnv(envs, start_method="spawn")
        previous_count = attempts = 0
        if args.resume_from:
            model, state, normalization = resume(args.resume_from, raw, vector, args, device)
            previous_count = state["physical_steps"]
            attempts = state["development_attempts"]
        else:
            if sac:
                frequency = 1 if args.smoke else 8
                model = SAC("MlpPolicy", vector, seed=args.seed, device=device, gamma=0., learning_rate=.00035,
                            learning_starts=8 if args.smoke else 512, buffer_size=1000 if args.smoke else 240000,
                            batch_size=16 if args.smoke else 256, train_freq=frequency,
                            gradient_steps=frequency * args.workers, ent_coef="auto_0.12",
                            policy_kwargs={"net_arch": [128, 128]}, verbose=0)
                with torch.no_grad():
                    model.actor.log_std.weight.zero_()
                    model.actor.log_std.bias.fill_(-.35)
            else:
                model = PPO("MlpPolicy", vector, seed=args.seed, device=device, n_steps=16 if args.smoke else 128,
                            batch_size=16 if args.smoke else 128, n_epochs=8, gamma=0., gae_lambda=0.,
                            learning_rate=.00065, clip_range=.20, ent_coef=.006, vf_coef=.4,
                            policy_kwargs={"activation_fn": torch.nn.ReLU, "log_std_init": -.12,
                                           "net_arch": {"pi": [128, 128], "vf": [128, 128]}}, verbose=0)
            model.environment_version = ENVIRONMENT_VERSION
            model.interface_signature = raw.interface_signature
            normalization = initialize_input(model, config, 15000000 + args.seed, args.smoke)
        first = int(model.num_timesteps)
        if args.steps <= first:
            raise ValueError("The decision budget must exceed the parent's")
        effective = {"method": PHYSICAL_SAC if sac else PHYSICAL_PPO, "controller": "bounded", "reward_variant": "improved",
                     "seed": args.seed, "smoke": args.smoke, "steps": args.steps, "interval": args.interval,
                     "workers": args.workers, "device": device.type,
                     "rollout_size_per_worker": model.train_freq.frequency if sac else model.n_steps,
                     "alternatives_per_context": alternatives, "physical_control_horizon_per_decision": 4,
                     "stable_transport_reward": sac, "development_first_seed": 18980000 if sac else 15980000,
                     "validation_first_seed": VALIDATION_START}
        snapshot = {"config": config, "effective": effective, "interface_signature": raw.interface_signature,
                    "interface": raw.interface_spec(), "input_initialization": normalization,
                    "simulation_only": True, "demonstrations": 0, "supervised_updates": 0,
                    "parent_steps": first, "parent_physical_steps": previous_count,
                    "training_inputs": "sampled actions and their own simulated returns",
                    "context_collection": "training only; select among actor samples by realized rewards or random draw",
                    "initialization": f"restored reward-only {algorithm.__name__} checkpoint" if args.resume_from else "random"}
        if args.resume_from:
            snapshot["resume"] = {"manifest": str(args.resume_from.resolve()), "sha256": sha256(args.resume_from),
                                  "partial_episode_restored": False, "new_rollout_seed": args.seed}
        write_json(run / "run_config.json", snapshot)
        verify_run_sources(run)
        best = None
        met = False
        progress = DecisionProgress(run, previous_count)
        while model.num_timesteps < args.steps and not met:
            model.learn(min(args.interval, args.steps - model.num_timesteps), callback=progress, reset_num_timesteps=False)
            steps = int(model.num_timesteps)
            directory = run / "checkpoints" / str(steps)
            directory.mkdir(parents=True)
            policy_path = directory / "policy.zip"
            model.save(policy_path)
            hashes = {"policy.zip": sha256(policy_path)}
            if sac:
                model.save_replay_buffer(directory / "replay.pkl")
                hashes["replay.pkl"] = sha256(directory / "replay.pkl")
            frozen = algorithm.load(policy_path, device="cpu")
            require_learned_actions(frozen)
            digest = hashes["policy.zip"]
            counts = vector.env_method("counters")
            physical = previous_count + sum(c["physical_steps"] for c in counts)
            decisions = sum(c["sampled_actions"] for c in counts)
            if decisions != steps - first:
                raise ValueError("Decision counter differs from simulated action samples")
            print(f"{algorithm.__name__} teacher {steps}/{args.steps} decisions, {physical} physical control steps", flush=True)
            validation = assess(frozen, raw, VALIDATION_START, 1 if args.smoke else 10, directory / "validation.json", digest)
            rank = (validation["successes"], validation["lifts"], validation["grasps"], -validation["mean_final_goal_distance_m"])
            if best is None or rank > best:
                best = rank
                shutil.copyfile(policy_path, run / "policy_best.zip")
            if not args.smoke and validation["successes"] >= 8:
                start = effective["development_first_seed"] + 50 * attempts
                attempts += 1
                report = assess(frozen, raw, start, 50, directory / "development.json", digest)
                met = report["successes"] >= 45
            state = {"steps": steps, "physical_steps": physical, "actor_optimizer_steps": gradient_updates(frozen),
                     "development_attempts": attempts, "workers": counts, "sha256": hashes}
            write_json(directory / "checkpoint.json", state)
        shutil.copyfile(policy_path, run / "policy_final.zip")
        write_json(run / "metrics.json", {"steps_completed": steps, "parent_steps": first, "physical_steps": physical,
                   "new_physical_steps": physical - previous_count, "development_target_met": met,
                   "checkpoint": str(directory.relative_to(run)), "policy_sha256": digest,
                   "actor_optimizer_steps": state["actor_optimizer_steps"]})
    except BaseException as exc:
        write_json(run / "run_error.json", {"type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        if vector is not None:
            vector.close()
        raw.close()


if __name__ == "__main__":
    parser = physical_ppo_parser()
    args = parser.parse_args()
    validate_physical_ppo_args(parser, args)
    train(args)
