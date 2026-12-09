"""Physical reward trials for learning transport and stable grasp policies by episodic policy search."""

import numpy as np

from .env import load_config
from .task import GOAL_XY
from .teacher_curriculum import TeacherCurriculum, _geometry
from .teacher_physics import TeacherTrainingPhysics


FEATURES = {"release": [], "carry": [15, 16, 11, 14, 5], "grasp": [12, 13, 14, 17, 18]}


def practice_environment(stage):
    if stage == "grasp":
        return TeacherTrainingPhysics(config=load_config(), reward_variant="improved")
    return TeacherCurriculum(load_config(), "contact")


def carry_seeds(env, start, count, distance_range=(.025, .13)):
    selected = []
    for seed in range(start, start + 200 * count):
        _, info = env.reset(seed=seed)
        distance = np.linalg.norm(env.unwrapped.data.geom_xpos[env.unwrapped.cube, :2] - GOAL_XY)
        if info["curriculum_start"] == "loaded" and distance_range[0] < distance < distance_range[1]:
            selected.append(seed)
            if len(selected) == count:
                return selected
    raise RuntimeError("Insufficient force-closed carry starts")


def actor_description(stage, env, training):
    indices = FEATURES[stage]
    if indices:
        sample = np.asarray([env.reset(seed=seed)[0][indices] for seed in training])
        center = sample.mean(axis=0).tolist()
        scale = np.maximum(sample.std(axis=0), .08).tolist()
    else:
        center, scale = [], []
    return {"stage": stage, "features": indices, "center": center, "scale": scale,
            "feature_clip": 3., "parent_log_gain_limit": 1.2}


class SearchActor:
    """A learned affine policy or a learned affine residual on the genuine SAC actor."""

    def __init__(self, description, parameters, parent=None):
        self.stage = description["stage"]
        self.indices = description["features"]
        self.center = np.asarray(description["center"])
        self.scale = np.asarray(description["scale"])
        self.limit = description["feature_clip"]
        self.bias = parameters[:6]
        end = 6 + 6 * len(self.indices)
        self.weight = parameters[6:end].reshape((6, len(self.indices)))
        self.parent = parent
        self.gain = np.exp(np.clip(parameters[end:], -description["parent_log_gain_limit"],
                                  description["parent_log_gain_limit"]))

    def __call__(self, obs):
        features = np.clip((obs[self.indices] - self.center) / self.scale, -self.limit, self.limit)
        mean = self.bias + self.weight @ features
        if self.parent is not None:
            prior, _ = self.parent.predict(obs, deterministic=True)
            mean = mean + self.gain * np.arctanh(np.clip(prior, -.999999, .999999))
        return np.tanh(mean).astype(np.float32)


def search_spread(stage, transport_reward="progress"):
    if stage == "release":
        return np.full(6, 1.8), np.full(6, .18)
    feedback = 6 * len(FEATURES[stage])
    if stage == "carry":
        if transport_reward == "dwell":
            # Symmetric exploration around zero. Delta wrist actions accumulate every tick.
            bias = np.array([.55, .55, .35, .14, .14, 1.6])
            feedback = np.repeat([.55, .55, .28, .08, .08, .16], len(FEATURES[stage]))
            return np.r_[bias, feedback], np.r_[bias, feedback] * .12
        return np.r_[np.full(6, 1.3), np.full(feedback, .25)], np.r_[np.full(6, .10), np.full(feedback, .035)]
    return (np.r_[np.full(6, .6), np.full(feedback, .14), np.full(6, .3)],
            np.r_[np.full(6, .06), np.full(feedback, .025), np.full(6, .04)])


def carry_trial(env, actor, seed, *, dwell=False, observe=None):
    obs, initial = env.reset(seed=seed)
    raw = env.unwrapped
    start = float(np.linalg.norm(raw.data.geom_xpos[raw.cube, :2] - GOAL_XY))
    if initial["curriculum_start"] != "loaded" or not (0. if dwell else .025) < start < .13:
        raise ValueError("Expected a loaded carry start away from the goal")
    closest, best_near = start, 0.
    loaded_steps = ready_steps = longest = 0
    quality_area = motion_area = lost = peak_ready = 0
    cube_dof = raw.model.body_dofadr[raw.model.geom_bodyid[raw.cube]]
    for steps in range(1, 145):
        action = actor(obs)
        obs, _, terminated, truncated, info = env.step(action)
        state = raw._state()
        distance = float(np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY))
        speed = float(np.linalg.norm(raw.data.qvel[cube_dof:cube_dof + 3]))
        raised = state["both_jaws_loaded"] and not state["floor_contact"] and state["clearance_m"] >= .001
        loaded_steps = loaded_steps + 1 if raised else 0
        longest = max(longest, loaded_steps)
        if raised and speed < .30:
            closest = min(closest, distance)
            best_near = max(best_near, np.exp(-distance / .025) * np.exp(-max(state["clearance_m"] - .025, 0.) / .04))
        ready = (raised and distance <= .009 and speed <= .12 and state["clearance_m"] <= .035
                 and raw.task_state["entire_supporting_face_in_goal"])
        ready_steps = ready_steps + 1 if ready else 0
        if observe is not None:
            observe(raw, raised, distance, ready_steps)
        if dwell:
            peak_ready = max(peak_ready, ready_steps)
            quality_area += float(raised) * np.exp(-distance / .035 - max(0., speed - .075) / .10
                                                   - max(0., state["clearance_m"] - .030) / .025)
            motion_area += float(np.mean(np.square(action[:5])))
            lost = 0 if state["both_jaws_loaded"] else lost + 1
        if ready_steps >= 4 or terminated or truncated or (dwell and lost >= 4):
            break
    success = bool(ready_steps >= 4 or info["is_success"])
    score = (100. * success + 50. * (start - closest) / start + 14. * best_near
             + 10. * min(longest / 30., 1.) - 8. * (terminated and not success) - .02 * steps)
    if dwell:
        score = (150. * success + 10. * peak_ready + 1.5 * quality_area
                 + 12. * (start - closest) / max(start, .020) + 8. * min(longest / 48., 1.)
                 - 12. * (terminated and not success or lost >= 4) - .035 * motion_area)
    return {"seed": seed, "steps": steps, "success": success, "score": float(score),
            "initial_goal_distance_m": start, "closest_loaded_goal_distance_m": closest,
            "longest_airborne_grasp_steps": longest, "goal_ready_steps": ready_steps,
            "stable_goal_proximity_integral": float(quality_area) if dwell else None,
            "termination_reason": info["termination_reason"] or ("carry_ready" if success else "practice_search_cutoff")}


def grasp_trial(env, actor, seed):
    obs, _ = env.reset(seed=seed)
    raw = env.unwrapped
    initial_xy = raw.data.geom_xpos[raw.cube, :2].copy()
    cube_dof = raw.model.body_dofadr[raw.model.geom_bodyid[raw.cube]]
    firm_streak = lift_streak = best_firm = best_lift = 0
    best_pose = best_height = slip = 0.
    for steps in range(1, 161):
        obs, _, terminated, truncated, info = env.step(actor(obs))
        state = raw._state()
        reach, alignment, _ = _geometry(raw, state)
        best_pose = max(best_pose, np.exp(-reach / .022) * (.4 + .6 * alignment))
        speed = np.linalg.norm(raw.data.qvel[cube_dof:cube_dof + 3])
        firm = state["both_jaws_loaded"] and not state["unsafe_collision"] and speed < .22
        raised = firm and not state["floor_contact"] and state["clearance_m"] >= .004
        firm_streak = firm_streak + 1 if firm else 0
        lift_streak = lift_streak + 1 if raised else 0
        best_firm, best_lift = max(best_firm, firm_streak), max(best_lift, lift_streak)
        if firm:
            best_height = max(best_height, state["clearance_m"])
        if not raw.monitor.lifted:
            slip = max(slip, np.linalg.norm(state["cube_xyz"][:2] - initial_xy))
        if lift_streak >= 5 or terminated or truncated:
            break
    success = bool(lift_streak >= 5 or info["is_success"])
    score = (100. * success + 20. * min(best_firm / 6., 1.) + 18. * min(best_lift / 5., 1.)
             + 15. * min(best_height / .01, 1.) + 15. * best_pose - 30. * slip - .015 * steps)
    return {"seed": seed, "steps": steps, "success": success, "score": float(score), "grasped": info["grasped"],
            "lifted": info["lifted"], "longest_grasp_steps": best_firm, "longest_lift_steps": best_lift,
            "max_loaded_clearance_m": float(best_height), "prelift_planar_displacement_m": float(slip),
            "termination_reason": info["termination_reason"] or ("stable_lift" if success else "practice_search_cutoff")}
