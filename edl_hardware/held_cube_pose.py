"""Forward-kinematics estimates for a manually confirmed held-cube preview."""

import mujoco
import numpy as np

from edl_advanced.contract_replay import ordered_joint_positions, vector
from edl_advanced.env import AdvancedEnv, JOINTS

# Provisional window around the three stationary blue-cube readings.
# Manual confirmation is required; this window only rejects inconsistent poses.
GRIPPER_WINDOW_RAD = (0.20, 0.25)


class HeldCubeEstimate:
    def __init__(self, gripper_to_center_m=(0., 0., 0.), *, gripper_window_rad=GRIPPER_WINDOW_RAD):
        self.offset = vector(gripper_to_center_m, 3, "gripper-to-center offset")
        from .runtime_limits import RuntimeLimits
        low, high = vector(gripper_window_rad, 2, 'held gripper window')
        self.gripper_window = RuntimeLimits(held_gripper_low_rad=float(low),
                                            held_gripper_high_rad=float(high)).gripper_window
        self.env = AdvancedEnv()
        self.rotation = None

    def close(self):
        self.env.close()

    def __call__(self, joint_state):
        q = ordered_joint_positions({**joint_state, "angle_unit": "rad"})
        env = self.env
        if np.any(q < env.bounds[:, 0]) or np.any(q > env.bounds[:, 1]):
            raise ValueError("measured joints outside the policy limits")
        low, high = self.gripper_window
        if not low <= q[JOINTS.index("gripper")] <= high:
            raise ValueError("gripper angle outside the held-blue-cube preview window")
        mujoco.mj_resetData(env.model, env.data)
        env.data.qpos[env.qadr] = q
        mujoco.mj_forward(env.model, env.data)
        rotation = env.data.site_xmat[env.eef].reshape(3, 3)
        self.rotation = rotation.copy()
        position = env.data.site_xpos[env.eef] + rotation @ self.offset
        return position.tolist()
