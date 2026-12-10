"""Normal-terminal entry point for the side-grasp benchmark and gated training campaign."""

import os
from pathlib import Path
import platform
import sys

from scripts.run_experiment import side_grasp_parser


def main():
    mode = sys.argv[1]
    args = side_grasp_parser(mode).parse_args(sys.argv[2:])
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    import torch
    from .env import ROOT, load_config
    from .environment_factory import make_environment
    from .evaluate import resolve_policy_device
    from .side_grasp import PROTOCOL
    from .side_grasp_evaluation import DEV_START, benchmark, record, score
    from .train import snapshot_sources
    from .train_teacher import parent_checkpoint, sha256, write_json

    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", ".."):
        raise ValueError("Expected a new single-directory run name")
    torch.set_num_threads(1)
    device = resolve_policy_device("cuda")
    # Exercise the installed wheel/driver as well as CUDA device discovery.
    assert (torch.ones(3, device=device) * 2).sum().item() == 6
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    config = load_config()
    write_json(run / "protocol.json", {"pose": PROTOCOL, "development_seeds": [DEV_START, DEV_START+49],
               "pass": 45, "holdout": "50 contiguous unused seeds chosen once after both policies are sealed",
               "student_hidden_widths": [256, 224], "torch": str(torch.__version__), "cuda": torch.version.cuda,
               "gpu": torch.cuda.get_device_name(device), "os": platform.platform(), "machine": platform.machine()})
    if mode == "side-grasp-benchmark":
        raw = make_environment("bounded", config=config)
        try:
            _, checkpoint = parent_checkpoint(args.parent, raw, False)
        finally:
            raw.close()
        policy = args.parent.parent / "policy.zip"
        counts = sorted({min(os.cpu_count() or 1, n) for n in (1, 2, 4, 6)})
        rates = benchmark(config, policy, counts)
        rates.update(machine=platform.node(), cpu_count=os.cpu_count(), signature=raw.interface_signature,
                     protocol=PROTOCOL, policy_sha256=sha256(policy))
        write_json(run / "benchmark.json", rates)
        baseline = score(policy, checkpoint["sha256"]["policy.zip"], config, rates["evaluation_workers"],
                         range(DEV_START, DEV_START+50), run / "prior_teacher_development.json")
        record(policy, rates["policy_sha256"], config, baseline["trials"][0], run / "prior_teacher_top.mp4")
    else:
        from .side_grasp_training import campaign
        campaign(args, run, config)


if __name__ == "__main__":
    main()
