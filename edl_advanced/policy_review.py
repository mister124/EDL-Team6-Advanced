"""Describe who chooses actions; a SAC ZIP alone does not prove RL control.

This is a conservative architecture/counter check, not course approval or an
independent proof of how weights were trained. Unknown custom actors need review.
"""

import hashlib
from pathlib import Path


PHYSICAL_PPO = "online PPO on counterfactual physical returns"
PHYSICAL_SAC = "online SAC on counterfactual physical returns"


def is_ppo_student_run(snapshot):
    return snapshot["effective"].get("method") == "distillation, DAgger, PPO"


def load_run_policy(path, snapshot, device):
    from stable_baselines3 import PPO, SAC

    algorithm = PPO if is_ppo_student_run(snapshot) or snapshot["effective"].get("method") == PHYSICAL_PPO else SAC
    return algorithm.load(str(path), device=device)


def run_is_smoke(snapshot):
    if is_ppo_student_run(snapshot):
        # The distillation/PPO entry point only runs the full protocol.
        return snapshot["effective"].get("smoke", False)
    return snapshot["effective"]["smoke"]


def gradient_updates(model):
    """SB3 PPO counts epochs in _n_updates. Read the actual action-head Adam step."""
    from stable_baselines3 import PPO

    if isinstance(model, PPO):
        return int(model.policy.optimizer.state.get(model.policy.action_net.weight, {}).get("step", 0))
    return int(model._n_updates)


def direct_ppo_actor(model):
    from stable_baselines3 import PPO
    from stable_baselines3.common.distributions import DiagGaussianDistribution
    from stable_baselines3.common.policies import ActorCriticPolicy
    from stable_baselines3.common.torch_layers import FlattenExtractor, MlpExtractor
    from torch import nn

    if type(model) is not PPO or type(model.policy) is not ActorCriticPolicy:
        return False
    policy = model.policy
    if (type(policy.features_extractor) is not FlattenExtractor or not policy.share_features_extractor
            or policy.pi_features_extractor is not policy.features_extractor
            or type(policy.mlp_extractor) is not MlpExtractor or type(policy.action_dist) is not DiagGaussianDistribution
            or type(policy.action_net) is not nn.Linear or policy.action_net.out_features != 6
            or type(policy.mlp_extractor.policy_net) is not nn.Sequential):
        return False
    methods = ("predict", "_predict", "obs_to_tensor", "extract_features", "get_distribution",
               "_get_action_dist_from_latent", "forward_actor", "get_actions", "mode", "proba_distribution")
    components = (policy, policy.mlp_extractor, policy.action_dist)
    if any(name in vars(component) for component in components for name in methods):
        return False
    network = policy.mlp_extractor.policy_net
    if any(type(layer) not in (nn.Linear, nn.ReLU) for layer in network):
        return False
    return all("forward" not in vars(module) and not module._forward_hooks and not module._forward_pre_hooks
               for module in policy.modules())


def review_policy(model):
    from stable_baselines3 import SAC
    from stable_baselines3.common.base_class import BaseAlgorithm
    from stable_baselines3.sac.policies import Actor, SACPolicy

    policy = getattr(model, "policy", None)
    actor = getattr(model, "actor", None)
    ppo = direct_ppo_actor(model)
    if ppo:
        actor = policy.action_net
    policy_name = f"{type(policy).__module__}.{type(policy).__name__}"
    actor_name = f"{type(actor).__module__}.{type(actor).__name__}"
    mro = {(cls.__module__, cls.__name__) for cls in type(policy).__mro__}
    first_lift = ("edl_advanced.first_lift_policy", "FirstLiftPolicy") in mro
    placement = ("edl_advanced.placement_policy", "PlacementPolicy") in mro
    rules = []
    if placement:
        rules += ["geometry_threshold_switches_grasp_and_placement_heads",
                  "gripper_output_remapped_to_demonstration_endpoints"]
    if first_lift:
        rules += ["cube_face_and_height_thresholds_override_gripper_closure"]
        if getattr(actor, "align_open_hand", False):
            rules.append("geometry_alignment_overrides_xyz_and_wrist_actions")
        if getattr(actor, "limit_grasp_yaw", False):
            rules.append("geometry_rule_modifies_yaw_seen_by_grasp_network")
    sac = (type(policy) is SACPolicy and type(actor) is Actor
                and actor is getattr(policy, "actor", None)
                and getattr(getattr(model, "predict", None), "__func__", None) is BaseAlgorithm.predict
                and not any(name in vars(actor) for name in ("forward", "get_action_dist_params", "_predict"))
                and not any(name in vars(policy) for name in ("predict", "_predict")))
    standard = sac or (ppo and getattr(getattr(model, "predict", None), "__func__", None) is BaseAlgorithm.predict)
    # Existing assembled/BC artifacts must not become pure RL just by changing a class.
    markers = [key for key in vars(model)
               if any(word in key.lower() for word in ("placement_metadata", "demonstration", "imitation"))]
    authority = "rule_assisted_learned_actor" if rules else "learned_actor" if standard else "unreviewed_custom"
    trained = int(getattr(model, "num_timesteps", 0)) > 0 and int(getattr(model, "_n_updates", 0)) > 0
    ppo_steps = gradient_updates(model) if ppo else 0
    gate = standard and trained and not markers and (not ppo or ppo_steps > 0)
    return {
        "learned_policy_used": policy is not None,
        "rl_policy_used": gate,
        "policy_action_authority": authority,
        "policy_review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "policy_review": {
            "version": "action_authority_review_v2",
            "policy_class": policy_name, "actor_class": actor_name,
            "task_rule_assistance": True if rules else False if standard else None,
            "task_rules": rules, "training_metadata_markers": markers,
            "positive_sac_counters": trained and isinstance(model, SAC),
            "ppo_actor_optimizer_steps": ppo_steps,
            "final_action_gate_passed": gate,
            "training_provenance_verified": False,
            "course_approval_verified": False,
            "scope": "Architecture and saved counters only; inspect training logs and provenance separately.",
        },
    }


def require_learned_actions(model):
    report = review_policy(model)
    if not report["policy_review"]["final_action_gate_passed"]:
        raise ValueError("Final evaluation/recording requires a reviewed unassisted learned actor with positive "
                         "training counters and no demonstration/assembly markers; "
                         f"got {report['policy_action_authority']}. Keep this policy in development evaluation "
                         "and review its action source; a SAC ZIP is not proof of RL-only control.")
    return report
