"""Measure where a bounded policy carries, opens and lands during development rollouts."""

import argparse
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.environment_factory import controller_from_snapshot
from edl_advanced.evaluate import evaluate_model, resolve_policy_device, verify_run_sources
from edl_advanced.task import GOAL_XY
from scripts.check_policy_grasp_stages import save_new


# Keys identify fixed cases for the evaluator's seed loop. The reset option
# cube_pose supplies both endpoints of each axis in the cube's starting range.
CORNER_POSES = {
    key: (x, y, math.radians(degrees))
    for key, (x, y, degrees) in enumerate(product((.270, .330), (-.060, .060), (0., 22.5, 45.)), start=70000)
}


def event(state):
    cube = state["cube_xyz"]
    return {
        "time_s": state["time_s"], "cube_xyz_m": cube.tolist(),
        "goal_distance_xy_m": float(np.linalg.norm(cube[:2] - GOAL_XY)),
        "bottom_clearance_m": state["clearance_m"],
        "both_jaws_loaded": state["both_jaws_loaded"], "floor_contact": state["floor_contact"],
    }


def grasp_event(state):
    delta_xy = state["cube_xyz"][:2] - state["eef_xyz"][:2]
    yaw = state["gripper_yaw_rad"]
    return {
        **event(state), "eef_xyz_m": state["eef_xyz"].tolist(),
        "hand_to_cube_xy_m": float(np.linalg.norm(delta_xy)),
        "along_jaw_m": float(delta_xy @ [np.cos(yaw), np.sin(yaw)]),
        "across_jaw_m": float(delta_xy @ [-np.sin(yaw), np.cos(yaw)]),
        "wrist_flex_roll_rad": state["joint_positions"][3:5].tolist(),
        "gripper_angle_rad": float(state["joint_positions"][5]),
    }


class PlacementMeasurements(BoundedControlCandidate):
    """Read the original physics monitor. Only the opt-in baseline changes a requested action."""

    def __init__(self, *, snap_close=False, **kwargs):
        super().__init__(**kwargs)
        self.snap_close = snap_close
        limits = self.control["gripper_range_rad"]
        self.closed = np.float32(np.interp(0., limits, [-1., 1.]))
        opened = np.interp(.6, limits, [-1., 1.])
        self.midpoint = (float(self.closed) + opened) / 2

    def reset(self, **kwargs):
        self.first_close = self.first_bilateral = self.first_lift = None
        self.last_prelift_load = None
        self.prelift_floor_ticks = self.prelift_air_ticks = 0
        self.rejected_steps = 0
        self.rejections_at_last_prelift_load = None
        self.first_open = self.first_landing = self.last_loaded = None
        self.first_carried_in_goal = None
        self.closest_loaded_m = None
        self.loaded_ticks = self.longest_loaded_ticks = 0
        return super().reset(**kwargs)

    def _observe_task(self, state):
        was_lifted = self.monitor.lifted
        super()._observe_task(state)
        if not was_lifted and state["both_jaws_loaded"] and self.physics_steps:
            if self.first_bilateral is None:
                self.first_bilateral = grasp_event(state)
            self.last_prelift_load = state
            self.rejections_at_last_prelift_load = self.rejected_steps + int(self.ik_rejected)
            if state["floor_contact"]:
                self.prelift_floor_ticks += 1
            else:
                self.prelift_air_ticks += 1
        if self.monitor.lifted and not was_lifted:
            self.first_lift = grasp_event(state)
        if not self.monitor.lifted:
            return
        airborne = state["both_jaws_loaded"] and not state["floor_contact"]
        if airborne:
            self.last_loaded = state
            if self.first_carried_in_goal is None and self.task_state["entire_supporting_face_in_goal"]:
                self.first_carried_in_goal = event(state)
            distance = float(np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY))
            if self.closest_loaded_m is None or distance < self.closest_loaded_m:
                self.closest_loaded_m = distance
        if self.first_landing is None and state["floor_contact"] and not state["both_jaws_loaded"]:
            self.first_landing = event(state)
        self.loaded_ticks = self.loaded_ticks + 1 if airborne and state["clearance_m"] >= .010 else 0
        self.longest_loaded_ticks = max(self.longest_loaded_ticks, self.loaded_ticks)

    def step(self, action):
        if action[-1] > self.midpoint:
            if self.monitor.lifted and self.first_open is None:
                self.first_open = event(self._state())
        else:
            if self.first_close is None and not self.monitor.lifted:
                self.first_close = grasp_event(self._state())
            if self.snap_close:
                action = np.array(action, dtype=np.float32, copy=True)
                action[-1] = self.closed
        transition = super().step(action)
        self.rejected_steps += int(self.ik_rejected)
        return transition

    def placement_report(self):
        duration = float(self.longest_loaded_ticks * self.model.opt.timestep)
        return {
            "first_close_before_lift": self.first_close, "first_bilateral": self.first_bilateral,
            "last_bilateral_through_first_lift": grasp_event(self.last_prelift_load) if self.last_prelift_load else None,
            "first_lift": self.first_lift,
            "first_carried_in_goal": self.first_carried_in_goal,
            "loaded_on_floor_through_first_lift_s": self.prelift_floor_ticks * self.model.opt.timestep,
            "loaded_off_floor_through_first_lift_s": self.prelift_air_ticks * self.model.opt.timestep,
            "ik_rejections_through_last_prelift_load": self.rejections_at_last_prelift_load,
            "first_open_after_lift": self.first_open,
            "last_bilateral_airborne": event(self.last_loaded) if self.last_loaded is not None else None,
            "first_floor_without_bilateral_after_lift": self.first_landing,
            "closest_bilateral_airborne_goal_distance_m": self.closest_loaded_m,
            "longest_bilateral_10mm_s": duration, "sustained_lift": duration >= .5,
        }


class CornerMeasurements(PlacementMeasurements):
    def reset(self, *, seed, options=None):
        pose = CORNER_POSES[seed]
        return super().reset(seed=seed, options={**(options or {}), "cube_pose": pose})


def collect(run, policy, seeds, device, snap_close, *, corners=False):
    from stable_baselines3 import SAC

    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    if controller_from_snapshot(snapshot) != "bounded":
        raise ValueError("Placement comparison requires a bounded policy")
    model = SAC.load(policy, device=resolve_policy_device(device))
    environment = CornerMeasurements if corners else PlacementMeasurements
    env = environment(config=snapshot["config"], reward_variant=snapshot["effective"]["reward_variant"],
                      snap_close=snap_close)
    rows = []
    try:
        if env.interface_signature != snapshot["interface_signature"]:
            raise ValueError("Saved run and diagnostic environment signatures differ")
        for seed in seeds:
            trial = evaluate_model(model, env, [seed])["trials"][0]
            if corners and tuple(trial["initial_cube_pose"]) != CORNER_POSES[seed]:
                raise RuntimeError("Fixed corner pose differs from the requested layout")
            rows.append({**trial, **env.placement_report()})
    finally:
        env.close()
    from edl_advanced.policy_review import review_policy
    authority = review_policy(model)
    if snap_close:
        authority["rl_policy_used"] = False
        authority["policy_action_authority"] = "rule_assisted_learned_actor"
        authority["policy_review"]["task_rule_assistance"] = True
        authority["policy_review"]["task_rules"].append("diagnostic_environment_snaps_gripper_closed")
        authority["policy_review"]["final_action_gate_passed"] = False
    return {
        **authority, "simulation_only": True, "snap_close": snap_close, "controller": "bounded",
        "layout": "four_corners_three_angles" if corners else "seeded_random",
        "policy_sha256": hashlib.sha256(policy.read_bytes()).hexdigest(),
        "run_config_sha256": hashlib.sha256((run / "run_config.json").read_bytes()).hexdigest(),
        "diagnostic_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "interface_signature": env.interface_signature, "device": str(model.device),
        "event_definition": "Close/open requests use the midpoint of 0 and 0.6 rad and the pre-step pose. "
                            "Bilateral load durations include the first official lift sample, or extend to the deadline "
                            "if no lift occurs. Carried in goal requires both jaws loaded, no floor contact and all "
                            "four supporting-face vertices in the goal after lift. Contact events use physics steps.",
        "episodes": len(rows), "successes": sum(row["success"] for row in rows), "trials": rows,
    }


def main():
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path, help="Trusted SAC policy ZIP")
    layouts = parser.add_mutually_exclusive_group(required=True)
    layouts.add_argument("--seed-start", type=int)
    layouts.add_argument("--corners", action="store_true", help="Evaluate all 12 fixed XY and yaw combinations")
    parser.add_argument("--episodes", type=int, help="Number of seeded random layouts (default 10)")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--snap-close", action="store_true", help="Project closed intent to 0 rad for the grasp baseline")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    if args.corners:
        if args.episodes is not None:
            parser.error("--corners always evaluates all 12 poses")
        seeds = CORNER_POSES
    else:
        episodes = 10 if args.episodes is None else args.episodes
        if args.seed_start < 10 or not 1 <= episodes <= 100:
            parser.error("Choose development seeds >=10 and 1..100 episodes")
        seeds = range(args.seed_start, args.seed_start + episodes)
    torch.set_num_threads(1)
    report = collect(args.run_dir, args.policy, seeds, args.device, args.snap_close, corners=args.corners)
    save_new(args.output, report)
    print(f"Completed placements {report['successes']}/{report['episodes']} (snap_close={args.snap_close})")


if __name__ == "__main__":
    main()
