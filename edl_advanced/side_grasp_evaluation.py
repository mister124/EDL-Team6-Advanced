"""CPU rollouts and fixed overhead recordings for the side-grasp experiment."""

from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from multiprocessing import get_context
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from stable_baselines3 import SAC

from .environment_factory import make_environment
from .evaluate import check_policy_interface
from .policy_review import require_learned_actions, review_policy
from .side_grasp import PROTOCOL, PoseTrial, SideGeometry
from .teacher_physics import TeacherTrainingPhysics
from .top_camera import goal_pixels
from .train_teacher import sha256, write_json


DEV_START = 32980000


def checked_actor(path, digest, env, *, student=False):
    if sha256(path) != digest:
        raise ValueError("Saved policy hash differs from its registered digest")
    actor = SAC.load(path, device="cpu")
    check_policy_interface(actor, env)
    if student:
        report = review_policy(actor)
        if (report["policy_action_authority"] != "learned_actor" or report["policy_review"]["task_rule_assistance"]
                or actor.actor.net_arch != [256, 224] or not getattr(actor, "imitation_training", {}).get("teacher_sha256")):
            raise ValueError("Expected an unassisted 256x224 supervised development student")
    else:
        require_learned_actions(actor)
    return actor


def rollout(env, actor, seed, limit=None, capture=None):
    geometry = SideGeometry(env)
    trial = PoseTrial()
    obs, info = env.reset(seed=seed)
    terminated = truncated = False
    steps = 0
    while True:
        state = env._state()
        frame = geometry.measure(state)
        trial.sample(info["elapsed_s"], frame, state["cube_xyz"][:2],
                     placement=info["placement_candidate"], floor_contact=state["floor_contact"])
        if capture:
            capture(env, frame, info)
        if terminated or truncated or steps == limit:
            break
        action, _ = actor.predict(obs, deterministic=True)
        obs, _, terminated, truncated, info = env.step(action)
        steps += 1
    return {"seed": seed, "initial_cube_pose": info["initial_cube_pose"], "steps": steps,
            "elapsed_s": info["elapsed_s"], "hold_elapsed_s": info["hold_elapsed_s"],
            "physical_reason": info["termination_reason"], "final_cube_xyz": info["cube_xyz"],
            **trial.report(info)}


def init_worker(config, barrier=None):
    global raw_eval, raw_train, worker_actor, worker_key, ready
    torch.set_num_threads(1)
    raw_eval = make_environment("bounded", config=config, reward_variant="improved")
    raw_train = TeacherTrainingPhysics(config=config, reward_variant="improved")
    worker_actor = worker_key = None
    ready = barrier


def cached_actor(path, digest, student=False):
    global worker_actor, worker_key
    key = (path, digest, student)
    if key != worker_key:
        worker_actor = checked_actor(path, digest, raw_eval, student=student)
        worker_key = key
    return worker_actor


def warm_worker(job):
    path, digest = job
    actor = cached_actor(path, digest)
    rollout(raw_train, actor, 864010, limit=2)
    rollout(raw_eval, actor, 864010, limit=2)
    ready.wait(timeout=180)


def run_case(job):
    path, digest, seed, student, physics, limit = job
    return rollout(raw_train if physics == "train" else raw_eval,
                   cached_actor(path, digest, student), seed, limit)


def pool_for(config, workers, barrier=None):
    return ProcessPoolExecutor(workers, mp_context=get_context("spawn"), initializer=init_worker,
                               initargs=(config, barrier))


def benchmark(config, path, counts):
    digest = sha256(path)
    rows = []
    for n in counts:
        barrier = get_context("spawn").Barrier(n)
        with pool_for(config, n, barrier) as pool:
            list(pool.map(warm_worker, [(path, digest)] * n))
            row = {"workers": n}
            for physics in ("train", "eval"):
                jobs = [(path, digest, 864012+i, False, physics, 32) for i in range(12)]
                start = perf_counter()
                count = sum(result["steps"] for result in pool.map(run_case, jobs))
                elapsed = perf_counter() - start
                row[physics] = {"steps": count, "seconds": elapsed, "steps_per_s": count / elapsed}
            rows.append(row)
            print(f"CPU workers {n}: rollout {row['train']['steps_per_s']:.1f}, "
                  f"evaluation {row['eval']['steps_per_s']:.1f} controls/s", flush=True)
    return {"measurements": rows, "warmup_excluded": True, "seeds": [864012, 864023],
            "training_workers": max(rows, key=lambda r: r["train"]["steps_per_s"])["workers"],
            "evaluation_workers": max(rows, key=lambda r: r["eval"]["steps_per_s"])["workers"]}


def score(path, digest, config, workers, seeds, output, *, student=False):
    seeds = list(seeds)
    with pool_for(config, workers) as pool:
        rows = list(pool.map(run_case, [(path, digest, seed, student, "eval", None) for seed in seeds]))
    if [r["seed"] for r in rows] != seeds or sha256(path) != digest:
        raise ValueError("Seed order or saved policy changed during evaluation")
    result = {"policy": str(path), "policy_sha256": digest, "simulation_state_observation": True,
              "policy_device": "cpu", "workers": workers, "protocol": PROTOCOL, "episodes": len(rows),
              "successes": sum(r["success"] for r in rows),
              "physical_placements": sum(r["physical_placement"] for r in rows), "trials": rows}
    write_json(output, result)
    print(f"{output}: side grasp {result['successes']}/{len(rows)}, "
          f"physical placement {result['physical_placements']}/{len(rows)}", flush=True)
    return result


def record(path, digest, config, expected, destination, *, student=False):
    import av
    from PIL import Image, ImageDraw

    if destination.exists():
        raise FileExistsError(destination)
    env = make_environment("bounded", config=config, reward_variant="improved", render_mode="rgb_array")
    actor = checked_actor(path, digest, env, student=student)
    tick = Fraction(str(env.model.opt.timestep))
    trace = []
    goal_outline = []
    try:
        with av.open(str(destination), "w") as video:
            stream = video.add_stream("libx264", rate=1 / (env.control["frame_skip"] * tick))
            stream.width, stream.height = 640, 512
            stream.pix_fmt = "yuv420p"
            stream.time_base = stream.codec_context.time_base = tick
            def capture(raw, frame, info):
                if not goal_outline:
                    goal_outline.extend(map(tuple, goal_pixels(raw)))
                canvas = Image.new("RGB", (640, 512))
                canvas.paste(Image.fromarray(raw.render()))
                draw = ImageDraw.Draw(canvas)
                draw.line(goal_outline + goal_outline[:1], fill="deepskyblue", width=2)
                label = (f"SIM top_view   seed {expected['seed']}   {info['elapsed_s']:.3f}s   "
                         f"top {frame['tiles']}/25   corners {frame['corners']}/4   "
                         f"opposing tips {int(frame['opposing_tips'])}")
                draw.text((8, 490), label, fill="white")
                draw.text((532, 490), "50 mm goal", fill="deepskyblue")
                image = av.VideoFrame.from_image(canvas)
                image.pts, image.time_base = raw.physics_steps, tick
                for packet in stream.encode(image):
                    video.mux(packet)
                trace.append({"t": info["elapsed_s"], **frame, "cube_xyz": info["cube_xyz"],
                              "joints": raw.data.qpos[raw.qadr].tolist(), "previous_action": raw.previous_action.tolist()})
            actual = rollout(env, actor, expected["seed"], capture=capture)
            if actual != expected:
                raise ValueError("Video rollout differs from the registered evaluation trial")
            for packet in stream.encode():
                video.mux(packet)
        with av.open(str(destination)) as video:
            decoded = sum(1 for _ in video.decode(video=0))
        if decoded != len(trace):
            raise ValueError("Incomplete overhead video")
        write_json(destination.with_suffix(".json"), {"policy_sha256": digest, "video_sha256": sha256(destination),
                   "trial": actual, "camera": "top_view", "goal_polygon_uv": goal_outline, "frames": trace,
                   "decoded_frames": decoded})
    finally:
        env.close()
