from copy import deepcopy
import unittest

import numpy as np

from edl_hardware.held_cube_pose import HeldCubeEstimate
from edl_hardware.live_policy_preview import live_record
from edl_hardware.policy_input import demo_record


class HeldCubePreviewTests(unittest.TestCase):
    def setUp(self):
        self.record = demo_record()
        self.joint = self.record["joint_state"]
        self.joint["position"][self.joint["name"].index("gripper")] = 0.2255
        cube = self.record["board"]["cubes"]["cube1"]
        cube["board_xy_m"] = cube.pop("center_xy_m")
        cube["z_m"] = None
        self.estimate = HeldCubeEstimate()
        self.addCleanup(self.estimate.close)

    def sample(self, joint):
        return live_record(joint, self.record["board"], "cube1", 100_000_000_000,
                           held_cube=self.estimate)

    def test_height_follows_joints_without_mutating_camera_frame(self):
        first, source = self.sample(self.joint)
        moved = deepcopy(self.joint)
        moved["position"][moved["name"].index("shoulder_lift")] += .1
        second, _ = self.sample(moved)
        self.assertEqual(source, "held_cube_fk_estimate")
        original = self.record["board"]["cubes"]["cube1"]
        before = first["board"]["cubes"]["cube1"]
        after = second["board"]["cubes"]["cube1"]
        self.assertIsNone(original["z_m"])
        self.assertEqual(before["yaw_rad"], original["yaw_rad"])
        self.assertGreater(abs(after["z_m"] - before["z_m"]), .001)

    def test_local_offset_rotates_with_wrist(self):
        estimate = HeldCubeEstimate((0., .02, 0.))
        self.addCleanup(estimate.close)
        turned = deepcopy(self.joint)
        turned["position"][turned["name"].index("wrist_roll")] += .5
        before = np.subtract(estimate(self.joint), self.estimate(self.joint))
        after = np.subtract(estimate(turned), self.estimate(turned))
        self.assertAlmostEqual(np.linalg.norm(before), .02)
        self.assertAlmostEqual(np.linalg.norm(after), .02)
        self.assertGreater(np.linalg.norm(before - after), .001)

    def test_open_empty_and_lost_camera_do_not_produce_estimates(self):
        index = self.joint["name"].index("gripper")
        for value in (.793, .0138):
            with self.subTest(gripper=value):
                moved = deepcopy(self.joint)
                moved["position"][index] = value
                with self.assertRaisesRegex(ValueError, "outside the held"):
                    self.sample(moved)
        self.record["board"]["cubes"]["cube1"] = None
        with self.assertRaisesRegex(ValueError, "selected cube or yaw unavailable"):
            self.sample(self.joint)
