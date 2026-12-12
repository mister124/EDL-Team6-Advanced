"""Validity of one cube's pixel observation, updated once per inference frame."""
from math import isfinite


class CubePixel:
    def __init__(self, max_age_s):
        if max_age_s is not None and (not isfinite(max_age_s) or max_age_s <= 0):
            raise ValueError("max_age_s must be finite and positive")
        self.max_age_s = max_age_s
        self._stamp = float("-inf")
        self._pixel = None

    def update_frame(self, stamp_s, pixel):
        """Use the image capture stamp. Pass None for a miss or inference failure."""
        if not isfinite(stamp_s):
            self._pixel = None
            return
        if stamp_s == self._stamp and pixel is None:
            self._pixel = None
        if stamp_s <= self._stamp:
            return
        self._stamp = stamp_s
        self._pixel = None
        if pixel is not None and len(pixel) == 2 and all(isfinite(v) for v in pixel):
            self._pixel = tuple(pixel)

    def read(self, now_s):
        """Check at each consumer tick, even when no camera callback arrives."""
        age = now_s - self._stamp
        if not isfinite(age) or age < 0 or (self.max_age_s is not None and age > self.max_age_s):
            self._pixel = None
        return self._pixel


class Week7Pixels:
    """One atomic frame update from the course detector's prediction dictionary."""

    def __init__(self, max_age_s):
        self.cubes = {name: CubePixel(max_age_s) for name in ("cube1", "cube2")}

    def update(self, stamp, detections):
        seconds = stamp.sec + stamp.nanosec * 1e-9
        for name, cube in self.cubes.items():
            detection = detections.get(name)
            cube.update_frame(seconds, detection["point"] if detection is not None else None)
