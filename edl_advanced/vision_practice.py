"""Camera-only online SAC. Contact state changes rewards, never the actor command."""
import numpy as np

from . import observation
from .face_practice import FacePractice
from .setdown_sensor import TopCamera, YawTracker
from .side_grasp_evaluation import checked_actor
from .task import HOLD_SECONDS
from .teacher_pose_coverage import EmptyPoseCoverage
from .teacher_setdown import SetdownPractice


EXTRA_REWARD = {"drop": -12., "slip_m_deadband": .0005, "slip_m_cap": .010,
                "slip_per_m": -400., "stable_per_s": 4., "missing_observation": -5.}
FACE_REWARD = {**EXTRA_REWARD, "stable_requires_safe_face": True,
               "peak_slip_per_m": -400., "peak_slip_deadband_m": .001, "peak_slip_cap_m": .015}


def carried_offset(env):
    """Cube center in the fixed jaw frame, invariant to rigid wrist motion."""
    state = env._state()
    if not state["both_jaws_loaded"] or state["floor_contact"]:
        return None
    rotation = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)
    return rotation.T @ (state["cube_xyz"] - state["eef_xyz"])


def stability_terms(before, after, dropped, previous_hold, hold):
    slip = 0.
    if before is not None and after is not None:
        displacement = np.linalg.norm(after - before)
        slip = np.clip(displacement - EXTRA_REWARD["slip_m_deadband"], 0., EXTRA_REWARD["slip_m_cap"])
    # Losing a valid hold also loses the accrued bonus, preventing repeated partial holds.
    return {"drop": EXTRA_REWARD["drop"] * float(dropped),
            "slip": EXTRA_REWARD["slip_per_m"] * float(slip),
            "stable": EXTRA_REWARD["stable_per_s"] * (hold - previous_hold)}


class CameraInputs:
    """Only training may stop early on an unavailable pose. Full evaluation holds and keeps sensing."""

    def __init__(self, config, evidence, index=0):
        super().__init__(config)
        self.index = index
        self.full_fraction = 1.  # empty hand, normal, grid, edge and arm-jitter starts
        self.camera = TopCamera(self.env, evidence)

    def sense(self, info):
        env = self.env
        detection, = self.camera.detect([self.camera.render(env)])
        return self.camera.observe(self.tracker, detection, env.data.qpos[env.qadr],
                                   env.previous_action, info["elapsed_s"])

    def reset(self, *, seed=None, options=None):
        _, info = super().reset(seed=seed, options=options)
        self.tracker = YawTracker()
        self.bonus_hold = 0.
        self.totals = dict(drop=0., slip=0., stable=0., tracked=0, missing=0)
        obs, _ = self.sense(info)
        if obs is None:
            raise RuntimeError("No valid initial YOLO pose for SAC")
        return obs, {}

    def stability(self, before, after, dropped, hold):
        terms = stability_terms(before, after, dropped, self.bonus_hold, hold)
        self.bonus_hold = hold
        return terms

    def step(self, action):
        before = carried_offset(self.env)
        _, reward, done, truncated, info = super().step(action)
        trace = self.env.trace
        dropped = bool((trace.release and not trace.supported) or info["termination_reason"] == "dropped_outside_goal")
        hold = min(info["hold_elapsed_s"], HOLD_SECONDS) if trace.gentle else 0.
        extra = self.stability(before, carried_offset(self.env), dropped, hold)
        reward += sum(extra.values())
        for key, value in extra.items():
            self.totals[key] += value
        obs = None
        if not done:
            obs, detection = self.sense(info)
            self.totals["tracked"] += int(bool(detection["yaw_age_ns"]))
            if obs is None:
                self.totals["missing"] += 1
                done, truncated = True, False
                info["termination_reason"] = "training_pose_gap"
                reward += EXTRA_REWARD["missing_observation"]
        if done:
            # Absorbing terminal only. Never bootstrap from a placeholder or simulated truth.
            obs = np.zeros(26, np.float32)
        report = {key: info[key] for key in ("strict_success", "termination_reason", "practice_phase")}
        return obs, float(reward), done, truncated, {**report, **self.totals}

    def close(self):
        self.camera.close()
        super().close()

    def student_trajectories(self, path, digest, start, count):
        """Offline DAgger queries only. The behavior student never sees the label state."""
        env = self.env
        actor = checked_actor(path, digest, env, student=True)
        episodes = []
        for i in range(count):
            seed = start + self.index * count + i
            # Do not let a held-out outcome influence another reset or online SAC.
            self.coverage = EmptyPoseCoverage()
            obs, _ = self.reset(seed=seed)
            rows = []
            for _ in range(120):
                action, _ = actor.predict(obs, deterministic=True)
                state = env._state()
                truth = observation.build(state, env.bounds, env.control, env.previous_action)
                rows.append((obs, truth, state["both_jaws_loaded"], state["placement_candidate"], action))
                obs, _, done, truncated, info = self.step(action)
                if done or truncated:
                    break
            fields = ("camera", "truth", "loaded", "placed", "applied")
            episodes.append({"seed": seed, "check": i % 8 == 7, "reason": info["termination_reason"] or "cap",
                             "queries": dict(zip(fields, map(np.asarray, zip(*rows)), strict=True))})
        self.coverage = EmptyPoseCoverage()
        return episodes


class VisionPractice(CameraInputs, SetdownPractice):
    """Legacy camera student rewards."""


class FaceVisionPractice(CameraInputs, FacePractice):
    """Camera observations with the face teacher's physics rewards and cumulative slip."""

    def reset(self, *, seed=None, options=None):
        result = super().reset(seed=seed, options=options)
        self.reference_offset = None
        self.peak_slip = 0.
        self.totals["peak_slip"] = 0.
        return result

    def stability(self, before, after, dropped, hold):
        terms = super().stability(before, after, dropped, hold if self.env.landing.safe else 0.)
        # Slow motion can stay below the per-step deadband. Charge each new peak
        # only once within a continuous airborne grasp, in the rotating jaw frame.
        increase = 0.
        if after is None:
            self.reference_offset, self.peak_slip = None, 0.
        elif self.reference_offset is None:
            self.reference_offset = after.copy()
        else:
            drift = np.linalg.norm(after - self.reference_offset)
            excess = min(FACE_REWARD["peak_slip_cap_m"], drift - FACE_REWARD["peak_slip_deadband_m"])
            increase = max(0., excess - self.peak_slip)
            self.peak_slip += increase
        terms["peak_slip"] = float(increase * FACE_REWARD["peak_slip_per_m"])
        return terms
