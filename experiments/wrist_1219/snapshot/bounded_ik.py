"""A joint-limit-aware IK retry for the hardware bridge."""

from itertools import product

import mujoco
import numpy as np

from edl_advanced.control_candidate import BoundedControlCandidate


def bounded_step(jacobian, error, low, high):
    """Solve a damped, box-constrained step for the three arm joints."""
    hessian = jacobian.T @ jacobian + 1e-6 * np.eye(3)
    gradient = jacobian.T @ error
    step = np.linalg.solve(hessian, gradient)
    if np.all(low <= step) and np.all(step <= high):
        return step

    best, cost = np.zeros(3), 0.
    # Three joints give only 27 patterns of free / lower-limit / upper-limit.
    for pattern in product((-1, 0, 1), repeat=3):
        active = np.asarray(pattern)
        free = active == 0
        step = np.where(active < 0, low, np.where(active > 0, high, 0.))
        if free.any():
            step[free] = np.linalg.solve(hessian[np.ix_(free, free)],
                                         gradient[free] - hessian[free] @ step)
        if np.any(step < low - 1e-12) or np.any(step > high + 1e-12):
            continue
        value = step @ (.5 * hessian @ step - gradient)
        if value < cost:
            best, cost = step, value
    return np.clip(best, low, high)


class HardwareBoundedIK(BoundedControlCandidate):
    """Keep successful training-controller commands; retry rejected commands."""

    _retry = False

    def _command(self, action):
        command = super()._command(action)
        if not self.ik_rejected:
            return command
        original_error = self.last_ik_error
        self._retry = True
        try:
            command = super()._command(action)
            if self.ik_rejected:
                self.last_ik_error = min(original_error, self.last_ik_error)
            return command
        finally:
            self._retry = False

    def _solve_arm(self, xyz, wrist, grip, seed):
        if not self._retry:
            return super()._solve_arm(xyz, wrist, grip, seed)

        current = self.data.qpos[self.qadr[:3]]
        radius = self.control["max_arm_delta_rad"]
        low = np.maximum(self.bounds[:3, 0], current - radius)
        high = np.minimum(self.bounds[:3, 1], current + radius)
        if np.any(low > high):
            raise RuntimeError("Actual joints are too far outside configured limits")

        data = self.ik_data
        data.qpos[:] = self.data.qpos
        data.qvel[:] = 0.
        data.qpos[self.qadr[3:]] = np.r_[wrist, grip]
        jacobian = np.zeros((3, self.model.nv))

        def residual(arm):
            data.qpos[self.qadr[:3]] = arm
            mujoco.mj_forward(self.model, data)
            return xyz - data.site_xpos[self.eef]

        arm = np.clip(seed, low, high)
        error = residual(arm)
        norm = np.linalg.norm(error)
        for _ in range(self.control["ik_iterations"]):
            if norm < 1e-5:
                break
            mujoco.mj_jacSite(self.model, data, jacobian, None, self.eef)
            reduced = jacobian[:, self.dadr[:3]]
            step = bounded_step(reduced, error, np.maximum(low - arm, -.08),
                                np.minimum(high - arm, .08))
            for fraction in (1., .5, .25, .125, .0625):
                candidate = np.clip(arm + fraction * step, low, high)
                candidate_error = residual(candidate)
                candidate_norm = np.linalg.norm(candidate_error)
                if candidate_norm < norm - 1e-10:
                    arm, error, norm = candidate, candidate_error, candidate_norm
                    break
            else:
                break
        return arm, float(norm)
