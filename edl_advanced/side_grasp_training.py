"""GPU SAC and replay distillation with fresh-run retries and paired, post-freeze evaluation."""

from functools import partial
import math
from pathlib import Path
import platform
import secrets

import torch
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from . import distill_teacher as kd
from .env import ENVIRONMENT_VERSION
from .environment_factory import make_environment
from .evaluate import check_policy_interface, verify_run_sources
from .policy_review import require_learned_actions, review_policy
from .side_grasp import PROTOCOL
from .side_grasp_evaluation import DEV_START, record, score
from .side_grasp_practice import SidePractice
from .train import snapshot_sources
from .train_teacher import Progress, parent_checkpoint, sha256, write_json


METHOD = "side-grasp SAC with simulated overhead visibility and opposing fingertip contact rewards"
DEV = range(DEV_START, DEV_START + 50)
BALANCED_STARTS = ("coverage", "contact_replay", "precision")


def training_env(config, output, practice="full"):
    keywords = ("curriculum_start", "is_success", "side_success", "grasped", "lifted", "carried", "termination_reason")
    if practice in ("stages", "dwell", "refinement", *BALANCED_STARTS):
        from .side_grasp_stages import SideStagePractice
        from .side_grasp_dwell import SideDwellPractice
        from .side_grasp_coverage import SideCoveragePractice
        from .side_grasp_refinement import SideRefinementPractice
        from .side_contact_replay import SideContactPractice
        from .side_grasp_precision import SidePrecisionPractice
        wrapper = {"stages": SideStagePractice, "dwell": SideDwellPractice, "coverage": SideCoveragePractice,
                   "refinement": SideRefinementPractice, "contact_replay": SideContactPractice,
                   "precision": SidePrecisionPractice}[practice]
        if practice in BALANCED_STARTS:
            keywords += ("balanced_training_layout",)
        return Monitor(wrapper(config), str(output), info_keywords=keywords+("practice_phase", "practice_skill_reached"))
    return Monitor(SidePractice(config), str(output), info_keywords=keywords)


def new_attempt(root, kind, index):
    path = root.with_name(f"{root.name}_{kind}_{index:04d}")
    path.mkdir(exist_ok=False)
    snapshot_sources(path)
    return path


def snapshot(raw, method, seed, **details):
    return {"config": raw.config, "interface": raw.interface_spec(), "interface_signature": raw.interface_signature,
            "simulation_only": True, "pose_protocol": PROTOCOL,
            "effective": {"controller": "bounded", "reward_variant": "improved", "smoke": False,
                          "method": method, "seed": seed, "device": "cuda", **details}}


def verify_side_checkpoint(manifest, raw):
    state = kd.read_json(manifest)
    run = manifest.parents[2]
    verify_run_sources(run)
    spec = kd.read_json(run / "run_config.json")
    if (state["method"] != METHOD or spec["pose_protocol"] != PROTOCOL
            or spec["interface_signature"] != raw.interface_signature):
        raise ValueError("Side-grasp training protocol or interface changed")
    hashes = kd.read_json(run / "source_sha256.json")
    modules = ["side_grasp", "side_grasp_practice", "teacher_physics", "teacher_curriculum"]
    if state.get("practice") in ("stages", "dwell", "refinement", *BALANCED_STARTS):
        modules.append("side_grasp_stages")
    if state.get("practice") == "refinement":
        modules.append("side_grasp_refinement")
    if state.get("practice") in ("dwell", *BALANCED_STARTS):
        modules.append("side_grasp_dwell")
    if state.get("practice") in BALANCED_STARTS:
        modules.extend(("side_grasp_coverage", "teacher_pose_coverage"))
    if state.get("practice") == "contact_replay":
        modules.append("side_contact_replay")
    if state.get("practice") == "precision":
        modules.append("side_grasp_precision")
    for module in modules:
        source = Path(__file__).with_name(module + ".py")
        if sha256(source) != hashes["edl_advanced/" + source.name]:
            raise ValueError(f"Side-grasp reward or physics source changed: {source.name}")
    for name in ("policy.zip", "replay.pkl"):
        if sha256(manifest.parent / name) != state["sha256"][name]:
            raise ValueError(f"Checkpoint hash mismatch: {name}")
    if state.get("practice") in BALANCED_STARTS:
        if sha256(manifest.with_name("layout_coverage.json")) != state["sha256"]["layout_coverage.json"]:
            raise ValueError("Training layout history differs from its checkpoint")
    return state


def train_chunk(run, parent, workers, requested_steps, seed, raw, practice="full"):
    policy = parent.with_name("policy.zip")
    side_parent = kd.read_json(parent).get("method") == METHOD
    if side_parent:
        previous = verify_side_checkpoint(parent, raw)
        if previous["workers"] != workers:
            raise ValueError("Replay worker count differs from the benchmark")
    else:
        _, previous = parent_checkpoint(parent, raw, False)
    parent_practice = previous.get("practice", "full")
    predecessor = {"coverage": "dwell", "refinement": "stages", "contact_replay": "coverage"}
    same_reward = parent_practice in (practice, predecessor.get(practice))
    continued = side_parent and same_reward
    if practice == "precision" and (not side_parent or parent_practice not in BALANCED_STARTS):
        raise ValueError("Precision practice needs a sealed balanced-layout SAC donor")
    if practice in predecessor and not continued:
        raise ValueError(f"{practice} requires a checkpoint and replay with its original {predecessor[practice]} reward")
    controls = math.ceil(requested_steps / (8 * workers)) * 8 * workers
    distribution = ({"empty": .32, "near": .27, "carrying": .23, "placing": .18} if practice in ("stages", "dwell")
                    else {"empty": .45, "near": .28, "loaded": .27})
    if practice in BALANCED_STARTS:
        distribution = {"uniform_empty": .42, "training_failure_weighted_empty": .36,
                        "near": .08, "carrying": .08, "placing": .06}
    if practice == "refinement":
        distribution = {"empty": .65, "near": .15, "carrying": .10, "placing": .10}
    spec = snapshot(raw, METHOD, seed, workers=workers, requested_new_controls=controls, practice=practice,
                    replay_capacity=120000, practice_distribution=distribution)
    spec.update(parent=str(parent), parent_sha256=sha256(parent), parent_policy_sha256=sha256(policy),
                restored_optimizers_and_replay=continued, partial_episode_restored=False,
                resume_episode="New worker seeds and empty episode histories at each run boundary.",
                initialization="full side-grasp checkpoint" if continued else "sealed reward-only SAC actor with fresh critics, optimizers and replay for the new reward",
                training_inputs="26D simulator state for actor; privileged geometry for scalar reward and reset only",
                demonstrations=0, supervised_updates=0)
    if practice in BALANCED_STARTS:
        spec["effective"].update(learning_rate=.00010, coverage_outcome="strict empty-hand side success",
                                 coverage_grid=[3, 3, 4], parent_reward="dwell")
    if practice == "contact_replay":
        from .side_contact_replay import SideContactReplay
        spec["effective"].update(contact_window=SideContactReplay.window, replay_batch_uniform_min=.70,
                                 failed_first_contact_batch_max=.15, opposed_first_contact_batch_max=.15)
    if practice == "precision":
        spec["effective"].update(learning_rate=.00008, parent_reward="dwell with fingertip margin and irreversible pose termination",
                                 new_reward_warmup_transitions=3072, contact_margin_m=.018, first_pose_violation_penalty=35.)
        if not continued:
            spec["initialization"] = "SAC actor and critic/target parameters from the donor; fresh optimizer, entropy tuning, replay and layout counts for the new reward"
    if practice == "refinement":
        from .side_grasp_refinement import ActorAverage
        spec["effective"].update(learning_rate=.00005, parent_reward="stages", actor_average_interval=ActorAverage.interval,
                                 actor_average_half_life=ActorAverage.half_life,
                                 optimizer_state="Keep online Adam moments when sealing the averaged SAC actor.")
    write_json(run / "run_config.json", spec)
    creators = [partial(training_env, raw.config, run / f"worker_{i}.monitor.csv", practice) for i in range(workers)]
    vector = DummyVecEnv(creators) if workers == 1 else SubprocVecEnv(creators, start_method="spawn")
    try:
        if continued:
            model = SAC.load(policy, env=vector, device="cuda", force_reset=True)
            require_learned_actions(model)
            model.load_replay_buffer(parent.with_name("replay.pkl"))
            if (model.num_timesteps, model._n_updates) != (previous["steps"], previous["updates"]):
                raise ValueError("Restored SAC counters differ from the checkpoint")
            model.set_random_seed(seed)
            if practice == "contact_replay":
                model.replay_buffer = SideContactReplay.resume(model.replay_buffer)
            if practice in (*BALANCED_STARTS, "refinement"):
                from stable_baselines3.common.utils import FloatSchedule
                model.learning_rate = spec["effective"]["learning_rate"]
                model.lr_schedule = FloatSchedule(model.learning_rate)
                if parent_practice in BALANCED_STARTS:
                    saved = kd.read_json(parent.with_name("layout_coverage.json"))
                    if len(saved) != workers:
                        raise ValueError("Expected one training layout history per worker")
                    for index, coverage in enumerate(saved):
                        vector.env_method("restore_coverage", coverage, indices=index)
        else:
            donor = SAC.load(policy, device="cpu")
            require_learned_actions(donor)
            check_policy_interface(donor, raw)
            model = SAC("MlpPolicy", vector, device="cuda", seed=seed, use_sde=True, sde_sample_freq=8,
                        use_sde_at_warmup=True, learning_starts=3072 if practice == "precision" else 768, batch_size=256, buffer_size=120000,
                        gamma=.99, tau=.005, learning_rate=spec["effective"].get("learning_rate", .00025), train_freq=8,
                        gradient_steps=4 * workers, ent_coef="auto_0.08", policy_kwargs={"net_arch": [256, 256]})
            model.actor.load_state_dict(donor.actor.state_dict())
            if practice == "precision":
                model.critic.load_state_dict(donor.critic.state_dict())
                model.critic_target.load_state_dict(donor.critic_target.state_dict())
            model.environment_version, model.interface_signature = ENVIRONMENT_VERSION, raw.interface_signature
            del donor
        check_policy_interface(model, raw)
        if next(model.actor.parameters()).device.type != "cuda":
            raise RuntimeError("Teacher training requires CUDA")
        first = model.num_timesteps
        print(f"{run.name}: CUDA SAC from {first} for {controls} transitions, {workers} CPU workers", flush=True)
        callbacks = [Progress(run, first+controls, first)]
        if practice == "refinement":
            average = ActorAverage()
            callbacks.append(average)
        model.learn(total_timesteps=controls, reset_num_timesteps=False, callback=callbacks)
        directory = run / "checkpoints" / str(model.num_timesteps)
        directory.mkdir(parents=True, exist_ok=False)
        model.save(directory / "policy.zip")
        model.save_replay_buffer(directory / "replay.pkl")
        state = {"method": METHOD, "practice": practice, "steps": int(model.num_timesteps), "updates": int(model._n_updates),
                 "workers": workers, "replay_transitions": model.replay_buffer.size() * workers,
                 "parent_manifest": str(parent), "parent_manifest_sha256": sha256(parent),
                 "sha256": {name: sha256(directory / name) for name in ("policy.zip", "replay.pkl")}}
        if practice in BALANCED_STARTS:
            coverage_file = directory/"layout_coverage.json"
            write_json(coverage_file, vector.env_method("saved_coverage"))
            state["sha256"][coverage_file.name] = sha256(coverage_file)
        if practice == "contact_replay":
            marked = model.replay_buffer.contact
            state["first_contact_replay_rows"] = {"opposed": int((marked == 1).sum()),
                                                  "off_tip": int((marked == -1).sum())}
        if practice == "refinement":
            state.update(actor_average_samples=average.samples, actor_average_through_step=average.previous_step)
        write_json(directory / "action_authority.json", require_learned_actions(model))
        manifest = directory / "checkpoint.json"
        write_json(manifest, state)
        return manifest
    finally:
        vector.close()


def fit_compact(run, teacher_manifest, teacher_hash, raw, seed):
    state = verify_side_checkpoint(teacher_manifest, raw)
    if state["sha256"]["policy.zip"] != teacher_hash:
        raise ValueError("Frozen teacher hash changed before distillation")
    policy, replay = teacher_manifest.with_name("policy.zip"), teacher_manifest.with_name("replay.pkl")
    teacher = SAC.load(policy, device="cuda")
    require_learned_actions(teacher)
    check_policy_interface(teacher, raw)
    target = teacher.actor.requires_grad_(False).double().eval()
    check_rows = min(kd.CHECK_ROWS, max(1, state["replay_transitions"] // 10))
    fit_rows = min(kd.FIT_ROWS, state["replay_transitions"] - check_rows)
    states, check, population = kd.sample_replay(replay, seed, teacher.device, fit_rows=fit_rows, check_rows=check_rows)
    student = SAC("MlpPolicy", raw, device="cuda", seed=seed, use_sde=True, buffer_size=1,
                  policy_kwargs={"net_arch": {"pi": [256, 224], "qf": [16]}, "clip_mean": target.clip_mean})
    student.environment_version, student.interface_signature = ENVIRONMENT_VERSION, raw.interface_signature
    student.imitation_training = {"method": kd.METHOD, "teacher_sha256": teacher_hash}
    spec = snapshot(raw, kd.METHOD, seed, actor_widths=[256, 224])
    spec.update(teacher=str(policy), teacher_sha256=teacher_hash, replay=str(replay),
                replay_sha256=state["sha256"]["replay.pkl"], replay_rows=population,
                fit_rows=fit_rows, check_rows=check_rows, box_probes=kd.BOX_PROBES, latent_probes=kd.FEATURE_PROBES,
                student_reward_updates=0)
    write_json(run / "run_config.json", spec)
    fit = kd.fit_student(target, student, states, check, 224, seed)
    path = run / "student_256x224.zip"
    student.save(path)
    write_json(run / "distillation.json", fit)
    write_json(run / "action_authority.json", review_policy(student))
    return path


def campaign(args, root, config):
    rates = kd.read_json(args.benchmark)
    raw = make_environment("bounded", config=config, reward_variant="improved")
    try:
        if (rates["machine"] != platform.node() or rates["protocol"] != PROTOCOL
                or rates["signature"] != raw.interface_signature):
            raise ValueError("Use this host's compatible side-grasp CPU benchmark")
        train_workers, eval_workers = rates["training_workers"], rates["evaluation_workers"]
        parent = args.parent.resolve()
        write_json(root / "campaign.json", {"parent": str(parent), "parent_sha256": sha256(parent),
                   "benchmark": str(args.benchmark), "benchmark_sha256": sha256(args.benchmark),
                   "training_workers": train_workers, "evaluation_workers": eval_workers,
                   "interval": args.interval, "practice": args.practice, "development_seeds": [DEV.start, DEV.stop-1]})
        attempt = 0
        while True:
            attempt += 1
            run = new_attempt(root, "teacher", attempt)
            base_seed = {"full": 2370000, "stages": 3770000, "dwell": 4370000,
                         "coverage": 7370000, "refinement": 8370000, "contact_replay": 9370000, "precision": 10370000}[args.practice]
            parent = train_chunk(run, parent, train_workers, args.interval, base_seed + attempt*100, raw, args.practice)
            teacher = parent.with_name("policy.zip")
            teacher_hash = kd.read_json(parent)["sha256"]["policy.zip"]
            development = score(teacher, teacher_hash, config, eval_workers, DEV, run / "development.json")
            if attempt == 1 or development["successes"] >= 45:
                record(teacher, teacher_hash, config, development["trials"][0], run / "top_development.mp4")
            if development["successes"] >= 45:
                repeated = score(teacher, teacher_hash, config, eval_workers, DEV, run / "reproduced.json")
                if repeated["trials"] != development["trials"]:
                    raise ValueError("Reloaded teacher did not reproduce every development trial")
                break
        write_json(root / "teacher_frozen.json", {"checkpoint": str(parent), "policy_sha256": teacher_hash,
                   "replay_sha256": kd.read_json(parent)["sha256"]["replay.pkl"],
                   "development": str(run / "development.json"), "reproduction": str(run / "reproduced.json")})
        torch.set_float32_matmul_precision("highest")
        index = 0
        while True:
            index += 1
            student_run = new_attempt(root, "student", index)
            student = fit_compact(student_run, parent, teacher_hash, raw, 2470000 + index)
            student_hash = sha256(student)
            student_dev = score(student, student_hash, config, eval_workers, DEV, student_run / "development.json", student=True)
            if student_dev["successes"] >= 45:
                break
        write_json(root / "student_frozen.json", {"policy": str(student), "sha256": student_hash,
                   "development": str(student_run / "development.json"), "widths": [256, 224]})
        # New domain outside all training, benchmark and historical development seed ranges.
        # Draw only AFTER writing both model hashes. Do not tune or retry on this batch.
        start = (1 << 48) + secrets.randbelow(1 << 44)
        holdout = range(start, start + 50)
        write_json(root / "holdout_seeds.json", {"seeds": list(holdout), "teacher": teacher_hash, "student": student_hash})
        left = score(teacher, teacher_hash, config, eval_workers, holdout, root / "teacher_holdout.json")
        right = score(student, student_hash, config, eval_workers, holdout, root / "student_holdout.json", student=True)
        for result in (left, right, development, student_dev):
            result["interface_signature"] = raw.interface_signature
        write_json(root / "comparison.json", {"development": kd.paired(development, student_dev),
                   "holdout": kd.paired(left, right), "real_yolo_evaluation": "requires paired physical sensor evidence"})
        record(teacher, teacher_hash, config, left["trials"][0], root / "teacher_top.mp4")
        record(student, student_hash, config, right["trials"][0], root / "student_top.mp4", student=True)
    finally:
        raw.close()
