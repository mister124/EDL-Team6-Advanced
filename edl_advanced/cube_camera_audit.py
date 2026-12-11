"""Test a frozen detector on archived RGB and on a bounded policy using only camera and joint observations."""

import hashlib
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from time import perf_counter

import mujoco
import numpy as np

from . import observation
from .camera_command_guard import CameraCommandGuard, GuardedCameraEnvironment
from .camera_sensor_video import sensor_video
from .cube_yolo_data import color_scene, sim_plane_homography, SIZE
from .distill_teacher import read_json
from .env import ROOT
from .environment_factory import make_environment
from .evaluate import verify_run_sources
from .side_grasp import GapLog, PoseTrial, SideGeometry
from .side_grasp_evaluation import checked_actor
from .task import CUBE_HALF
from .train_cube_yolo import archive_clips, detect
from .train_teacher import sha256, write_json
from edl_hardware.observation_gaps import observation_gaps
from scripts.run_experiment import camera_audit_parser


def decode_pose(detection, q, fk, floor_z, camera_z):
    """Backproject the detected centre. Estimate height from calibrated board or finger FK.

    The estimator has no access to the simulation cube joint, contact forces or task phase.
    A missing orientation is retained independently from the availability of position.
    """
    xy = detection["board_xy_m"]
    if xy is None:
        return None, None, None
    fk.data.qpos[fk.qadr] = q
    mujoco.mj_kinematics(fk.model, fk.data)
    middle = .5 * (fk.data.site_xpos[fk.tip] + fk.data.site_xpos[fk.eef])
    cam = fk.data.cam_xpos[fk.model.camera("top_view").id]
    height = floor_z + CUBE_HALF
    source = "board_height"
    held_z = max(height, float(middle[2]) - .004)
    def at_top(z):
        scale = (camera_z - z - CUBE_HALF) / (camera_z - floor_z)
        return cam[:2] + (np.asarray(xy) - cam[:2]) * scale
    if q[-1] < .28 and np.linalg.norm(middle[:2] - at_top(held_z)) < .030:
        height, source = held_z, "finger_midpoint_height"
    return np.r_[at_top(height), height], detection["yaw_rad"], source


def actor_observation(q, cube, yaw, previous, now, fk):
    c, s = np.cos(yaw), np.sin(yaw)
    return observation.build({"joint_positions": q, "eef_xyz": fk.data.site_xpos[fk.eef],
                             "cube_xyz": cube, "cube_rotation": np.array([[c,-s,0.],[s,c,0.],[0.,0.,1.]]),
                             "time_s": now}, fk.bounds, fk.control, previous)


def sensor_trial(env, fk, renderer, detector, actor, seed, mode, *, driver_guard=False, capture=None, edge_supported_yaw=False):
    obs, info = env.reset(seed=seed)
    fk.reset(seed=81123)  # Only FK of measured arm joints and fixed camera calibration are consumed.
    floor = float(env.data.geom_xpos[env.floor, 2] + env.model.geom_size[env.floor, 2])
    cam_z = float(env.data.cam_xpos[env.model.camera("top_view").id, 2])
    inverse = sim_plane_homography(env, floor)
    gaps = {key: GapLog() for key in ("position_xyz", "yaw", "position_xyz_and_yaw")}
    geometry, trial = SideGeometry(env), PoseTrial()
    frames, last_pose = [], None
    guard = CameraCommandGuard() if driver_guard and mode == "camera_closed_loop" else None
    previous = np.zeros(6, dtype=np.float32)
    done = False
    reason = ""
    while True:
        t = info["elapsed_s"]
        q = env.data.qpos[env.qadr].copy()
        color_scene(renderer, env, (.035, .18, .76))
        rgb = renderer.render()
        detection = detect(detector, rgb, inverse, edge_supported_yaw=edge_supported_yaw)
        xyz, yaw, source = decode_pose(detection, q, fk, floor, cam_z)
        valid = xyz is not None and yaw is not None
        for log, present in zip(gaps.values(), (xyz is not None, yaw is not None, valid)):
            log.sample(t, present)
        if valid:
            last_pose = (t, xyz, yaw)
        # Ground truth below is used only by the independent scorer, and in explicitly labelled shadow mode.
        state = env._state()
        truth_yaw = np.arctan2(state["cube_rotation"][1, 0], state["cube_rotation"][0, 0])
        trial.sample(t, geometry.measure(state), state["cube_xyz"][:2],
                     placement=info["placement_candidate"], floor_contact=state["floor_contact"])
        row = {"time_s": t, "joints_rad": q.tolist(), "rgb_sha256": hashlib.sha256(rgb).hexdigest(),
               "detection": detection, "xyz_source": source,
               "estimated_xyz_m": None if xyz is None else xyz.tolist(),
               "xyz_error_m": None if xyz is None else float(np.linalg.norm(xyz - state["cube_xyz"])),
               "yaw_error_deg_mod_90": None if yaw is None else float(abs(np.rad2deg((yaw-truth_yaw+np.pi/4)%(np.pi/2)-np.pi/4)))}
        frames.append(row)
        command = "actor"
        if done:
            command = "episode_end"
        elif guard is not None:
            command = guard.update(round(t * 1e9), valid)
        if guard is not None:
            row["command_source"] = command
        if capture:
            capture(rgb, row, command)
        if done:
            reason = info["termination_reason"]
            break
        if guard is not None and command != "actor":
            obs, _, terminated, truncated, info = env.hold_last_setpoint()
            done = terminated or truncated
            continue
        if mode == "camera_closed_loop":
            if guard is None and (last_pose is None or t-last_pose[0] >= .25-1e-9):
                reason = "no_initial_pose" if last_pose is None else "pose_expired_250ms"
                break
            # FK must use current measured angles even if this image was missed.
            fk.data.qpos[fk.qadr] = q
            mujoco.mj_kinematics(fk.model, fk.data)
            obs = actor_observation(q, *last_pose[1:], previous, t, fk)
            row["pose_sample_time_s"] = last_pose[0]
        action, _ = actor.predict(obs, deterministic=True)
        obs, _, terminated, truncated, info = env.step(action)
        previous = action.copy()
        done = terminated or truncated
    fresh = {name: observation_gaps((r["time_s"] for r in frames), available, t) for name, available in (
        ("position_xyz", [r["estimated_xyz_m"] is not None for r in frames]),
        ("yaw", [r["detection"]["yaw_rad"] is not None for r in frames]),
        ("position_xyz_and_yaw", [r["estimated_xyz_m"] is not None and r["detection"]["yaw_rad"] is not None for r in frames]))}
    return {"seed": seed, "mode": mode, "reason": reason, "elapsed_s": t, "simulated_synchronous_20hz": True,
            "camera": "top_view", "side_pose": trial.report(info),
            "guard": None if guard is None else guard.report(t),
            "gap_right_censored_at_stop": not valid if guard is not None else reason in ("no_initial_pose", "pose_expired_250ms"),
            "gaps": {k: g.report(t) for k, g in gaps.items()}, "between_fresh_observations": fresh, "frames": frames}


MODES = ("camera_closed_loop", "sim_state_shadow")


def deterministic_inference():
    import torch

    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False


def measure_seeds(seeds, *, config, path, weights, digest, student, guarded, run, first_seed, edge_supported_yaw=False):
    from ultralytics import YOLO

    deterministic_inference()
    detector = YOLO(str(weights))
    results = {mode: [] for mode in MODES}
    with GuardedCameraEnvironment(config=config, reward_variant="improved") as env, make_environment("bounded", config=config) as fk:
        actor = checked_actor(path, digest, env, student=student)
        # Multisampled shadow edges vary by a colour level across identical renders on this GPU.
        # Keep one rasterization sample per pixel with the original shadows, lighting and calibration.
        env.model.vis.quality.offsamples = 0
        with mujoco.Renderer(env.model, width=SIZE[0], height=SIZE[1]) as renderer:
            for seed in seeds:
                for mode in MODES:
                    movie = run/f"{mode}_{seed}_top.mp4" if guarded and mode == "camera_closed_loop" and seed == first_seed else None
                    with sensor_video(movie, env) as capture:
                        row = sensor_trial(env, fk, renderer, detector, actor, seed, mode, driver_guard=guarded,
                                           capture=capture, edge_supported_yaw=edge_supported_yaw)
                    if movie:
                        row["top_video"] = {"path": str(movie), "sha256": sha256(movie), "frames": len(row["frames"])}
                    write_json(run / f"{mode}_{seed}.json", row)
                    summary = {k: row[k] for k in ("seed", "reason", "elapsed_s", "gaps", "between_fresh_observations",
                                                   "gap_right_censored_at_stop", "guard")}
                    first = row["frames"][0]
                    results[mode].append({**summary, "success": row["side_pose"]["success"],
                                          "initial_sensor_input": {"rgb_sha256": first["rgb_sha256"],
                                                                   "joints_rad": first["joints_rad"]}})
    return results


def audit(args):
    import torch
    from ultralytics import YOLO

    deterministic_inference()
    if not torch.cuda.is_available():
        raise ValueError("YOLO audit requires CUDA")
    trained = args.detector_run.resolve()
    evidence = read_json(trained / "frozen.json")
    weights = trained / "fit/weights/best.pt"
    independent = read_json(trained / "test_metrics.json")
    if (sha256(weights) != evidence["sha256"] or independent["weights_sha256"] != evidence["sha256"]
            or independent["count"] <= 0 or independent["metrics"]["metrics/mAP50(B)"] <= 0):
        raise ValueError("Expected retrievable frozen weights and independent synthetic detection evidence")
    detector = YOLO(str(weights))
    if detector.names != {0: "blue_cube"}:
        raise ValueError("Unexpected class mapping")
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    path = args.policy.resolve()
    source_run = path.parents[2] if path.parent.parent.name == "checkpoints" else path.parent
    verify_run_sources(source_run)
    config = read_json(source_run / "run_config.json")["config"]
    guarded = getattr(args, "driver_guard", False)
    edge_supported_yaw = getattr(args, "edge_supported_yaw", False)
    seeds = range(args.seed_start, args.seed_start+args.episodes)
    requested = getattr(args, "workers", 1)
    if requested < 1:
        raise ValueError("Camera evaluation needs at least one CPU worker")
    workers = min(requested, len(seeds))
    write_json(run / "protocol.json", {"camera": "one fixed top_view", "policy": str(path), "policy_sha256": sha256(path),
               "yolo": str(weights), "yolo_sha256": evidence["sha256"], "seed_start": args.seed_start, "episodes": args.episodes,
               "physical_policy_trials": None, "physical_joint_trace_present": False, "cpu_seed_workers": workers,
               "physics_device": "cpu", "policy_device": "cpu", "detector_device": "cuda:0", "driver_observation_hold": guarded,
               "yaw_method": "edge_supported" if edge_supported_yaw else "original",
               "deterministic_torch": True, "tf32": False, "fp16": False, "offscreen_multisamples": 0,
               "software_sha256": {p.name: sha256(p) for p in (Path(__file__), Path(__file__).with_name("train_cube_yolo.py"),
               Path(__file__).with_name("camera_command_guard.py"), Path(__file__).with_name("top_camera.py"),
               ROOT/"edl_hardware/guarded_arm_io.py",
               ROOT/"scripts/hardware/estimate_cube_yaw.py", ROOT/"scripts/check_camera_board_alignment.py")}})
    real = archive_clips(detector, run, edge_supported_yaw=edge_supported_yaw)
    del detector
    torch.cuda.empty_cache()
    measure = partial(measure_seeds, config=config, path=path, weights=weights, digest=args.policy_sha256,
                      student=args.student, guarded=guarded, run=run, first_seed=args.seed_start,
                      edge_supported_yaw=edge_supported_yaw)
    started = perf_counter()
    if workers == 1:
        batches = [measure(seeds)]
    else:
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            batches = list(pool.map(measure, (seeds[i::workers] for i in range(workers))))
    results = {mode: sorted((r for b in batches for r in b[mode]), key=lambda r: r["seed"]) for mode in MODES}
    write_json(run / "camera_evaluation.json", {"archived_clips": real, "simulation": results,
               "cpu_seed_workers": workers, "rollout_wall_seconds": perf_counter()-started,
               "physical_xyz_yaw_policy_gaps": None, "physical_policy_success_rate": None})


if __name__ == "__main__":
    audit(camera_audit_parser().parse_args())
