"""Inspect a trusted policy ZIP without a rollout, training or motor commands."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from edl_advanced.environment_factory import controller_from_snapshot, make_environment
from edl_advanced.evaluate import check_policy_interface, resolve_policy_device, verify_run_sources
from edl_advanced.policy_review import load_run_policy, require_learned_actions, review_policy


def main():

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--model", choices=("best", "final"), default="final")
    parser.add_argument("--policy", type=Path, help="Explicit trusted ZIP; existing files are never modified")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--require-learned-actions", action="store_true", help="Fail if the conservative final action gate fails")
    parser.add_argument("--output", type=Path, help="Optional new JSON; never overwrites")
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Output exists; choose a new path")
    verify_run_sources(args.run_dir)
    snapshot = json.loads((args.run_dir / "run_config.json").read_text(encoding="utf-8"))
    controller = controller_from_snapshot(snapshot)
    policy = args.policy or args.run_dir / f"policy_{args.model}.zip"
    model = load_run_policy(policy, snapshot, resolve_policy_device(args.device))
    env = make_environment(controller, config=snapshot["config"], reward_variant=snapshot["effective"]["reward_variant"])
    try:
        check_policy_interface(model, env)
        if env.interface_signature != snapshot["interface_signature"]:
            raise ValueError("Saved run interface differs from review environment")
        report = {**review_policy(model), "offline_only": True, "physics_steps": 0,
                  "motor_commands_sent": False, "policy_file": str(policy), "controller": controller,
                  "policy_sha256": hashlib.sha256(policy.read_bytes()).hexdigest(),
                  "interface_signature": env.interface_signature}
        if "method" in snapshot["effective"]:
            report["training_method"] = snapshot["effective"]["method"]
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
        print(json.dumps(report, indent=2, allow_nan=False), flush=True)
        if args.require_learned_actions:
            require_learned_actions(model)
    finally:
        env.close()


if __name__ == "__main__":
    main()
