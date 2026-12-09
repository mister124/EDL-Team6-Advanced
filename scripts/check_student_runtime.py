"""Measure a frozen student's CPU runtime using unchanged development rollouts.

Inputs come from the real frozen bundle and an existing evaluation report.
No fabricated observations, sensor perturbations or hardware commands are used.
"""

import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys
from time import perf_counter_ns


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[924200, 924245])
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (args.output.exists() or args.repeats < 1 or not args.seeds
            or any(seed < 10 for seed in args.seeds)
            or len(set(args.seeds)) != len(args.seeds)):
        parser.error("Use a new output, positive repeats and unique development seeds >=10")

    root = args.bundle_root.resolve()
    sys.path.insert(0, str(root))
    import numpy as np
    import torch
    import mujoco
    import stable_baselines3
    from stable_baselines3 import PPO
    from edl_advanced import env as environment_module
    from edl_advanced.control_candidate import BoundedControlCandidate
    from edl_advanced.evaluate import check_policy_interface, verify_run_sources
    from edl_advanced.policy_review import require_learned_actions

    if Path(environment_module.__file__).resolve() != root / "edl_advanced/env.py":
        raise ValueError("Environment did not load from the requested bundle")
    meta = json.loads((root / "B-R3.json").read_text(encoding="utf-8"))
    candidate = meta["candidates"]["student_ppo_4096"]
    run, policy = root / candidate["run_directory"], root / candidate["policy"]
    digest = sha256(policy)
    reference = json.loads(args.reference.read_text(encoding="utf-8"))
    if digest != candidate["policy_sha256"] or digest != reference["policy_sha256"]:
        raise ValueError("Bundle/reference policy SHA256 mismatch")
    rows = {row["seed"]: row for row in reference["trials"]}
    if any(seed not in rows for seed in args.seeds):
        raise ValueError("Every requested seed must exist in the reference report")
    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    torch.set_num_threads(1)
    model = PPO.load(policy, device="cpu")
    require_learned_actions(model)
    env = BoundedControlCandidate(config=snapshot["config"], reward_variant="improved")
    observations, actions, trials, step_ms = [], [], [], []
    try:
        check_policy_interface(model, env)
        if env.interface_signature != snapshot["interface_signature"]:
            raise ValueError("Bundle interface signature mismatch")
        period_ms = env.model.opt.timestep * snapshot["config"]["control"]["frame_skip"] * 1000
        for seed in args.seeds:
            obs, initial = env.reset(seed=seed)
            total, steps, done = 0.0, 0, False
            while not done:
                observations.append(obs.copy())
                action, _ = model.predict(obs, deterministic=True)
                actions.append(action.copy())
                start = perf_counter_ns()
                obs, reward, terminated, truncated, info = env.step(action)
                step_ms.append((perf_counter_ns() - start) / 1e6)
                total += reward
                steps += 1
                done = terminated or truncated
            measured = dict(initial_cube_pose=initial["initial_cube_pose"],
                            success=bool(info["is_success"]),
                            termination_reason=info["termination_reason"],
                            elapsed_s=float(info["elapsed_s"]), steps=steps,
                            episode_return=total, final_cube_xyz=info["cube_xyz"])
            differences = [key for key, value in measured.items() if value != rows[seed][key]]
            trials.append(dict(seed=seed, **measured, reference_differences=differences))
            print(f"seed={seed} steps={steps} success={measured['success']} reference_differences={differences}", flush=True)
    finally:
        env.close()

    # Warm up with observations actually produced above; no zero/random fixtures.
    for index in range(50):
        model.predict(observations[index % len(observations)], deterministic=True)
    predict_ms = []
    for _ in range(args.repeats):
        for obs, expected in zip(observations, actions):
            start = perf_counter_ns()
            action, _ = model.predict(obs, deterministic=True)
            predict_ms.append((perf_counter_ns() - start) / 1e6)
            np.testing.assert_array_equal(action, expected)
    if sha256(policy) != digest:
        raise ValueError("Policy changed during measurement")

    def stats(values):
        return dict(samples=len(values), mean_ms=float(np.mean(values)),
                    median_ms=float(np.median(values)), p95_ms=float(np.percentile(values, 95)),
                    p99_ms=float(np.percentile(values, 99)), max_ms=float(np.max(values)),
                    samples_over_simulation_period=int(np.sum(np.asarray(values) > period_ms)))

    report = dict(policy_sha256=digest, bundle_root=str(root),
                  reference_path=str(args.reference.resolve()), reference_sha256=sha256(args.reference),
                  diagnostic_sha256=sha256(Path(__file__)),
                  observation_source="unchanged_frozen_policy_simulation_rollouts",
                  simulation_only=True, hardware_verified=False, motor_commands_sent=False,
                  sensor_noise_injected=False, action_overrides=False, policy_unchanged=True,
                  torch_threads=torch.get_num_threads(), device="cpu", platform=platform.platform(),
                  python=platform.python_version(), torch=torch.__version__, numpy=np.__version__,
                  mujoco=mujoco.__version__, stable_baselines3=stable_baselines3.__version__,
                  interface_signature=snapshot["interface_signature"],
                  simulation_control_period_ms=float(period_ms),
                  observations_count=len(observations),
                  observations= [obs.tolist() for obs in observations],
                  actions=[action.tolist() for action in actions], trials=trials,
                  repeated_actions_exact=True, predict_only=stats(predict_ms),
                  simulation_step_only=stats(step_ms),
                  raw_predict_ms=predict_ms, raw_simulation_step_ms=step_ms,
                  limits="CPU predict and simulator timings only; camera, ROS, network, Jetson and servo latency excluded.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps({key: report[key] for key in ("observations_count", "predict_only", "simulation_step_only")}, indent=2))
    if any(trial["reference_differences"] for trial in trials):
        raise SystemExit("Measured replay differs from reference; report preserved, do not claim exact reproduction")


if __name__ == "__main__":
    main()
