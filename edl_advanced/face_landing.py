"""Per-physics-step face landing measurements. No control or observation changes."""

from collections import deque
from itertools import product
import math

import mujoco
import numpy as np

from .task import CUBE_HALF, TaskMonitor
from .teacher_setdown import SPEED, SetdownEvaluation, SetdownTraining


TILT = math.degrees(TaskMonitor().face_tilt_tolerance_rad)
WINDOW = .100
LOAD_N = 1e-5
MIN_SUPPORT = 3
LOCAL = CUBE_HALF * np.array(list(product((-1, 1), repeat=3)))
FACE_RULES = {
    "before_touch_s": WINDOW, "max_tilt_deg_through_end": TILT,
    "min_distinct_loaded_corners_before_and_at_release": MIN_SUPPORT,
    "normal_force_exclusive_n": LOAD_N, "max_rotation_from_release_deg": TILT,
    "max_new_corner_downward_m_s": SPEED,
    "speed": "Each contact onset including recontacts, preceding two airborne samples of that vertex",
    "success": "Legacy success AND all face conditions, from approach through end of physical trial",
}


def angle(cosine):
    return math.degrees(math.acos(min(1., max(-1., float(cosine)))))


def floor_corners(env, state):
    """Return distinct physical vertex IDs, and the subset carrying floor load on the bottom face."""
    contacts, loaded = set(), set()
    if not state["floor_contact"]:
        return contacts, loaded
    rotation = state["cube_rotation"]
    normal = int(np.argmax(abs(rotation[2])))
    wrench = np.empty(6)
    for i, c in enumerate(env.data.contact):
        if c.dist > 0. or {c.geom1, c.geom2} != {env.cube, env.floor}:
            continue
        # Box/table contact position is midway through penetration along the table normal.
        local = (c.pos - state["cube_xyz"]) @ rotation
        index = 4 * int(local[0] > 0) + 2 * int(local[1] > 0) + int(local[2] > 0)
        contacts.add(index)
        if LOCAL[index, normal] * rotation[2, normal] < 0.:
            mujoco.mj_contactForce(env.model, env.data, i, wrench)
            if wrench[0] > LOAD_N:
                loaded.add(index)
    return contacts, loaded


class FaceLanding:
    def __init__(self):
        self.history = deque(maxlen=2)
        self.approach = deque()
        self.contacts = set()
        self.loaded = 0
        self.tilt = 0.
        self.first_touch = self.touch_tilt = self.touch_count = None
        self.pre_tilt = self.peak_tilt = 0.
        self.full_window = False
        self.release = self.release_tilt = self.release_rotation = None
        self.before_count = self.release_count = 0
        self.rotation = self.impact = self.followup = self.post_impact = 0.
        self.incomplete_speed = False

    def sample(self, state, trace, contacts, loaded):
        """Called after the legacy trace has latched any first pending or confirmed release."""
        t = state["time_s"]
        r = state["cube_rotation"]
        self.tilt = angle(max(abs(r[2])))
        if trace.pending is None and trace.release is None:
            # A sub-6 ms loss away from the floor may have been contact chatter.
            self.release = self.release_tilt = self.release_rotation = None
            self.rotation = self.post_impact = 0.
            self.before_count = self.release_count = 0
        elif self.release is None:
            self.release, self.release_tilt, self.release_rotation = t, self.tilt, r.copy()
            self.before_count, self.release_count = self.loaded, len(loaded)
        self.loaded = len(loaded)
        if self.release is not None:
            relative_cos = (float(np.sum(self.release_rotation * r)) - 1.) * .5
            self.rotation = max(self.rotation, angle(relative_cos))

        first = self.first_touch is None
        if first:
            self.approach.append((t, self.tilt))
            while self.approach[0][0] < t - WINDOW - 1e-9:
                self.approach.popleft()
            if state["floor_contact"]:
                self.first_touch, self.touch_tilt, self.touch_count = t, self.tilt, self.loaded
                self.full_window = t - self.approach[0][0] >= WINDOW - 1e-9
                self.pre_tilt = max(v for _, v in self.approach)
                self.peak_tilt = self.pre_tilt
        if self.first_touch is not None:
            self.peak_tilt = max(self.peak_tilt, self.tilt)

        # Match a vertex in cube-local coordinates even if the nearest face changes.
        # Do not use the post-impact, solver-corrected velocity or the minimum height.
        new = contacts - self.contacts
        if new:
            if len(self.history) < 2:
                self.incomplete_speed = True
            else:
                (ta, za, ra), (tb, zb, rb) = self.history
                for index in new:
                    speed = max(0., float(za - zb + LOCAL[index] @ (ra - rb)) / (tb - ta))
                    self.impact = max(self.impact, speed)
                    if not first:
                        self.followup = max(self.followup, speed)
                    if self.release is not None and t > self.release:
                        self.post_impact = max(self.post_impact, speed)
        self.contacts = contacts
        self.history.append((t, float(state["cube_xyz"][2]), r[2].copy()))

    @property
    def supported(self):
        return min(self.before_count, self.release_count) >= MIN_SUPPORT

    @property
    def level(self):
        return self.full_window and self.peak_tilt <= TILT + 1e-9

    @property
    def safe(self):
        return (self.level and self.supported and self.rotation <= TILT + 1e-9
                and not self.incomplete_speed and self.impact <= SPEED)

    def report(self, legacy):
        success = bool(legacy["success"] and self.safe)
        return {**legacy, "legacy_success": legacy["success"], "success": success,
                "safe_landing_success": success, "first_touch_s": self.first_touch,
                "first_touch_tilt_deg": self.touch_tilt, "first_touch_loaded_corners": self.touch_count,
                "full_approach_window": self.full_window, "approach_peak_tilt_deg": self.pre_tilt,
                "peak_tilt_deg": self.peak_tilt, "level_landing": self.level,
                "loaded_before_release": self.before_count, "loaded_at_release": self.release_count,
                "three_point_release": self.supported, "release_tilt_deg": self.release_tilt,
                "post_release_rotation_deg": self.rotation, "peak_corner_m_s": self.impact,
                "followup_corner_m_s": self.followup, "post_release_corner_m_s": self.post_impact,
                "incomplete_speed": self.incomplete_speed}


class ObserveFace:
    def _observe_task(self, state):
        super()._observe_task(state)
        if self.physics_steps == 0:
            self.landing = FaceLanding()
        if self.task_state["lifted_history"]:
            self.landing.sample(state, self.trace, *floor_corners(self, state))


class FaceEvaluation(ObserveFace, SetdownEvaluation):
    """Full unmodified bounded task, with parallel legacy and face measurements."""


class FaceTraining(ObserveFace, SetdownTraining):
    """Training-only IK and the same physics measurements as evaluation."""
