import unittest

from edl_hardware.live_policy_preview import live_record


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

    def test_stalled_camera_and_missing_cube_are_rejected(self):
        self.joints["header"]["stamp"]["nanosec"] = 300_000_000
        with self.assertRaisesRegex(ValueError, "camera.*stale"):
            live_record(self.joints, self.board, "cube1", 10_300_000_000, 0.00765)
        self.board["stamp_ns"] = 10_300_000_000
        self.board["cubes"]["cube1"] = None
        with self.assertRaisesRegex(ValueError, "yaw unavailable"):
            live_record(self.joints, self.board, "cube1", 10_300_000_000, 0.00765)
