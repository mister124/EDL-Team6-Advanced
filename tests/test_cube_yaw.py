import unittest

import cv2
import numpy as np

from scripts.hardware.estimate_cube_yaw import estimate


class CubeYawTests(unittest.TestCase):
    def measure(self, outline, *, edge_supported=False):
        frame = np.zeros((100, 100, 3), np.uint8)
        if outline:
            rotation = cv2.getRotationMatrix2D((50, 50), 27, 1)
            pixels = cv2.transform(np.float32(outline)[:, None, :], rotation)
            cv2.fillPoly(frame, [pixels.round().astype(np.int32)], (105, 210, 160))
        return estimate(frame, np.array([.5, .5, .9, .9]), 88, 124, np.eye(3),
                        edge_supported_yaw=edge_supported)

    def test_cut_corner_with_two_visible_edges_recovers_yaw(self):
        outline = [(20, 20), (80, 20), (80, 32), (32, 80), (20, 80)]
        self.assertIsNone(self.measure(outline))
        angle, corners = self.measure(outline, edge_supported=True)
        self.assertAlmostEqual(angle, -27, delta=1)
        self.assertEqual(corners.shape, (4, 1, 2))

    def test_empty_thin_and_unsupported_shapes_still_return_missing(self):
        for outline in ([], [(20, 20), (80, 20), (20, 80)],
                        [(38, 20), (59, 20), (59, 80), (38, 80)],
                        [(20, 20), (80, 20), (80, 32), (60, 80), (40, 80), (20, 32)]):
            with self.subTest(outline=outline):
                self.assertIsNone(self.measure(outline, edge_supported=True))

    def test_full_square_keeps_original_angle_and_overlay(self):
        outline = [(20, 20), (80, 20), (80, 80), (20, 80)]
        original, corners = self.measure(outline)
        angle, improved_corners = self.measure(outline, edge_supported=True)
        self.assertEqual(angle, original)
        np.testing.assert_array_equal(improved_corners, corners)
