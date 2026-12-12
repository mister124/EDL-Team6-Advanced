"""CUDA policy search with reduced exploration variance on approach states."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

import torch

from .finetune_release import ROOT, Search, episode, summary


def initialize():
    global worker
    torch.set_num_threads(1)
    worker = Search(basis=[])


@torch.no_grad()
def measure(job):
    weights, seed = job
    worker.head.weight[[2, 3, 5]] = torch.tensor(weights, device="cuda")
    return episode(worker.env, worker.model, seed)


@torch.no_grad()
def covariance(search, seeds, early):
    features = []
    for seed in seeds:
        obs, _ = search.env.reset(seed=seed)
        for _ in range(80):
            x = torch.as_tensor(obs, device="cuda").unsqueeze(0)
            if early or search.env.monitor.lifted:
                features.append(search.model.actor.latent_pi(x)[0])
            action, _ = search.model.predict(obs, deterministic=True)
            obs, _, term, trunc, _ = search.env.step(action)
            if term or trunc or search.env.trace.release or (early and search.env.monitor.lifted):
                break
    X = torch.stack(features).double()
    return X.T @ X


@torch.no_grad()
def run(name):
    output = ROOT / "runs" / name
    output.mkdir(exist_ok=False)
    hard = [35000007, 35000011, 35000012, 35000024, 35000033, 35000038,
            35000047, 35000048, 34500004, 34500007, 34500026, 31000000]
    search = Search(seed=15100000)
    with ProcessPoolExecutor(12, initializer=initialize) as pool:
        def batch(weights, layouts, key):
            rows = list(pool.map(measure, [(weights, seed) for seed in layouts]))
            (output / (key + ".json")).write_text(json.dumps(rows))
            stats = summary(rows)
            print(key, stats, flush=True)
            return stats
        approach = covariance(search, hard + list(range(15600000, 15600006)), True)
        best = (-1, -1)
        for step in (2, 23):
            parent = ROOT / f"runs/release-cem04/candidate-{step}-0.json"
            state = json.loads(parent.read_text())
            search.apply(torch.tensor(state["theta"] + [0.] * 3, device="cuda"))
            delta = search.head.weight[[2, 3, 5]] - search.base
            carry = covariance(search, range(15600000, 15600008), False)
            for factor in (.01, .1, 1., 10., 100.):
                # Precondition the RL search directions with state covariances.
                # No action targets, phase classifier or runtime switches.
                reg = carry + .1 * torch.eye(len(carry), device="cuda")
                update = torch.linalg.solve(reg + factor * approach, reg @ delta.T.double())
                weights = search.base + update.T.float()
                key = f"policy-{step}-{factor}"
                stats = batch(weights.tolist(), hard, key)
                search.head.weight[[2, 3, 5]] = weights
                search.model.release_finetuning = dict(state, projection=factor, search_run=name)
                search.model.save(output / (key + ".zip"))
                score = (sum(r["physical_placement"] and r["release_m"] is not None and
                             r["release_m"] <= .001 for r in rows), stats["physical"])
                if score > best:
                    best = score
                    (output / "best.txt").write_text(key + ".zip")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-name", required=True)
    args = parser.parse_args()
    if not args.run_name.replace("-", "").isalnum():
        parser.error("Expected a new run name")
    run(args.run_name)
