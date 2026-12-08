"""Board-plane projections from the saved 640x480 camera calibration."""
import math

import cv2
import numpy as np

from scripts.hardware.estimate_cube_yaw import COLORS, H, estimate


def observe_frame(frame, detections):
    if frame.shape[:2] != (480, 640):
        raise ValueError("calibration requires a 640x480 detection frame")
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    observations = {}
    for index, name in enumerate(("cube1", "cube2")):
        detection = detections.get(name)
        if detection is None:
            continue
        u, v = detection["point"]
        x1, y1, x2, y2 = detection["bbox"]
        if not (0 <= x1 < x2 <= 640 and 0 <= y1 < y2 <= 480 and
                0 <= u < 640 and 0 <= v < 480):
            continue
        x, y, w = H @ [u, v, 1.]
        box = np.array([(x1+x2)/1280, (y1+y2)/960, (x2-x1)/640, (y2-y1)/480])
        _, low, high = COLORS[index]
        result = estimate(hsv, box, low, high)
        observations[name] = dict(board_xy_m=[x/w, y/w], z_m=None,
                                  yaw_rad=math.radians(result[0]) if result else None)
    return observations
