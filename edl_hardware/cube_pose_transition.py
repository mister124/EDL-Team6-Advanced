"""Provisional switching between board and held cube estimates."""

from collections import deque
from statistics import median
from math import dist

from edl_advanced.contract_replay import ordered_joint_positions, vector
from edl_advanced.env import JOINTS
from .held_cube_pose import GRIPPER_WINDOW_RAD

# Provisional gates for the single blue cube and the current gripper calibration.
OPEN_RAD = .50
EMPTY_CLOSED_RAD = .05
ACQUIRE_DISTANCE_M = .06
NEAR_BOARD_M = .05
STABLE_XY_M = .01
STABLE_GRIPPER_RAD = .008
GRASP_CONFIRM_NS = 100_000_000
RELEASE_SETTLE_NS = 150_000_000
OBSERVATION_MAX_GAP_NS = None


class CubePosePending(ValueError):
    """A usable estimate is temporarily unavailable, or this trial is blocked."""


class GraspPoseMismatch(CubePosePending):
    """Keep the halt reason stable and expose the failing measurements."""

    def __init__(self, diagnostics):
        super().__init__("grasp angle observed away from the cube on the board")
        self.diagnostics = diagnostics


class ClosingConflict(CubePosePending):
    """Angle alone does not establish a grasp when the board detection has shifted."""

    def __init__(self, reason, diagnostics):
        super().__init__(reason)
        self.diagnostics = diagnostics


class ClosingEvidence:
    # Development veto, not a contact sensor. Work in calibrated camera XY only.
    # Experimental veto only. Cube translation alone also occurs in loaded grasps.
    # Absolute uncorrected FK X residual: 5.06 mm max over nine static contacts,
    # 6.21 mm over twelve simulated grasps. 8 mm is a provisional margin.
    X_DISAGREEMENT_M = .008
    def __init__(self):
        self.open_samples = deque(maxlen=5)
        self.last_check = None
        self.reset_reason = None

    def reset_reference(self, reason):
        self.open_samples.clear()
        self.reset_reason = reason

    def observe_open(self, stamp, xy):
        if self.open_samples:
            dt = stamp - self.open_samples[-1][0]
            if dt <= 0:
                return
            if dt > 200_000_000:
                self.open_samples.clear()
        self.open_samples.append((stamp, tuple(xy)))
        if len(self.open_samples) >= 3:
            self.reset_reason = None

    def check(self, stamp, xy, held):
        samples = self.open_samples
        age = stamp - samples[-1][0] if samples else None
        info = dict(board_xy_m=xy, open_frames=len(samples), reference_age_ns=age,
                    displacement_limit_mm=STABLE_XY_M*1000,
                    x_disagreement_limit_mm=self.X_DISAGREEMENT_M*1000,
                    fk_minus_board_x_mm=(held[0]-xy[0])*1000)
        self.last_check = info
        # Age is diagnostic only. Do not reuse a failed closure's reference.
        if self.reset_reason is not None:
            raise ClosingConflict(self.reset_reason, info)
        if len(samples) < 3 or age is None or age <= 0:
            raise ClosingConflict("missing or unordered open-gripper samples", info)
        ref = [median(axis) for axis in zip(*(v for _,v in samples))]
        moved = dist(ref, xy)
        info.update(open_reference_m=ref, displacement_mm=moved*1000,
                    displacement_xy_mm=[(v-u)*1000 for u,v in zip(ref,xy)])
        if max(dist(ref,v) for _,v in samples) > STABLE_XY_M:
            raise ClosingConflict("unstable open-gripper reference", info)
        if moved > STABLE_XY_M and abs(held[0]-xy[0]) > self.X_DISAGREEMENT_M:
            raise ClosingConflict("cube shifted and forward FK disagrees; grasp unconfirmed", info)


class CubeTransitionWaiting(CubePosePending):
    """Fresh observations, but wait for the prior gripper goal to take effect."""


class BlueCubePoseTransition:
    def __init__(self, estimate_held, floor_center_z, *, observation_max_gap_ns=None,
                 gripper_window_rad=GRIPPER_WINDOW_RAD, calibration=None):
        from .runtime_limits import RuntimeLimits
        if observation_max_gap_ns is not None and (type(observation_max_gap_ns) is not int or observation_max_gap_ns <= 0):
            raise ValueError('observation_max_gap_ns must be a positive integer')
        self.observation_max_gap_ns = observation_max_gap_ns
        low, high = gripper_window_rad
        self.gripper_window = RuntimeLimits(held_gripper_low_rad=low,
                                            held_gripper_high_rad=high).gripper_window
        self.estimate_held = estimate_held
        self.calibration = calibration
        self.evidence = (ClosingEvidence() if calibration is not None and
                         calibration.arm_xy is not None else None)
        self.floor_center_z = floor_center_z
        self.phase = "waiting_for_open_gripper"
        self.grasp_since = None
        self.grasp_angle = None
        self.settling_since = None
        self.settling_xy = None
        self.last_held = None
        self.last_observation_ns = None

    def observation_lost(self):
        if self.evidence is not None:
            self.evidence.reset_reference("observation lost; open reference reset")
        self.grasp_since = None
        self.settling_since = None
        if self.phase in ("held", "settling"):
            self.phase = "lost"

    def observation_unavailable(self, now_ns):
        """Suppress previews during a brief miss; reset transition evidence."""
        self.grasp_since = self.settling_since = None
        if (self.observation_max_gap_ns is not None and self.last_observation_ns is not None and
                now_ns - self.last_observation_ns >= self.observation_max_gap_ns):
            self.observation_lost()

    def _floor(self, xy, source):
        return [*xy, self.floor_center_z], source

    def update(self, joint, joint_stamp_ns, cube, frame_stamp_ns):
        observed_ns = min(joint_stamp_ns, frame_stamp_ns)
        if (self.observation_max_gap_ns is not None and self.last_observation_ns is not None and
                observed_ns - self.last_observation_ns >= self.observation_max_gap_ns):
            self.observation_lost()
        if self.phase == "lost":
            raise CubePosePending("cube pose lost during transfer; restart with cube on board")
        angle = ordered_joint_positions({**joint, "angle_unit": "rad"})[JOINTS.index("gripper")]
        original_xy = vector(cube.get("board_xy_m"), 2, "board_xy_m").tolist()
        cal = self.calibration
        xy = cal.board_xy(original_xy) if cal is not None else original_xy
        self.last_observation_ns = observed_ns

        if self.phase == "waiting_for_open_gripper":
            if angle < OPEN_RAD:
                raise CubePosePending("start with the cube on the board and the gripper open")
            self.phase = "on_board"

        if self.phase == "on_board":
            if self.evidence is not None and angle >= OPEN_RAD:
                self.evidence.observe_open(frame_stamp_ns, xy)
            low, high = self.gripper_window
            if self.evidence is not None and angle < low:
                self.evidence.reset_reference("closed below grasp range; no new open reference")
            if not low <= angle <= high:
                self.grasp_since = None
                return self._floor(xy, "board_before_grasp_estimate")
            held = self.estimate_held(joint)
            # Never mask a rejected grasp with the new alignment.
            xy_gap = max(dist(held[:2], original_xy), dist(held[:2], xy))
            nominal = held[:2]
            if cal is not None and cal.arm_xy is not None:
                nominal = cal.arm_xy.nominal_xy(held[:2])
                xy_gap = max(xy_gap, dist(nominal, original_xy), dist(nominal, xy))
            dz = float(held[2] - self.floor_center_z)
            if xy_gap > ACQUIRE_DISTANCE_M or abs(dz) > NEAR_BOARD_M:
                self.grasp_since = None
                raise GraspPoseMismatch({
                    "phase": self.phase,
                    "gripper_rad": float(angle),
                    "gripper_window_rad": [float(low), float(high)],
                    "board_xy_m": xy,
                    "uncalibrated_board_xy_m": original_xy,
                    "fk_cube_xyz_m": [float(v) for v in held],
                    "nominal_fk_cube_xy_m": [float(v) for v in nominal],
                    "floor_center_z_m": float(self.floor_center_z),
                    "xy_gap_mm": xy_gap * 1000,
                    "z_delta_mm": dz * 1000,
                    "xy_limit_mm": ACQUIRE_DISTANCE_M * 1000,
                    "z_limit_mm": NEAR_BOARD_M * 1000,
                    "xy_exceeded": xy_gap > ACQUIRE_DISTANCE_M,
                    "z_exceeded": abs(dz) > NEAR_BOARD_M,
                    "joint_minus_frame_ms": (joint_stamp_ns - frame_stamp_ns) / 1e6,
                })
            restart = self.grasp_since is None or abs(angle - self.grasp_angle) > STABLE_GRIPPER_RAD
            if restart:
                self.grasp_since, self.grasp_angle = joint_stamp_ns, angle
            if cal is not None:
                cal.sample(xy[1], held[1], frame_stamp_ns, joint_stamp_ns, restart=restart,
                           nominal_y=nominal[1])
            if joint_stamp_ns - self.grasp_since < GRASP_CONFIRM_NS:
                raise CubeTransitionWaiting("waiting for a stable grasp-angle observation")
            if cal is not None:
                if self.evidence is not None:
                    try:
                        self.evidence.check(frame_stamp_ns, xy, held)
                    except ClosingConflict:
                        self.phase = "lost"
                        self.grasp_since = None
                        raise
                if not cal.lock(self.estimate_held.rotation, frame_stamp_ns, joint_stamp_ns):
                    raise CubeTransitionWaiting("waiting for paired stable camera and joint readings")
                held = cal.held(held, self.estimate_held.rotation)
            self.phase = "held"
            self.last_held = held
            return held, "held_cube_fk_estimate"

        if self.phase == "held":
            low, high = self.gripper_window
            if low <= angle <= high:
                self.last_held = self.estimate_held(joint)
                if cal is not None:
                    self.last_held = cal.held(self.last_held, self.estimate_held.rotation)
                return self.last_held, "held_cube_fk_estimate"
            if angle <= EMPTY_CLOSED_RAD:
                self.phase = "lost"
                raise CubePosePending("gripper closed without the cube; cube pose lost")
            if angle < low:
                raise CubePosePending("gripper left the grasp range toward closing")
            if angle < OPEN_RAD:
                raise CubeTransitionWaiting("gripper is opening; waiting for release evidence")
            if abs(self.last_held[2] - self.floor_center_z) > NEAR_BOARD_M:
                self.phase = "lost"
                raise CubePosePending("gripper opened away from the board; landing is unknown")
            self.phase = "settling"

        if self.phase == "settling":
            if angle < OPEN_RAD:
                self.phase = "lost"
                raise CubePosePending("gripper closed before the release observation settled")
            if self.settling_since is None or dist(self.settling_xy, xy) > STABLE_XY_M:
                self.settling_since, self.settling_xy = frame_stamp_ns, xy
            if frame_stamp_ns - self.settling_since < RELEASE_SETTLE_NS:
                raise CubeTransitionWaiting("waiting for the visible cube to settle after release")
            self.phase = "released"

        return self._floor(xy, "board_after_release_estimate")
