import unittest

from edl_hardware.live_policy_preview import ObservationBuffer, live_record


class LivePreviewInputTests(unittest.TestCase):
    def setUp(self):
        self.joints = {"header": {"stamp": {"sec": 10, "nanosec": 0}}}
        self.cube = {"board_xy_m": [0.28, 0.04], "z_m": None, "yaw_rad": 0.78}
        self.board = {"frame_id": "base_link", "stamp_ns": 10_000_000_000,
                      "cubes": {"cube1": self.cube}}

    def test_floor_assumption_requires_opt_in_and_preserves_observation(self):
        with self.assertRaisesRegex(ValueError, "XY or Z"):
            live_record(self.joints, self.board, "cube1", 10_100_000_000)
        record, source = live_record(self.joints, self.board, "cube1", 10_100_000_000, 0.00765)
        self.assertEqual(source, "stationary_floor_assumption")
        self.assertEqual(record["board"]["cubes"]["cube1"]["center_xy_m"], [0.28, 0.04])
        self.assertEqual(record["board"]["cubes"]["cube1"]["z_m"], 0.00765)
        self.assertEqual(record["previous_action"], [0.0] * 6)
        self.assertIsNone(self.cube["z_m"])

    def test_reversed_camera_projects_both_axes_around_the_red_reference(self):
        self.cube["board_xy_m"] = [.347, .012]
        record, _ = live_record(self.joints, self.board, "cube1", 10_100_000_000,
                                .00765, rotate_board_camera=True)
        result = record["board"]["cubes"]["cube1"]
        self.assertAlmostEqual(result["center_xy_m"][0], .193)
        self.assertAlmostEqual(result["center_xy_m"][1], -.012)
        self.assertEqual(result["yaw_rad"], self.cube["yaw_rad"])
        self.assertEqual(self.cube["board_xy_m"], [.347, .012])

    def test_stalled_camera_and_missing_cube_are_rejected(self):
        self.joints["header"]["stamp"]["nanosec"] = 300_000_000
        with self.assertRaisesRegex(ValueError, "camera.*stale"):
            live_record(self.joints, self.board, "cube1", 10_300_000_000, 0.00765, max_age_ns=250_000_000)
        self.board["stamp_ns"] = 10_300_000_000
        self.board["cubes"]["cube1"] = None
        with self.assertRaisesRegex(ValueError, "yaw unavailable"):
            live_record(self.joints, self.board, "cube1", 10_300_000_000, 0.00765, max_age_ns=250_000_000)


class ObservationBufferTests(unittest.TestCase):
    def test_uses_latest_mature_sample_with_newer_samples_still_in_future(self):
        buffer = ObservationBuffer(future_tolerance_ns=250_000_000)
        now = 10_000_000_000
        buffer.add(now + 90_000_000, "first", now)
        buffer.add(now + 140_000_000, "second", now + 50_000_000)
        self.assertIsNone(buffer.current(now + 80_000_000))
        self.assertEqual(buffer.current(now + 100_000_000), "first")
        self.assertEqual(buffer.current(now + 150_000_000), "second")

    def test_invalid_or_far_future_stamp_invalidates_cached_data(self):
        now = 10_000_000_000
        for stamp in (None, now + 250_000_001):
            with self.subTest(stamp=stamp):
                buffer = ObservationBuffer(future_tolerance_ns=250_000_000)
                buffer.add(now, "valid", now)
                buffer.add(stamp, "invalid", now)
                self.assertIsNone(buffer.current(now + 300_000_000))
