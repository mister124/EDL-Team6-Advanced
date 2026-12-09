"""Collect actual arrivals of a frozen, reward-trained carry policy for further reward-only practice."""

import pickle

import numpy as np

from .teacher_actor_network import read_skill
from .teacher_revisit import capture_physics
from .teacher_skill_trials import SearchActor, carry_seeds, carry_trial
from .train_teacher import sha256


def build_bank(env, directory, batches):
    record = read_skill(directory, "carry")
    actor = SearchActor(record["description"], np.asarray(record["parameters"]))
    bank, selected = {}, {}
    steps = 0
    for split, start, count in batches:
        chosen = []
        for seed in carry_seeds(env, start, 3 * count):
            snapshots = {}
            def observe(raw, raised, distance, ready_steps):
                if raised and .014 < distance < .035 and "approach" not in snapshots:
                    snapshots["approach"] = capture_physics(raw)
                if ready_steps >= 4:
                    snapshots["ready"] = capture_physics(raw)
            trial = carry_trial(env, actor, seed, dwell=True, observe=observe)
            steps += trial["steps"]
            if "ready" in snapshots:
                bank[seed] = snapshots
                chosen.append(seed)
                if len(chosen) == count:
                    break
        if len(chosen) != count:
            raise ValueError(f"Insufficient true carry arrivals for the {split} split")
        selected[split] = chosen
    return bank, selected, {"carry_frozen": record["sha256"], "carry_directory": record["directory"],
                            "arrival_collection_control_steps": steps}


def load_bank(path, expected):
    if sha256(path) != expected:
        raise ValueError("Post-carry physics bank hash mismatch")
    with path.open("rb") as stream:
        return pickle.load(stream)
