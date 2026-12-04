"""Measure grasp timing in the unchanged bounded controller; no RL claim."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edl_advanced.control_candidate import BoundedControlCandidate
from scripts.check_bounded_mission import BoundedMission
from scripts.check_candidate_mission import MissionFinished


class GraspStageCandidate(BoundedControlCandidate):
    """Read-only diagnostic hooks; reset samples are excluded from durations."""

    def reset(self, **kwargs):
        self.physics_trace = []
        self.closing_trace = []
        self._collecting_step = False
        return super().reset(**kwargs)

    def _observe_task(self, state):
        super()._observe_task(state)
        if self._collecting_step:
            self.physics_trace.append({
                "time_s": float(state["time_s"]),
                "both_jaws_loaded": bool(state["both_jaws_loaded"]),
                "floor_contact": bool(state["floor_contact"]),
                "clearance_m": float(state["clearance_m"]),
                "fixed_force_n": float(state["fixed_jaw_force_n"]),
                "moving_force_n": float(state["moving_jaw_force_n"]),
            })

    def step(self, action):
        before = self._state()
        lo, hi = self.control["gripper_range_rad"]
        target = lo + (float(np.asarray(action)[5]) + 1.) * .5 * (hi - lo)
        self._collecting_step = True
        try:
            result = super().step(action)
        finally:
            self._collecting_step = False
        after = self._state()
        # A closing request means target below the measured pre-step angle.
        if target < float(before["joint_positions"][-1]) - 1e-6:
            self.closing_trace.append({
                "time_s": float(after["time_s"]), "target_gripper_rad": target,
                "eef_displacement_m": (after["eef_xyz"] - before["eef_xyz"]).tolist(),
            })
        return result


def summarize(physics, closing, dt):
    longest = current = off_floor = 0
    for row in physics:
        current = current + 1 if row["both_jaws_loaded"] else 0
        longest = max(longest, current)
        off_floor += int(row["both_jaws_loaded"] and not row["floor_contact"])
    distances = [float(np.linalg.norm(row["eef_displacement_m"])) for row in closing]
    return {
        "physics_samples": len(physics), "physics_timestep_s": dt,
        "longest_bilateral_loading_s": longest * dt,
        "bilateral_off_floor_s": off_floor * dt,
        "first_bilateral_off_floor_s": next((r["time_s"] for r in physics
            if r["both_jaws_loaded"] and not r["floor_contact"]), None),
        "closing_control_steps": len(closing),
        "closing_eef_path_m": sum(distances),
        "max_closing_step_eef_displacement_m": max(distances, default=0.),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pose", type=float, nargs=3, default=[.3, 0., 0.], metavar=("X", "Y", "YAW"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new path")
    if not np.all(np.isfinite(args.pose)):
        parser.error("Pose must be finite")
    env = GraspStageCandidate()
    mission = None
    reason = ""
    try:
        mission = BoundedMission(env, args.pose)
        try:
            mission.run_pick_place(*args.pose)
        except MissionFinished as exc:
            reason = str(exc)
        report = {
            "diagnostic_only": True, "rl_policy_used": False,
            "hardware_verified": False, "physics_parameters_changed": False,
            "interface_signature": env.interface_signature, "initial_pose": args.pose,
            "success": bool(env.monitor.success), "grasped": bool(env.monitor.grasped),
            "lifted": bool(env.monitor.lifted), "reason": reason,
            "elapsed_s": float(env.data.time),
            "summary": summarize(env.physics_trace, env.closing_trace, float(env.model.opt.timestep)),
            "definitions": {
                "loading": "Both existing jaw force thresholds exceeded; not proof of stable grasp",
                "off_floor": "No floor contact at sampled physics endpoint; not the task lift threshold",
                "closing_motion": "Sum of control-endpoint EEF distances when target < measured pre-step gripper angle - 1e-6; not a continuous path length",
            },
            "physics_trace": env.physics_trace, "closing_trace": env.closing_trace,
            "source_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                for p in ["scripts/check_grasp_stages.py", "scripts/check_bounded_mission.py",
                          "edl_advanced/env.py", "edl_advanced/control_candidate.py"]},
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        print(json.dumps({"success": report["success"], **report["summary"]}, indent=2))
        print(f"Scripted diagnostic only: {args.output}")
    finally:
        env.close()


if __name__ == "__main__":
    main()
