"""Offline checks of the detector input gate; no ROS or motor access."""

import math
import unittest

from edl_hardware.vision_gate import PixelDetectionGate


class PixelDetectionGateTests(unittest.TestCase):
    def test_recent_pixel_is_available(self):
        gate = PixelDetectionGate()
        gate.set_detected(True)
        # A labeled cube1 box center from the local 640x480 vision dataset.
        gate.set_pixel(0.44322917 * 640, 0.42546296 * 480,
                       "top_camera_pixel", 10.0)
        self.assertAlmostEqual(gate.current(10.1)[0], 283.6666688)

    def test_detection_loss_discards_previous_pixel(self):
        gate = PixelDetectionGate()
        gate.set_detected(True)
        gate.set_pixel(300, 200, "top_camera_pixel", 10.0)
        gate.set_detected(False)
        gate.set_detected(True)
        with self.assertRaises(ValueError):
            gate.current(10.1)

    def test_stale_or_future_pixel_is_rejected(self):
        gate = PixelDetectionGate(max_age_s=0.25)
        gate.set_detected(True)
        gate.set_pixel(300, 200, "top_camera_pixel", 10.0)
        for now in (9.9, 10.251):
            with self.subTest(now=now), self.assertRaises(ValueError):
                gate.current(now)

    def test_wrong_frame_or_out_of_image_pixel_is_rejected(self):
        gate = PixelDetectionGate()
        for u, v, frame in ((640, 20, "top_camera_pixel"),
                            (20, math.nan, "top_camera_pixel"),
                            (20, 20, "base_link")):
            with self.subTest(u=u, v=v, frame=frame), self.assertRaises(ValueError):
                gate.set_pixel(u, v, frame, 10.0)


if __name__ == "__main__":
    unittest.main()
