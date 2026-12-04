import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from edl_advanced.environment_factory import make_environment
from scripts.check_policy_grasp_stages import EpisodeMeasurements, MeasuredBoundedEnv, save_new


class GraspStageTests(unittest.TestCase):
    def test_short_contacts_gaps_and_first_lift_use_physics_time(self):
        measured = EpisodeMeasurements()
        for tick in range(1, 51):
            measured.physics_sample(tick, 3 <= tick <= 10 or 24 <= tick <= 26,
                                    tick >= 25, tick * .002)
        report = measured.report(.002)
        self.assertEqual(report["bilateral_intervals_physics_steps"], [[3, 10], [24, 26]])
        self.assertEqual(report["longest_bilateral_ms"], 16)
        self.assertEqual(report["total_bilateral_ms"], 22)
        self.assertEqual(report["first_lift_s"], .05)

    def test_closing_displacement_includes_stationary_hand_and_excludes_missing(self):
        m = EpisodeMeasurements()
        m.control_sample(.5, .49, .48, .015, np.ones(3), False)  # tiny requested change
        m.control_sample(.5, .1, .51, .015, np.ones(3), False)   # jaw actually opened
        m.control_sample(.5, .1, .45, .026, np.array([.003, .004, 0]), True)
        self.assertIsNone(m.report(.002)["median_near_closing_displacement_mm"])
        m.control_sample(.5, .1, .45, .025, np.zeros(3), False)
        result = m.report(.002)
        self.assertEqual(result["near_closing_steps"], 1)
        self.assertEqual(result["median_near_closing_displacement_mm"], 0)
        self.assertEqual(result["median_closing_displacement_mm"], 2.5)
        self.assertEqual(result["ik_rejections"], 1)

    def test_passive_measurement_preserves_bounded_transitions_across_reset(self):
        measured, original = MeasuredBoundedEnv(), make_environment("bounded")
        self.addCleanup(measured.close)
        self.addCleanup(original.close)
        for seed in (20009, 20001):
            x, _ = measured.reset(seed=seed)
            y, _ = original.reset(seed=seed)
            np.testing.assert_array_equal(x, y)
            self.assertEqual(measured.measurements.control_steps, 0)
            for action in np.random.default_rng(seed).uniform(-1, 1, (5, 6)).astype(np.float32):
                x, reward, stop, limit, info = measured.step(action)
                y, expected_reward, expected_stop, expected_limit, expected = original.step(action)
                np.testing.assert_array_equal(x, y)
                np.testing.assert_array_equal(measured.data.qpos, original.data.qpos)
                self.assertEqual((reward, stop, limit, info), (expected_reward, expected_stop, expected_limit, expected))

    def test_assistance_uses_one_timed_anchor_and_returns_all_actions(self):
        env = MeasuredBoundedEnv(steady_close=True)
        self.addCleanup(env.close)
        env.reset(seed=20009)
        xyz = env.data.site_xpos[env.eef].copy()
        action = np.array([.8, -.5, .7, .3, -.8, -1], dtype=np.float32)
        self.assertIs(env._with_steady_close(action, xyz, .026, .6), action)
        self.assertIsNone(env.hold_start_s)
        open_action = action.copy()
        open_action[-1] = 1
        self.assertIs(env._with_steady_close(open_action, xyz, .025, .6), open_action)
        original_action = action.copy()
        first = env._with_steady_close(action, xyz, .025, .6)
        np.testing.assert_array_equal(action, original_action)
        np.testing.assert_array_equal(first[:5], np.zeros(5))
        self.assertAlmostEqual(env._requested_grip(first), 0, places=6)
        for index in range(1, 20):
            env.data.time = index * .05
            correction = env._with_steady_close(open_action, xyz + [.004, 0, 0], .031, .5)
            self.assertAlmostEqual(correction[0], -.5)
        for time_s in (1., 1.05, 2.):
            env.data.time = time_s
            self.assertIs(env._with_steady_close(action, xyz, .02, .6), action)
        self.assertEqual(env.assisted_steps, 20)
        env.reset(seed=20009)
        self.assertIsNone(env.hold_start_s)
        self.assertEqual(env.assisted_steps, 0)

    def test_completed_evidence_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            save_new(path, {"one": 1})
            with self.assertRaises(FileExistsError):
                save_new(path, {"two": 2})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"one": 1})


if __name__ == "__main__":
    unittest.main()
