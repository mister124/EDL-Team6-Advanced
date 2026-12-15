"""Shared top-camera sensor for privileged pairs, SAC and closed-loop simulation."""
from pathlib import Path

import cv2
import mujoco
import numpy as np

from .cube_camera_audit import actor_observation, decode_pose, deterministic_inference
from .cube_yolo_data import SIZE, color_scene, sim_plane_homography
from .env import ROOT
from .environment_factory import make_environment
from .train_cube_yolo import CONFIDENCE, IMGSZ, IOU, decode_result
from .train_setdown import read
from .train_teacher import sha256


BLUE = (.035, .18, .76)
MAX_AGE_NS = 150_000_000
SENSOR = {"camera": "top_view", "size": list(SIZE), "imgsz": IMGSZ, "conf": CONFIDENCE, "iou": IOU,
          "classes": {"0": "blue_cube"}, "device": "cuda:0", "fp16": False, "multisamples": 0,
          "xyz": "YOLO center, board plane and finger midpoint FK",
          "yaw": "edge_supported with bounded FK propagation", "max_yaw_age_ns": MAX_AGE_NS,
          "track_confidence": .60, "max_xy_step_m": .015}
YAW_CODE = ROOT / "scripts/hardware/estimate_cube_yaw.py"


def detector_evidence(directory):
    weights = directory / "fit/weights/best.pt"
    frozen = read(directory / "frozen.json")
    test = read(directory / "test_metrics.json")
    if (sha256(weights) != frozen["sha256"] or test["weights_sha256"] != frozen["sha256"]
            or frozen["classes"] != SENSOR["classes"] or test["count"] <= 0
            or not 0 < test["metrics"]["metrics/mAP50(B)"] <= 1):
        raise ValueError("Invalid frozen YOLO weights, classes or independent detection test")
    return {"weights": str(weights), "sha256": frozen["sha256"], "test": test,
            "sensor": SENSOR, "yaw_sha256": sha256(YAW_CODE)}


class TopCamera:
    """One renderer and one CUDA detector per process. No detector fallback."""

    def __init__(self, env, evidence):
        from ultralytics import YOLO

        deterministic_inference()
        cv2.setNumThreads(1)
        weights = Path(evidence["weights"])
        if detector_evidence(weights.parents[2]) != evidence:
            raise ValueError("Camera configuration changed")
        self.detector = YOLO(str(weights))
        if self.detector.task != "detect" or self.detector.names != {0: "blue_cube"}:
            raise ValueError("Expected single-class blue_cube YOLO")
        self.fk = make_environment("bounded", config=env.config)
        self.fk.reset(seed=81123)
        fk = self.fk
        self.floor = float(fk.data.geom_xpos[fk.floor, 2] + fk.model.geom_size[fk.floor, 2])
        self.z = float(fk.data.cam_xpos[fk.model.camera("top_view").id, 2])
        self.inverse = sim_plane_homography(fk, self.floor)
        env.model.vis.quality.offsamples = 0
        self.renderer = mujoco.Renderer(env.model, width=SIZE[0], height=SIZE[1])

    def render(self, env, blue=BLUE, arm=None):
        color_scene(self.renderer, env, blue, arm)
        return cv2.cvtColor(self.renderer.render(), cv2.COLOR_RGB2BGR)

    def detect(self, images):
        results = self.detector.predict(images, imgsz=IMGSZ, conf=CONFIDENCE, iou=IOU, classes=[0],
                                        device=0, half=False, verbose=False)
        if self.detector.predictor.device.type != "cuda":
            raise RuntimeError("YOLO must run on CUDA")
        return [decode_result(result, bgr, self.inverse, edge_supported_yaw=True)
                for result, bgr in zip(results, images, strict=True)]

    def observe(self, tracker, detection, q, previous, t):
        xyz, yaw, source = decode_pose(detection, q, self.fk, self.floor, self.z)
        rot = None
        if source == "finger_midpoint_height":
            rot = self.fk.data.xmat[self.fk.model.site_bodyid[self.fk.eef]].reshape(3, 3).copy()
        used, age = tracker.update(round(t * 1e9), detection, xyz, yaw, rot)
        obs = None if used is None else actor_observation(q, xyz, used, previous, t, self.fk)
        return obs, {**detection, "xyz_m": None if xyz is None else xyz.tolist(), "xyz_source": source,
                     "used_yaw_rad": used, "yaw_age_ns": age}

    def close(self):
        self.renderer.close()
        self.fk.close()


class YawTracker:
    """Only bridge a short orientation gap with a *new*, continuous high-confidence box."""

    def __init__(self):
        self.previous = self.measurement = None

    def update(self, ns, detection, xyz, yaw, rotation):
        if xyz is None or detection["count"] != 1:
            self.previous = self.measurement = None
            return None, None
        confident = detection["confidence"] >= SENSOR["track_confidence"]
        if (not confident or self.previous is None
                or np.linalg.norm(xyz[:2] - self.previous) > SENSOR["max_xy_step_m"]):
            self.measurement = None
        self.previous = xyz[:2].copy()
        if yaw is not None:
            self.measurement = (ns, yaw, rotation) if confident else None
            return yaw, 0
        if self.measurement is None:
            return None, None
        then, angle, initial = self.measurement
        if not 0 < ns - then <= MAX_AGE_NS:
            self.measurement = None
            return None, None
        if rotation is None:
            self.measurement = (then, angle, None)
        elif initial is not None:
            change = rotation @ initial.T
            angle += float(np.arctan2(change[1, 0] - change[0, 1], change[0, 0] + change[1, 1]))
        return angle, ns - then
