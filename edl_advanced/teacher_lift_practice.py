"""Training starts physically reached by a sealed direct-action teacher on empty-hand trials."""

import numpy as np

from .task import GOAL_XY
from .teacher_revisit import capture_physics, restore_physics


KINDS = ("approach", "ground_grasp", "first_lift", "stable_lift", "carried", "at_goal")


def collect_starts(env, actor, first_seed, episodes, horizon=160):
    pool = {name: [] for name in KINDS}
    trials = []
    for seed in range(first_seed, first_seed + episodes):
        obs, _ = env.reset(seed=seed)
        saved = set()
        firm_airborne = 0
        lift_distance = None
        for step in range(1, horizon + 1):
            action, _ = actor.predict(obs, deterministic=True)
            obs, _, done, truncated, info = env.step(action)
            if done or truncated:
                break
            state = env._state()
            firm = state["both_jaws_loaded"] and not state["unsafe_collision"]
            airborne = firm and not state["floor_contact"] and state["clearance_m"] >= .001
            firm_airborne = firm_airborne + 1 if airborne else 0
            distance = float(np.linalg.norm(state["cube_xyz"][:2] - GOAL_XY))
            if airborne and lift_distance is None:
                lift_distance = distance
            eligible = {"approach": not env.monitor.grasped and np.linalg.norm(state["cube_xyz"] - state["eef_xyz"]) < .037,
                        "ground_grasp": firm and state["floor_contact"] and not env.monitor.lifted,
                        "first_lift": firm_airborne >= 2,
                        "stable_lift": firm_airborne >= 4 and state["clearance_m"] >= .004,
                        "carried": airborne and lift_distance - distance >= .015,
                        "at_goal": airborne and env.task_state["entire_supporting_face_in_goal"]}
            reached = [kind for kind in KINDS if eligible[kind] and kind not in saved]
            if reached:
                snapshot = capture_physics(env)
                for kind in reached:
                    pool[kind].append((seed, snapshot))
                    saved.add(kind)
        trials.append({"seed": seed, "control_steps": step, "grasped": info["grasped"], "lifted": info["lifted"],
                       "success": info["is_success"], "collected": sorted(saved)})
    return pool, trials


def sample_start(env, pool, rng):
    # Weight actual raised grasps more heavily. Each saved seed contributes at most once per category.
    weights = np.array([.12, .15, .20, .25, .18, .10]) * [bool(pool[kind]) for kind in KINDS]
    if not weights.sum():
        raise ValueError("Empty pool of actor-visited practice starts")
    kind = str(rng.choice(KINDS, p=weights / weights.sum()))
    seed, snapshot = pool[kind][int(rng.integers(len(pool[kind])))]
    restore_physics(env, snapshot)
    state = env._state()
    if env.monitor.success or env.monitor.hold_elapsed_s != 0. or env.task_state["placement_candidate"]:
        raise ValueError("Actor-visited practice cannot start with a credited placement")
    if kind != "approach" and not state["both_jaws_loaded"]:
        raise ValueError("Actor-visited grasp has no opposing jaw loads after restoration")
    if kind not in ("approach", "ground_grasp") and (state["floor_contact"] or not env.monitor.lifted):
        raise ValueError("Actor-visited airborne state lost its lift")
    return kind, seed
