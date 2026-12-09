"""Follow a reward-only teacher in a normal terminal and resume until 45 full placements in 50 trials."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def load(path):
    # The existing trainers publish some JSON files directly. A follower can see a
    # new file just before the writer flushes it, especially on a Windows junction.
    for attempt in range(12):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, PermissionError):
            if attempt == 11:
                raise
            time.sleep(.25)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def single_follower(path):
    # The OS releases this advisory lock when the process exits, including on a crash.
    with path.open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verify_score(report, policy, expected_seed=None):
    data = load(report)
    trials = data["trials"]
    seeds = [r["seed"] for r in trials]
    successes = sum(r["success"] is True for r in trials)
    if (data["episodes"] != 50 or len(trials) != 50 or seeds != list(range(seeds[0], seeds[0] + 50))
            or (expected_seed is not None and seeds[0] != expected_seed)
            or seeds[0] < 10 or data["successes"] != successes or data.get("smoke_model")
            or not data["learned_policy_used"] or not data["rl_policy_used"]
            or data["policy_action_authority"] != "learned_actor" or not data["policy_review"]["final_action_gate_passed"]
            or data["policy_review"]["task_rule_assistance"] is not False or not data["simulation_state_observation"]
            or data["policy_sha256"] != digest(policy)):
        raise ValueError(f"Invalid 50-trial learned-action result: {report}")
    for row in trials:
        if row["success"] and not (row["grasped"] and row["lifted"] and row["termination_reason"] == "success"
                                   and row["hold_elapsed_s"] >= 2. - 1e-9 and row["elapsed_s"] <= 30. + 1e-9):
            raise ValueError(f"Incomplete successful placement in {report}")
    return successes


def record_if_met(report, policy, goal, expected_seed=None):
    successes = verify_score(report, policy, expected_seed)
    if successes < 45:
        return False
    receipt = {"successes": successes, "episodes": 50, "report": str(report.resolve()),
               "policy": str(policy.resolve()), "policy_sha256": digest(policy)}
    temporary = goal.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    try:
        # Atomic, exclusive publication when two teacher candidates finish simultaneously.
        os.link(temporary, goal)
    except FileExistsError:
        pass
    finally:
        temporary.unlink()
    return True


def resume_command(python, root_name, current, metrics, effective, increment, revisit_on_extension=False,
                   full_task_after=None, balance_empty_after=None):
    completed = metrics["steps_completed"]
    manifest = current / Path(metrics["checkpoint"].replace("\\", "/")) / "checkpoint.json"
    if load(manifest)["steps"] != completed:
        raise ValueError("Last checkpoint and completed training counters disagree")
    name = f"{root_name}_to_{completed + increment}"
    ppo = effective.get("method") == "online PPO on counterfactual physical returns"
    physical_sac = effective.get("method") == "online SAC on counterfactual physical returns"
    mode = "teacher-physics-sac" if physical_sac else "teacher-physics-ppo" if ppo else "teacher-rl"
    command = [str(python), "-u", "scripts/run_experiment.py", mode, "--run-name", name,
               "--resume-from", str(manifest.resolve()), "--steps", str(completed + increment),
               "--interval", str(effective["interval"]), "--workers", str(effective["workers"]),
               "--device", effective["device"], "--seed", str(effective["seed"] + effective["workers"] + 1)]
    # Older fixed progress checkouts predate the profile argument.
    if effective.get("profile", "progress") != "progress":
        command.extend(["--profile", effective["profile"]])
    if effective.get("practice_visited_lifts", False):
        command.append("--practice-visited-lifts")
    if effective.get("revisit_states", False) or revisit_on_extension:
        if ppo or physical_sac or effective.get("profile", "progress") != "progress":
            raise ValueError("Visited-state practice requires the progress reward")
        command.append("--revisit-states")
    if effective.get("full_task_practice", False) or (full_task_after is not None and completed >= full_task_after):
        if not effective.get("revisit_states"):
            raise ValueError("Full-task practice must continue an existing visited-state teacher")
        command.append("--full-task-practice")
    if effective.get("balance_empty") or (balance_empty_after is not None and completed >= balance_empty_after):
        if not effective.get("full_task_practice"):
            raise ValueError("Balanced empty starts must continue an existing full-task reset curriculum")
        command.append("--balance-empty")
    return name, command, manifest


def follow(args):
    checkout = args.checkout.resolve()
    python = checkout / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    runs = (checkout / "runs").resolve()
    logs = runs / "process_logs"
    goal = args.goal.resolve()
    goal.parent.mkdir(parents=True, exist_ok=True)
    name = args.run_name
    batch = 0
    child = None
    inspected = set()
    with single_follower(logs / f"{name}.follow.lock"):
        print(f"Following {name}; add {args.increment} steps after each insufficient budget assessment", flush=True)
        while True:
            if goal.exists():
                winner = load(goal)
                winner_policy = Path(winner["policy"])
                verified = verify_score(Path(winner["report"]), winner_policy)
                if (verified < 45 or verified != winner["successes"] or winner["episodes"] != 50
                        or digest(winner_policy) != winner["policy_sha256"]):
                    raise ValueError(f"Invalid shared goal receipt: {goal}")
                print(f"Goal met: {winner['report']}", flush=True)
                return
            run = runs / name
            meta = logs / f"{name}.json"
            config_path = run / "run_config.json"
            if config_path.is_file():
                snapshot = load(config_path)
                effective = snapshot["effective"]
                if (effective.get("method") not in ("online SAC, physical reward and reset curriculum",
                                                    "online PPO on counterfactual physical returns",
                                                    "online SAC on counterfactual physical returns") or effective["smoke"]
                        or snapshot.get("demonstrations") != 0 or snapshot.get("supervised_updates") != 0):
                    raise ValueError(f"Expected a full reward-only teacher: {run}")
                for score in run.glob("checkpoints/*/development.json"):
                    if score in inspected or not (score.parent / "checkpoint.json").exists():
                        continue
                    if record_if_met(score, score.parent / "policy.zip", goal):
                        break
                    inspected.add(score)
                if goal.exists():
                    continue
            metrics_path = run / "metrics.json"
            if not metrics_path.is_file():
                # A deliberate device switch may have a different successor. Do not silently restart a failed run.
                if meta.exists() and load(meta)["exit_code"] not in (None, 0):
                    raise RuntimeError(f"Training stopped before completing its budget: {meta}")
                if child is not None and child.poll() is not None and not metrics_path.exists():
                    raise RuntimeError(f"Child exited without training metrics: {name}")
                time.sleep(15)
                continue
            metrics = load(metrics_path)
            if not config_path.is_file():
                raise ValueError(f"Missing training configuration: {run}")
            start = args.challenge_seed + batch * 50
            score = run / f"budget_development_{start}.json"
            policy = run / "policy_best.zip"
            if not score.exists():
                print(f"Evaluating frozen validation-best {name} on seeds {start}..{start + 49}", flush=True)
                subprocess.run([str(python), "-m", "edl_advanced.evaluate", "--run-dir", str(run),
                                "--model", "best", "--device", "cpu", "--controller", "bounded",
                                "--episodes", "50", "--seed-start", str(start), "--output", str(score)],
                               cwd=checkout, check=True)
            if record_if_met(score, policy, goal, expected_seed=start):
                continue
            name, command, parent = resume_command(python, args.run_name, run, metrics, effective, args.increment,
                                                   args.revisit_on_extension, getattr(args, "full_task_after", None),
                                                   getattr(args, "balance_empty_after", None))
            if goal.exists():
                continue
            next_config = runs / name / "run_config.json"
            if next_config.exists():
                successor = load(next_config)
                if successor.get("resume", {}).get("sha256") != digest(parent):
                    raise ValueError(f"Existing successor has a different parent: {next_config}")
                if "--revisit-states" in command and not successor["effective"].get("revisit_states"):
                    raise ValueError(f"Existing successor did not enable the requested reset curriculum: {next_config}")
                if "--full-task-practice" in command and not successor["effective"].get("full_task_practice"):
                    raise ValueError(f"Existing successor did not enable full-task practice: {next_config}")
                if "--balance-empty" in command and not successor["effective"].get("balance_empty"):
                    raise ValueError(f"Existing successor did not enable balanced empty resets: {next_config}")
            elif not (logs / f"{name}.json").exists():
                print(f"Resuming from {parent} into {name}; starting fresh episodes", flush=True)
                child = subprocess.Popen(command, cwd=checkout)
            batch += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True, help="Fixed checkout used by the active teacher")
    parser.add_argument("--run-name", required=True, help="Existing or queued full teacher-rl run")
    parser.add_argument("--increment", type=int, default=240000)
    parser.add_argument("--challenge-seed", type=int, required=True, help="Start of a separate budget-end seed series")
    parser.add_argument("--goal", type=Path, required=True, help="Local receipt shared by competing teacher runs")
    parser.add_argument("--revisit-on-extension", action="store_true",
                        help="On insufficient progress-reward runs retain optimizers and replay and add actor-visited starts")
    parser.add_argument("--full-task-after", type=int, help="Adopt more original empty-hand episodes at this completed budget")
    parser.add_argument("--balance-empty-after", type=int, help="Use stratified original empty starts at this completed budget")
    args = parser.parse_args()
    if (args.increment < 1 or args.challenge_seed < 10 or (args.full_task_after is not None and args.full_task_after <= 0)
            or (args.balance_empty_after is not None and args.balance_empty_after <= 0)
            or Path(args.run_name).name != args.run_name
            or args.run_name in ("", ".", "..")):
        parser.error("Specify a single run name, a positive increment and development seeds >=10")
    follow(args)


if __name__ == "__main__":
    main()
