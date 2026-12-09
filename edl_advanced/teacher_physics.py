"""Faster training rollouts on the same MuJoCo physics. Full evaluation uses the original controller."""

import math

import mujoco
import numpy as np

from .control_candidate import BoundedControlCandidate
from .task import CUBE_HALF, GOAL_HALF, GOAL_XY, TIME_LIMIT


class TeacherTrainingPhysics(BoundedControlCandidate):
    def _solve_arm(self, xyz, wrist, grip, seed):
        # Scratch IK needs site positions and the Jacobian. Contacts and dynamics only run on the live data.
        arm = self.qadr[:3]
        current = self.data.qpos[arm]
        radius = self.control["max_arm_delta_rad"]
        low = np.maximum(self.bounds[:3, 0], current - radius)
        high = np.minimum(self.bounds[:3, 1], current + radius)
        if np.any(low > high):
            raise RuntimeError("Actual joints are too far outside configured limits")
        data = self.ik_data
        data.qpos[:] = self.data.qpos
        data.qvel[:] = 0.
        data.qpos[arm] = np.clip(seed, low, high)
        data.qpos[self.qadr[3:5]] = wrist
        data.qpos[self.qadr[-1]] = grip
        jac = np.zeros((3, self.model.nv))
        for _ in range(self.control["ik_iterations"]):
            mujoco.mj_kinematics(self.model, data)
            mujoco.mj_comPos(self.model, data)
            error = xyz - data.site_xpos[self.eef]
            if np.linalg.norm(error) < 1e-5:
                break
            mujoco.mj_jacSite(self.model, data, jac, None, self.eef)
            reduced = jac[:, self.dadr[:3]]
            delta = reduced.T @ np.linalg.solve(reduced @ reduced.T + 1e-6 * np.eye(3), error)
            previous = data.qpos[arm]
            updated = np.clip(previous + np.clip(delta, -.08, .08), low, high)
            if np.array_equal(updated, previous):
                break
            data.qpos[arm] = updated
        mujoco.mj_kinematics(self.model, data)
        return data.qpos[arm].copy(), float(np.linalg.norm(xyz - data.site_xpos[self.eef]))

    def _command_fk_error(self, command, target):
        self.ik_data.qpos[:] = self.data.qpos
        self.ik_data.qpos[self.qadr] = command
        mujoco.mj_kinematics(self.model, self.ik_data)
        return float(np.linalg.norm(target - self.ik_data.site_xpos[self.eef]))

    def _observe_task(self, state):
        cube = state["cube_xyz"]
        limit = GOAL_HALF + math.sqrt(3.) * CUBE_HALF + 1e-12
        if abs(cube[0] - GOAL_XY[0]) <= limit and abs(cube[1] - GOAL_XY[1]) <= limit:
            return super()._observe_task(state)
        # Even the closest vertex is outside this goal coordinate, for every cube orientation.
        monitor = self.monitor
        time_s = state["time_s"]
        if not math.isfinite(time_s) or time_s < max(0., monitor.last_time_s):
            raise ValueError("Physical time must be finite, nonnegative and monotonic")
        monitor.last_time_s = time_s
        if time_s <= TIME_LIMIT + 1e-9:
            monitor.grasped |= state["both_jaws_loaded"]
            monitor.lifted |= bool(monitor.grasped and state["both_jaws_loaded"] and not state["floor_contact"]
                                   and state["clearance_m"] >= monitor.lift_clearance_m)
        monitor.valid_since_s = None
        monitor.hold_elapsed_s = 0.
        self.task_state = {"grasped_history": monitor.grasped, "lifted_history": monitor.lifted,
                           "entire_supporting_face_in_goal": False, "placement_candidate": False,
                           "resting_face": max(abs(state["cube_rotation"][2])) >= math.cos(monitor.face_tilt_tolerance_rad),
                           "hold_elapsed_s": 0., "success": monitor.success,
                           "time_limit_reached": time_s >= TIME_LIMIT - 1e-9}
