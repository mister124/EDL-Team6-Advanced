"""Measure closing motion and substep contacts of bounded SAC or its scripted control."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.environment_factory import controller_from_snapshot
from edl_advanced.evaluate import evaluate_model, resolve_policy_device, verify_run_sources
from edl_advanced.task import CUBE_HALF
from scripts.check_bounded_mission import BoundedMission
from scripts.check_candidate_mission import MissionFinished


NEAR_M = 2 * CUBE_HALF
CLOSE_DEADBAND_RAD = 0.03
STEADY_CLOSE_SECONDS = 1.0


class EpisodeMeasurements:
    def __init__(self):
        self.contacts = []  # Inclusive, one-based physics step indices.
        self.close_steps = []
        self.first_lift_s = None
        self.ik_rejections = 0
        self.control_steps = 0

    def physics_sample(self, tick, loaded, lifted, time_s):
        if loaded:
            if self.contacts and self.contacts[-1][1] == tick - 1:
                self.contacts[-1][1] = tick
            else:
                self.contacts.append([tick, tick])
        if lifted and self.first_lift_s is None:
            self.first_lift_s = float(time_s)

    def control_sample(self, start_angle, target_angle, end_angle, distance_m, delta_m, rejected):
        self.control_steps += 1
        self.ik_rejections += int(rejected)
        if start_angle - target_angle >= CLOSE_DEADBAND_RAD and end_angle < start_angle:
            self.close_steps.append({
                "step": self.control_steps, "start_reach_mm": 1000 * distance_m,
                "start_grip_rad": start_angle, "target_grip_rad": target_angle,
                "end_grip_rad": end_angle, "eef_delta_xyz_mm": (1000 * delta_m).tolist(),
                "eef_displacement_mm": float(1000 * np.linalg.norm(delta_m)),
            })

    def report(self, dt):
        lengths = [end - start + 1 for start, end in self.contacts]
        near = [s["eef_displacement_mm"] for s in self.close_steps if s["start_reach_mm"] <= 1000 * NEAR_M]
        return {
            "control_steps": self.control_steps, "ik_rejections": self.ik_rejections,
            "closing_steps": self.close_steps, "near_closing_steps": len(near),
            "median_closing_displacement_mm": median(s["eef_displacement_mm"] for s in self.close_steps) if self.close_steps else None,
            "median_near_closing_displacement_mm": median(near) if near else None,
            "bilateral_intervals_physics_steps": self.contacts,
            "longest_bilateral_ms": 1000 * dt * max(lengths, default=0),
            "total_bilateral_ms": 1000 * dt * sum(lengths),
            "first_lift_s": self.first_lift_s,
        }


class MeasuredBoundedEnv(BoundedControlCandidate):
    """The original physics and task monitor run on every step."""

    def __init__(self, *, steady_close=False, **kwargs):
        super().__init__(**kwargs)
        self.steady_close = steady_close

    def reset(self, **kwargs):
        self.measurements = EpisodeMeasurements()
        self.hold_start_s = None
        self.assisted_steps = 0
        return super().reset(**kwargs)

    def _observe_task(self, state):
        super()._observe_task(state)
        if self.physics_steps:  # reset observes a pose before the first physics sample
            self.measurements.physics_sample(self.physics_steps, state["both_jaws_loaded"],
                                             self.monitor.lifted, state["time_s"])

    def _requested_grip(self, action):
        lo, hi = self.control["gripper_range_rad"]
        target = lo + (float(np.clip(action[-1], -1, 1)) + 1) * 0.5 * (hi - lo)
        return float(np.clip(target, *self.bounds[-1]))

    def _with_steady_close(self, action, xyz, distance, start_angle):
        time_s = float(self.data.time)
        wrist = self.data.qpos[self.qadr[3:5]]
        if self.hold_start_s is None:
            if distance > NEAR_M or start_angle - self._requested_grip(action) < CLOSE_DEADBAND_RAD:
                return action
            self.hold_start_s = time_s
            self.hold_xyz = xyz.copy()
            self.hold_wrist = wrist.copy()
        if time_s - self.hold_start_s >= STEADY_CLOSE_SECONDS - 1e-9:
            return action
        # Use ordinary 6D commands, as in BoundedMission. Contact is only measured.
        result = np.array(action, dtype=np.float32, copy=True)
        result[:3] = np.clip((self.hold_xyz - xyz) / self.control["position_scale_m"], -1, 1)
        result[3:5] = np.clip((self.hold_wrist - wrist) / self.control["wrist_scale_rad"], -0.5, 0.5)
        result[-1] = np.interp(0.0, self.control["gripper_range_rad"], [-1.0, 1.0])
        self.assisted_steps += 1
        return result

    def step(self, action):
        xyz = self.data.site_xpos[self.eef].copy()
        start_angle = float(self.data.qpos[self.qadr[-1]])
        distance = float(np.linalg.norm(xyz - self.data.geom_xpos[self.cube]))
        if self.steady_close:
            action = self._with_steady_close(action, xyz, distance, start_angle)
        transition = super().step(action)
        self.measurements.control_sample(start_angle, self._requested_grip(action),
                                         float(self.data.qpos[self.qadr[-1]]), distance,
                                         self.data.site_xpos[self.eef] - xyz, self.ik_rejected)
        return transition


def scripted_trial(env, seed):
    _, initial = env.reset(seed=seed)
    pose = initial["initial_cube_pose"]
    mission = BoundedMission(env, pose)
    try:
        mission.run_pick_place(*pose)
        reason = "script_finished"
    except MissionFinished as finished:
        reason = str(finished)
    except RuntimeError as stopped:
        reason = str(stopped)
        if not reason.startswith(("lost_grasp:", "surface_contact_during_transport:", "unreachable_", "cube_not_lifted")):
            raise
    return {"seed": seed, "initial_cube_pose": pose, "success": bool(env.monitor.success),
            "grasped": bool(env.monitor.grasped), "lifted": bool(env.monitor.lifted),
            "hold_elapsed_s": float(env.monitor.hold_elapsed_s), "elapsed_s": float(env.data.time),
            "steps": env.measurements.control_steps, "termination_reason": reason}


def collect(run, policy_path, mode, seeds, device):
    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    if controller_from_snapshot(snapshot) != "bounded":
        raise ValueError("Grasp-stage comparison requires a saved bounded run")
    if mode not in ("sac", "sac_with_steady_close", "scripted") or (mode == "scripted") != (policy_path is None):
        raise ValueError("Select a policy for SAC modes or no policy for the scripted control")
    if not seeds or min(seeds) < 10 or len(seeds) != len(set(seeds)):
        raise ValueError("Use distinct development seeds >=10")
    effective = snapshot["effective"]
    policy = None
    identity = {}
    if policy_path is not None:
        from stable_baselines3 import SAC
        policy_path = policy_path.resolve()
        if not policy_path.is_relative_to(run.resolve()):
            raise ValueError("Use a trusted checkpoint from the selected run")
        policy = SAC.load(str(policy_path), device=resolve_policy_device(device))
        identity = {"policy_sha256": hashlib.sha256(policy_path.read_bytes()).hexdigest(),
                    "policy_file": str(policy_path), "timesteps": int(policy.num_timesteps),
                    "gradient_updates": int(policy._n_updates), "device": str(next(policy.policy.parameters()).device)}
    env = MeasuredBoundedEnv(config=snapshot["config"], reward_variant=effective["reward_variant"],
                             steady_close=mode == "sac_with_steady_close")
    trials = []
    try:
        if env.interface_signature != snapshot["interface_signature"]:
            raise ValueError("Saved bounded interface differs from the diagnostic environment")
        dt = float(env.model.opt.timestep)
        for seed in seeds:
            row = scripted_trial(env, seed) if policy is None else evaluate_model(policy, env, [seed])["trials"][0]
            m = env.measurements.report(dt)
            if (bool(m["bilateral_intervals_physics_steps"]), m["first_lift_s"] is not None, m["control_steps"]) != (row["grasped"], row["lifted"], row["steps"]):
                raise RuntimeError("Physics measurements disagree with the task monitor")
            row.update(measurements=m, assist_started_s=env.hold_start_s, assisted_steps=env.assisted_steps)
            trials.append(row)
    finally:
        env.close()
    if policy is not None:
        from edl_advanced.policy_review import review_policy
        authority = review_policy(policy)
        if mode == "sac_with_steady_close":
            authority["rl_policy_used"] = False
            authority["policy_action_authority"] = "rule_assisted_learned_actor"
            authority["policy_review"]["task_rule_assistance"] = True
            authority["policy_review"]["task_rules"].append("diagnostic_environment_steady_close_override")
            authority["policy_review"]["final_action_gate_passed"] = False
    else:
        authority = {"learned_policy_used": False, "rl_policy_used": False, "policy_action_authority": "scripted"}
    return {**authority, "mode": mode, "pure_sac": authority["rl_policy_used"], "simulation_only": True,
            "run": str(run.resolve()), "reward": effective["reward_variant"], "training_seed": effective["seed"],
            "interface_signature": snapshot["interface_signature"], "near_cube_mm": 1000 * NEAR_M,
            "closing_deadband_rad": CLOSE_DEADBAND_RAD, "physics_dt_s": dt,
            "diagnostic_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            **identity, "trials": trials}


def save_new(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, allow_nan=False)
        os.link(temporary, path)  # Atomically publish without replacing a previous result.
    finally:
        os.unlink(temporary)


def main():
    import torch
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--mode", choices=("sac", "sac_with_steady_close", "scripted"), required=True)
    parser.add_argument("--policy", type=Path, help="Trusted ZIP path from the working directory")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--seed-start", type=int, default=20000)
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.episodes <= 100 or args.seed_start < 10 or args.output.exists():
        parser.error("Use 1..100 development episodes, seed-start >=10, and a fresh output path")
    torch.set_num_threads(1)
    result = collect(args.run_dir, args.policy, args.mode, list(range(args.seed_start, args.seed_start + args.episodes)), args.device)
    save_new(args.output, result)
    trials = result["trials"]
    print(f"{args.mode}: grasp {sum(t['grasped'] for t in trials)}/{len(trials)}, "
          f"lift {sum(t['lifted'] for t in trials)}/{len(trials)}, success {sum(t['success'] for t in trials)}/{len(trials)}")


if __name__ == "__main__":
    main()
