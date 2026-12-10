"""Estimate square orientation in a labelled 640x480 jetsonVision frame."""
import argparse
import math
from pathlib import Path

import cv2
import numpy as np


# Saved camera's board-plane calibration; XY is in metres.
H = np.array([[-.00000417833782, -.00121259243, .517417129],
              [-.00160214212, .00000613591, .477937452],
              [.0000212317910, -.00004674665, 1.]])
COLORS = {0: ("blue", 88, 124), 1: ("yellow", 17, 38)}


def estimate(hsv, box, hue_min, hue_max, homography=H):
    height, width = hsv.shape[:2]
    cx, cy, bw, bh = box * [width, height, width, height]
    # Allow small differences between hand labels and the colour boundary.
    x, y = max(0, math.floor(cx-bw/2)-3), max(0, math.floor(cy-bh/2)-3)
    roi = hsv[y:math.ceil(cy+bh/2)+4, x:math.ceil(cx+bw/2)+4]
    mask = cv2.inRange(roi, (hue_min, 80, 45), (hue_max, 255, 255))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    outline = max(contours, key=cv2.contourArea)
    if cv2.contourArea(outline) < 45:
        return None
    points = np.float32(outline + [x, y])
    xy = cv2.perspectiveTransform(points, homography)
    rect = cv2.minAreaRect(xy)
    sides = rect[1]
    if min(sides) <= 0 or min(sides)/max(sides) < .65:
        return None
    if cv2.contourArea(xy) / (sides[0]*sides[1]) < .75:
        return None
    corners = cv2.boxPoints(rect)
    dx, dy = corners[1] - corners[0]
    angle = (math.degrees(math.atan2(dy, dx)) + 45) % 90 - 45
    pixels = cv2.perspectiveTransform(corners[:, None, :], np.linalg.inv(homography))
    return angle, np.rint(pixels).astype(np.int32)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("overlay", type=Path, help="output PNG")
    args = parser.parse_args()
    frame = cv2.imdecode(np.frombuffer(args.image.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if frame is None or frame.shape[:2] != (480, 640):
        parser.error("expected a 640x480 colour image")
    if args.overlay.suffix.lower() != ".png":
        parser.error("overlay must be a PNG path")
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    labels = np.loadtxt(args.labels, ndmin=2)
    for class_id, (name, low, high) in COLORS.items():
        rows = [row for row in labels if int(row[0]) == class_id]
        result = estimate(hsv, rows[0][1:5], low, high) if len(rows) == 1 else None
        if result is None:
            print(f"{name}: unavailable")
            continue
        angle, corners = result
        print(f"{name}: {angle:+.1f} deg")
        cv2.polylines(frame, [corners], True, (0, 255, 120), 1, cv2.LINE_AA)
        x, y = corners[:, 0].min(axis=0)
        cv2.putText(frame, f"{name} {angle:+.1f}", (max(0,x-25), max(15,y-5)),
                    cv2.FONT_HERSHEY_SIMPLEX, .43, (0, 240, 130), 1, cv2.LINE_AA)
    args.overlay.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode(".png", frame)
    if not ok:
        raise OSError("could not encode overlay")
    args.overlay.write_bytes(encoded.tobytes())


if __name__ == "__main__":
    main()
