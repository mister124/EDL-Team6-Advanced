"""Compare frozen face landing teachers on paired, fresh ordinary starts without training."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
import secrets
import sys
from types import SimpleNamespace

import torch

from scripts.run_experiment import face_compare_args
from . import face_evaluation as face
from . import setdown_evaluation as base
from .env import ROOT, load_config
from .face_landing import FaceEvaluation, floor_corners
from .policy_review import require_learned_actions
from .side_grasp_evaluation import checked_actor
from .train import snapshot_sources
from .train_face_setdown import METHOD, verify_parent
from .train_setdown import read
from .train_teacher import sha256, write_json


class ContactEvaluation(FaceEvaluation):
    """Distinguish geometric first contact from the loaded-corner count in the existing score."""

    def _observe_task(self, state):
        super()._observe_task(state)
        if self.physics_steps == 0:
            self.first_contacts = None
        if self.landing.first_touch == state["time_s"]:
            self.first_contacts = len(floor_corners(self, state)[0])


def init_worker(config):
    torch.set_num_threads(1)
    base.evaluation_env = ContactEvaluation(config=config, reward_variant="improved")
    base.cached = None


def trial(job):
    return {**face.run_trial(job), "first_touch_contact_corners": base.evaluation_env.first_contacts}


def selected_runs(runs, env, steps=None):
    """By default select perfect legacy outcomes on the complete original development grid."""
    selected, history = [], []
    grid = base.grid_cases(base.DEV_SEED, False)
    for run in runs:
        spec = read(run / "run_config.json")
        effective = spec["effective"]
        if effective["method"] != METHOD or effective["smoke"] or spec["protocol"] != face.PROTOCOL:
            raise ValueError("Expected a full face landing training run")
        for report in sorted((run / "checkpoints").glob("*/development.json")):
            dev = read(report)
            rows = dev["trials"]
            if (len(rows) != len(grid) or any(r["seed"] != seed or r["initial_cube_pose"] != opts["cube_pose"]
                    or r["arm_offset"] != [0., 0.] for r, (seed, opts) in zip(rows, grid, strict=True))):
                raise ValueError(f"Wrong development cases: {report}")
            counts = face.summarize(rows, "development")["counts"]
            if dev["counts"] != counts or len(rows) != dev["episodes"]:
                raise ValueError(f"Incorrect development counts: {report}")
            history.append(report)
            include = (int(report.parent.name) in steps if steps else counts["legacy_success"] == len(grid))
            if not include:
                continue
            manifest = report.with_name("checkpoint.json")
            settings = SimpleNamespace(smoke=False, workers=effective["workers"])
            state = verify_parent(manifest, settings, env)
            digest = state["sha256"]["policy.zip"]
            if dev["policy_sha256"] != digest or int(report.parent.name) != state["steps"]:
                raise ValueError("Development policy differs from its checkpoint")
            policy = report.with_name("policy.zip")
            model = checked_actor(policy, digest, env)
            if (model.num_timesteps != state["steps"] or model._n_updates != state["updates"]
                    or model.actor.net_arch != [256, 256] or not model.use_sde):
                raise ValueError("Invalid teacher architecture or counters")
            selected.append({"steps": state["steps"], "policy": str(policy), "policy_sha256": digest,
                             "checkpoint_sha256": sha256(manifest), "development_sha256": sha256(report),
                             "development_counts": counts, "authority": require_learned_actions(model)})
        for split in ("stress", "ordinary"):
            history.extend((run / "checkpoints").glob(f"*/{split}.json"))
    if (not selected or len({r["policy_sha256"] for r in selected}) != len(selected)
            or len({r["steps"] for r in selected}) != len(selected)):
        raise ValueError("Expected distinct qualifying policies and step counts")
    if steps and set(steps) != {r["steps"] for r in selected}:
        raise ValueError("Missing requested checkpoint")
    return sorted(selected, key=lambda r: r["steps"]), history


def fresh_cases(env, history, paired_with=None):
    seeds, poses = set(), set()
    for report in history:
        for row in read(report)["trials"]:
            seeds.add(row["seed"])
            poses.add(tuple(row["initial_cube_pose"]))
    if paired_with:
        prior = read(paired_with)
        if (prior["rules"] != face.PROTOCOL or prior["config"] != env.config
                or prior["interface_signature"] != env.interface_signature):
            raise ValueError("Incompatible comparison protocol")
        start = prior["ordinary_paired_cases"][0]["seed"]
    else:
        start = (1 << 52) + secrets.randbits(50)
    cases = []
    for seed in range(start, start + base.STANDARD_N):
        _, info = env.reset(seed=seed)
        pose = tuple(info["initial_cube_pose"])
        if seed in seeds or pose in poses or info["grasped"] or info["lifted"]:
            raise ValueError("Repeated or non-empty evaluation start")
        seeds.add(seed)
        poses.add(pose)
        cases.append({"seed": seed, "initial_cube_pose": list(pose)})
    if paired_with and cases != prior["ordinary_paired_cases"]:
        raise ValueError("Seed or pose differs from the original comparison")
    return cases


def verify_pairs(rows, cases):
    if len(rows) != base.STANDARD_N or len(cases) != base.STANDARD_N:
        raise ValueError("Expected a complete ordinary batch")
    for row, case in zip(rows, cases, strict=True):
        if (row["seed"] != case["seed"] or row["initial_cube_pose"] != case["initial_cube_pose"]
                or row["arm_offset"] != [0., 0.]):
            raise ValueError("Mismatched paired start")


def main():
    args = face_compare_args(sys.argv[1:])
    if args.dry_run:
        return
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    torch.set_num_threads(1)
    config = load_config()
    run = ROOT / "runs" / args.run_name
    with FaceEvaluation(config=config, reward_variant="improved") as env:
        selected, history = selected_runs(args.teacher_runs, env, args.steps)
        cases = fresh_cases(env, history, args.paired_with)
        run.mkdir(parents=True, exist_ok=False)
        snapshot_sources(run)
        write_json(run / "protocol.json", {
            "simulation_only": True, "qualification": False, "training_updates": 0,
            "config": config, "interface_signature": env.interface_signature, "rules": face.PROTOCOL,
            "selection": "Explicit checkpoints" if args.steps else "All legacy 36/36 in the supplied teacher runs",
            "paired_protocol_sha256": sha256(args.paired_with) if args.paired_with else None, "teachers": selected,
            "workers": args.workers, "device": "cpu", "deterministic": True,
            "prior_reports_checked": len(history), "ordinary_paired_cases": cases})
    print(f"Frozen {len(selected)} actors, {len(cases)} paired starts from seed {cases[0]['seed']}", flush=True)
    summaries = []
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn"),
                             initializer=init_worker, initargs=(config,)) as pool:
        for teacher in selected:
            steps, digest = teacher["steps"], teacher["policy_sha256"]
            policy = ROOT / teacher["policy"]
            jobs = [(policy, digest, case["seed"], {}) for case in cases]
            rows = []
            for row in pool.map(trial, jobs):
                rows.append(row)
                if len(rows) % 50 == 0:
                    print(f"{steps}: {len(rows)} / {len(jobs)} trials", flush=True)
            verify_pairs(rows, cases)
            if sha256(policy) != digest:
                raise ValueError("Teacher changed during evaluation")
            result = face.summarize(rows, "ordinary")
            summary = {"steps": steps, "policy_sha256": digest, **result}
            path = run / f"ordinary_{steps}.json"
            write_json(path, {**summary, "trials": rows})
            summaries.append({**summary, "report_sha256": sha256(path)})
            print(f"{steps}: legacy {result['counts']['legacy_success']}, safe {result['successes']}", flush=True)
    write_json(run / "comparison.json", {"protocol_sha256": sha256(run / "protocol.json"),
                                         "teachers": summaries})


if __name__ == "__main__":
    main()
