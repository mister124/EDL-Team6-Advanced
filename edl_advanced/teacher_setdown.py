"""Positive-roll side grasp and supported set-down. Only training resets and rewards use privileged state."""

import gymnasium as gym
import mujoco
import numpy as np

from . import observation
from .control_candidate import BoundedControlCandidate
from .env import INITIAL
from .finetune_release import ReleaseTrace, SPEED
from .side_grasp import PoseTrial, SideGeometry, PROTOCOL
from .side_grasp_practice import lateral_direction
from .side_grasp_precision import opposing_face_distance
from .task import GOAL_XY, HOLD_SECONDS
from .teacher_curriculum import TeacherCurriculum, _reset_arm
from .teacher_physics import TeacherTrainingPhysics
from .teacher_pose_coverage import EmptyPoseCoverage


MIN_ROLL = .75
MAX_REVERSE = .10
PAN_RANGE = .11
LIFT_RANGE = .035


class SetdownTrace(ReleaseTrace):
    """Observe every physics substep. A later landing cannot repair an earlier release."""

    def __init__(self):
        super().__init__()
        self.first_grasp_roll = None
        self.min_roll = 0.
        self.wrong_way = False
        self.loaded_on_floor = False
        self.support_before_release = False
        self.relifted = False

    def sample(self, state, task):
        roll = float(state["joint_positions"][4])
        loaded = state["both_jaws_loaded"]
        if self.release is None:
            self.min_roll = min(self.min_roll, roll)
            if loaded and self.first_grasp_roll is None:
                self.first_grasp_roll = roll
            self.wrong_way |= self.min_roll < -MAX_REVERSE or (loaded and roll < MIN_ROLL)
        else:
            self.relifted |= state["clearance_m"] >= .001
            super().sample(state, task)
            return
        # Require load transfer to the floor IN the goal while both jaws still hold the cube.
        # ReleaseTrace remembers the first unloaded substep even during its chatter filter.
        if loaded:
            self.loaded_on_floor = bool(task["lifted_history"] and state["floor_contact"]
                                        and task["entire_supporting_face_in_goal"])
        elif self.pending is None:
            self.support_before_release = self.loaded_on_floor
        super().sample(state, task)

    @property
    def correct_roll(self):
        return self.first_grasp_roll is not None and not self.wrong_way

    @property
    def supported(self):
        return bool(self.release and self.release[3] and self.release[4] and self.support_before_release
                    and not self.relifted)

    @property
    def gentle(self):
        return self.supported and max(self.release[2], self.impact) <= SPEED

    def report(self, trial):
        details = self.score(trial)
        details.pop("reward")
        return {**trial, **details, "first_grasp_roll_rad": self.first_grasp_roll,
                "min_roll_before_release_rad": self.min_roll, "correct_roll": self.correct_roll,
                "first_release_s": self.release[0] if self.release else None,
                "supported_setdown": self.supported, "relift_after_release": self.relifted,
                "side_success": trial["success"],
                "success": bool(trial["success"] and self.correct_roll and self.gentle)}


class ObserveSetdown:
    def _observe_task(self, state):
        super()._observe_task(state)
        if self.physics_steps == 0:
            self.trace = SetdownTrace()
        self.trace.sample(state, self.task_state)

    def reset(self, *, seed=None, options=None):
        result = super().reset(seed=seed, options=options)
        if not options or "arm_offset" not in options:
            return result
        # The ordinary evaluation never requests this separate training/stress-test reset.
        pan, lift = options["arm_offset"]
        if not (-PAN_RANGE <= pan <= PAN_RANGE and -LIFT_RANGE <= lift <= LIFT_RANGE):
            raise ValueError("Arm offset outside the stress-test range")
        joints = INITIAL.copy()
        joints[:2] += [pan, lift]
        self.data.qpos[self.qadr] = self.data.ctrl[self.actuators] = joints
        mujoco.mj_forward(self.model, self.data)
        state = self._state()
        if state["robot_contact"] or state["unsafe_collision"]:
            raise ValueError("Invalid empty-hand start")
        self._observe_task(state)
        return observation.build(state, self.bounds, self.control, self.previous_action), self._info(state, "", {})


class SetdownEvaluation(ObserveSetdown, BoundedControlCandidate):
    """Original bounded physics, observations, IK, deadline and termination."""


class SetdownTraining(ObserveSetdown, TeacherTrainingPhysics):
    """Use the existing faster scratch IK in training only."""


def arm_offset(rng):
    return rng.uniform([-PAN_RANGE, -LIFT_RANGE], [PAN_RANGE, LIFT_RANGE]).tolist()


def sample_frame(env, geometry, trial, state):
    frame = geometry.measure(state)
    trial.sample(state["time_s"], frame, state["cube_xyz"][:2],
                 placement=state["placement_candidate"], floor_contact=state["floor_contact"])
    return frame


class SetdownPractice(TeacherCurriculum):
    """Reward a single actor for outcomes. No phase, desired action or force enters its observation."""

    def __init__(self, config):
        gym.Wrapper.__init__(self, SetdownTraining(config=config, reward_variant="improved"))
        self.geometry = SideGeometry(self.env)
        self.coverage = EmptyPoseCoverage()
        self.full_fraction = .35

    def configure_practice(self, steps, saved=None):
        self.full_fraction = .35 + .50 * min(steps / 500_000, 1.)
        if saved is not None:
            self.coverage.restore(saved)

    def saved_coverage(self):
        return self.coverage.saved()

    def _sample_start(self, kind):
        # These are static reset states only. Verify real contacts after passive settling.
        env, rng = self.env, self.env.np_random
        cube = env.data.geom_xpos[env.cube].copy()
        loaded = kind != "near"
        if loaded:
            fraction = 1. if kind == "placing" else rng.uniform(.1, .75)
            cube[:2] += fraction * (GOAL_XY - cube[:2]) + rng.uniform(-.007, .007, 2)
            cube[2] += rng.uniform(.005, .020)
            env.data.qpos[env.cube_qadr:env.cube_qadr+3] = cube
        side = -lateral_direction(cube)
        heading = np.arctan2(side[1], side[0]) + rng.uniform(-.03, .03)
        fixed = cube - .016 * side
        fixed[0] += rng.uniform(.002, .008)
        fixed[2] += rng.uniform(-.001, .004)
        if not loaded:
            fixed[:2] += rng.uniform(-.015, .015, 2)
            fixed[2] += rng.uniform(.005, .032)
        aperture = rng.uniform(.045, .105) if loaded else rng.uniform(.38, .60)
        if not _reset_arm(env, fixed, heading, aperture):
            return False
        if loaded:
            mujoco.mj_step(env.model, env.data, nstep=60)
            mujoco.mj_forward(env.model, env.data)
        state = env._state()
        frame = self.geometry.measure(state)
        if (np.any(env.data.warning.number) or state["unsafe_collision"] or not frame["visible"]
                or frame["offset_m"] < PROTOCOL["min_motor_center_offset_m"]
                or state["joint_positions"][4] < MIN_ROLL
                or (loaded and not (frame["opposing_tips"] and frame["airborne"]))
                or (not loaded and state["robot_contact"])):
            return False
        self._restart_task_at_pose()
        return True

    def reset(self, *, seed=None, options=None):
        env = self.env
        obs, info = env.reset(seed=seed, options=options)
        rng = env.np_random
        self.start_kind = "empty"
        if options is None and rng.random() < self.full_fraction:
            opts = {}
            if rng.random() < .5:
                pose = self.coverage.sample(rng)
                # Continuous draws almost never hit an exact workspace boundary.
                if rng.random() < .25:
                    for axis, i in enumerate(self.coverage.cell(pose)[:2]):
                        if i in (0, 2):
                            pose[axis] = float(self.coverage.edges[axis][0 if i == 0 else -1])
                opts["cube_pose"] = pose
            if rng.random() < .4:
                opts["arm_offset"] = arm_offset(rng)
            if opts:
                obs, info = env.reset(options=opts)
        elif options is None:
            kind = str(rng.choice(["near", "carrying", "placing"], p=[.45, .25, .30]))
            for _ in range(8):
                if self._sample_start(kind):
                    self.start_kind = kind
                    state = env._state()
                    obs = observation.build(state, env.bounds, env.control, env.previous_action)
                    info = env._info(state, "", {})
                    break
                obs, info = env.reset()
        self.phase = {"placing": "place", "carrying": "carry"}.get(self.start_kind, "approach")
        self.elapsed_steps = 0
        self.trial = PoseTrial()
        state = env._state()
        sample_frame(env, self.geometry, self.trial, state)
        self.previous_cost = self.cost(state)
        self.previous_xy = state["cube_xyz"][:2].copy()
        self.previous_hold = 0.
        self.rewarded_support = False
        info["curriculum_start"] = self.start_kind
        return obs, info

    def cost(self, state):
        env = self.env
        cube = state["cube_xyz"]
        fixed = state["eef_xyz"]
        grip = state["joint_positions"][-1]
        height = max(0., state["clearance_m"])
        distance = np.linalg.norm(cube[:2] - GOAL_XY)
        if self.phase == "hold":
            gap = min(np.linalg.norm(env.data.site_xpos[site] - cube) for site in (env.eef, env.tip))
            return 200. * distance + 140. * max(.032 - gap, 0.) + 7. * abs(grip - .60)
        side = -lateral_direction(cube)
        radial = np.array([side[1], -side[0], 0.])
        axes = env.data.xmat[env.model.site_bodyid[env.eef]].reshape(3, 3)
        angle = 6. * (1. - axes[:, 0] @ side) + 7. * (1. - axes[:, 2] @ (-.94 * radial + [0., 0., .34]))
        if self.phase == "approach":
            target = cube + .006 * radial - .016 * side
            xy = np.linalg.norm(fixed[:2] - target[:2])
            target[2] += .002 + .027 * np.clip(max(xy / .030, angle / 4.) - .25, 0., 1.)
            reach = np.linalg.norm(fixed - target)
            ready = np.clip(1. - reach / .019, 0., 1.) * np.clip(1. - angle / 3., 0., 1.)
            rotation = state["cube_rotation"]
            tips = (env.data.site_xpos[[env.eef, env.tip]] - cube) @ rotation
            face_error = opposing_face_distance(tips, int(np.argmax(abs(rotation[2]))))
            # Keep entering the last 19 mm rewarding even with the jaws still wide.
            return (180. * reach + angle + 6. * (1. - ready) * max(0., .54 - grip)
                    + ready * (135. * min(.04, face_error) + 4. * max(0., grip - .10) - 8.))
        if self.phase == "lift":
            return 290. * max(0., .012 - height) + 5. * abs(grip - .08) + .6 * angle
        if self.phase == "carry":
            return 260. * distance + 130. * abs(height - .012) + 5. * abs(grip - .08) + .5 * angle
        # Only physical load transfer makes opening valuable. No target is sent to the actuator.
        supported = env.trace.loaded_on_floor or env.trace.supported
        return 260. * distance + 300. * height + (9. * abs(grip - .60) if supported else 8. * abs(grip - .08))

    def step(self, action):
        env = self.env
        obs, _, done, truncated, info = env.step(action)
        state = env._state()
        frame = sample_frame(env, self.geometry, self.trial, state)
        trace = env.trace
        xy = state["cube_xyz"][:2]
        current = self.cost(state)
        reward = self.previous_cost - current - .015 * max(0., current) - .04
        good = frame["opposing_tips"] and frame["visible"] and trace.correct_roll
        practice = self.start_kind != "empty"
        reached = False
        if self.phase == "approach":
            reward -= 240. * max(0., np.linalg.norm(xy - self.previous_xy) - .0005)
            if good:
                self.phase = "lift"
                reward += 7.
        elif self.phase == "lift" and good and frame["airborne"] and state["clearance_m"] >= .006:
            self.phase = "carry"
            reward += 10.
            reached = self.start_kind == "near"
        elif self.phase == "carry" and good and frame["airborne"] and np.linalg.norm(xy - GOAL_XY) <= .009:
            self.phase = "place"
            reward += 15.
            reached = self.start_kind == "carrying"
        elif self.phase == "place" and trace.gentle:
            self.phase = "hold"
            reward += 18.
        if self.phase in ("lift", "carry") and not good:
            reward -= 1.2
        if self.phase == "place":
            reward -= 15. * max(0., trace.last_speed - .06)
            if trace.loaded_on_floor and not self.rewarded_support:
                self.rewarded_support = True
                reward += 9.
        if self.phase == "hold":
            hold = min(info["hold_elapsed_s"], HOLD_SECONDS)
            reward += 8. * (hold - self.previous_hold)
            self.previous_hold = hold
        reward -= .4 * state["unsafe_collision"] + .12 * state["ik_rejected"]
        reward -= 1.5 * (not frame["visible"]) + 1.5 * (frame["both"] and not frame["opposing_tips"])
        valid = info["is_success"] and trace.correct_roll and trace.gentle
        strict = bool(valid and not practice and self.trial.arrived and not self.trial.bad)
        # A placing reset begins over the goal and cannot satisfy the full 25 mm carry.
        # Exempt only this short exercise from the carry history, never a scored trial.
        placed = bool(self.start_kind == "placing" and valid
                      and not (self.trial.bad.keys() - {"lost_grip_before_goal"}))
        if trace.release and not trace.gentle:
            reward -= 10. + 550. * min(trace.release[1], .035) + 30. * min(trace.impact, .30)
            done, reached = True, False
            info["termination_reason"] = "unsupported_or_hard_release"
        elif strict or placed:
            reward += 50. if strict else 25.
            reached = placed
        elif reached and not done:
            done = True
            info["termination_reason"] = "practice_skill_reached"
        elif done:
            reward -= 10.
        if trace.wrong_way:
            reward -= 1.
        if not practice and self.trial.bad and not done:
            reward -= 10.
            done = True
            info["termination_reason"] = "side_grasp_violation"
        self.elapsed_steps += 1
        if not done and self.elapsed_steps >= (120 if practice else 220):
            truncated = True
            info["termination_reason"] = "practice_cutoff"
        if (done or truncated) and not practice:
            self.coverage.observe(env.initial_pose, strict)
        self.previous_xy = xy.copy()
        self.previous_cost = self.cost(state)
        info.update(curriculum_start=self.start_kind, practice_phase=self.phase, practice_skill_reached=reached,
                    correct_roll=trace.correct_roll, supported=trace.supported, strict_success=strict)
        return obs, float(reward), done, truncated, info
