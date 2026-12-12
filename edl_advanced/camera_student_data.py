"""Replay guarded camera-student commands and pair their observations with same-state supervision."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from .cube_camera_audit import actor_observation, decode_pose, deterministic_inference
from .camera_command_guard import CameraCommandGuard, GuardedCameraEnvironment
from .distill_teacher import read_json
from .environment_factory import make_environment
from .evaluate import verify_run_sources
from .side_grasp import PoseTrial, SideGeometry
from .side_grasp_evaluation import checked_actor
from .train_teacher import sha256


def before_events(times, events, lead_s=.25):
    """Include the event and commands within its preceding interval on the sensor clock."""
    times, events = np.asarray(times), np.asarray(events)
    if not len(events):
        return np.zeros(len(times), dtype=bool)
    following = np.searchsorted(events, times-1e-9)
    return (following < len(events)) & (events[np.minimum(following, len(events)-1)] <= times+lead_s+1e-9)


def replay_trial(env, fk, behavior, path):
    trace = read_json(path)
    if trace["mode"] != "camera_closed_loop" or not trace["guard"] or not trace["simulated_synchronous_20hz"]:
        raise ValueError("Training samples require a recorded guarded camera-controlled rollout")
    seed = trace["seed"]
    truth, info = env.reset(seed=seed)
    fk.reset(seed=81123)
    floor = float(env.data.geom_xpos[env.floor, 2] + env.model.geom_size[env.floor, 2])
    camera_z = float(env.data.cam_xpos[env.model.camera("top_view").id, 2])
    # Old frozen trace format used a 250ms guard but did not store the value.
    # New recordings store null explicitly when custom timeouts are disabled.
    guard = CameraCommandGuard(timeout_ns=trace['guard'].get('command_timeout_ns', 250_000_000))
    geometry, trial = SideGeometry(env), PoseTrial()
    times, cameras, truths, actions, loaded, transport, fractions = [], [], [], [], [], [], []
    focus_times, risk_onsets = [], []
    at_risk = done = False
    transport_off_tip = False
    for i, frame in enumerate(trace["frames"]):
        t = info["elapsed_s"]
        q = env.data.qpos[env.qadr].copy()
        if t != frame["time_s"] or not np.array_equal(q, frame["joints_rad"]):
            raise ValueError(f"Student replay diverged from sensor frame {i} of seed {seed}")
        xyz, yaw, _ = decode_pose(frame["detection"], q, fk, floor, camera_z)
        if not np.array_equal(xyz, frame["estimated_xyz_m"]):
            raise ValueError("Cube position differs from the archived camera/FK estimate")
        state = env._state()
        side = geometry.measure(state)
        placing = info["placement_candidate"]
        carrying = trial.lift and not trial.arrived and not placing
        off_tip = side["both"] and not side["opposing_tips"] and not placing
        transport_off_tip |= carrying and off_tip
        if (side["both"] and not placing) or carrying:
            focus_times.append(t)
        risk = off_tip or (carrying and not side["opposing_tips"])
        if risk and not at_risk:
            risk_onsets.append(t)
        at_risk = risk
        trial.sample(t, side, state["cube_xyz"][:2], placement=placing, floor_contact=state["floor_contact"])
        command = "episode_end" if done else guard.update(round(t*1e9), xyz is not None and yaw is not None)
        if command != frame["command_source"] or done != (i == len(trace["frames"])-1):
            raise ValueError("Command guard or episode boundary differs from the recorded rollout")
        if done:
            break
        if command == "actor":
            # Only this camera observation drives the behavior student. The state observation is a label input.
            camera = actor_observation(q, xyz, yaw, env.previous_action, t, fk)
            action, _ = behavior.predict(camera, deterministic=True)
            times.append(t)
            cameras.append(camera)
            truths.append(truth)
            actions.append(action)
            loaded.append(side["both"] and not placing)
            transport.append(carrying)
            fractions.append(side["side_force_fraction"])
            truth, _, terminated, truncated, info = env.step(action)
        else:
            truth, _, terminated, truncated, info = env.hold_last_setpoint()
        done = terminated or truncated
    result = trial.report(info)
    if (not done or result != trace["side_pose"] or guard.report(info["elapsed_s"]) != trace["guard"]
            or info["termination_reason"] != trace["reason"] or len(times) != trace["guard"]["policy_commands"]):
        raise ValueError(f"Physical outcome, pose score or command history differs for seed {seed}")
    rows = {"camera": np.asarray(cameras, np.float32).reshape(-1, 26),
            "state": np.asarray(truths, np.float32).reshape(-1, 26),
            "behavior_action": np.asarray(actions, np.float32).reshape(-1, 6),
            "seed": np.full(len(times), seed, dtype=np.int64), "time_s": np.asarray(times, np.float64),
            "loaded": np.asarray(loaded, bool), "transport": np.asarray(transport, bool),
            "opposing_force_fraction": np.asarray(fractions, np.float32),
            "focus": before_events(times, focus_times), "risk": before_events(times, risk_onsets)}
    secondary = {"seed": seed, "trace_sha256": sha256(path), "matched_frames": len(trace["frames"]),
                 "policy_commands": len(times), "focus_commands": int(rows["focus"].sum()),
                 "risk_commands": int(rows["risk"].sum()), "strict": result["success"],
                 "physical": result["physical_placement"], "transport_off_tip": bool(transport_off_tip),
                 "off_tip": "loaded_off_opposing_tips" in result["first_violation_s"],
                 "lost_before_goal": "lost_grip_before_goal" in result["first_violation_s"]}
    return rows, secondary


def init_replay(config):
    global replay_env, replay_fk, loaded_actor, loaded_path
    deterministic_inference()
    replay_env = GuardedCameraEnvironment(config=config, reward_variant="improved")
    replay_fk = make_environment("bounded", config=config)
    loaded_actor = loaded_path = None


def replay_job(job):
    global loaded_actor, loaded_path
    policy, digest, trace = job
    if loaded_path != (policy, digest):
        loaded_actor = checked_actor(policy, digest, replay_env, student=True)
        loaded_path = (policy, digest)
    return replay_trial(replay_env, replay_fk, loaded_actor, trace)


def training_data(plan, group, round_number, workers):
    """Only the exact registered training ranges and camera mode can enter the optimizer."""
    first = plan["training_seed_start"]
    count = plan["episodes_per_batch"]
    runs = [name for names in plan["rounds"][:round_number] for name in names]
    all_seeds = range(first, first+count*len(runs))
    dev = range(plan["development_start"], plan["development_start"]+plan["development_episodes"])
    if set(dev).intersection(all_seeds) or min(all_seeds) < 10 or len(set(runs)) != len(runs):
        raise ValueError("Training blocks must be distinct from development and course evaluation")
    jobs, manifests = [], []
    for i, name in enumerate(runs):
        run = group.parent / name
        log = read_json(run / "protocol.json")
        policy = Path(log["policy"])
        expected = plan["student_sha256"] if name in plan["rounds"][0] else read_json(group/"round2_behavior.json")["sha256"]
        seeds = list(range(first+i*count, first+(i+1)*count))
        summary = read_json(run/"camera_evaluation.json")["simulation"]["camera_closed_loop"]
        if (log["seed_start"] != seeds[0] or log["episodes"] != count or not log["driver_observation_hold"]
                or log["yaw_method"] != "edge_supported" or log["yolo_sha256"] != plan["detector_sha256"]
                or log["software_sha256"] != plan["audit_software_sha256"] or sha256(policy) != expected
                or log["policy_sha256"] != expected or [r["seed"] for r in summary] != seeds):
            raise ValueError(f"Unexpected behavior policy, sensor configuration or training split in {name}")
        verify_run_sources(policy.parent)
        manifests.append({"run": name, "seed_range": [seeds[0], seeds[-1]], "behavior_sha256": expected,
                          "audit_sha256": sha256(run/"camera_evaluation.json"), "protocol_sha256": sha256(run/"protocol.json")})
        jobs.extend((policy, expected, run/f"camera_closed_loop_{seed}.json") for seed in seeds)
    config = read_json(Path(plan["student"]).parent/"run_config.json")["config"]
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn"),
                             initializer=init_replay, initargs=(config,)) as pool:
        records = list(pool.map(replay_job, jobs))
    data = {k: np.concatenate([rows[k] for rows, _ in records]) for k in records[0][0]}
    data["check"] = (data["seed"]-first) % 8 == 7
    if not all(np.any(data["focus"] & mask) for mask in (data["check"], ~data["check"])):
        raise ValueError("Disjoint fit and validation episodes must each contain student contact samples")
    return data, [summary for _, summary in records], manifests
