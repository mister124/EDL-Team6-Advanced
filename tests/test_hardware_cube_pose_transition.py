from copy import deepcopy
import json
import unittest

from edl_hardware.cube_pose_transition import BlueCubePoseTransition, CubePosePending
from edl_hardware.live_policy_preview import ObservationUnavailable, check_transition_start, live_record
from edl_hardware.policy_input import demo_record


class CubePoseTransitionTests(unittest.TestCase):
    def setUp(self):
        self.record = demo_record()
        self.cube = self.record["board"]["cubes"]["cube1"]
        self.xy = self.cube.pop("center_xy_m")
        self.floor_z = self.cube["z_m"]
        self.cube.update(board_xy_m=self.xy, z_m=None)
        self.held_z = self.floor_z
        self.tracker = BlueCubePoseTransition(lambda _: [*self.xy, self.held_z], self.floor_z, observation_max_gap_ns=250_000_000)

    def sample(self, angle, time_ms, *, joint_time_ms=None):
        joint = deepcopy(self.record["joint_state"])
        position = joint["name"].index("gripper")
        joint["position"][position] = angle
        if joint_time_ms is None:
            joint_time_ms = time_ms
        joint["header"]["stamp"]["nanosec"] = joint_time_ms * 1_000_000
        board = deepcopy(self.record["board"])
        now = 100_000_000_000 + time_ms * 1_000_000
        board["stamp_ns"] = now
        return live_record(joint, board, "cube1", now, pose_transition=self.tracker)

    def grasp(self):
        _, source = self.sample(.6, 0)
        self.assertEqual(source, "board_before_grasp_estimate")
        with self.assertRaisesRegex(CubePosePending, "stable grasp"):
            self.sample(.2255, 50)
        _, source = self.sample(.2255, 150)
        self.assertEqual(source, "held_cube_fk_estimate")

    def test_board_held_release_and_stability(self):
        self.grasp()
        self.held_z = self.floor_z + .12
        record, source = self.sample(.2255, 200)
        self.assertEqual(source, "held_cube_fk_estimate")
        self.assertAlmostEqual(record["board"]["cubes"]["cube1"]["z_m"], self.held_z)
        self.held_z = self.floor_z + .02
        self.sample(.2255, 250)
        with self.assertRaisesRegex(CubePosePending, "settle"):
            self.sample(.56, 300)
        self.cube["board_xy_m"] = [self.xy[0] + .02, self.xy[1]]
        with self.assertRaisesRegex(CubePosePending, "settle"):
            self.sample(.56, 450)
        record, source = self.sample(.57, 600)
        self.assertEqual(source, "board_after_release_estimate")
        self.assertAlmostEqual(record["board"]["cubes"]["cube1"]["z_m"], self.floor_z)
        self.assertIsNone(self.cube["z_m"])

    def test_target_trial_start_rejects_already_held_and_outside_pose(self):
        record, _ = self.sample(.6, 0)
        record["board"]["cubes"]["cube1"]["center_xy_m"] = [.30, 0.]
        check_transition_start(record, "on_board")
        with self.assertRaisesRegex(ValueError, "gripper open"):
            check_transition_start(record, "held")
        record["board"]["cubes"]["cube1"]["center_xy_m"] = [.19, 0.]
        with self.assertRaisesRegex(ValueError, "starting region"):
            check_transition_start(record, "on_board")

    def test_duplicate_joint_sample_does_not_confirm_grasp(self):
        self.sample(.61, 0)
        with self.assertRaisesRegex(CubePosePending, "stable grasp"):
            self.sample(.2255, 30)
        with self.assertRaisesRegex(CubePosePending, "stable grasp"):
            self.sample(.2255, 150, joint_time_ms=30)

    def test_grasp_mismatch_diagnostics_preserve_halt(self):
        self.sample(.6, 0)
        for dx, dz in ((.061, 0.), (0., -.051), (.070, .060)):
            with self.subTest(dx=dx, dz=dz):
                self.tracker.estimate_held = lambda _: [self.xy[0] + dx, self.xy[1], self.floor_z + dz]
                with self.assertRaisesRegex(CubePosePending, "grasp angle observed away") as error:
                    self.sample(.225, 50, joint_time_ms=40)
                check = json.loads(json.dumps(error.exception.diagnostics, allow_nan=False))
                self.assertEqual(check["xy_exceeded"], dx > .06)
                self.assertEqual(check["z_exceeded"], abs(dz) > .05)
                self.assertAlmostEqual(check["xy_gap_mm"], 1000 * dx)
                self.assertAlmostEqual(check["z_delta_mm"], 1000 * dz)
                self.assertEqual(check["joint_minus_frame_ms"], -10.)
                self.assertEqual(self.tracker.phase, "on_board")
                self.assertIsNone(self.tracker.grasp_since)

    def test_closing_motion_through_the_grasp_window_is_not_confirmation(self):
        self.sample(.61, 0)
        for time_ms, angle in ((50, .246), (100, .232), (150, .217)):
            with self.assertRaisesRegex(CubePosePending, "stable grasp"):
                self.sample(angle, time_ms)

    def test_empty_close_and_camera_gap_latch_loss(self):
        for loss in ("empty", "camera"):
            with self.subTest(loss=loss):
                self.setUp()
                self.grasp()
                if loss == "empty":
                    with self.assertRaisesRegex(CubePosePending, "closed without the cube"):
                        self.sample(.0138, 200)
                else:
                    self.tracker.observation_lost()
                with self.assertRaisesRegex(CubePosePending, "restart"):
                    self.sample(.2255, 250)

    def test_short_camera_gap_pauses_output_and_allows_release(self):
        self.grasp()
        cube = deepcopy(self.cube)
        self.record["board"]["cubes"]["cube1"] = None
        with self.assertRaisesRegex(ObservationUnavailable, "cube or yaw unavailable"):
            self.sample(.38, 205)
        self.tracker.observation_unavailable(100_205_000_000)
        self.assertEqual(self.tracker.phase, "held")
        self.record["board"]["cubes"]["cube1"] = cube
        with self.assertRaisesRegex(CubePosePending, "settle"):
            self.sample(.56, 260)
        _, source = self.sample(.57, 420)
        self.assertEqual(source, "board_after_release_estimate")

    def test_prolonged_gap_cannot_resume_with_a_new_frame(self):
        self.grasp()
        self.tracker.observation_unavailable(100_300_000_000)
        with self.assertRaisesRegex(CubePosePending, "restart"):
            self.sample(.58, 401)

    def test_opening_in_air_does_not_create_a_floor_pose(self):
        self.grasp()
        self.held_z = self.floor_z + .12
        self.sample(.2255, 200)
        with self.assertRaisesRegex(CubePosePending, "landing is unknown"):
            self.sample(.55, 300)
