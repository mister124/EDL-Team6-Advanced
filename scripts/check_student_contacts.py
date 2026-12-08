"""Read physics contact/command traces from a trusted frozen PPO student bundle."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", required=True, type=Path)
    parser.add_argument("--seeds", nargs="+", type=int, default=[924200, 924245])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() or any(seed < 10 for seed in args.seeds) or len(set(args.seeds)) != len(args.seeds):
        parser.error("Choose a new output and development seeds >=10")
    root = args.bundle_root.resolve()
    if not (root / "B-R3.json").is_file() or not (root / "edl_advanced/env.py").is_file():
        parser.error("Expected the extracted student bundle root")
    sys.path.insert(0, str(root))
    import mujoco
    import numpy as np
    import torch
    from stable_baselines3 import PPO
    from edl_advanced.control_candidate import BoundedControlCandidate
    from edl_advanced.evaluate import check_policy_interface, verify_run_sources
    from edl_advanced.policy_review import require_learned_actions
    from edl_advanced import env as environment_module
    if Path(environment_module.__file__).resolve() != root / "edl_advanced/env.py":
        raise ValueError("Environment was not loaded from the requested bundle")

    torch.set_num_threads(1)
    meta = json.loads((root / "B-R3.json").read_text(encoding="utf-8"))
    candidate = meta["candidates"]["student_ppo_4096"]
    run = root / candidate["run_directory"]
    policy = root / candidate["policy"]
    digest = hashlib.sha256(policy.read_bytes()).hexdigest()
    if digest != candidate["policy_sha256"]:
        raise ValueError("Policy SHA256 mismatch")
    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    model = PPO.load(policy, device="cpu")
    require_learned_actions(model)

    class Measurements(BoundedControlCandidate):
        def reset(self, **kwargs):
            self.samples = []
            self.collect = False
            return super().reset(**kwargs)

        def sample(self, state):
            gripper = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "gripper")
            rotation = self.data.xmat[gripper].reshape(3, 3)
            return {
                "t": float(state["time_s"]),
                "cube": state["cube_xyz"].tolist(), "eef": state["eef_xyz"].tolist(),
                "cube_in_gripper": (rotation.T @ (state["cube_xyz"] - self.data.xpos[gripper])).tolist(),
                "joints": state["joint_positions"].tolist(),
                "fixed_n": float(state["fixed_jaw_force_n"]),
                "moving_n": float(state["moving_jaw_force_n"]),
                "both": bool(state["both_jaws_loaded"]), "floor": bool(state["floor_contact"]),
                "clearance": float(state["clearance_m"]), "lifted": bool(self.monitor.lifted),
                "entire_supporting_face_in_goal": bool(self.task_state.get("entire_supporting_face_in_goal", False)),
                "cube_yaw_rad": float(np.arctan2(state["cube_rotation"][1, 0], state["cube_rotation"][0, 0])),
            }

        def _observe_task(self, state):
            super()._observe_task(state)
            if self.collect:
                self.samples.append(self.sample(state))

    env = Measurements(config=snapshot["config"], reward_variant="improved")
    reference = BoundedControlCandidate(config=snapshot["config"], reward_variant="improved")
    check_policy_interface(model, env)
    if env.interface_signature != snapshot["interface_signature"]:
        raise ValueError("Interface signature mismatch")
    trials = []
    try:
        for seed in args.seeds:
            obs, initial = env.reset(seed=seed)
            reference.reset(seed=seed)
            controls = []
            total = 0.
            done = False
            while not done:
                before = env.sample(env._state())
                action, _ = model.predict(obs, deterministic=True)
                env.collect = True
                obs, reward, terminated, truncated, info = env.step(action)
                env.collect = False
                ref_obs, ref_reward, ref_term, ref_trunc, _ = reference.step(action)
                np.testing.assert_array_equal(env.data.qpos, reference.data.qpos)
                np.testing.assert_array_equal(env.data.qvel, reference.data.qvel)
                np.testing.assert_array_equal(obs, ref_obs)
                if (reward, terminated, truncated) != (ref_reward, ref_term, ref_trunc):
                    raise AssertionError("Instrumented transition differs")
                controls.append({"before": before, "after": env.sample(env._state()),
                    "action": action.tolist(), "command": env.data.ctrl[env.actuators].tolist(),
                    "ik_rejected": bool(env.ik_rejected), "accepted_scale": float(env.accepted_scale),
                    "command_fk_error_m": float(env.last_ik_error)})
                total += reward
                done = terminated or truncated
            trials.append({"seed": seed, "initial_cube_pose": initial["initial_cube_pose"],
                "success": bool(info["is_success"]), "termination_reason": info["termination_reason"],
                "elapsed_s": float(info["elapsed_s"]), "episode_return": total,
                "final_cube_xyz": info["cube_xyz"], "controls": controls, "physics": env.samples})
            print(f"seed={seed} success={info['is_success']} reason={info['termination_reason']}", flush=True)
    finally:
        env.close()
        reference.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"policy_sha256": digest, "device": "cpu", "physics_timestep_s": .002,
            "identical_reference_transitions": True, "action_overrides": False,
            "bundle_root": str(root), "diagnostic_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "trials": trials}, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
