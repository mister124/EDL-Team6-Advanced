"""Run training in a terminal with durable combined logs and recovery snapshots.

For long experiments, run this in normal PowerShell outside the managed chat
session and keep that terminal open. No execution-policy change is needed.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")


def main():
    if sys.argv[1:2] == ["grasp-early-eval"]:
        parser = argparse.ArgumentParser(prog="grasp-early-eval")
        parser.add_argument("--run-name", required=True)
        parser.add_argument("--workers", type=int, default=14, choices=range(1,21))
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.evaluate_early_close",
                   "--run-name", args.run_name, "--workers", str(args.workers)]
        return run_logged(parser, args, command, {"mode":"grasp-early-eval", "device":"cpu",
                          "workers":args.workers, "pairs":1000})
    if sys.argv[1:2] == ["grasp-transfer"]:
        parser = argparse.ArgumentParser(prog="grasp-transfer")
        parser.add_argument("--run-name", required=True)
        parser.add_argument("--steps", type=int, default=131072)
        parser.add_argument("--workers", type=int, default=8)
        parser.add_argument("--seed", type=int, default=261218)
        parser.add_argument("--smoke", action="store_true")
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        if (args.workers not in (2, 4, 8) or args.steps % 1024 or args.steps < 4096
                or not 0 <= args.seed < 2**31):
            parser.error("Expected 2/4/8 workers, >= 4096 steps in multiples of 1024 and a valid seed")
        if args.smoke:
            args.workers, args.steps = 2, 256
        command = [str(PYTHON), "-u", "-m", "edl_advanced.train_grasp_transfer",
                   "--run-name", args.run_name, "--steps", str(args.steps),
                   "--workers", str(args.workers), "--seed", str(args.seed)]
        if args.smoke:
            command.append("--smoke")
        return run_logged(parser, args, command, {"mode": "grasp-transfer", "device": "cuda",
                          "workers": args.workers, "requested_steps": args.steps, "seed": args.seed,
                          "smoke": args.smoke})
    if sys.argv[1:2] == ["compare-face-setdown"]:
        args = face_compare_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.compare_face_setdown", *sys.argv[2:]]
        return run_logged(argparse.ArgumentParser(prog="compare-face-setdown"), args, command,
                          {"mode": "compare-face-setdown", "device": "cpu", "workers": args.workers})
    if sys.argv[1:2] == ["vision-eval"]:
        args = vision_eval_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.vision_evaluation", *sys.argv[2:]]
        return run_logged(argparse.ArgumentParser(prog="vision-eval"), args, command,
                          {"mode": "vision-eval", "device": "cuda", "full": args.full, "workers": args.workers})
    if sys.argv[1:2] == ["vision-student"]:
        args = vision_student_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.vision_student", *sys.argv[2:]]
        return run_logged(argparse.ArgumentParser(prog="vision-student"), args, command,
                          {"mode": "vision-student", "device": "cuda", "steps": args.steps, "seed": args.seed})
    if sys.argv[1:2] == ["setdown-pairs"]:
        args = setdown_pairs_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.setdown_pairs", *sys.argv[2:]]
        return run_logged(argparse.ArgumentParser(prog="setdown-pairs"), args, command,
                          {"mode": "setdown-pairs", "device": "cuda", "rounds": args.rounds, "seed": args.seed})
    if sys.argv[1:2] == ["distill-setdown"]:
        args = setdown_student_args(sys.argv[2:])
        parser = argparse.ArgumentParser(prog="distill-setdown")
        command = [str(PYTHON), "-u", "-m", "edl_advanced.distill_setdown", "--run-name", args.run_name,
                   "--teacher", str(args.teacher), "--workers", str(args.workers), "--seed", str(args.seed)]
        return run_logged(parser, args, command, {"mode": "distill-setdown", "device": "cuda",
                          "teacher": str(args.teacher), "workers": args.workers, "seed": args.seed})
    if sys.argv[1:2] in (["teacher-setdown"], ["teacher-face-setdown"]):
        args = setdown_args(sys.argv[2:])
        mode = sys.argv[1]
        parser = argparse.ArgumentParser(prog=mode)
        module = "train_face_setdown" if mode == "teacher-face-setdown" else "train_setdown"
        command = [str(PYTHON), "-u", "-m", f"edl_advanced.{module}", *sys.argv[2:]]
        return run_logged(parser, args, command, {"mode": mode, "device": "cuda",
                          "workers": args.workers, "seed": args.seed, "smoke": args.smoke,
                          "interval": args.interval, "target_percent": 95})
    if sys.argv[1:2] == ["student-release"]:
        sys.path.insert(0, str(ROOT))
        from edl_advanced.finetune_release import parser as release_parser
        parser = release_parser()
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.finetune_release", *sys.argv[2:]]
        return run_logged(parser, args, command, {"mode": "student-release", "device": "cuda"})
    if sys.argv[1:2] == ["camera-student-distill"]:
        parser = camera_distill_parser()
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.camera_student_distill", *sys.argv[2:]]
        return run_logged(parser, args, command, {"mode": "camera-student-distill", "round": args.round})
    if sys.argv[1:2] == ["side-grasp-camera-pair"]:
        parser = sensor_pair_parser()
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.side_grasp_sensor_pair", *sys.argv[2:]]
        return run_logged(parser, args, command, {"mode": "side-grasp-camera-pair", "device": "cuda"})
    if sys.argv[1:2] == ["cube-yolo-audit"]:
        parser = camera_audit_parser()
        args = parser.parse_args(sys.argv[2:])
        if not 1 <= args.episodes <= 100 or args.seed_start < 10:
            parser.error("Use 1..100 camera evaluation episodes and a seed >= 10")
        command = [str(PYTHON), "-u", "-m", "edl_advanced.cube_camera_audit", *sys.argv[2:]]
        return run_logged(parser, args, command, {"mode": "cube-yolo-audit", "device": "cuda"})
    if sys.argv[1:2] == ["cube-yolo"]:
        parser = cube_yolo_parser()
        args = parser.parse_args(sys.argv[2:])
        if args.epochs < 1:
            parser.error("Epoch count must be positive")
        command = [str(PYTHON), "-u", "-m", "edl_advanced.train_cube_yolo", "--run-name", args.run_name,
                   "--base", str(args.base.resolve()), "--epochs", str(args.epochs)]
        return run_logged(parser, args, command, {"mode": "cube-yolo", "device": "cuda", "epochs": args.epochs})
    if sys.argv[1:2] in (["side-grasp-benchmark"], ["side-grasp"]):
        mode = sys.argv[1]
        parser = side_grasp_parser(mode)
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.side_grasp_experiment", mode,
                   "--run-name", args.run_name, "--parent", str(args.parent.resolve())]
        if mode == "side-grasp":
            command.extend(["--benchmark", str(args.benchmark.resolve()), "--interval", str(args.interval),
                            "--practice", args.practice])
            if args.interval < 1:
                parser.error("Interval must be positive")
        return run_logged(parser, args, command, {"mode": mode, "parent": str(args.parent.resolve())})
    if sys.argv[1:2] == ["distill-teacher"]:
        parser = distillation_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        command = [str(PYTHON), "-u", "-m", "edl_advanced.distill_teacher", "--run-name", args.run_name,
                   "--teacher", str(args.teacher.resolve()), "--seed", str(args.seed)]
        return run_logged(parser, args, command, {"mode": "distill-teacher", "device_request": "cuda",
                                                  "teacher": str(args.teacher.resolve()), "seed": args.seed})
    if sys.argv[1:2] == ["teacher-episode-search"]:
        parser = episode_search_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_episode_search_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.teacher_episode_search", "--run-name", args.run_name,
                   "--parent", str(args.parent.resolve()), "--generations", str(args.generations),
                   "--workers", str(args.workers), "--seed", str(args.seed), "--development-seed", str(args.development_seed),
                   "--goal", str(args.goal.resolve())]
        if args.smoke:
            command.append("--smoke")
        return run_logged(parser, args, command, {"mode": "teacher-episode-search", "seed": args.seed,
                          "generations": args.generations, "workers": args.workers})
    if sys.argv[1:2] == ["teacher-group-returns"]:
        parser = group_return_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_group_return_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.teacher_group_returns", "--run-name", args.run_name,
                   "--parent", str(args.parent.resolve()), "--cycles", str(args.cycles), "--seed", str(args.seed),
                   "--device", args.device, "--development-seed", str(args.development_seed), "--goal", str(args.goal.resolve())]
        if args.smoke:
            command.append("--smoke")
        return run_logged(parser, args, command, {"mode": "teacher-group-returns", "cycles": args.cycles, "seed": args.seed})
    if sys.argv[1:2] == ["teacher-replay-update"]:
        parser = replay_update_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_replay_update_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.teacher_replay_update", "--run-name", args.run_name,
                   "--parent", str(args.parent.resolve()), "--updates", *map(str, args.updates),
                   "--seed", str(args.seed), "--device", args.device, "--development-seed", str(args.development_seed),
                   "--goal", str(args.goal.resolve())]
        return run_logged(parser, args, command, {"mode": "teacher-replay-update", "seed": args.seed,
                          "offline_updates": args.updates, "new_training_environment_steps": 0})
    if sys.argv[1:2] in (["teacher-physics-ppo"], ["teacher-physics-sac"]):
        parser = physical_ppo_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args([*sys.argv[2:], "--algorithm", sys.argv[1].rsplit("-", 1)[1]])
        validate_physical_ppo_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.train_physical_ppo", "--run-name", args.run_name,
                   "--seed", str(args.seed), "--workers", str(args.workers), "--steps", str(args.steps),
                   "--device", args.device, "--interval", str(args.interval), "--algorithm", args.algorithm]
        if args.resume_from:
            command.extend(["--resume-from", str(args.resume_from.resolve())])
        if args.practice_visited_lifts:
            command.append("--practice-visited-lifts")
        if args.smoke:
            command.append("--smoke")
        return run_logged(parser, args, command, {"mode": sys.argv[1], "seed": args.seed,
                          "requested_policy_decisions": args.steps, "workers": args.workers})
    if sys.argv[1:2] == ["teacher-options"]:
        parser = option_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_option_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.teacher_option_learning", "--run-name", args.run_name,
                   "--seed", str(args.seed), "--workers", str(args.workers), "--cases", str(args.cases),
                   "--rounds", str(args.rounds), "--training-seed-start", str(args.training_seed_start)]
        for stage in ("grasp", "carry", "release"):
            command.extend([f"--{stage}", str(getattr(args, stage).resolve())])
        return run_logged(parser, args, command, {"mode": "teacher-options", "seed": args.seed, "rounds": args.rounds})
    if sys.argv[1:2] in (["teacher-release-search"], ["teacher-policy-search"]):
        parser = release_search_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_release_search_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.teacher_release_search", "--run-name", args.run_name,
                   "--seed", str(args.seed), "--generations", str(args.generations),
                   "--population", str(args.population), "--workers", str(args.workers), "--stage", args.stage]
        if args.transport_reward != "progress":
            command.extend(["--transport-reward", args.transport_reward])
        if args.after_carry:
            command.extend(["--after-carry", str(args.after_carry.resolve())])
        if args.parent:
            command.extend(["--parent", str(args.parent.resolve())])
        return run_logged(parser, args, command, {"mode": sys.argv[1], "stage": args.stage, "seed": args.seed,
                          "workers": args.workers, "population": args.population, "generations": args.generations})
    if sys.argv[1:2] == ["teacher-rl"]:
        parser = teacher_parser()
        parser.add_argument("--dry-run", action="store_true")
        args = parser.parse_args(sys.argv[2:])
        validate_teacher_args(parser, args)
        command = [str(PYTHON), "-u", "-m", "edl_advanced.train_teacher", "--run-name", args.run_name,
                   "--steps", str(args.steps), "--interval", str(args.interval), "--workers", str(args.workers),
                   "--device", args.device, "--seed", str(args.seed), "--profile", args.profile]
        if args.resume_from:
            command.extend(["--resume-from", str(args.resume_from.resolve())])
        if args.init_actor_from:
            command.extend(["--init-actor-from", str(args.init_actor_from.resolve())])
        if args.init_options:
            command.extend(["--init-options", str(args.init_options.resolve())])
        if args.development_seed is not None:
            command.extend(["--development-seed", str(args.development_seed)])
        if args.revisit_states:
            command.append("--revisit-states")
        if args.full_task_practice:
            command.append("--full-task-practice")
        if args.balance_empty:
            command.append("--balance-empty")
        if args.smoke:
            command.append("--smoke")
        return run_logged(parser, args, command, {"mode": "teacher-rl", "requested_steps": args.steps,
                          "workers": args.workers, "seed": args.seed, "device_request": args.device})
    if sys.argv[1:2] in (["student-data"], ["student"]):
        return student_experiment(sys.argv[1], sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--reward", choices=("baseline", "improved"), default="baseline")
    parser.add_argument("--device", choices=("cpu", "cuda"), help="SAC device; default CPU, resume inherits the parent")
    parser.add_argument("--controller", choices=("default", "bounded"), help="Opt in to bounded IK; omitted on resume to inherit the parent")
    parser.add_argument("--steps", type=int, default=120000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-frequency", type=int, default=1000)
    parser.add_argument("--validation-frequency", type=int)
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.steps < 1 or args.checkpoint_frequency < 1 or args.seed < 10:
        parser.error("Use positive steps/checkpoint-frequency and a training seed >=10")
    if args.validation_frequency is not None and args.validation_frequency < 0:
        parser.error("validation-frequency must be nonnegative")
    command = [str(PYTHON), "-u", "-m", "edl_advanced.train", "--reward", args.reward,
               "--steps", str(args.steps), "--seed", str(args.seed), "--run-name", args.run_name,
               "--checkpoint-frequency", str(args.checkpoint_frequency)]
    if args.smoke: command.append("--smoke")
    if args.device is not None: command += ["--device", args.device]
    if args.controller is not None: command += ["--controller", args.controller]
    if args.validation_frequency is not None: command += ["--validation-frequency", str(args.validation_frequency)]
    if args.resume_from: command += ["--resume-from", str(args.resume_from.resolve())]
    return run_logged(parser, args, command, {"requested_steps": args.steps, "seed": args.seed,
                      "reward": args.reward, "controller_request": args.controller, "device_request": args.device})


def check_run_name(parser, name):
    if not name or Path(name).name != name or name in (".", ".."):
        parser.error("run-name must be a single directory name")


def vision_eval_args(argv):
    parser = argparse.ArgumentParser(description="Pair frozen camera students in unchanged bounded simulation.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--student-run", type=Path, required=True)
    reference = parser.add_mutually_exclusive_group()
    reference.add_argument("--baseline", type=Path, help="Optional trusted distill-setdown ZIP for comparison only")
    reference.add_argument("--reference-run", type=Path, help="Compare the distilled actor of an earlier YOLO run")
    reference.add_argument("--margin-preview", action="store_true",
                           help="Simulation only: compare the same face SAC with tighter IK targets")
    parser.add_argument("--workers", type=int, default=4)
    split = parser.add_mutually_exclusive_group()
    split.add_argument("--episodes", type=int, default=100, help="Paired ordinary starts for development")
    split.add_argument("--full", action="store_true", help="36 development, 180 stress, 200 ordinary per actor")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    check_run_name(parser, args.run_name)
    args.student_run = args.student_run.resolve()
    if args.full and args.margin_preview:
        parser.error("The joint margin diagnostic cannot replace a full evaluation")
    if not (args.student_run / "frozen.json").is_file() or (args.baseline and not args.baseline.is_file()):
        parser.error("Expected a frozen camera student run and an existing baseline if specified")
    if args.reference_run:
        args.reference_run = args.reference_run.resolve()
        if args.reference_run == args.student_run or not (args.reference_run / "frozen.json").is_file():
            parser.error("Expected a separate frozen camera student as reference")
    if not 1 <= args.workers <= 16 or not 1 <= args.episodes <= 200:
        parser.error("Use 1..16 workers and 1..200 episodes")
    return args


def vision_student_args(argv):
    parser = argparse.ArgumentParser(description="Distill setdown camera pairs and fine-tune with online CUDA SAC.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=15560000)
    parser.add_argument("--steps", type=int, default=4096, help="Online student transitions")
    parser.add_argument("--rounds", type=int, default=2, help="Student-driven DAgger rounds before online SAC")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    check_run_name(parser, args.run_name)
    if not 1 <= args.workers <= 16 or not 10 <= args.seed < 40_000_000:
        parser.error("Use 1..16 workers and seed 10..39999999")
    if args.steps < 512 or args.steps % (8 * args.workers):
        parser.error("Use at least 512 SAC steps in multiples of 8 times the worker count")
    if not 0 <= args.rounds <= 8:
        parser.error("Expected 0..8 DAgger rounds")
    args.pairs = args.pairs.resolve()
    if not (args.pairs / "manifest.json").is_file():
        parser.error("Expected a completed pairs directory")
    return args


def setdown_pairs_args(argv):
    parser = argparse.ArgumentParser(description="Collect CUDA YOLO / privileged teacher action pairs.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--teacher", type=Path, required=True, help="Trusted setdown or face landing checkpoint.json for labels")
    parser.add_argument("--behavior-teachers", type=Path, nargs="+", default=[],
                        help="Additional face landing checkpoints to drive trajectories only")
    parser.add_argument("--detector-run", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=22, help="36 independent starts per round")
    parser.add_argument("--seed", type=int, default=15260000)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    check_run_name(parser, args.run_name)
    if not 1 <= args.workers <= 16 or not 2 <= args.rounds <= 256 or not 10 <= args.seed < 40_000_000:
        parser.error("Use 1..16 workers, 2..256 rounds and seed 10..39999999")
    args.teacher, args.detector_run = args.teacher.resolve(), args.detector_run.resolve()
    args.behavior_teachers = [p.resolve() for p in args.behavior_teachers]
    teachers = [args.teacher, *args.behavior_teachers]
    if (len(set(teachers)) != len(teachers) or not args.detector_run.is_dir()
            or any(p.name != "checkpoint.json" or not p.is_file() for p in teachers)):
        parser.error("Expected distinct teacher checkpoint.json files and a detector run")
    return args


def face_compare_args(argv):
    parser = argparse.ArgumentParser(description="Compare frozen face landing teachers on 200 paired starts.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--teacher-runs", nargs="+", type=Path, required=True,
                        help="Trusted face landing training directories")
    parser.add_argument("--steps", type=int, nargs="+", help="Explicit checkpoints instead of all legacy 36/36")
    parser.add_argument("--paired-with", type=Path, help="Reuse a comparison protocol.json in a separate run")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    check_run_name(parser, args.run_name)
    args.teacher_runs = [p.resolve() for p in args.teacher_runs]
    if not 1 <= args.workers <= 32 or len(set(args.teacher_runs)) != len(args.teacher_runs):
        parser.error("Use 1..32 workers and distinct teacher directories")
    if any(not (p / "run_config.json").is_file() for p in args.teacher_runs):
        parser.error("Missing face landing teacher run")
    if args.steps and (min(args.steps) <= 0 or len(set(args.steps)) != len(args.steps)):
        parser.error("Use distinct positive checkpoint steps")
    if args.paired_with and not args.paired_with.is_file():
        parser.error("Missing comparison protocol")
    return args


def setdown_args(argv):
    parser = argparse.ArgumentParser(description="Fresh CUDA SAC until supported placement reaches 95%.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=131213)
    parser.add_argument("--interval", type=int, default=49152, help="New transitions per checkpoint")
    parser.add_argument("--resume-from", type=Path, help="Trusted teacher-setdown checkpoint.json")
    parser.add_argument("--smoke", action="store_true", help="Short CUDA and evaluation check only")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not args.run_name or Path(args.run_name).name != args.run_name or args.run_name in (".", ".."):
        parser.error("Use a new single-directory run name")
    if not 1 <= args.workers <= 32 or not 10 <= args.seed < 40_000_000 or args.interval < 4096:
        parser.error("Use 1..32 workers, seed 10..39999999 and interval >= 4096")
    return args


def setdown_student_args(argv):
    parser = argparse.ArgumentParser(description="Distill a sealed setdown SAC teacher and compare frozen actors.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--teacher", type=Path, required=True, help="Trusted teacher-setdown checkpoint.json")
    parser.add_argument("--workers", type=int, default=6, help="Parallel MuJoCo evaluation processes")
    parser.add_argument("--seed", type=int, default=141213)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not args.run_name or Path(args.run_name).name != args.run_name or args.run_name in (".", ".."):
        parser.error("Use a new single-directory run name")
    if not 1 <= args.workers <= 32 or not 10 <= args.seed < 40_000_000:
        parser.error("Use 1..32 workers and seed 10..39999999")
    if args.teacher.name != "checkpoint.json" or not args.teacher.is_file():
        parser.error("Expected an existing teacher-setdown checkpoint.json")
    args.teacher = args.teacher.resolve()
    return args


def sensor_pair_parser():
    parser = argparse.ArgumentParser(description="Evaluate the first qualified side-grasp pair through fixed RGB and joint sensing.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--campaign", type=Path, action="append", required=True)
    parser.add_argument("--detector-run", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def camera_distill_parser():
    parser = argparse.ArgumentParser(description="Re-distill the student on registered camera-student trajectories.")
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--round", type=int, choices=(1, 2), required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def camera_audit_parser():
    parser = argparse.ArgumentParser(description="Audit frozen cube YOLO on archived video and RGB/joint simulation rollouts.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--detector-run", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--policy-sha256", required=True)
    parser.add_argument("--student", action="store_true")
    parser.add_argument("--driver-guard", action="store_true",
                        help="Hold the last issued joint targets on missing poses and continue sensing after the 250 ms latch")
    parser.add_argument("--edge-supported-yaw", action="store_true",
                        help="Accept a partially filled YOLO ROI when two adjacent square edges support its yaw")
    parser.add_argument("--seed-start", type=int, required=True)
    parser.add_argument("--episodes", type=int, default=3)
    parser.add_argument("--workers", type=int, default=1, help="CPU processes for independent camera and joint rollouts")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def cube_yolo_parser():
    parser = argparse.ArgumentParser(description="Train a blue cube YOLO from fixed overhead simulation images on CUDA.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--base", type=Path, required=True, help="Trusted YOLO11n initialization archive")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def side_grasp_parser(mode):
    parser = argparse.ArgumentParser(description="Measure CPU throughput or train and compare side-grasp SAC policies.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--parent", type=Path, required=True, help="Sealed SAC checkpoint.json")
    parser.add_argument("--dry-run", action="store_true")
    if mode == "side-grasp":
        parser.add_argument("--benchmark", type=Path, required=True, help="CPU worker benchmark.json")
        parser.add_argument("--interval", type=int, default=8192, help="New training transitions before each development test")
        parser.add_argument("--practice", choices=("full", "stages", "dwell", "coverage", "refinement", "contact_replay", "precision"), default="full",
                            help="Choose the practice distribution and SAC continuation settings")
    return parser


def episode_search_parser():
    parser = argparse.ArgumentParser(description="Optimize a native SAC output layer by complete empty-hand episode returns")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--parent", required=True, type=Path, help="Sealed reward-only SAC or episodic-search checkpoint")
    parser.add_argument("--generations", type=int, default=16, help="Cumulative generation budget")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=71628)
    parser.add_argument("--development-seed", type=int, default=35980000)
    parser.add_argument("--goal", required=True, type=Path)
    parser.add_argument("--smoke", action="store_true")
    return parser


def validate_episode_search_args(parser, args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or min(args.generations, args.workers) < 1 or min(args.seed, args.development_seed) < 10):
        parser.error("Use a new run name, positive generations and workers, and non-final seeds")


def group_return_parser():
    parser = argparse.ArgumentParser(description="Improve a direct-action teacher by comparing its own sampled actions at identical states")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--cycles", type=int, default=32, help="Cumulative collection and policy-improvement cycles")
    parser.add_argument("--seed", type=int, default=71625)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--development-seed", type=int, default=29980000)
    parser.add_argument("--goal", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    return parser


def validate_group_return_args(parser, args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or args.cycles < 1 or min(args.seed, args.development_seed) < 10):
        parser.error("Use a new run name, positive cycle budget and non-final seeds")


def replay_update_parser():
    parser = argparse.ArgumentParser(description="Continue SAC optimization on the teacher's own recorded transitions")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--parent", required=True, type=Path)
    parser.add_argument("--updates", nargs="+", type=int, default=[512, 2048, 8192])
    parser.add_argument("--seed", type=int, default=71618)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--development-seed", type=int, default=20980000)
    parser.add_argument("--goal", required=True, type=Path)
    return parser


def validate_replay_update_args(parser, args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or min(args.seed, args.development_seed) < 10 or args.updates[0] <= 0
            or args.updates != sorted(set(args.updates))):
        parser.error("Use a new name, development seeds and strictly increasing positive update budgets")


def physical_ppo_parser():
    parser = argparse.ArgumentParser(description="Train a native teacher from sampled physical action returns")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--algorithm", choices=("ppo", "sac"), default="ppo")
    parser.add_argument("--steps", type=int, default=65536, help="Total sampled actions; simulated control steps are recorded separately")
    parser.add_argument("--interval", type=int, default=8192)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=71616)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--practice-visited-lifts", action="store_true",
                        help="Restore a reward-only SAC teacher and practice its actual empty-hand grasp and lift states")
    parser.add_argument("--smoke", action="store_true")
    return parser


def validate_physical_ppo_args(parser, args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or args.seed < 10 or min(args.workers, args.interval, args.steps) < 1):
        parser.error("Use a new run name, a training seed >=10 and positive budgets")
    frequency = (1 if args.smoke else 8) if args.algorithm == "sac" else (16 if args.smoke else 128)
    size = args.workers * frequency
    if args.interval % size or args.steps % size:
        parser.error(f"Use complete rollouts with multiples of {size} decisions")
    if args.algorithm == "sac" and min(args.interval, args.steps) <= (8 if args.smoke else 512):
        parser.error("SAC needs an interval and budget beyond the random-action warm-up")
    if args.practice_visited_lifts and (not args.resume_from or args.algorithm != "sac"):
        parser.error("Actor-visited lift practice requires a physical SAC --resume-from checkpoint")


def option_parser():
    parser = argparse.ArgumentParser(description="Learn when to use reward-trained actions via physical returns")
    parser.add_argument("--run-name", required=True)
    for stage in ("grasp", "carry", "release"):
        parser.add_argument(f"--{stage}", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=71613)
    parser.add_argument("--training-seed-start", type=int, default=10000000)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--cases", type=int, default=24, help="Physical reset seeds per reset group per round")
    parser.add_argument("--rounds", type=int, default=3)
    return parser


def validate_option_args(parser, args):
    if (Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..")
            or args.seed < 10 or args.training_seed_start < 10 or min(args.workers, args.cases, args.rounds) < 1
            or args.cases > 50):
        parser.error("Use a new run name, up to 50 cases per reset group, and positive rounds and workers")


def release_search_parser():
    parser = argparse.ArgumentParser(description="Optimize grasp, carry or release policies from physical returns")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--stage", choices=("release", "carry", "grasp"), default="release")
    parser.add_argument("--transport-reward", choices=("progress", "dwell"), default="progress")
    parser.add_argument("--after-carry", type=Path, help="Train release from actual arrivals of a sealed carry policy")
    parser.add_argument("--parent", type=Path, help="Sealed reward-only SAC checkpoint for grasp residual learning")
    parser.add_argument("--seed", type=int, default=71610)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--population", type=int, default=24)
    parser.add_argument("--generations", type=int, default=8)
    return parser


def validate_release_search_args(parser, args):
    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        parser.error("Use a new single directory name")
    if args.seed < 10 or args.workers < 1 or args.generations < 1 or args.population < 8:
        parser.error("Use a training seed >=10, at least 8 candidates, and positive generations and workers")
    if (args.stage == "grasp") != (args.parent is not None):
        parser.error("Specify a reward-only SAC --parent for grasp practice only")
    if args.transport_reward == "dwell" and args.stage != "carry":
        parser.error("The physical dwell reward applies to carry practice")
    if args.after_carry and args.stage != "release":
        parser.error("Post-carry release starts require --stage release")


def teacher_parser():
    parser = argparse.ArgumentParser(description="Train an online SAC teacher and test the original full task.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--steps", type=int, default=480000, help="Total steps, including resumed steps")
    parser.add_argument("--interval", type=int, default=40000, help="Checkpoint and validation interval")
    parser.add_argument("--seed", type=int, default=71210)
    parser.add_argument("--development-seed", type=int, help="First seed in the frozen teacher's development batch series")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--profile", choices=("progress", "contact", "stages"), default="progress")
    parser.add_argument("--revisit-states", action="store_true",
                        help="Continue the progress teacher and practice from physically loaded states its actor visits")
    parser.add_argument("--full-task-practice", action="store_true",
                        help="Continue visited-state SAC with additional original empty starts and nearby successful reset poses")
    parser.add_argument("--balance-empty", action="store_true",
                        help="Continue full-task SAC with more original poses from cells with poor training success")
    parent = parser.add_mutually_exclusive_group()
    parent.add_argument("--resume-from", type=Path, help="Continue a completed teacher-rl checkpoint.json")
    parent.add_argument("--init-actor-from", type=Path, help="Start a new reward experiment with a reward-only teacher's action mean")
    parent.add_argument("--init-options", type=Path, help="Initialize the native actor from sealed reward-trained policies")
    parser.add_argument("--smoke", action="store_true")
    return parser


def validate_teacher_args(parser, args):
    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        parser.error("Use a new single directory name")
    if args.workers < 1 or args.seed < 10 or min(args.steps, args.interval) <= (8 if args.smoke else 3000):
        parser.error("Use positive workers, a training seed >=10, and an interval/budget beyond warm-up")
    if args.development_seed is not None and args.development_seed < 10:
        parser.error("Reserve seeds 0 through 9 for the final evaluation")
    if args.revisit_states and (not args.resume_from or args.profile != "progress"):
        parser.error("Visited-state practice requires a progress teacher --resume-from checkpoint")
    if args.full_task_practice and not args.revisit_states:
        parser.error("Full-task practice requires the continued --revisit-states teacher")
    if args.balance_empty and not args.full_task_practice:
        parser.error("Balanced empty starts require --full-task-practice")
    if args.init_options and args.profile != "stages":
        parser.error("Use the stages reward for native fine-tuning of reward-trained options")
    rollout_size = args.workers * (1 if args.smoke else 8)
    if args.steps % rollout_size or args.interval % rollout_size:
        parser.error(f"Steps and interval must be multiples of the rollout size ({rollout_size})")


def distillation_parser():
    parser = argparse.ArgumentParser(description="Distill a sealed full-task SAC teacher on CUDA and compare frozen policies.")
    parser.add_argument("--teacher", type=Path, required=True, help="Teacher policy_final.zip with its run and checkpoint")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--seed", type=int, default=761210, help="Replay sampling and student initialization")
    return parser


def student_experiment(mode, argv):
    parser = argparse.ArgumentParser(description="Collect candidate 42 demonstrations or train a direct-action student.")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    if mode == "student-data":
        parser.add_argument("--teacher-dir", required=True, type=Path)
    else:
        parser.add_argument("--dataset", required=True, type=Path)
        parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("workers must be positive")
    module = "edl_advanced.student_data" if mode == "student-data" else "edl_advanced.train_student"
    command = [str(PYTHON), "-u", "-m", module, "--run-dir", str(ROOT / "runs" / args.run_name),
               "--workers", str(args.workers)]
    if mode == "student-data":
        command.extend(["--teacher-dir", str(args.teacher_dir.resolve())])
    else:
        command.extend(["--dataset", str(args.dataset.resolve()), "--device", args.device])
    return run_logged(parser, args, command, {"mode": mode, "workers": args.workers})


def run_logged(parser, args, command, settings):
    check_run_name(parser, args.run_name)
    if not PYTHON.is_file():
        parser.error("Project .venv is missing")
    run = ROOT / "runs" / args.run_name
    logs = ROOT / "runs/process_logs"
    record = logs / f"{args.run_name}.json"
    output = logs / f"{args.run_name}.combined.log"
    if run.exists() or record.exists() or output.exists():
        parser.error("Run or logs already exist; choose a new run-name")
    print(subprocess.list2cmdline(command), flush=True)
    if args.dry_run:
        print("DRY RUN: no process launched or artifacts created.")
        return 0
    logs.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace", bufsize=1)
        metadata = {"run_name": args.run_name, "pid": process.pid, "execution_mode": "foreground_terminal",
                    "launched_at_utc": datetime.now(timezone.utc).isoformat(), **settings,
                    "stdout": str(output), "stderr": str(output),
                    "combined_output": True, "exit_code": None}
        record.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        try:
            for line in process.stdout:
                print(line, end="", flush=True)
                stream.write(line); stream.flush()
            code = process.wait()
        except KeyboardInterrupt:
            print("Stopping; the last completed recovery snapshot is retained.", flush=True)
            try:
                code = process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.terminate(); code = process.wait()
        metadata.update(exit_code=code, ended_at_utc=datetime.now(timezone.utc).isoformat())
        record.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
