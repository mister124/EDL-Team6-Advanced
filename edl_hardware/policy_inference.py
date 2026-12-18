"""Run a verified PPO bundle or released side-grasp SAC student on recorded input."""

from contextlib import contextmanager
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from stable_baselines3 import PPO, SAC

from edl_advanced.contract_replay import ContractReplay
from edl_advanced.env import ACTION_NAMES, load_config
from edl_advanced.policy_review import require_learned_actions, review_policy
from .bounded_ik import HardwareBoundedIK
from .joint_target import preview_target
from .policy_input import build_input, demo_record
from .runtime_limits import RuntimeLimits, load_runtime_limits


BUNDLE_SHA = "323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459"
POLICY_SHA = "255dfe9d53c199e08fe25bb63753f2f72297ca083b9ce40fb2aca990d5830393"
SIDE_STUDENT_SHA = '4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705'
CEM06_SHA = '6d754c595f985e1452efcafd030c04813f94191008190b70a97c9211e77985a1'
APPROACH02_SHA = '009bfaf618f0d91337cd671a9f878516e131feb3ea0debdea7fd8c7978782394'
SIDE_INTERFACE = '5bac63f8fafe13c20b7e75c68c8916c2e1ff516f64e8940e805d6b243dfa962e'


def load_verified_policy(bundle):
    raw_bundle = bundle.read_bytes()
    digest = hashlib.sha256(raw_bundle).hexdigest()
    if digest in (SIDE_STUDENT_SHA, CEM06_SHA, APPROACH02_SHA):
        model = SAC.load(io.BytesIO(raw_bundle), device='cpu')
        if (model.observation_space.shape != (26,) or model.action_space.shape != (6,)
                or getattr(model, 'interface_signature', None) != SIDE_INTERFACE):
            raise ValueError('Side-grasp student input/output or interface mismatch')
        review = review_policy(model)
        if review['policy_action_authority'] != 'learned_actor' or review['policy_review']['task_rule_assistance']:
            raise ValueError('Side-grasp student must use its own unassisted actor')
        # A pinned supervised student is valid for development inference. Do not
        # rewrite its zero RL counters or bypass the final evaluation gate.
        method = 'supervised_distillation'
        if digest in (CEM06_SHA, APPROACH02_SHA):
            history = getattr(model, 'release_finetuning', None)
            if (not isinstance(history, dict) or history.get('parent_sha256') != SIDE_STUDENT_SHA
                    or history.get('step') != 27
                    or history.get('method') != 'Cross-entropy policy search, full episodes'):
                raise ValueError('Unexpected CEM06 checkpoint provenance')
            method = 'supervised_distillation + CEM06'
        if digest == APPROACH02_SHA:
            approach = getattr(model, 'approach_training', None)
            if (not isinstance(approach, dict) or approach.get('parent_sha256') != CEM06_SHA
                    or approach.get('method') != 'CEM full episodes'
                    or approach.get('generations') != 6):
                raise ValueError('Unexpected approach02 checkpoint provenance')
            method += ' + approach02'
        review.update(policy_sha256=digest, algorithm='SAC',
                      development_only=True, training_method=method)
        return model, review, load_config(), SIDE_INTERFACE
    if digest != BUNDLE_SHA:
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
    review.update(policy_sha256=POLICY_SHA, algorithm='PPO', development_only=False,
                  training_method='distillation, DAgger, PPO')
    return model, review, snapshot["config"], candidate["interface_signature"]


def check_interface(replay, bounded, signature):
    if replay.env.config["control"] != bounded.config["control"]:
        raise ValueError("Step-3 observation uses different control settings from the policy")
    if bounded.interface_signature != signature:
        raise ValueError("Local bounded interface does not match the selected policy")


def predict_action(model, observation):
    action, _ = model.predict(observation, deterministic=True)
    if action.shape != (6,) or not np.isfinite(action).all() or np.any(np.abs(action) > 1):
        raise ValueError("Expected six finite actions in [-1, 1]")
    return action


@contextmanager
def policy_preview(bundle, *, runtime_limits=None, arm_xy=None):
    limits = runtime_limits if runtime_limits is not None else RuntimeLimits()
    model, review, config, signature = load_verified_policy(bundle)
    replay = ContractReplay(max_age_s=limits.observation_max_age_s)
    try:
        bounded = HardwareBoundedIK(config=config, reward_variant="improved")
        try:
            check_interface(replay, bounded, signature)
            if arm_xy is not None:
                arm_xy.apply(replay.env)
                arm_xy.apply(bounded)

            def preview(record, driver_config=None):
                result = infer_record(model, review, replay, bounded, signature, record, driver_config)
                if arm_xy is not None:
                    eef = replay.env.data.site_xpos[replay.env.eef]
                    result["eef_board_xyz_m"] = eef.tolist()
                    result["eef_nominal_xy_m"] = arm_xy.nominal_xy(eef[:2])
                return result
            yield preview
        finally:
            bounded.close()
    finally:
        replay.close()


def infer(bundle, record, driver_config=None, *, runtime_limits=None):
    with policy_preview(bundle, runtime_limits=runtime_limits) as preview:
        return preview(record, driver_config)


def infer_record(model, review, replay, bounded, signature, record, driver_config):
    observation = build_input(replay, **record)
    action = predict_action(model, observation)
    result = {
        "policy_sha256": review['policy_sha256'],
        'algorithm': review['algorithm'],
        'training_method': review['training_method'],
        'development_only': review['development_only'],
        'final_action_gate_passed': review['policy_review']['final_action_gate_passed'],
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
    parser.add_argument('--runtime-limits', type=Path, help='JSON timing/calibration profile')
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
        limits = load_runtime_limits(args.runtime_limits)
        result = infer(args.bundle, record, driver_config, runtime_limits=limits)
        result['runtime_limits'] = limits.report()
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    result["observation_source"] = "synthetic_simulator_fixture" if args.demo else "recorded_input"
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
