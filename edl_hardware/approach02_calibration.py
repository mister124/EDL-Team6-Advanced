"""Soda lab, 2026-12-18. Board, arm and per-grasp registration."""

from collections import deque
from copy import copy
from math import cos, isfinite, radians, sin
from statistics import median

import numpy as np


# Least-squares fit of eight unobstructed 60 mm checkerboard intersections.
# Input is in metres, AFTER the existing 180-degree camera rotation.
BOARD_AFFINE = (
    (0.990873727, -0.000942394, -0.00417941651),
    (-0.000272667, 0.985948970, -0.00819993004),
)
PAIR_SKEW_NS = 200_000_000
MAX_Y_SHIFT_M = .040
MAX_SPREAD_M = .008


class SodaArmXY:
    """Map nominal base XY to the printed board for this installation only.

    Least-squares rigid fit at (270, 0), (330, 60), (330, -60) mm.
    The fourth point (390, 0) was reserved for validation. See C_hardware.md.
    This angle is a frame transform, never a servo calibration constant.
    """

    yaw_deg = -7.23756116264207
    translation_m = (.008036192339720344, .016068169312812312)

    def apply(self, env):
        # AdvancedEnv caches one compiled model across all environments.
        # Install a private kinematic model before the first sensor sample.
        import mujoco
        from edl_advanced.env import classroom_single_cube_model

        if env.model is not classroom_single_cube_model():
            raise ValueError("arm registration requires the unmodified classroom model")
        model = copy(env.model)
        base = model.body("base")
        shoulder = model.body("shoulder")
        if (not np.array_equal(base.pos, [0., 0., 0.]) or
                not np.array_equal(base.quat, [1., 0., 0., 0.]) or
                int(shoulder.parentid[0]) != base.id):
            raise ValueError("arm registration requires the unmodified base pose")
        # Move the arm chain in the board frame. Keep the reference site,
        # board, cube, joint coordinates and servo limits in their own frames.
        half = radians(self.yaw_deg) / 2
        quat = np.array([cos(half), 0., 0., sin(half)])
        mujoco.mju_rotVecQuat(shoulder.pos, shoulder.pos.copy(), quat)
        shoulder.pos[:2] += self.translation_m
        mujoco.mju_mulQuat(shoulder.quat, quat, shoulder.quat.copy())
        data = mujoco.MjData(model)
        mujoco.mj_setConst(model, data)
        env.model, env.data, env.ik_data = model, data, mujoco.MjData(model)

    def nominal_xy(self, aligned_xy):
        """Recover the pre-registration estimate for the original grasp gate."""
        x, y = np.asarray(aligned_xy, dtype=float) - self.translation_m
        theta = radians(self.yaw_deg)
        return [cos(theta)*x + sin(theta)*y, -sin(theta)*x + cos(theta)*y]

    def report(self):
        return dict(profile="soda_arm_xy_20261218", yaw_deg=self.yaw_deg,
                    translation_m=list(self.translation_m))


class Approach02Calibration:
    """One trial. Register lateral position while the cube is still on the board."""

    def __init__(self, *, arm_xy=None):
        self.arm_xy = arm_xy
        self.samples = deque(maxlen=5)
        self.board_before = self.board_after = None
        self.local_y = None
        self.shift_m = None
        self.applied_m = None

    def board_xy(self, xy):
        x, y = xy
        self.board_before = [x, y]
        self.board_after = [a*x + b*y + c for a, b, c in BOARD_AFFINE]
        return self.board_after

    def sample(self, board_y, held_y, frame_ns, joint_ns, *, restart, nominal_y=None):
        if restart:
            self.samples.clear()
        if self.samples and (frame_ns <= self.samples[-1][0] or joint_ns <= self.samples[-1][1]):
            return
        if abs(joint_ns - frame_ns) > PAIR_SKEW_NS:
            return
        if self.samples and frame_ns - self.samples[-1][0] > PAIR_SKEW_NS:
            self.samples.clear()
        delta = float(board_y - held_y)
        if self.arm_xy is not None and nominal_y is None:
            raise ValueError("missing nominal grasp measurement")
        before = delta if nominal_y is None else float(board_y - nominal_y)
        if not isfinite(delta) or not isfinite(before):
            raise ValueError("non-finite grasp calibration")
        self.samples.append((frame_ns, joint_ns, delta, before))

    def lock(self, rotation, frame_ns, joint_ns):
        if (len(self.samples) < 2 or self.samples[-1][:2] != (frame_ns, joint_ns)
                or abs(frame_ns - joint_ns) > PAIR_SKEW_NS):
            return False
        # Preserve the old bounds even if the frame registration reduces a gap.
        for index in (3, 2):
            offsets = [s[index] for s in self.samples]
            if max(offsets) - min(offsets) > MAX_SPREAD_M:
                return False
            if abs(median(offsets)) > MAX_Y_SHIFT_M:
                raise ValueError("grasp Y correction exceeds 40 mm; check camera and grasp")
        # R.T @ [0, 1, 0] in the wrist frame. Freeze it before transport.
        self.local_y = np.array(rotation[1], dtype=float, copy=True)
        self.shift_m = median(s[2] for s in self.samples)
        return True

    def held(self, xyz, rotation):
        # Reproject only on base Y. Neither FK height nor reach is re-estimated.
        weight = float(np.dot(rotation[1], self.local_y))
        if not isfinite(weight) or abs(weight) > 1.000001:
            raise ValueError("invalid grasp calibration rotation")
        self.applied_m = self.shift_m * weight
        return [xyz[0], xyz[1] + self.applied_m, xyz[2]]

    def report(self, phase):
        result = dict(profile="soda_approach02_20261218", board_before_m=self.board_before,
                      board_after_m=self.board_after, paired_frames=len(self.samples),
                      grasp_y_shift_m=self.shift_m,
                      applied_y_shift_m=self.applied_m if phase == "held" else None)
        if self.arm_xy is not None:
            result["arm_xy"] = self.arm_xy.report()
            if self.shift_m is not None:
                result["nominal_grasp_y_shift_m"] = median(s[3] for s in self.samples)
        return result
