import csv
import math
from pathlib import Path
import tempfile
import unittest

from scripts.check_cube_pose_errors import FIELDS, score


class CubePoseErrorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "pairs.csv"
        self.pair = dict(sample_id="one", location_id="p1", split="heldout", height_group="floor",
                         frame_id="base_link", stamp_s=1, ref_x_m=.3, ref_y_m=0, ref_z_m=.0125,
                         ref_yaw_rad=math.radians(1), est_x_m=.303, est_y_m=.004, est_z_m=.0105,
                         est_yaw_rad=math.radians(90), detected="true")

    def calculate(self, *rows):
        with self.path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        return score(self.path)

    def test_heldout_groups_use_mm_and_cube_symmetry_and_retain_misses(self):
        report = self.calculate(self.pair, dict(self.pair, sample_id="two", detected="false", est_x_m=""),
                                dict(self.pair, sample_id="cal", location_id="p2", split="calibration"),
                                dict(self.pair, sample_id="three", height_group="raised", ref_z_m=.1, est_z_m=.11))
        floor, raised = report["groups"]["floor"], report["groups"]["raised"]
        self.assertEqual((report["heldout_pairs"], report["excluded_calibration_rows"]), (3, 1))
        self.assertEqual(floor["detection_rate"], .5)
        for field, value in (("xy_mm", 5.), ("abs_z_mm", 2.), ("abs_yaw_deg", 1.)):
            self.assertAlmostEqual(floor["mean_error"][field], value)
        self.assertAlmostEqual(raised["mean_error"]["abs_z_mm"], 10.)

    def test_missing_samples_and_overlap_are_not_counted_as_accurate(self):
        self.assertIsNone(self.calculate()["groups"]["floor"]["mean_error"]["xy_mm"])
        with self.assertRaisesRegex(ValueError, "both calibration"):
            self.calculate(self.pair, dict(self.pair, sample_id="two", split="calibration"))
        with self.assertRaisesRegex(ValueError, "base_link"):
            self.calculate(dict(self.pair, frame_id="camera"))
        with self.assertRaisesRegex(ValueError, "finite"):
            self.calculate(dict(self.pair, est_x_m="nan"))


if __name__ == "__main__":
    unittest.main()
