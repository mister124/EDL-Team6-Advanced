"""Independent camera simulation probe on two noncentral starts. No hardware or training."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
from pathlib import Path
import sys
import numpy as np

from run_camera import ROOT, RUNS, read, save, sha

STUDENT = RUNS / "fixed_final_student"
TABLE = [.44, -44.03, 87.80, .88, .44, 34.80]
SPREAD = [5., 1.25, 1.25, 1.25, 5., 2.]


def init(config, model):
    global task, camera, actor
    from edl_advanced import vision_evaluation as v
    class Probe(v.ObserveFace, v.CameraSetdown):
        pass
    task = Probe(config=config["config"], reward_variant="improved")
    camera = v.TopCamera(task, config["camera"])
    actor = v.checked_actor(model[0], model[1], task, student=True)
    if (actor.imitation_training["teacher_sha256"] != config["teacher_sha256"]
            or actor.num_timesteps != 6144 or actor._n_updates != 576):
        raise ValueError("changed SAC student")


def episode(case):
    from edl_advanced import env, vision_evaluation as v
    from package_camera import recount
    seed, q, cube = case
    original = env.INITIAL
    try:
        env.INITIAL = np.deg2rad(q)
        task.reset(seed=seed)
        if task.data.ncon or task._state()["robot_contact"]:
            raise ValueError(("unexpected contact at reset", seed, q))
        row, frames = v.trial(task, camera, actor, seed, {})
        row = task.landing.report(row)
        row["start_mode"] = "noncentral_simulation_probe"
        np.testing.assert_allclose(row["initial_deg"], q, rtol=0, atol=1e-9)
        np.testing.assert_allclose(frames[0]["q"], env.INITIAL, rtol=0, atol=1e-12)
        if row["initial_cube_pose"] != cube:
            raise ValueError("nonmatching cube")
        recount(row)
        return row
    finally:
        env.INITIAL = original


def evaluate(name):
    from edl_advanced import vision_evaluation as v
    from edl_advanced.empty_starts import TARGET
    output = RUNS / name
    output.mkdir()
    config, models = v.frozen_models(STUDENT)
    model = models["student_sac"]
    if sha(model[0]) != "ee06849a5c17b0d414b910ee4aae3d96611f6aefc50c62cd739eb2d25e7af92f":
        raise ValueError("unexpected model")
    source = RUNS / "fixed_final_eval/ordinary_student_sac.json"
    base = read(source)["trials"]
    assert len(base) == 200
    rng = np.random.default_rng(12182026)
    groups = {"table": [TABLE]*200,
              "varied": (TARGET + rng.uniform(-1.,1.,(200,6))*SPREAD).tolist()}
    save(output / "plan.json", dict(simulation_only=True, students_sha256=model[1], probe_sha256=sha(Path(__file__)),
         paired_with=str(source), source_sha256=sha(source), spreads_deg=SPREAD, starts=groups,
         description="Frozen camera policy, identical 200 cube seeds. No Jetson driver, live interlocks or motor output."))
    with ProcessPoolExecutor(8, mp_context=get_context("spawn"), initializer=init,
                             initargs=(config,model)) as pool:
        for group, poses in groups.items():
            rows = []
            for row in pool.map(episode, [(r["seed"], q, r["initial_cube_pose"]) for r,q in zip(base,poses)]):
                rows.append(row)
                if len(rows)%20 == 0:
                    print(group,len(rows),sum(r["legacy_success"] for r in rows),
                          sum(r["safe_landing_success"] for r in rows),flush=True)
            save(output / (group+".json"), dict(episodes=200, legacy_success=sum(r["legacy_success"] for r in rows),
                safe_landing_success=sum(r["safe_landing_success"] for r in rows), trials=rows))


if __name__ == "__main__":
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["YOLO_CONFIG_DIR"] = str(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name",required=True)
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    args = parser.parse_args()
    if args.worker:
        evaluate(args.run_name)
    else:
        from scripts.run_experiment import run_logged
        raise SystemExit(run_logged(parser,args,[sys.executable,"-u",str(Path(__file__).resolve()),
             "--worker","--run-name",args.run_name],dict(mode="camera_start_probe",workers=8,device="cuda")))
