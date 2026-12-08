import unittest
from types import SimpleNamespace

from edl_hardware.camera_observation import CubePixel, Week7Pixels


class CameraObservationTest(unittest.TestCase):
    def test_week7_frame_with_partial_detection_and_failure(self):
        pixels = Week7Pixels(0.25)
        stamp = SimpleNamespace(sec=7, nanosec=100000000)
        pixels.update(stamp, {"cube1": {"point": (23, 42)}, "tip": {"point": (8, 9)}})
        self.assertEqual(pixels.cubes["cube1"].read(7.2), (23, 42))
        self.assertIsNone(pixels.cubes["cube2"].read(7.2))
        pixels.update(stamp, {})
        self.assertIsNone(pixels.cubes["cube1"].read(7.2))

    def setUp(self):
        self.cube = CubePixel(max_age_s=0.25)

    def test_miss_clears_until_newer_detection(self):
        self.assertIsNone(self.cube.read(1))
        self.cube.update_frame(1, (120, 90))
        self.assertEqual(self.cube.read(1.05), (120, 90))
        self.cube.update_frame(1.1, None)
        self.cube.update_frame(1.05, (120, 90))
        self.assertIsNone(self.cube.read(1.12))
        self.cube.update_frame(1.2, (125, 91))
        self.assertEqual(self.cube.read(1.21), (125, 91))

    def test_silence_expires_at_consumer_without_new_frame(self):
        self.cube.update_frame(2, (30, 40))
        self.assertEqual(self.cube.read(2.25), (30, 40))
        self.assertIsNone(self.cube.read(2.251))
        self.cube.update_frame(2, (30, 40))
        self.assertIsNone(self.cube.read(2.3))
        self.cube.update_frame(2.31, (32, 41))
        self.assertEqual(self.cube.read(2.32), (32, 41))
