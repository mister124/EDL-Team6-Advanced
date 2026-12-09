"""Represent a reward-trained combination of three policies as ordinary dense ReLU layers."""

import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .teacher_skill_trials import SearchActor


LIMIT = 5.


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_skill(directory, stage):
    from .train_teacher import sha256

    directory = Path(directory)
    protocol = read_json(directory / "protocol.json")
    frozen = read_json(directory / "frozen.json")
    evidence = read_json(directory / f"{stage}_heldout.json")
    if (protocol.get("supervised_updates") != 0 or protocol.get("demonstrations") != 0
            or protocol["full_task_evaluation"] or evidence["full_task_evaluation"]
            or evidence["frozen_sha256"] != sha256(directory / "frozen.json")
            or evidence["training_steps"] != frozen["training_steps"] or frozen["training_steps"] < 1):
        raise ValueError(f"Expected a sealed reward-only {stage} practice policy")
    description = frozen.get("policy")
    if description is None and stage == "release" and len(frozen["parameters"]) == 6:
        description = {"stage": "release", "features": [], "center": [], "scale": [], "feature_clip": 3.,
                       "parent_log_gain_limit": 1.2}
    if description["stage"] != stage:
        raise ValueError(f"Expected {stage} policy")
    params = np.asarray(frozen["parameters"], dtype=float)
    if params.shape != (6 + 6 * len(description["features"]) + (6 if stage == "grasp" else 0),) or not np.isfinite(params).all():
        raise ValueError(f"Invalid {stage} policy coefficients")
    return {"directory": str(directory.resolve()), "sha256": evidence["frozen_sha256"],
            "training_steps": frozen["training_steps"], "description": description,
            "parameters": params.tolist(), "parent_manifest": protocol.get("parent_manifest"),
            "parent_sha256": protocol.get("parent_policy_sha256")}


def load_skills(records, env):
    from stable_baselines3 import SAC
    from .evaluate import check_policy_interface
    from .policy_review import require_learned_actions
    from .train_teacher import parent_checkpoint

    if set(records) != {"grasp", "carry", "release"}:
        raise ValueError("Expected grasp, carry and release practice records")
    for stage, record in records.items():
        if read_skill(record["directory"], stage) != record:
            raise ValueError(f"The registered {stage} policy changed")
    grasp = records["grasp"]
    manifest = Path(grasp["parent_manifest"])
    _, state = parent_checkpoint(manifest, env, False)
    if state["sha256"]["policy.zip"] != grasp["parent_sha256"]:
        raise ValueError("Grasp parent hash mismatch")
    parent = SAC.load(manifest.parent / "policy.zip", device="cpu")
    require_learned_actions(parent)
    check_policy_interface(parent, env)
    actors = [SearchActor(records[name]["description"], np.asarray(records[name]["parameters"]),
                          parent if name == "grasp" else None) for name in ("grasp", "carry", "release")]
    return parent, actors


def gate_logits(gate, obs):
    features = (obs - np.asarray(gate["center"])) / np.asarray(gate["scale"])
    hidden = np.maximum(0, np.asarray(gate["first_weight"]) @ features + gate["first_bias"])
    return np.asarray(gate["last_weight"]) @ hidden + gate["last_bias"]


def blend(first, second, preference):
    threshold = LIMIT * (1. - np.clip(preference, -1., 1.))
    return first + np.maximum(0., second - first - threshold) - np.maximum(0., first - second - threshold)


def combined_action(actors, gate, obs):
    means = [np.clip(np.arctanh(np.clip(actor(obs), -.999999, .999999)), -LIMIT, LIMIT) for actor in actors]
    carry, release = gate_logits(gate, obs)
    return np.tanh(blend(blend(means[0], means[1], carry), means[2], release)).astype(np.float32)


def linear(weight, bias, inputs):
    rows = np.asarray(weight, dtype=float) @ inputs
    rows[:, -1] += bias
    return rows


class DenseLayers:
    """Each row describes one affine function of the previous layer and its constant 1."""

    def __init__(self):
        self.layers = []

    def relu(self, **groups):
        matrix = np.vstack(list(groups.values()))
        self.layers.append(matrix)
        identity = np.eye(len(matrix) + 1)
        self.one = identity[-1]
        offset = 0
        outputs = {}
        for name, rows in groups.items():
            outputs[name] = identity[offset:offset + len(rows)]
            offset += len(rows)
        return outputs


def compile_layers(parent, actors, gate):
    """Fold feature normalization, learned scores and policies into Linear/ReLU/Linear."""
    layers = DenseLayers()
    x = np.eye(27)[:26]
    one = np.eye(27)[-1]
    grasp, carry, release = actors
    net = parent.actor.latent_pi
    head = parent.actor.mu
    if (len(net) != 4 or not all(type(net[i]) is nn.Linear for i in (0, 2))
            or not all(type(net[i]) is nn.ReLU for i in (1, 3)) or not isinstance(head, nn.Sequential)
            or len(head) != 2 or type(head[0]) is not nn.Linear or type(head[1]) is not nn.Hardtanh):
        raise ValueError("Expected the verified two-layer gSDE grasp parent")
    def affine(layer, inputs):
        return linear(layer.weight.detach().cpu().numpy(), layer.bias.detach().cpu().numpy(), inputs)

    def feature_rows(actor):
        return (x[actor.indices] - actor.center[:, None] * one) / actor.scale[:, None]

    z_grasp, z_carry = feature_rows(grasp), feature_rows(carry)
    z_gate = (x - np.asarray(gate["center"])[:, None] * one) / np.asarray(gate["scale"])[:, None]
    a = layers.relu(parent=affine(net[0], x), gp=z_grasp + grasp.limit * one, gn=z_grasp - grasp.limit * one,
                    cp=z_carry + carry.limit * one, cn=z_carry - carry.limit * one,
                    gate=linear(gate["first_weight"], gate["first_bias"], z_gate))
    one = layers.one
    g = linear(grasp.weight, grasp.bias, a["gp"] - a["gn"] - grasp.limit * one)
    c = linear(carry.weight, carry.bias, a["cp"] - a["cn"] - carry.limit * one)
    h = linear(gate["last_weight"], gate["last_bias"], a["gate"])
    b = layers.relu(parent=affine(net[2], a["parent"]), gp=g, gn=-g, cp=c + LIMIT * one, cn=c - LIMIT * one,
                    hp=h + one, hn=h - one)
    p = affine(head[0], b["parent"])
    one = layers.one
    c = layers.relu(pp=p - head[1].min_val * one, pn=p - head[1].max_val * one,
                    gp=b["gp"], gn=b["gn"], cp=b["cp"], cn=b["cn"], hp=b["hp"], hn=b["hn"])
    one = layers.one
    g = c["gp"] - c["gn"] + grasp.gain[:, None] * (c["pp"] - c["pn"] + head[1].min_val * one)
    d = layers.relu(gp=g + LIMIT * one, gn=g - LIMIT * one, cp=c["cp"], cn=c["cn"], hp=c["hp"], hn=c["hn"])
    one = layers.one
    g = d["gp"] - d["gn"] - LIMIT * one
    carry_mean = d["cp"] - d["cn"] - LIMIT * one
    t = LIMIT * (2. * one - d["hp"] + d["hn"])
    e = layers.relu(gp=d["gp"], gn=d["gn"], up=carry_mean - g - t[0], down=g - carry_mean - t[0],
                    t=t[1:2])
    one = layers.one
    mid = e["gp"] - e["gn"] - LIMIT * one + e["up"] - e["down"]
    r = np.clip(release.bias, -LIMIT, LIMIT)[:, None] * one
    f = layers.relu(pos=mid, neg=-mid, up=r - mid - e["t"], down=mid - r - e["t"])
    layers.layers.append(f["pos"] - f["neg"] + f["up"] - f["down"])
    return layers.layers


def install_layers(model, layers):
    hidden = list(model.actor.latent_pi)
    native = hidden[::2] + [model.actor.mu]
    if len(native) != len(layers) or any(type(layer) is not nn.ReLU for layer in hidden[1::2]):
        raise ValueError("Compiled actor architecture differs from native SAC")
    with torch.no_grad():
        for target, matrix in zip(native, layers):
            if type(target) is not nn.Linear or target.weight.shape != matrix[:, :-1].shape:
                raise ValueError("Compiled actor width differs from native SAC")
            target.weight.copy_(torch.as_tensor(matrix[:, :-1]))
            target.bias.copy_(torch.as_tensor(matrix[:, -1]))
