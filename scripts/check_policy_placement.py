"""Measure where a bounded policy carries, opens and lands during development rollouts."""

import argparse
import hashlib
import json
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


def event(state):
    cube = state["cube_xyz"]
    return {
        "time_s": state["time_s"], "cube_xyz_m": cube.tolist(),
        "goal_distance_xy_m": float(np.linalg.norm(cube[:2] - GOAL_XY)),
        "bottom_clearance_m": state["clearance_m"],
        "both_jaws_loaded": state["both_jaws_loaded"], "floor_contact": state["floor_contact"],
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
        self.first_open = self.first_landing = self.last_loaded = None
        self.closest_loaded_m = None
        self.loaded_ticks = self.longest_loaded_ticks = 0
        return super().reset(**kwargs)

    def _observe_task(self, state):
        super()._observe_task(state)
        if not self.monitor.lifted:
            return
        airborne = state["both_jaws_loaded"] and not state["floor_contact"]
        if airborne:
            self.last_loaded = state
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
        elif self.snap_close:
            action = np.array(action, dtype=np.float32, copy=True)
            action[-1] = self.closed
        return super().step(action)

    def placement_report(self):
        duration = float(self.longest_loaded_ticks * self.model.opt.timestep)
        return {
            "first_open_after_lift": self.first_open,
            "last_bilateral_airborne": event(self.last_loaded) if self.last_loaded is not None else None,
            "first_floor_without_bilateral_after_lift": self.first_landing,
            "closest_bilateral_airborne_goal_distance_m": self.closest_loaded_m,
            "longest_bilateral_10mm_s": duration, "sustained_lift": duration >= .5,
        }


def collect(run, policy, seeds, device, snap_close):
    from stable_baselines3 import SAC

    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    if controller_from_snapshot(snapshot) != "bounded":
        raise ValueError("Placement comparison requires a bounded policy")
    model = SAC.load(policy, device=resolve_policy_device(device))
    env = PlacementMeasurements(config=snapshot["config"], reward_variant=snapshot["effective"]["reward_variant"],
                                snap_close=snap_close)
    rows = []
    try:
        if env.interface_signature != snapshot["interface_signature"]:
            raise ValueError("Saved run and diagnostic environment signatures differ")
        for seed in seeds:
            trial = evaluate_model(model, env, [seed])["trials"][0]
            rows.append({**trial, **env.placement_report()})
    finally:
        env.close()
    return {
        "simulation_only": True, "snap_close": snap_close, "controller": "bounded",
        "policy_sha256": hashlib.sha256(policy.read_bytes()).hexdigest(),
        "run_config_sha256": hashlib.sha256((run / "run_config.json").read_bytes()).hexdigest(),
        "diagnostic_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "interface_signature": env.interface_signature, "device": str(model.device),
        "event_definition": "First control request after recorded lift above midpoint of 0 and 0.6 rad (pre-step pose). "
                            "Load, clearance and landing sampled at physics steps. Missing events are null.",
        "episodes": len(rows), "successes": sum(row["success"] for row in rows), "trials": rows,
    }


def main():
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path, help="Trusted SAC policy ZIP")
    parser.add_argument("--seed-start", type=int, required=True)
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--snap-close", action="store_true", help="Project closed intent to 0 rad for the grasp baseline")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.seed_start < 10 or not 1 <= args.episodes <= 100 or args.output.exists():
        parser.error("Choose development seeds >=10, 1..100 episodes and a fresh output path")
    torch.set_num_threads(1)
    seeds = range(args.seed_start, args.seed_start + args.episodes)
    report = collect(args.run_dir, args.policy, seeds, args.device, args.snap_close)
    save_new(args.output, report)
    print(f"Completed placements {report['successes']}/{report['episodes']} (snap_close={args.snap_close})")


if __name__ == "__main__":
    main()
