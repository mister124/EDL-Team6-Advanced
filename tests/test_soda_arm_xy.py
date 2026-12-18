"""Soda stationary touch measurements. All tests run without a robot."""
import unittest

import mujoco
import numpy as np

from edl_advanced.env import JOINTS
from edl_hardware.approach02_calibration import Approach02Calibration, SodaArmXY
from edl_hardware.bounded_ik import HardwareBoundedIK
from edl_hardware.cube_pose_transition import BlueCubePoseTransition, GraspPoseMismatch
from edl_hardware.held_cube_pose import HeldCubeEstimate
from edl_hardware.joint_target import preview_target


# Same fixed finger on the board at four indicated intersections, 2026-12-18.
# Rows A-C fit the rigid transform. D is the task goal and must stay held out.
TICKS = np.array([[2007, 2409, 1818, 2987, 2096, 3085],
                  [1844, 2728, 1274, 3064, 2097, 3083],
                  [2127, 2728, 1274, 3063, 2094, 3083],
                  [1993, 2813, 1222, 2843, 2033, 3085]])
BOARD_MM = np.array([[270., 0.], [330., 60.], [330., -60.], [390., 0.]])


def touch_mm(env, ticks):
    """Centroid of the lowest 0.15 mm of the rounded fixed pad mesh vertices."""
    m, d = env.model, env.data
    mujoco.mj_resetData(m, d)
    d.qpos[env.qadr] = (ticks - 2048) * np.pi / 2048
    mujoco.mj_forward(m, d)
    g = m.geom("fixed_jaw_collision_01")
    mesh = m.mesh(g.dataid[0])
    i = mesh.vertadr[0]
    vertices = m.mesh_vert[i:i + mesh.vertnum[0]]
    world = 1000 * (vertices @ d.geom_xmat[g.id].reshape(3, 3).T + d.geom_xpos[g.id])
    return world[world[:, 2] < world[:, 2].min() + .15].mean(axis=0)


class ArmXYTests(unittest.TestCase):
    def setUp(self):
        self.arm = SodaArmXY()
        self.env = HardwareBoundedIK(reward_variant="improved")
        self.addCleanup(self.env.close)

    def test_refit_three_points_and_check_independent_goal(self):
        raw = np.array([touch_mm(self.env, q) for q in TICKS])
        a, b = raw[:3, :2], BOARD_MM[:3]
        x, y = a - a.mean(0), b - b.mean(0)
        angle = np.arctan2(np.sum(x[:, 0]*y[:, 1] - x[:, 1]*y[:, 0]), np.sum(x*y))
        self.assertAlmostEqual(np.degrees(angle), self.arm.yaw_deg, delta=.02)
        c, s = np.cos(angle), np.sin(angle)
        rotation = np.array([[c, -s], [s, c]])
        np.testing.assert_allclose(b.mean(0) - rotation @ a.mean(0),
                                   np.multiply(self.arm.translation_m, 1000), atol=.1)
        shared = self.env.model
        anchor = shared.body("shoulder").pos.copy()
        self.arm.apply(self.env)
        aligned = np.array([touch_mm(self.env, q) for q in TICKS])
        self.assertIsNot(self.env.model, shared)
        np.testing.assert_array_equal(shared.body("shoulder").pos, anchor)
        np.testing.assert_allclose(self.env.data.site_xpos[self.env.base], 0., atol=1e-12)
        errors = np.linalg.norm(aligned[:, :2] - BOARD_MM, axis=1)
        self.assertAlmostEqual(np.linalg.norm(raw[3, :2] - BOARD_MM[3]), 31.85, delta=.1)
        self.assertAlmostEqual(np.mean(errors[:3]**2)**.5, 3.97, delta=.1)
        self.assertAlmostEqual(errors[3], 5.35, delta=.1)
        np.testing.assert_allclose(aligned[:, 2], raw[:, 2], atol=1e-7)
        for pt, original in zip(aligned, raw):
            np.testing.assert_allclose(self.arm.nominal_xy(pt[:2]/1000), original[:2]/1000, atol=1e-8)
        with self.assertRaisesRegex(ValueError, "unmodified"):
            self.arm.apply(self.env)

    def test_ik_uses_board_axes_and_keeps_joint_limits(self):
        env = self.env
        limits = env.bounds.copy()
        self.arm.apply(env)
        config = dict(joint_names=list(JOINTS), limit_rad=dict(zip(JOINTS, limits.tolist())))
        q = (TICKS[0] - 2048) * np.pi / 2048
        joint = dict(name=list(JOINTS), position=q.tolist())
        action = np.array([.25, -.3, .25, 0., 0., .5])
        result = preview_target(env, action, joint, config)
        self.assertTrue(result["accepted"], result)
        before = env.data.site_xpos[env.eef].copy()
        env.data.qpos[env.qadr] = result["message"]["position"]
        mujoco.mj_forward(env.model, env.data)
        delta = env.data.site_xpos[env.eef] - before
        expected = result["ik_scale"] * action[:3] * env.control["position_scale_m"]
        np.testing.assert_allclose(delta, expected, atol=.0002)
        np.testing.assert_array_equal(limits, env.bounds)
        joint["position"][0] = float(limits[0, 1] + .01)
        with self.assertRaisesRegex(ValueError, "outside"):
            preview_target(env, action, joint, config)

    def test_held_plane_residual_only_and_unmodified_camera(self):
        held = HeldCubeEstimate((-.00259878, .00414439, .00011615))
        self.addCleanup(held.close)
        joint = dict(name=list(JOINTS), position=[-.192, .212, .969, -.535, -2.006, .225])
        raw = held(joint)
        self.arm.apply(held.env)
        aligned = held(joint)
        np.testing.assert_allclose(self.arm.nominal_xy(aligned[:2]), raw[:2], atol=1e-10)
        self.assertAlmostEqual(aligned[2], raw[2])
        cal = Approach02Calibration(arm_xy=self.arm)
        board = cal.board_xy([.315, .0385])
        np.testing.assert_allclose(board, Approach02Calibration().board_xy([.315, .0385]))
        for ns in (1_000_000_000, 1_100_000_000):
            cal.sample(board[1], aligned[1], ns, ns, restart=(ns == 1_000_000_000), nominal_y=raw[1])
        self.assertTrue(cal.lock(held.rotation, ns, ns))
        self.assertLess(abs(cal.shift_m), .006)
        self.assertAlmostEqual(cal.held(aligned, held.rotation)[1], board[1])
        self.assertEqual(cal.report("held")["arm_xy"]["profile"], "soda_arm_xy_20261218")
        self.assertAlmostEqual(cal.report("held")["nominal_grasp_y_shift_m"], board[1] - raw[1])

    def test_registration_cannot_hide_original_y_limit(self):
        cal = Approach02Calibration(arm_xy=self.arm)
        for ns in (1_000_000_000, 1_100_000_000):
            cal.sample(.01, .031, ns, ns, restart=False, nominal_y=.052)
        with self.assertRaisesRegex(ValueError, "40 mm"):
            cal.lock(np.eye(3), ns, ns)
        self.assertIsNone(cal.shift_m)

    def test_unregistered_grasp_mismatch_still_stops(self):
        cal = Approach02Calibration(arm_xy=self.arm)
        track = BlueCubePoseTransition(lambda _: [.300, .046, .0125], .0125, calibration=cal)
        cube = dict(board_xy_m=[.307, .0084])
        joint = dict(name=list(JOINTS), position=[0.]*5 + [.6])
        track.update(joint, 1, cube, 1)
        joint["position"][-1] = .225
        with self.assertRaises(GraspPoseMismatch):
            track.update(joint, 2, cube, 2)
        self.assertFalse(cal.samples)


if __name__ == "__main__":
    unittest.main()
