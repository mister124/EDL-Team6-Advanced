"""Gate the 7th-week detector's pixel and detected topics before use."""

import math


class PixelDetectionGate:
    """Keep only a recent, in-frame pixel while the detector reports a hit.

    Call ``set_detected`` for each /detected Bool and ``set_pixel`` for each
    /pixel PointStamped. ``arrived_at_s`` and ``now_s`` must use the same
    monotonic clock. This class does not infer base_link XYZ or cube yaw.
    """

    def __init__(self, width=640, height=480, max_age_s=0.25):
        if isinstance(width, bool) or not isinstance(width, int) or width <= 0:
            raise ValueError("width must be a positive integer")
        if isinstance(height, bool) or not isinstance(height, int) or height <= 0:
            raise ValueError("height must be a positive integer")
        if not math.isfinite(max_age_s) or max_age_s <= 0:
            raise ValueError("max_age_s must be positive and finite")
        self.width = width
        self.height = height
        self.max_age_s = float(max_age_s)
        self._detected = False
        self._pixel = None
        self._arrived_at_s = None

    def set_detected(self, detected):
        if not isinstance(detected, bool):
            raise ValueError("detected must be a bool")
        self._detected = detected
        if not detected:
            self._pixel = None
            self._arrived_at_s = None

    def set_pixel(self, u, v, frame_id, arrived_at_s):
        if frame_id != "top_camera_pixel":
            raise ValueError("pixel frame must be top_camera_pixel")
        try:
            u, v, arrived_at_s = float(u), float(v), float(arrived_at_s)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("pixel and arrival time must be finite numbers") from exc
        if not all(math.isfinite(value) for value in (u, v, arrived_at_s)):
            raise ValueError("pixel and arrival time must be finite numbers")
        if not (0 <= u < self.width and 0 <= v < self.height):
            raise ValueError("pixel is outside the configured image")
        self._pixel = (u, v)
        self._arrived_at_s = arrived_at_s

    def current(self, now_s):
        """Return (u, v); reject missing, lost, future, or stale observations."""
        if not self._detected or self._pixel is None:
            raise ValueError("cube is not currently detected with a pixel")
        try:
            now_s = float(now_s)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("now_s must be finite") from exc
        if not math.isfinite(now_s):
            raise ValueError("now_s must be finite")
        age = now_s - self._arrived_at_s
        if age < 0 or age > self.max_age_s:
            raise ValueError("cube pixel is future-dated or stale")
        return self._pixel
