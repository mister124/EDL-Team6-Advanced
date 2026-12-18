"""Frozen paired CPU rollouts for the 12/18 side-student early-closure comparison."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "runs/releases/side-grasp-yolo-20261212/student_256x224.zip"
TRAIN = ROOT / "runs/grasp_transfer_20261218_01"
CANDIDATE = TRAIN / "student_0098304.zip"
HASHES = ("4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705",
          "0187110eaf0f03b035d7b88b35c0523b7e0a0f70439a7a9fdad3da2df54dd83a")
DEV, START, PAIRS = 53180000, 73641000, 1000
KEYS = ("early", "stable", "lift8", "is_success", "transition", "rejected", "air_release",
        "reached", "termination_reason", "stalls", "back_mm", "pushed_mm", "reference_ms")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def init():
    global models, envs
    import torch
    from stable_baselines3 import SAC
    from .grasp_transfer import TransferPractice

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if tuple(digest(f) for f in (ORIGINAL, CANDIDATE)) != HASHES:
        raise ValueError("Model digest mismatch")
    models = [SAC.load(f, device="cpu", buffer_size=1) for f in (ORIGINAL, CANDIDATE)]
    envs = [TransferPractice(registered=reg, evaluation=True) for reg in (False, True)]
    if any(m.interface_signature != envs[0].env.interface_signature for m in models):
        raise ValueError("Unexpected policy interface")


def rollout(env, model, seed, severity):
    e = env.env
    # A newly constructed evaluation resets from these parameters before drawing new lag.
    e.model.geom_friction[e.cube] = e.friction
    e.model.dof_damping[e.dadr] = e.damping
    obs, first = env.reset(seed=seed, options={"severity":severity})
    sensor = env.sensor
    conditions = (first["initial_cube_pose"], sensor.bias.tolist(), sensor.yaw_error, sensor.stop,
                  e.limits.tolist(), e.model.geom_friction[e.cube].tolist(), e.model.dof_damping[e.dadr].tolist(),
                  obs.tolist())
    command = measured = forward = False
    first_cmd = first_q = dx_cmd = dx_q = None
    for k in range(601):
        a, _ = model.predict(obs, deterministic=True)
        old_cmd, old_angle = env.previous_target, env.previous_q
        active, ready, dx = not env.stable, env.ready, env.dx
        obs, _, done, truncated, info = env.step(a)
        cmd = old_cmd > .25 >= env.previous_target
        angle = old_angle > .25 >= env.previous_q
        if cmd and first_cmd is None:
            first_cmd, dx_cmd = k*e.dt, dx
        if angle and first_q is None:
            first_q, dx_q = info["elapsed_s"], env.dx
        if active and (cmd or angle) and not ready and not env.ready and not e._state()["both_jaws_loaded"]:
            command |= bool(cmd)
            measured |= bool(angle)
            forward |= bool(angle and env.dx > 9.)
        if done or truncated:
            break
    else:
        raise RuntimeError("Missing termination")
    if bool(info["early"]) != (command or measured):
        raise AssertionError("Decomposed event differs from the original metric")
    result = {k:info[k] for k in KEYS}
    result.update(early_command=int(command), early_measured=int(measured), early_measured_short_x=int(forward),
                  any_command=int(first_cmd is not None), any_measured=int(first_q is not None),
                  first_command_s=first_cmd, first_measured_s=first_q, first_command_dx_mm=dx_cmd,
                  first_measured_dx_mm=dx_q, elapsed_s=info["elapsed_s"])
    return conditions, result


def pair(seed):
    registered = bool(seed % 2)
    severity = (.5,.5,1.,1.)[seed % 4]
    (a, old), (b, new) = [rollout(envs[int(registered)], m, seed, severity) for m in models]
    if a != b:
        raise AssertionError(f"Unmatched starting conditions for {seed}")
    pose, bias, yaw, stop, limits, _, _, _ = a
    return dict(seed=seed, registered=int(registered), severity=severity, x_mm=pose[0]*1000, y_mm=pose[1]*1000,
                yaw_rad=pose[2], bias_x_mm=bias[0]*1000, bias_y_mm=bias[1]*1000,
                yaw_error=yaw, loaded_rad=stop, grip_rad_s=limits[-1]/.05,
                **{f"{tag}_{key}": val for tag,d in (("old",old),("new",new)) for key,val in d.items()})


def check_dev(rows):
    for tag, step in (("old",0),("new",98304)):
        archived = json.loads((TRAIN/f"evaluation_{step:07d}.json").read_text(encoding="utf-8"))
        for r,t in zip(rows, archived["trials"], strict=True):
            if r["seed"] != t["seed"] or any(r[tag+"_"+k] != t["stress"][k] for k in KEYS):
                raise AssertionError(f"Development replay differs at {r['seed']}, {tag}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run-name", required=True)
    p.add_argument("--workers", type=int, default=14)
    args = p.parse_args()
    if not 1 <= args.workers <= 20 or Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        raise ValueError("Bad run name or worker count")
    out = ROOT / "runs" / args.run_name
    out.mkdir(exist_ok=False)
    for var in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"
    cfg = json.loads((TRAIN/"run_config.json").read_text(encoding="utf-8"))
    for file, expected in cfg["source_hashes"].items():
        file = Path(file.replace(chr(92), "/"))
        if file.name != "run_experiment.py" and digest(ROOT/file) != expected:
            raise ValueError(f"Changed source {file}")
    meta = dict(first=START, pairs=PAIRS, workers=args.workers, models=[str(ORIGINAL),str(CANDIDATE)],
                sha256=HASHES, development_replay_excluded=list(range(DEV,DEV+8)), eval_mode=True,
                primary="existing early, any occurrence per 30 s trial", registration="odd seeds",
                severity="0.5,0.5,1,1 in each four seeds", hardware=False,
                source_sha256={str(f.relative_to(ROOT)):digest(f) for f in
                (Path(__file__), ROOT/"edl_advanced/grasp_transfer.py", ROOT/"edl_advanced/env.py",
                 ROOT/"edl_hardware/cube_pose_transition.py", ROOT/"edl_hardware/held_cube_pose.py")})
    (out/"protocol.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    shutil.copyfile(__file__,out/Path(__file__).name)
    start = monotonic()
    with ProcessPoolExecutor(args.workers, mp_context=multiprocessing.get_context("spawn"), initializer=init) as pool:
        checks = list(pool.map(pair, range(DEV,DEV+8)))
        check_dev(checks)
        print("Reproduced all 8 archived pairs. Excluded from holdout.", flush=True)
        with (out/"paired.csv").open("x",encoding="utf-8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=checks[0].keys())
            writer.writeheader()
            for i,r in enumerate(pool.map(pair, range(START,START+PAIRS)),1):
                writer.writerow(r)
                if i%20 == 0:
                    stream.flush()
                    print(f"{i}/{PAIRS} pairs in {monotonic()-start:.1f}s", flush=True)
    print(f"Completed {PAIRS} pairs. CSV sha256={digest(out/'paired.csv')}", flush=True)


if __name__ == "__main__":
    main()
