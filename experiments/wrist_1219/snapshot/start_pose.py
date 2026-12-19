"""Current-pose eligibility and the separate, optional home tolerance. No motor output."""
import hashlib
import json
import math
from pathlib import Path
import time


NAMES = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
OPEN_RAD = .50
# Intersection of the pinned Week 9 limits with the simulation's measured-joint bounds.
# The actual bus and the IK module also enforce their own configuration independently.
JOINT_BOUNDS = ((-1.91986, 1.91986), (-1.7453292519943224, 1.7453292519943366),
                (-1.69, 1.69), (-1.65806, 1.65806), (-2.7438472969992493, 2.841206309382605),
                (-.17453, 1.7453291995659765))
SPEC_SHA = "19a53a3023b884724424d9cbe87d35a1f571c180016dbe7aa16633e8b05728a2"
POSE_FILE = Path(__file__).resolve().parents[1] / "configs/start_pose.json"


def load_spec():
    raw = POSE_FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SPEC_SHA:
        raise ValueError("Start pose file changed")
    return json.loads(raw)


def report(names, values):
    spec = load_spec()
    if len(names) != 6 or set(names) != set(NAMES) or len(values) != 6:
        raise ValueError("Expected six unique named joints")
    q = dict(zip(names, values))
    degrees = {}
    failed = []
    for i, name in enumerate(NAMES):
        if isinstance(q[name], bool) or not math.isfinite(q[name]):
            raise ValueError("Expected finite joint positions in radians")
        deg = math.degrees(q[name])
        degrees[name] = round(deg, 6)
        if not spec["low"][i] - 1e-10 <= deg <= spec["high"][i] + 1e-10:
            failed.append(name)
    return {"start_pose_ok": not failed, "measured_deg": degrees, "outside": failed,
            "target_deg": dict(zip(NAMES, spec["target"])), "tolerance_deg": spec["tolerance"]}


def require_start(names, values):
    """Used only to verify arrival at the optional fixed home position."""
    result = report(names, values)
    if result["outside"]:
        raise ValueError("START_BLOCKED " + json.dumps(result, allow_nan=False))
    return result


def current_report(names, values):
    home = report(names, values)
    q = dict(zip(names, values, strict=True))
    outside_limits = [n for n, (low, high) in zip(NAMES, JOINT_BOUNDS, strict=True)
                      if not low <= q[n] <= high]
    opened = q["gripper"] >= OPEN_RAD
    return {"start_mode": "current", "start_pose_ok": opened and not outside_limits,
            "measured_deg": home["measured_deg"], "outside_joint_limits": outside_limits,
            "gripper_open": opened, "home_pose_ok": home["start_pose_ok"],
            "outside_home": home["outside"]}


def require_current(names, values):
    result = current_report(names, values)
    if not result["start_pose_ok"]:
        raise ValueError("START_BLOCKED " + json.dumps(result, allow_nan=False))
    return result
