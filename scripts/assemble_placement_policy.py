"""Package a frozen grasp actor and a fitted placement actor for deterministic simulation evaluation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
from stable_baselines3 import SAC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edl_advanced.environment_factory import controller_from_snapshot, make_environment
from edl_advanced.evaluate import check_policy_interface, verify_run_sources
from edl_advanced.first_lift_policy import FirstLiftPolicy
from edl_advanced.placement_policy import PlacementPolicy


def assemble(run, grasp_path, placement_path, output, *, first_lift=False, limit_grasp_yaw=False, align_open_hand=False):
    if output.exists():
        raise FileExistsError(output)
    if (limit_grasp_yaw or align_open_hand) and not first_lift:
        raise ValueError("The open-hand approach corrections require the first-lift policy")
    verify_run_sources(run)
    snapshot = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
    if controller_from_snapshot(snapshot) != "bounded":
        raise ValueError("Placement checkpoints require bounded control")
    env = make_environment("bounded", config=snapshot["config"], reward_variant=snapshot["effective"]["reward_variant"])
    try:
        if env.interface_signature != snapshot["interface_signature"] or env.control["gripper_range_rad"] != [-.05, .6]:
            raise ValueError("Unexpected bounded interface or gripper endpoints")
        grasp = SAC.load(grasp_path, device="cpu")
        placement = SAC.load(placement_path, device="cpu")
        for model in (grasp, placement):
            check_policy_interface(model, env)
        obs, _ = env.reset(seed=20000)
    finally:
        env.close()

    policy_class = FirstLiftPolicy if first_lift else PlacementPolicy
    if first_lift:
        grasp.policy_kwargs = {**grasp.policy_kwargs, "limit_grasp_yaw": limit_grasp_yaw,
                               "align_open_hand": align_open_hand}
    policy = policy_class(grasp.observation_space, grasp.action_space, grasp.lr_schedule, **grasp.policy_kwargs)
    weights = grasp.policy.state_dict().copy()
    for idx, module in enumerate((placement.actor.latent_pi, placement.actor.mu)):
        weights.update({f"actor.placement_mean.{idx}.{name}": value for name, value in module.state_dict().items()})
    policy.load_state_dict(weights)
    grasp.policy = policy
    grasp.policy_class = policy_class
    grasp._create_aliases()
    grasp.placement_metadata = {
        "purpose": "deterministic simulation development evaluation",
        "grasp_sha256": hashlib.sha256(grasp_path.read_bytes()).hexdigest(),
        "placement_head_sha256": hashlib.sha256(placement_path.read_bytes()).hexdigest(),
        "placement_fit": placement.placement_metadata,
        "policy_source_sha256": hashlib.sha256((ROOT / "edl_advanced/placement_policy.py").read_bytes()).hexdigest(),
        "additional_sac_updates": 0,
    }
    if first_lift:
        grasp.placement_metadata["first_lift"] = {
            "source_sha256": hashlib.sha256((ROOT / "edl_advanced/first_lift_policy.py").read_bytes()).hexdigest(),
            "limit_grasp_yaw": limit_grasp_yaw,
            "align_open_hand": align_open_hand,
        }
    # Exercise both means after a fresh load before publishing the archive.
    lifted = obs.copy()
    lifted[11] = (.04 + .03) / .115 - 1.
    aligned = obs.copy()
    aligned[12:15] = [.015 / .25, 0., -.006 / .25]
    aligned[17:19] = [0., 1.]
    samples = np.stack((obs, aligned, lifted))
    expected, _ = grasp.predict(samples, deterministic=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        archive = Path(directory) / "policy.zip"
        grasp.save(archive)
        restored = SAC.load(archive, device="cpu")
        actual, _ = restored.predict(samples, deterministic=True)
        np.testing.assert_array_equal(actual, expected)
        os.link(archive, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--grasp-policy", required=True, type=Path, help="Trusted bounded grasp SAC ZIP")
    parser.add_argument("--placement-policy", required=True, type=Path, help="Trusted fitted SAC ZIP with placement_metadata")
    parser.add_argument("--first-lift", action="store_true", help="Close when aligned beside a cube face")
    approach = parser.add_mutually_exclusive_group()
    approach.add_argument("--limit-grasp-yaw", action="store_true", help="Limit the grasp network's face heading cue to 30 degrees from radial")
    approach.add_argument("--align-open-hand", action="store_true", help="Align the open hand with the nearest radial cube face before descent")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if (args.limit_grasp_yaw or args.align_open_hand) and not args.first_lift:
        parser.error("Open-hand approach corrections require --first-lift")
    assemble(args.run_dir, args.grasp_policy, args.placement_policy, args.output,
             first_lift=args.first_lift, limit_grasp_yaw=args.limit_grasp_yaw, align_open_hand=args.align_open_hand)
    print(f"Packed placement policy {args.output}")


if __name__ == "__main__":
    main()
