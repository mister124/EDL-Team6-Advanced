"""Simulation-only SAC practice for the side student. No ROS or hardware commands."""

from collections import deque
from copy import copy, deepcopy

import gymnasium as gym
import mujoco
import numpy as np

from edl_hardware.approach02_calibration import SodaArmXY
from edl_hardware.cube_pose_transition import (
    ClosingConflict, ClosingEvidence, GRASP_CONFIRM_NS, OPEN_RAD, STABLE_GRIPPER_RAD,
)
from edl_hardware.held_cube_pose import GRIPPER_WINDOW_RAD
from . import observation
from .side_grasp import SideGeometry
from .side_grasp_precision import opposing_face_distance
from .task import GOAL_XY, TaskMonitor
from .teacher_physics import TeacherTrainingPhysics


# Calibrated offsets are in the gripper frame, in metres. No global forward bias.
SIM_CENTER = np.array([-.00338122472, .00305352116, .01369015211])
FK_CENTER = np.array([-.00259878, .00414439, .00011615])


class ServoPhysics(TeacherTrainingPhysics):
    """Rate limits on all servo targets approximate tracking lag, independent of the task."""

    def __init__(self, registered):
        super().__init__(reward_variant="improved")
        if registered:
            SodaArmXY().apply(self)
        else:
            self.model = copy(self.model)
            self.data = mujoco.MjData(self.model)
            self.ik_data = mujoco.MjData(self.model)
        self.friction = self.model.geom_friction[self.cube].copy()
        self.damping = self.model.dof_damping[self.dadr].copy()
        self.dt = self.control["frame_skip"] * self.model.opt.timestep
        self.limits = None

    def response(self, severity, rng):
        self.model.geom_friction[self.cube] = self.friction * (1 + severity * rng.uniform(-.25, .25))
        self.model.dof_damping[self.dadr] = self.damping + severity * rng.uniform(.3, 4.)
        self.limits = None
        if severity:
            # Closing speed near 0.5 rad/s is a stress case from the recorded approach.
            arm = rng.uniform(.48, .90, 5)
            grip = rng.uniform(.44, .76)
            self.limits = self.dt * np.r_[arm, grip] / severity

    def _command(self, action):
        requested = super()._command(action)
        self.requested_grip = float(requested[-1])
        if self.limits is None:
            return requested
        last = self.data.ctrl[self.actuators]
        return last + np.clip(requested - last, -self.limits, self.limits)


class SensorProxy:
    """Perturb only actor observations. Contact and outcome rewards use simulation truth.

    The aperture under load, planar sensing error and the board-to-FK transition
    are proxies for the logged signals, not a validated camera or driver replica.
    """
    def __init__(self, severity, rng):
        self.severity = severity
        self.bias = severity * rng.uniform([-.006, -.005], [.006, .005])
        self.yaw_error = severity * rng.uniform(-.065, .065)
        self.stop = rng.uniform(.212, .239)
        self.board_z = .00765 + severity * .00485
        self.offset = SIM_CENTER + severity * (FK_CENTER - SIM_CENTER)
        self.evidence = ClosingEvidence()
        self.held = self.confirmed = self.rejected = False
        self.since = self.reference_ms = None
        self.pairs = deque(maxlen=5)

    def observe(self, env, state):
        if not self.severity:
            return observation.build(state, env.bounds, env.control, env.previous_action)
        q = state["joint_positions"].copy()
        if state["both_jaws_loaded"]:
            # Simulated pad compliance changes the encoder reading under resistance.
            q[-1] = max(q[-1], self.stop)
        now = round(state["time_s"] * 1e9)
        angle = q[-1]
        board = state["cube_xyz"][:2] + self.bias + env.np_random.normal(0, self.severity*.00055, 2)
        rotation = env.data.site_xmat[env.eef].reshape(3, 3)
        fk = state["eef_xyz"] + rotation @ self.offset
        low, high = GRIPPER_WINDOW_RAD
        if angle >= OPEN_RAD:
            self.evidence.observe_open(now, board)
            self.held = False
        if not self.held and low <= angle <= high:
            if self.since is None or abs(self.ref_angle - angle) > STABLE_GRIPPER_RAD:
                self.since, self.ref_angle = now, angle
                self.pairs.clear()
            self.pairs.append(float(board[1] - fk[1]))
            if now - self.since >= GRASP_CONFIRM_NS:
                try:
                    self.evidence.check(now, board, fk)
                    self.reference_ms = self.evidence.last_check["reference_age_ns"] / 1e6
                    if (np.linalg.norm(fk[:2]-board) <= .06 and abs(fk[2]-self.board_z) <= .05
                            and np.ptp(self.pairs) <= .008 and abs(np.median(self.pairs)) <= .04):
                        self.held = self.confirmed = True
                        self.shift = float(np.median(self.pairs))
                        self.y_axis = rotation[1].copy()
                    else:
                        self.rejected = True
                except ClosingConflict:
                    self.rejected = True
        else:
            self.since = None
        if angle < low and self.held:
            self.held = False
            self.rejected = True
        if self.held:
            fk[1] += self.shift * float(rotation[1] @ self.y_axis)
        c, s = np.cos(self.yaw_error), np.sin(self.yaw_error)
        sensed = dict(state, joint_positions=q, cube_xyz=fk if self.held else np.r_[board, self.board_z],
                      cube_rotation=np.array([[c,-s,0.],[s,c,0.],[0.,0.,1.]]) @ state["cube_rotation"])
        return observation.build(sensed, env.bounds, env.control, env.previous_action)


def approach(env, state):
    center = state["cube_xyz"]
    expected = state["eef_xyz"] + env.data.site_xmat[env.eef].reshape(3,3) @ SIM_CENTER
    delta = center - expected
    tips = env.data.site_xpos[[env.eef,env.tip]] - center
    rot = state["cube_rotation"]
    faces = opposing_face_distance(tips @ rot, int(np.argmax(abs(rot[2]))))
    distance = np.linalg.norm(delta)
    # Reward both centering and opposite-face alignment, including signed forward error in diagnostics.
    potential = -55. * distance + 2. * np.exp(-distance/.018) + 3. * np.exp(-faces/.015)
    ready = np.linalg.norm(delta[:2]) <= .009 and abs(delta[2]) <= .012 and faces <= .024
    return float(potential), bool(ready), float(1000*delta[0])


def transport_reward(previous_m, current_m):
    return 300. * (previous_m - current_m)


class TransferPractice(gym.Wrapper):
    """Unmodified six-action policy. Extra starts replay the student's own physical states."""

    def __init__(self, registered=False, evaluation=False, worker_id=0):
        super().__init__(ServoPhysics(registered))
        self.geometry = SideGeometry(self.env)
        self.evaluation = evaluation
        self.worker_id = worker_id
        self.bank = {key: deque(maxlen=48) for key in ("near", "contact")}

    def _snapshot(self, kind):
        e = self.env
        d = e.data
        self.bank[kind].append((d.qpos.copy(), d.qvel.copy(), d.ctrl.copy(), d.qacc_warmstart.copy(),
                                e.previous_action.copy(), deepcopy(self.sensor), e.initial_pose.copy(), float(d.time)))
        self.stored.add(kind)

    def _restore(self, sample):
        e = self.env
        d = e.data
        q, v, u, warm, prev, sensor, pose, time_s = sample
        d.qpos[:], d.qvel[:], d.ctrl[:], d.qacc_warmstart[:] = q, v, u, warm
        e.previous_action = prev.copy()
        e.initial_pose = pose.copy()
        d.time = time_s
        e.physics_steps = round(time_s / e.model.opt.timestep)
        self.sensor = deepcopy(sensor)
        mujoco.mj_forward(e.model, d)
        e.monitor = TaskMonitor()
        e.task_state = {}
        e._observe_task(e._state())

    def reset(self, *, seed=None, options=None):
        e = self.env
        _, info = e.reset(seed=seed, options=options)
        rng = e.np_random
        self.kind = "empty"
        draw = rng.random()
        severity = 0. if draw < .25 else float(rng.uniform(.20,.58) if draw < .68 else rng.uniform(.75,1.))
        if self.evaluation:
            severity = (options or {}).get("severity", 1.)
        self.sensor = SensorProxy(severity, rng)
        self.stored = set()
        if not self.evaluation:
            choice = rng.choice(["empty","near","contact"], p=[.62,.18,.20])
            if choice in self.bank and self.bank[choice]:
                self.kind = str(choice)
                self._restore(self.bank[choice][rng.integers(len(self.bank[choice]))])
        e.response(self.sensor.severity, rng)
        state = e._state()
        self.time0 = self.last_progress = state["time_s"]
        self.streak = self.early = self.empty_close = self.stalls = 0
        self.stable = self.lift8 = self.arrived = self.placed = self.drop = self.air_release = False
        self.close_dx = None
        self.aligned = self.one_side_push = False
        self.previous_xy = state["cube_xyz"][:2].copy()
        self.distance = self.best_distance = float(np.linalg.norm(self.previous_xy - GOAL_XY))
        self.best_height = self.max_push = self.back_mm = 0.
        self.origin = self.previous_xy.copy()
        self.potential, self.ready, self.dx = approach(e, state)
        self.previous_q = state["joint_positions"][-1]
        self.previous_target = e.data.ctrl[e.actuators[-1]]
        obs = self.sensor.observe(e, state)
        return obs, dict(info, curriculum_start=self.kind)

    def step(self, action):
        e = self.env
        _, _, done, truncated, info = e.step(action)
        s = e._state()
        now = s["time_s"]
        xy = s["cube_xyz"][:2]
        d = float(np.linalg.norm(xy - GOAL_XY))
        h = max(0.,s["clearance_m"])
        loaded = bool(s["both_jaws_loaded"])
        q = s["joint_positions"][-1]
        potential, ready, dx = approach(e, s)
        was_rejected = self.sensor.rejected
        obs = self.sensor.observe(e, s)
        terms = {"step": -.025, "collision": -1. * s["unsafe_collision"], "ik": -.2 * s["ik_rejected"]}
        if self.sensor.rejected and not was_rejected:
            terms["inconsistent_observation"] = -3.
        if not self.stable:
            terms["approach"] = potential - self.potential
            if ready and not self.aligned:
                self.aligned = True
                terms["aligned"] = 3.
            if (self.previous_target > .25 >= e.requested_grip or self.previous_q > .25 >= q) and not loaded:
                if self.close_dx is None:
                    self.close_dx = self.dx
                if not self.ready and not ready and not self.early:
                    terms["early"] = -5.
                    self.early = 1
            if q < .05 and not loaded and not self.empty_close:
                terms["empty"] = -8.
                self.empty_close = 1
            if not loaded and s["floor_contact"]:
                terms["push"] = -400. * max(0., np.linalg.norm(xy-self.previous_xy) - .00015)
                self.max_push = max(self.max_push, float(1000*np.linalg.norm(xy-self.origin)))
                if (not self.one_side_push and self.max_push > 3.
                        and max(s["fixed_jaw_force_n"], s["moving_jaw_force_n"]) > 1e-5):
                    self.one_side_push = True
                    terms["single_jaw_push"] = -3.
            if loaded:
                top = int(np.argmax(abs(s["cube_rotation"][2])))
                _, fraction = self.geometry.side_contacts(s["cube_xyz"],s["cube_rotation"],top)
                self.streak = self.streak + 1 if fraction >= .50 else 0
            else:
                self.streak = 0
            if (self.streak - 1) * e.dt >= .1 - 1e-9:
                self.stable = True
                self.last_progress = now
                terms["grasp"] = 5.
            if not self.evaluation and self.kind == "empty" and now < 7.:
                if "near" not in self.stored and abs(dx) < 24. and potential > -2. and q > .4 and not s["robot_contact"]:
                    self._snapshot("near")
                if "contact" not in self.stored and loaded and h < .004 and self.streak == 1:
                    self._snapshot("contact")
        if self.stable and loaded:
            if not self.arrived:
                self.back_mm += 1000 * max(0., d - self.distance)
            if not self.lift8:
                terms["lift_progress"] = 4. * max(0.,min(h,.008)-self.best_height)/.008
                if h > self.best_height + .0003:
                    self.last_progress = now
                self.best_height = max(self.best_height, min(h,.008))
                if h >= .008 and not s["floor_contact"]:
                    self.lift8 = True
                    self.last_progress, self.best_distance = now, d
                    terms["lift"] = 10.
                else:
                    # Penalize retreat during the lift itself, before any carry reward exists.
                    terms["pre_lift_retreat"] = -300. * max(0., d - self.distance - .0005)
            if self.lift8 and not s["floor_contact"]:
                terms["carry"] = transport_reward(self.distance, d)
                if d < self.best_distance - .002:
                    self.last_progress, self.best_distance = now, d
                if e.task_state["entire_supporting_face_in_goal"] and not self.arrived:
                    self.arrived = True
                    terms["goal"] = 15.
            if not self.arrived and now - self.last_progress >= .5 - 1e-8:
                self.last_progress = now
                self.stalls += 1
                terms["stall"] = -2.
        if info["lifted"] and not loaded and not s["floor_contact"] and not self.air_release:
            self.air_release = True
            terms["air_release"] = -10.
        if self.stable and not loaded and not self.arrived and not self.drop:
            self.drop = True
            terms["lost"] = -15.
        if info["termination_reason"] == "dropped_outside_goal":
            terms["outside"] = -20.
        if info["placement_candidate"] and not self.placed:
            self.placed = True
            if self.arrived and not self.air_release:
                terms["supported_release"] = 20.
        if info["is_success"]:
            terms["success"] = 50.
        if not self.evaluation and not done and now - self.time0 >= 9.:
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        self.previous_xy, self.distance = xy.copy(), d
        self.previous_q, self.previous_target = q, e.requested_grip
        self.potential, self.ready, self.dx = potential, ready, dx
        info.update(curriculum_start=self.kind, reward_terms=terms, early=self.early,
                    close_dx_mm=self.close_dx, pushed_mm=self.max_push, stable=self.stable,
                    lift8=self.lift8, stalls=self.stalls, back_mm=self.back_mm,
                    reached=self.arrived, air_release=self.air_release, dropped=self.drop,
                    transition=self.sensor.confirmed, rejected=self.sensor.rejected,
                    reference_ms=self.sensor.reference_ms, severity=self.sensor.severity)
        return obs, float(sum(terms.values())), done, truncated, info

    def assess(self, checkpoint, seed_start):
        """Each worker evaluates one pair, independently of its training environment."""
        from stable_baselines3 import SAC
        from .control_candidate import BoundedControlCandidate
        from .side_grasp_evaluation import rollout
        model = SAC.load(checkpoint, device="cpu", buffer_size=1)
        seed = seed_start + self.worker_id
        normal = BoundedControlCandidate(reward_variant="improved")
        stress = TransferPractice(registered=self.worker_id % 2 == 1, evaluation=True)
        try:
            nominal = rollout(normal, model, seed)
            obs, first = stress.reset(seed=seed, options={"severity": (.5, .5, 1., 1.)[self.worker_id % 4]})
            if first["initial_cube_pose"] != nominal["initial_cube_pose"]:
                raise RuntimeError("Evaluation starts differ")
            while True:
                act = model.predict(obs, deterministic=True)[0]
                obs, _, done, truncated, info = stress.step(act)
                if done or truncated:
                    break
            keys = ("is_success", "termination_reason", "early", "stable", "lift8", "reached",
                    "transition", "rejected", "back_mm", "close_dx_mm", "pushed_mm",
                    "reference_ms", "stalls", "air_release", "dropped", "severity")
            return dict(seed=seed, registered=self.worker_id % 2 == 1,
                        nominal=nominal, stress={key:info[key] for key in keys})
        finally:
            normal.close()
            stress.close()
