"""Run the documented B-R3 PPO student once on a C step-3 observation."""

from contextlib import contextmanager
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from stable_baselines3 import PPO

from edl_advanced.contract_replay import ContractReplay
from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.env import ACTION_NAMES
from edl_advanced.policy_review import require_learned_actions
from .joint_target import preview_target
from .policy_input import build_input, demo_record


BUNDLE_SHA = "323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459"
POLICY_SHA = "255dfe9d53c199e08fe25bb63753f2f72297ca083b9ce40fb2aca990d5830393"


def load_verified_policy(bundle):
    raw_bundle = bundle.read_bytes()
    if hashlib.sha256(raw_bundle).hexdigest() != BUNDLE_SHA:
        raise ValueError("B-R3 delivery ZIP does not match the documented SHA256")
    with ZipFile(io.BytesIO(raw_bundle)) as archive:
        manifest = json.loads(archive.read("B-R3.json"))
        candidate = manifest["candidates"]["student_ppo_4096"]
        snapshot = json.loads(archive.read(candidate["run_directory"] + "/run_config.json"))
        policy = archive.read(candidate["policy"])
    if hashlib.sha256(policy).hexdigest() != POLICY_SHA:
        raise ValueError("Student checkpoint does not match the documented SHA256")

    model = PPO.load(io.BytesIO(policy), device="cpu")
    if model.observation_space.shape != (26,) or model.action_space.shape != (6,):
        raise ValueError("Expected policy input (26,) and action (6,)")
    review = require_learned_actions(model)
    return model, review, snapshot["config"], candidate["interface_signature"]


def check_interface(replay, bounded, signature):
    if replay.env.config["control"] != bounded.config["control"]:
        raise ValueError("Step-3 observation uses different control settings from the policy")
    if bounded.interface_signature != signature:
        raise ValueError("Local bounded interface does not match B-R3")


def predict_action(model, observation):
    action, _ = model.predict(observation, deterministic=True)
    if action.shape != (6,) or not np.isfinite(action).all() or np.any(np.abs(action) > 1):
        raise ValueError("Expected six finite actions in [-1, 1]")
    return action


@contextmanager
def policy_preview(bundle):
    model, review, config, signature = load_verified_policy(bundle)
    replay = ContractReplay()
    try:
        bounded = BoundedControlCandidate(config=config, reward_variant="improved")
        try:
            check_interface(replay, bounded, signature)
            def preview(record, driver_config=None):
                return infer_record(model, review, replay, bounded, signature, record, driver_config)
            yield preview
        finally:
            bounded.close()
    finally:
        replay.close()


def infer(bundle, record, driver_config=None):
    with policy_preview(bundle) as preview:
        return preview(record, driver_config)


def infer_record(model, review, replay, bounded, signature, record, driver_config):
    observation = build_input(replay, **record)
    action = predict_action(model, observation)
    result = {
        "policy_sha256": POLICY_SHA,
        "interface_signature": signature,
        "observation_shape": list(observation.shape),
        "action": dict(zip(ACTION_NAMES, action.tolist())),
        "action_authority": review["policy_action_authority"],
        "ppo_actor_optimizer_steps": review["policy_review"]["ppo_actor_optimizer_steps"],
        "motor_commands_sent": False,
    }
    if driver_config is not None:
        result["joint_target_preview"] = preview_target(bounded, action, record["joint_state"], driver_config)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--driver-config", type=Path, help="Week 9 joints.yaml for step-5 target preview")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use simulated sample values")
    source.add_argument("--input", type=Path, help="Use a recorded step-3 JSON input")
    args = parser.parse_args()
    try:
        record = demo_record() if args.demo else json.loads(args.input.read_text(encoding="utf-8-sig"))
        driver_config = None
        if args.driver_config is not None:
            import yaml
            driver_config = yaml.safe_load(args.driver_config.read_text(encoding="utf-8-sig"))
            if not isinstance(driver_config, dict):
                raise ValueError("expected a Week 9 driver mapping")
        result = infer(args.bundle, record, driver_config)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    result["observation_source"] = "synthetic_simulator_fixture" if args.demo else "recorded_input"
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
