import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from edl_advanced.side_grasp_sensor_pair import metrics, wait_for_teacher


class SideGraspSensorPairTests(unittest.TestCase):
    def test_earliest_freeze_selects_teacher_before_any_holdout_file(self):
        with TemporaryDirectory() as directory:
            roots = [Path(directory)/name for name in ("full", "stages", "dwell")]
            for i, root in enumerate(roots):
                root.mkdir()
                if i < 2:
                    marker = root/"teacher_frozen.json"
                    marker.write_text(json.dumps({"policy_sha256": root.name}), encoding="utf-8")
                    os.utime(marker, (1000-i, 1000-i))
            campaign, evidence = wait_for_teacher(roots)
            self.assertEqual((campaign, evidence["policy_sha256"]), (roots[1], "stages"))

    def test_gap_summary_preserves_seed_order_and_censored_interval(self):
        gap = {"start_s": .5, "end_s": .75, "duration_s": .25}
        rows = [{"seed": 10, "success": False, "gap_right_censored_at_stop": True,
                 "between_fresh_observations": {"position_xyz_and_yaw": {"longest_s": .25, "intervals_ge_250ms": [gap]}}}]
        result = metrics(rows, [10])
        self.assertEqual(result["intervals_ge_250ms"], [{"seed": 10, **gap}])
        self.assertEqual(result["gaps_right_censored_at_stop"], 1)
        with self.assertRaises(ValueError):
            metrics(rows, [11])


if __name__ == "__main__":
    unittest.main()
