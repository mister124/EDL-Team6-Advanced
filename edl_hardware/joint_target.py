"""Prepare an offline Week 9 JointState target using the bounded controller."""

import mujoco
import numpy as np

from edl_advanced.contract_replay import ordered_joint_positions, vector
from edl_advanced.env import JOINTS


def preview_target(controller, action, joint_state, driver_config):
    action = vector(action, 6, "policy action")
    if np.any(np.abs(action) > 1):
        raise ValueError("policy action must be in [-1, 1]")

    names = driver_config["joint_names"]
    if len(names) != len(JOINTS) or set(names) != set(JOINTS):
        raise ValueError("driver must configure all six policy joints exactly once")
    limits = np.array([vector(driver_config["limit_rad"][name], 2, name) for name in JOINTS])
    if np.any(limits[:, 0] >= limits[:, 1]):
        raise ValueError("invalid driver joint limits")

    current = ordered_joint_positions({**joint_state, "angle_unit": "rad"})
    lower = np.maximum(limits[:, 0], controller.bounds[:, 0])
    upper = np.minimum(limits[:, 1], controller.bounds[:, 1])
    if np.any(current < lower) or np.any(current > upper):
        raise ValueError("measured joints outside the policy or driver limits")

    mujoco.mj_resetData(controller.model, controller.data)
    controller.data.qpos[controller.qadr] = current
    mujoco.mj_forward(controller.model, controller.data)
    target = controller._command(action)
    accepted = not controller.ik_rejected
    reason = None
    if not accepted:
        reason = "bounded_ik_rejected"
    elif not np.isfinite(target).all() or np.any(target < lower) or np.any(target > upper):
        accepted = False
        reason = "target_outside_joint_limits"

    error = controller.last_ik_error
    positions = dict(zip(JOINTS, target.tolist()))
    return {
        "accepted": accepted,
        "reason": reason,
        "ik_scale": controller.accepted_scale,
        "fk_error_m": float(error) if np.isfinite(error) else None,
        "topic": "/joint_targets",
        "message_type": "sensor_msgs/msg/JointState",
        "position_unit": "rad",
        "message": {"name": names, "position": [positions[name] for name in names]} if accepted else None,
    }
