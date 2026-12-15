"""Supervise a compact SAC actor on actual camera inputs. Truth is only for auditing teacher labels."""
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from .distill_teacher import deterministic_mean
from .env import ROOT
from .setdown_pairs import cases, check_files, face_cases, teacher_record
from .setdown_sensor import detector_evidence
from .train_setdown import read
from .train_teacher import sha256


UPDATES = 12288
BATCH = 512


def verify_pairs(root, env, sac_seeds):
    spec = read(root / "run_config.json")
    manifest = read(root / "manifest.json")
    effective = spec["effective"]
    teachers = spec.get("face_teachers", [])
    plan = list(face_cases(effective["seed"], effective["rounds"], len(teachers)) if teachers
                else cases(effective["seed"], effective["rounds"]))
    if (manifest["config_sha256"] != sha256(root / "run_config.json")
            or manifest["cases_sha256"] != sha256(root / "cases.json")
            or read(root / "cases.json") != plan or spec["interface_signature"] != env.interface_signature
            or spec["config"] != env.config or len(plan) != len(manifest["episodes"])):
        raise ValueError("Mismatched pair collection or training protocol")
    if set(sac_seeds).intersection(case["seed"] for case in plan):
        raise ValueError("SAC and teacher episode seeds overlap")
    for case, row in zip(plan, manifest["episodes"], strict=True):
        if any(row[k] != v for k, v in case.items()):
            raise ValueError("Unexpected teacher episode or validation split")
    sources = ("setdown_pairs", "setdown_sensor", "train_cube_yolo", "cube_camera_audit",
               "cube_yolo_data", "top_camera", "teacher_pose_coverage")
    if teachers:
        # Pair snapshots store a signature, not a full policy interface. Match their
        # assets to the independently verified label teacher and check live sources.
        teacher_root = Path(spec["teacher"]).parents[2]
        if (effective["controller"] != "bounded"
                or read(root / "model_sha256.json") != read(teacher_root / "model_sha256.json")):
            raise ValueError("Pair controller or model assets differ from the teacher")
        sources += ("distill_setdown", "face_landing", "teacher_setdown", "teacher_physics",
                    "env", "observation", "reward", "task", "control_candidate", "environment_factory")
        check_files(teachers)
        if (any(spec[k] != v for k, v in teachers[0].items())
                or len({r["teacher_sha256"] for r in teachers}) != len(teachers)
                or any(teacher_record(Path(r["teacher"]), env, True) != r for r in teachers)):
            raise ValueError("Face landing label or behavior teachers differ from the collection")
    hashes = read(root / "source_sha256.json")
    for source in sources:
        key = f"edl_advanced/{source}.py"
        if sha256(ROOT / key) != hashes[key]:
            raise ValueError(f"Pair source changed: {source}")
    weights = Path(spec["camera"]["weights"])
    if (detector_evidence(weights.parents[2]) != spec["camera"]
            or sha256(Path(spec["teacher"])) != spec["checkpoint_sha256"]):
        raise ValueError("Teacher manifest or YOLO changed after collection")
    return spec, manifest


def load_data(root, manifest, teacher):
    batches = []
    for row in manifest["episodes"]:
        path = root / "episodes" / f"{row['seed']}.npz"
        if sha256(path) != row["sha256"] or sha256(path.with_suffix(".json")) != row["trace_sha256"]:
            raise ValueError("Camera pairs or detection trace changed")
        with np.load(path, allow_pickle=False) as data:
            n = row["pairs"]
            if (n <= 0 or data["camera"].shape != (n, 26) or data["truth"].shape != (n, 26)
                    or data["label"].shape != (n, 6) or data["frame"].shape != (n,)
                    or any(data[k].shape != (n,) or data[k].dtype != bool for k in ("loaded", "placed"))
                    or not np.all(np.diff(data["frame"]) > 0)
                    or data["frame"][0] < 0 or data["frame"][-1] >= row["frames"]
                    or not np.isfinite(data["truth"]).all()
                    or not np.array_equal(data["camera"][:, 19:], data["truth"][:, 19:])):
                raise ValueError("Inconsistent camera and teacher observations")
            batches.append({key: data[key] for key in ("camera", "truth", "label", "loaded", "placed")}
                           | {"check": np.full(n, row["check"], dtype=bool)})
    data = {k: torch.as_tensor(np.concatenate([b[k] for b in batches]), device=teacher.device) for k in batches[0]}
    if (len(data["camera"]) != manifest["pairs"] or data["check"].sum().item() != manifest["check_pairs"]
            or not torch.isfinite(data["camera"]).all() or data["camera"].abs().max() > 1):
        raise ValueError("Unexpected training population or invalid camera input")
    with torch.no_grad():
        # Regenerate every target on CUDA from the sealed teacher, including disturbed trajectories.
        labels = torch.cat([deterministic_mean(teacher.actor, part) for part in data.pop("truth").split(4096)])
        torch.testing.assert_close(labels, data["label"], atol=2e-5, rtol=1e-5)
        data["label"] = labels
    return data


def distill(actor, data, seed, updates=UPDATES, *, refine=False):
    camera, labels, check = data["camera"], data["label"], data["check"]
    contact = data["loaded"]
    other = ~contact & ~data["placed"]
    masks = {"all": torch.ones_like(check), "loaded": contact, "unloaded_before_hold": other}
    if any(not (mask & check).any() or not (mask & ~check).any() for mask in masks.values()):
        raise ValueError("Both fit and episode check need grasp and approach frames")
    rng = torch.Generator(device=camera.device).manual_seed(seed)
    training = {k: torch.where(mask & ~check)[0] for k, mask in masks.items()}
    layers = torch.nn.ModuleList([actor.latent_pi, actor.mu])
    # Whiten correlated pose differences using fit observations only. Fold the
    # transform into the actor so deployment still takes the original 26 floats.
    raw = camera
    fit = raw[~check].double()
    center = fit.mean(0)
    eigenvalues, basis = torch.linalg.eigh(torch.cov(fit.T))
    scale = (eigenvalues.clamp_min(0) + .015 ** 2).sqrt()
    whitening = (basis / scale) @ basis.T
    camera = ((raw.double() - center) @ whitening).float()
    first = actor.latent_pi[0]
    if refine:
        with torch.no_grad():
            first.bias.add_(first.weight.double() @ center)
            first.weight.copy_(first.weight.double() @ ((basis * scale) @ basis.T))
    optimizer = torch.optim.Adam(layers.parameters(), lr=.00035 if refine else .001, fused=camera.is_cuda)
    recent = torch.where(data["student"] & ~check)[0] if refine else None
    history = []
    best = None
    # Keep the validation population and pre-tanh targets on the training device.
    check_camera, check_labels = camera[check], labels[check]
    check_masks = {key: mask[check] for key, mask in masks.items()}
    target_logits = labels.atanh()
    if not torch.isfinite(target_logits).all():
        raise ValueError("Expected finite clipped-mean teacher targets")
    for step in range(updates + 1):
        if step % 128 == 0 or step == updates:
            with torch.no_grad():
                errors = (deterministic_mean(actor, check_camera) - check_labels).square()
                metrics = {k: errors[mask].mean().sqrt().item() for k, mask in check_masks.items()}
                score = metrics["all"] + metrics["loaded"] + metrics["unloaded_before_hold"]
                if not np.isfinite(score):
                    raise ValueError("Nonfinite imitation error")
                history.append({"step": step, "rmse": metrics, "score": score})
                if best is None or score < best["score"]:
                    best = history[-1]
                    weights = {k: v.detach().clone() for k, v in layers.state_dict().items()}
        if step == updates:
            break
        if step in (updates // 2, 5 * updates // 6):
            optimizer.param_groups[0]["lr"] *= .3
        indices = []
        for name, count in (("all", BATCH // 2), ("loaded", BATCH // 4), ("unloaded_before_hold", BATCH // 4)):
            pool = training[name]
            indices.append(pool[torch.randint(len(pool), (count,), generator=rng, device=camera.device)])
        ids = torch.cat(indices)
        if refine:
            ids[:BATCH // 4] = recent[torch.randint(len(recent), (BATCH // 4,), generator=rng, device=camera.device)]
        # Also supervise pre-clipping logits so a saturated wrong action can recover.
        logits = actor.mu[0](actor.latent_pi(camera[ids]))
        loss = F.smooth_l1_loss(logits.tanh(), labels[ids], beta=.08)
        loss += .2 * F.smooth_l1_loss(logits, target_logits[ids], beta=.15)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
    layers.load_state_dict(weights)
    if not refine and best["step"] == 0:
        raise ValueError("No camera distillation checkpoint improved the episode check")
    with torch.no_grad():
        expected = deterministic_mean(actor, check_camera)
        first.weight.copy_(first.weight.double() @ whitening)
        first.bias.sub_(first.weight.double() @ center)
        torch.testing.assert_close(deterministic_mean(actor, raw[check]), expected, atol=5e-5, rtol=5e-5)
    return {"fit_rows": len(training["all"]), "check_rows": int(check.sum().item()),
            "updates": updates, "selected": best, "history": history, "batch": BATCH,
            "selection": "lowest sum of all, loaded and unloaded-before-hold check action RMSE"}
