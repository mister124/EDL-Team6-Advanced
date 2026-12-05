"""Describe who chooses actions; a SAC ZIP alone does not prove RL control.

This is a conservative architecture/counter check, not course approval or an
independent proof of how weights were trained. Unknown custom actors need review.
"""

import hashlib
from pathlib import Path


def review_policy(model):
    from stable_baselines3.common.base_class import BaseAlgorithm
    from stable_baselines3.sac.policies import Actor, SACPolicy

    policy = getattr(model, "policy", None)
    actor = getattr(model, "actor", None)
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
    standard = (type(policy) is SACPolicy and type(actor) is Actor
                and actor is getattr(policy, "actor", None)
                and getattr(getattr(model, "predict", None), "__func__", None) is BaseAlgorithm.predict
                and not any(name in vars(actor) for name in ("forward", "get_action_dist_params", "_predict"))
                and not any(name in vars(policy) for name in ("predict", "_predict")))
    # Existing assembled/BC artifacts must not become pure RL just by changing a class.
    markers = [key for key in vars(model)
               if any(word in key.lower() for word in ("placement_metadata", "demonstration", "imitation"))]
    authority = "rule_assisted_learned_actor" if rules else "learned_actor" if standard else "unreviewed_custom"
    trained = int(getattr(model, "num_timesteps", 0)) > 0 and int(getattr(model, "_n_updates", 0)) > 0
    gate = standard and trained and not markers
    return {
        "learned_policy_used": policy is not None,
        "rl_policy_used": gate,
        "policy_action_authority": authority,
        "policy_review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "policy_review": {
            "version": "action_authority_review_v1",
            "policy_class": policy_name, "actor_class": actor_name,
            "task_rule_assistance": True if rules else False if standard else None,
            "task_rules": rules, "training_metadata_markers": markers,
            "positive_sac_counters": trained,
            "final_action_gate_passed": gate,
            "training_provenance_verified": False,
            "course_approval_verified": False,
            "scope": "Architecture and saved counters only; inspect training logs and provenance separately.",
        },
    }


def require_learned_actions(model):
    report = review_policy(model)
    if not report["policy_review"]["final_action_gate_passed"]:
        raise ValueError("Final evaluation/recording requires an unassisted learned SAC actor with positive "
                         "training counters and no demonstration/assembly markers; "
                         f"got {report['policy_action_authority']}. Keep this policy in development evaluation "
                         "and review its action source; a SAC ZIP is not proof of RL-only control.")
    return report
