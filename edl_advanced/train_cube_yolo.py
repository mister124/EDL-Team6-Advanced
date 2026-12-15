"""Fine-tune YOLO11n on blue cube images, reload its weights and evaluate independent scenes and lab clips."""

from pathlib import Path
import os
import shutil

import numpy as np
from PIL import Image

from .cube_yolo_data import SPLITS, dataset
from .env import ROOT
from .side_grasp import GapLog
from .train_teacher import sha256, write_json
from scripts.run_experiment import cube_yolo_parser


BASE_SHA256 = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"
CONFIDENCE = .35
IOU = .45
IMGSZ = 416
# Manually read in the original 165x265 crops before detector inference.
# The final approach frame is heavily occluded and is only scored for availability.
ARCHIVE_BOXES = {"cube-approach": {0: (65, 217, 82, 241), 11: (65, 217, 82, 241)},
                 "term-project-retry": {0: (57, 220, 79, 247), 18: (57, 220, 79, 247), 35: (57, 220, 79, 247)}}


def box_iou(a, b):
    if a is None or b is None:
        return 0.
    a, b = np.asarray(a), np.asarray(b)
    intersection = np.maximum(0., np.minimum(a[2:], b[2:])-np.maximum(a[:2], b[:2])).prod()
    return float(intersection / ((a[2:]-a[:2]).prod() + (b[2:]-b[:2]).prod() - intersection))


def detect(model, image, homography, device=0, *, edge_supported_yaw=False):
    import cv2

    bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    result = model.predict(bgr, imgsz=IMGSZ, device=device, conf=CONFIDENCE, iou=IOU, classes=[0],
                           verbose=False)[0]
    return decode_result(result, bgr, homography, edge_supported_yaw=edge_supported_yaw)


def decode_result(result, bgr, homography, *, edge_supported_yaw=False):
    """Apply exactly the same single-box and ROI checks to batched and live YOLO results."""
    import cv2
    from scripts.hardware.estimate_cube_yaw import COLORS, estimate

    boxes = result.boxes.xyxy.cpu().numpy()
    detection = {"count": len(boxes), "bbox_xyxy": None, "confidence": None,
                 "board_xy_m": None, "yaw_rad": None, "roi_corners_uv": None}
    if len(boxes) != 1:
        return detection
    box = boxes[0]
    center = (box[:2] + box[2:]) / 2
    world = homography @ [*center, 1.]
    detection.update(bbox_xyxy=box.tolist(), confidence=float(result.boxes.conf[0]), board_xy_m=(world[:2]/world[2]).tolist())
    h, w = bgr.shape[:2]
    norm = np.r_[center, box[2:]-box[:2]] / [w, h, w, h]
    _, low, high = COLORS[0]
    shape = estimate(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV), norm, low, high, homography,
                     edge_supported_yaw=edge_supported_yaw)
    if shape is not None:
        degrees, corners = shape
        detection.update(yaw_rad=float(np.deg2rad(degrees)), roi_corners_uv=corners.reshape(4, 2).tolist())
    return detection


def record_detections(path, frames, output):
    from fractions import Fraction
    import av
    from PIL import ImageDraw

    tick = Fraction(1, 1000)
    if output.exists():
        raise FileExistsError(output)
    with Image.open(path) as source, av.open(str(output), "w") as movie:
        stream = movie.add_stream("libx264", rate=10)
        stream.width, stream.height = 2*source.width, 2*source.height+30
        stream.pix_fmt = "yuv420p"
        stream.time_base = stream.codec_context.time_base = tick
        for row in frames:
            source.seek(row["frame"])
            scene = source.convert("RGB").resize((stream.width, stream.height-30))
            canvas = Image.new("RGB", (stream.width, stream.height))
            canvas.paste(scene)
            draw = ImageDraw.Draw(canvas)
            if row["bbox_xyxy"] is not None:
                draw.rectangle([2*v for v in row["bbox_xyxy"]], outline="deepskyblue", width=2)
            corners = row["roi_corners_uv"]
            if corners:
                points = [(2*x, 2*y) for x, y in corners]
                draw.line(points+[points[0]], fill="lime", width=2)
            draw.text((6, scene.height+8), f"Lab archive  {row['display_time_s']:.2f}s   "
                      f"YOLO {row['count']}   yaw {'available' if corners else 'missing'}", fill="white")
            frame = av.VideoFrame.from_image(canvas)
            frame.pts = round(row["display_time_s"]*1000)
            frame.time_base = tick
            frame.duration = round(row["duration_s"]*1000)
            for packet in stream.encode(frame):
                movie.mux(packet)
        for packet in stream.encode():
            movie.mux(packet)
    with av.open(str(output)) as movie:
        if sum(1 for _ in movie.decode(video=0)) != len(frames):
            raise ValueError("Incomplete detector overlay recording")


def archive_clips(model, run, *, edge_supported_yaw=False):
    from scripts.check_camera_board_alignment import FIT, HELD_OUT, measure
    from edl_hardware.observation_gaps import observation_gaps

    reports = []
    for path in sorted((ROOT / "docs/coordination/media/arm-lite-20261209").glob("*.gif")):
        gaps = {key: GapLog() for key in ("position_xy", "yaw", "position_xy_and_yaw")}
        rows, t = [], 0.
        with Image.open(path) as video:
            # The arm covers this check point in frame zero of the first clip.
            # All four independent fit points are visible in both recordings.
            hidden = [(210, 60)] if path.stem == "cube-approach" else []
            calibration = measure(video.copy(), {-60: 37, 60: 112, 120: 149}, {150: 110, 210: 159, 270: 209, 330: 259},
                                  held_out=[point for point in HELD_OUT if point not in hidden])
            calibration["occluded_check_points_mm"] = hidden
            homography = np.array(calibration["pixel_to_base_plane_xy_m"])
            for index in range(video.n_frames):
                video.seek(index)
                duration = video.info["duration"] / 1000.
                data = detect(model, np.asarray(video.convert("RGB")), homography, edge_supported_yaw=edge_supported_yaw)
                manual = ARCHIVE_BOXES[path.stem].get(index)
                if manual is not None:
                    data.update(manual_reference_xyxy=manual, reference_iou=box_iou(data["bbox_xyxy"], manual))
                xy, yaw = data["board_xy_m"] is not None, data["yaw_rad"] is not None
                for log, valid in zip(gaps.values(), (xy, yaw, xy and yaw)):
                    log.sample(t, valid)
                rows.append({"frame": index, "display_time_s": t, "duration_s": duration, **data})
                t += duration
        fresh = {name: observation_gaps((r["display_time_s"] for r in rows), (r[key] is not None for r in rows), t)
                 for name, key in (("position_xy", "board_xy_m"), ("yaw", "yaw_rad"), ("position_xy_and_yaw", "yaw_rad"))}
        report = {"clip": str(path), "sha256": sha256(path), "clock": "GIF presentation times, not ROS sensor stamps",
                  "model_input": "archived fixed overhead crop only", "matched_joints": None, "cube_z": None,
                  "policy": "historical Jetson PPO, not this side-grasp SAC", "calibration_fit_points": FIT,
                  "board_calibration": calibration, "frames": rows, "frames_with_one_detection": sum(r["count"] == 1 for r in rows),
                  "frames_with_xy_yaw": sum(r["yaw_rad"] is not None for r in rows),
                  "manual_iou_checks": [{"frame": r["frame"], "iou": r["reference_iou"]} for r in rows if "reference_iou" in r],
                  "gaps": {k: v.report(t) for k, v in gaps.items()}, "between_fresh_observations": fresh}
        video_path = run / (path.stem + "_yolo.mp4")
        record_detections(path, rows, video_path)
        report.update(overlay=video_path.name, overlay_sha256=sha256(video_path))
        write_json(run / (path.stem + "_detections.json"), report)
        reports.append({k: report[k] for k in ("clip", "sha256", "frames_with_one_detection", "frames_with_xy_yaw", "manual_iou_checks", "gaps", "between_fresh_observations")}
                       | {"frames": len(rows)})
    return reports


def train(args):
    import torch
    import ultralytics
    from ultralytics import YOLO
    from .train import snapshot_sources

    if Path(args.run_name).name != args.run_name or args.run_name in ("", ".", "..") or args.epochs < 1:
        raise ValueError("Choose a new run name and a positive epoch count")
    if not torch.cuda.is_available() or sha256(args.base) != BASE_SHA256:
        raise ValueError("Expected CUDA and the official v8.3.0 YOLO11n initialization")
    torch.set_num_threads(1)
    run = ROOT / "runs" / args.run_name
    run.mkdir(exist_ok=False)
    snapshot_sources(run)
    for file in (Path(__file__), ROOT / "scripts/hardware/estimate_cube_yaw.py", ROOT / "scripts/check_camera_board_alignment.py"):
        if file.parent != Path(__file__).parent:
            shutil.copy2(file, run / file.name)
    protocol = {"model": "YOLO11n detect", "classes": {0: "blue_cube"}, "data": "MuJoCo top_view RGB",
                "splits": SPLITS, "real_frames_used_for_training": 0, "confidence": CONFIDENCE, "iou": IOU,
                "epochs": args.epochs, "imgsz": IMGSZ, "batch": 8, "gpu": torch.cuda.get_device_name(0),
                "torch": str(torch.__version__), "ultralytics": ultralytics.__version__,
                "initial_weights": str(args.base), "initial_weights_sha256": BASE_SHA256,
                "base_url": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt"}
    write_json(run / "protocol.json", protocol)
    data = dataset(run / "dataset")
    model = YOLO(str(args.base))
    model.train(data=str(data), device=0, epochs=args.epochs, imgsz=IMGSZ, batch=8, workers=0, project=str(run),
                name="fit", exist_ok=False, seed=48123, amp=False, plots=False, save=True,
                hsv_h=.012, hsv_s=.25, hsv_v=.25, mosaic=.30, close_mosaic=5, flipud=.25, fliplr=.5)
    weights = run / "fit/weights/best.pt"
    digest = sha256(weights)
    frozen = YOLO(str(weights))
    if frozen.names != {0: "blue_cube"} or frozen.task != "detect":
        raise ValueError("Reloaded YOLO class map or task differs")
    write_json(run / "frozen.json", {"weights": str(weights), "sha256": digest, "classes": frozen.names,
               "dataset_manifest_sha256": sha256(data.with_name("scenes.json")), "training_args_sha256": sha256(run/"fit/args.yaml")})
    test = frozen.val(data=str(data), split="test", imgsz=IMGSZ, batch=8, device=0, workers=0, plots=False,
                      project=str(run), name="test", save_json=False)
    metrics = {str(k): float(v) for k, v in test.results_dict.items()}
    write_json(run / "test_metrics.json", {"split": "independent synthetic scenes", "count": SPLITS["test"][1],
               "weights_sha256": digest, "metrics": metrics})
    real = archive_clips(frozen, run)
    write_json(run / "evaluation.json", {"weights_sha256": digest, "synthetic_test": metrics,
               "archived_real_clips": real, "synchronized_physical_policy_evaluation": None})
    print(f"Frozen YOLO {digest}, independent synthetic test {metrics}", flush=True)


if __name__ == "__main__":
    os.environ["YOLO_AUTOINSTALL"] = "false"
    train(cube_yolo_parser().parse_args())
