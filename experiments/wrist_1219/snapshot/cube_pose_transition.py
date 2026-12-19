"""Provisional switching between board and held cube estimates."""

from math import dist

from edl_advanced.contract_replay import ordered_joint_positions, vector
from edl_advanced.env import JOINTS
from .held_cube_pose import GRIPPER_WINDOW_RAD

# Provisional gates for the single blue cube and the current gripper calibration.
from .start_pose import OPEN_RAD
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


class CubeTransitionWaiting(CubePosePending):
    """Fresh observations, but wait for the prior gripper goal to take effect."""


class BlueCubePoseTransition:
    def __init__(self, estimate_held, floor_center_z, *, observation_max_gap_ns=None,
                 gripper_window_rad=GRIPPER_WINDOW_RAD):
        from .runtime_limits import RuntimeLimits
        if observation_max_gap_ns is not None and (type(observation_max_gap_ns) is not int or observation_max_gap_ns <= 0):
            raise ValueError('observation_max_gap_ns must be a positive integer')
        self.observation_max_gap_ns = observation_max_gap_ns
        low, high = gripper_window_rad
        self.gripper_window = RuntimeLimits(held_gripper_low_rad=low,
                                            held_gripper_high_rad=high).gripper_window
        self.estimate_held = estimate_held
        self.floor_center_z = floor_center_z
        self.phase = "waiting_for_open_gripper"
        self.grasp_since = None
        self.grasp_angle = None
        self.settling_since = None
        self.settling_xy = None
        self.last_held = None
        self.last_observation_ns = None

    def observation_lost(self):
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
        xy = vector(cube.get("board_xy_m"), 2, "board_xy_m").tolist()
        self.last_observation_ns = observed_ns

        if self.phase == "waiting_for_open_gripper":
            if angle < OPEN_RAD:
                raise CubePosePending("start with the cube on the board and the gripper open")
            self.phase = "on_board"

        if self.phase == "on_board":
            low, high = self.gripper_window
            if not low <= angle <= high:
                self.grasp_since = None
                return self._floor(xy, "board_before_grasp_estimate")
            held = self.estimate_held(joint)
            xy_gap = dist(held[:2], xy)
            dz = float(held[2] - self.floor_center_z)
            if xy_gap > ACQUIRE_DISTANCE_M or abs(dz) > NEAR_BOARD_M:
                self.grasp_since = None
                raise GraspPoseMismatch({
                    "phase": self.phase,
                    "gripper_rad": float(angle),
                    "gripper_window_rad": [float(low), float(high)],
                    "board_xy_m": xy,
                    "fk_cube_xyz_m": [float(v) for v in held],
                    "floor_center_z_m": float(self.floor_center_z),
                    "xy_gap_mm": xy_gap * 1000,
                    "z_delta_mm": dz * 1000,
                    "xy_limit_mm": ACQUIRE_DISTANCE_M * 1000,
                    "z_limit_mm": NEAR_BOARD_M * 1000,
                    "xy_exceeded": xy_gap > ACQUIRE_DISTANCE_M,
                    "z_exceeded": abs(dz) > NEAR_BOARD_M,
                    "joint_minus_frame_ms": (joint_stamp_ns - frame_stamp_ns) / 1e6,
                })
            if self.grasp_since is None or abs(angle - self.grasp_angle) > STABLE_GRIPPER_RAD:
                self.grasp_since, self.grasp_angle = joint_stamp_ns, angle
            if joint_stamp_ns - self.grasp_since < GRASP_CONFIRM_NS:
                raise CubeTransitionWaiting("waiting for a stable grasp-angle observation")
            self.phase = "held"
            self.last_held = held
            return held, "held_cube_fk_estimate"

        if self.phase == "held":
            low, high = self.gripper_window
            if low <= angle <= high:
                self.last_held = self.estimate_held(joint)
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
