import unittest

import numpy as np

from edl_hardware.approach02_calibration import Approach02Calibration
from edl_hardware.cube_pose_transition import (
    BlueCubePoseTransition, CubeTransitionWaiting, GraspPoseMismatch,
)
from edl_hardware.held_cube_pose import HeldCubeEstimate
from edl_hardware.live_policy_preview import live_record
from edl_advanced.env import JOINTS


class ExampleFK:
    def __init__(self):
        self.rotation = np.eye(3)
        self.xyz = [.294, .0641, .0125]

    def __call__(self, joint):
        return list(self.xyz)


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.cal = Approach02Calibration()
        self.fk = ExampleFK()
        self.track = BlueCubePoseTransition(self.fk, .0125, calibration=self.cal)

    def observe(self, t, angle=.225, y=.0429, *, frame=None, x=.3008):
        stamp = 10_000_000_000 + (t if frame is None else frame)*1_000_000
        joint = dict(header=dict(stamp=dict(sec=10, nanosec=t*1_000_000)),
                     name=list(JOINTS), position=[0.]*5+[angle])
        cube = dict(board_xy_m=[.540-x, -y], z_m=None, yaw_rad=.08)
        board = dict(frame_id="base_link", stamp_ns=stamp, cubes=dict(cube1=cube))
        rec, _ = live_record(joint, board, "cube1", 10_000_000_000+t*1_000_000,
                             rotate_board_camera=True, pose_transition=self.track)
        self.assertEqual(cube["board_xy_m"], [.540-x, -y])
        self.assertIsNone(cube["z_m"])
        self.assertEqual(rec["board"]["cubes"]["cube1"]["yaw_rad"], .08)
        return rec["board"]["cubes"]["cube1"]

    def start(self):
        self.observe(0, angle=.6)
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(50)

    def test_board_grid_in_mm_and_actual_final_frame(self):
        # Post-rotation legacy XY from the eight unobstructed grid intersections.
        samples = [(276.600,-52.540,270,-60), (276.663,69.424,270,60),
                   (337.188,-52.623,330,-60), (337.459,8.289,330,0),
                   (337.478,69.367,330,60), (397.665,-52.015,390,-60),
                   (397.962,8.237,390,0), (397.661,69.157,390,60)]
        for x, y, u, v in samples:
            xy = self.cal.board_xy([x/1000, y/1000])
            self.assertLess(np.linalg.norm(np.multiply(xy, 1000)-[u,v]), .5)
        cube = self.observe(0, .6, -.02003316, x=.36653644)
        np.testing.assert_allclose(cube["center_xy_m"], [.35903,-.02805], atol=.00002)

    def test_alignment_uses_median_rotates_laterally_and_releases(self):
        self.start()
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(100, y=.046)
        center = self.observe(150, y=.0429)
        self.assertEqual(self.track.phase, "held")
        self.assertAlmostEqual(center["center_xy_m"][1], self.cal.board_after[1])
        self.assertAlmostEqual(self.cal.shift_m, -.0301, delta=.0002)
        self.assertEqual(self.cal.report("held")["paired_frames"], 3)
        self.fk.xyz = [.3734, -.003, .0282]
        self.fk.rotation[:] = [[.5, -.8660254, 0], [.8660254, .5, 0], [0, 0, 1]]
        moved = self.observe(200, y=-.05)
        self.assertAlmostEqual(moved["center_xy_m"][1], -.003 + .5*self.cal.shift_m)
        self.assertEqual(moved["center_xy_m"][0], .3734)
        self.assertEqual(moved["z_m"], .0282)
        with self.assertRaisesRegex(CubeTransitionWaiting, "opening"):
            self.observe(250, .435)
        with self.assertRaisesRegex(CubeTransitionWaiting, "settle"):
            self.observe(300, .55, -.02, x=.3667)
        released = self.observe(450, .55, -.02, x=.3667)
        self.assertEqual(self.track.phase, "released")
        self.assertEqual(released["center_xy_m"], self.cal.board_after)
        self.assertIsNone(self.cal.report("released")["applied_y_shift_m"])

    def test_duplicates_stale_pairs_and_unstable_offsets_cannot_lock(self):
        self.start()
        for time, frame in [(150, 50), (300, 90)]:
            with self.assertRaisesRegex(CubeTransitionWaiting, "paired"):
                self.observe(time, frame=frame)
        self.assertIsNone(self.cal.shift_m)
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(360)
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(420, y=.055)
        self.assertEqual(self.track.phase, "on_board")

    def test_interruption_requires_new_grasp_evidence(self):
        self.start()
        self.track.observation_unavailable(10_070_000_000)
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(180, y=.052)
        self.observe(290, y=.052)
        self.assertEqual(len(self.cal.samples), 2)
        self.assertAlmostEqual(self.cal.shift_m, self.cal.board_after[1] - self.fk.xyz[1])

    def test_excessive_correction_and_original_mismatch_both_block(self):
        self.observe(0, .6)
        with self.assertRaises(GraspPoseMismatch):
            self.observe(50, y=.127)
        with self.assertRaises(CubeTransitionWaiting):
            self.observe(100, y=.025)
        with self.assertRaisesRegex(ValueError, "40 mm"):
            self.observe(210, y=.025)
        self.assertIsNone(self.cal.shift_m)
        self.assertEqual(self.track.phase, "on_board")

    def test_real_fk_interface_keeps_rotation_at_each_sample(self):
        fk = HeldCubeEstimate((-.00259878, .00414439, .00011615))
        self.addCleanup(fk.close)
        sample = dict(name=list(JOINTS), position=[-.216,.272,1.019,-.709,-1.923,.225])
        xyz = fk(sample)
        initial = fk.rotation
        np.testing.assert_allclose(initial.T @ initial, np.eye(3), atol=1e-9)
        self.assertGreater(xyz[1], .060)
        sample["position"][4] += .3
        fk(sample)
        self.assertGreater(np.linalg.norm(fk.rotation - initial), .2)

    def test_lab_log_inputs_stay_within_correction_range(self):
        # The two positions in each run are asynchronous. These are scale
        # checks only, never extra live samples for the two-frame lock.
        for x, y, first_held_y in [(322.44,.92,25.12), (305.24,40.01,54.84),
                                   (295.72,-13.90,13.60), (300.77,42.93,64.08)]:
            corrected_y = self.cal.board_xy([x/1000, y/1000])[1]
            self.assertTrue(-.040 < corrected_y-first_held_y/1000 < -.020)


if __name__ == "__main__":
    unittest.main()
