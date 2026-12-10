import unittest

import numpy as np

from edl_advanced.side_grasp import GapLog, PoseTrial, SideGeometry
from edl_advanced.teacher_physics import TeacherTrainingPhysics


def good_frame(**changes):
    return {"tiles": 25, "corners": 4, "edge": True, "visible": True, "offset_m": .065,
            "both": True, "opposing_tips": True, "airborne": True, "over_goal": False, **changes}


class SideGraspTests(unittest.TestCase):
    def trial(self, bad=None):
        trial = PoseTrial()
        trial.sample(0., good_frame(both=False, opposing_tips=False, airborne=False), np.array([.3, 0.]),
                     placement=False, floor_contact=True)
        trial.sample(.5, good_frame(), np.array([.3, 0.]), placement=False, floor_contact=False)
        trial.sample(.55, bad or good_frame(), np.array([.34, 0.]), placement=False, floor_contact=False)
        trial.sample(.6, good_frame(over_goal=True), np.array([.39, 0.]), placement=False, floor_contact=False)
        trial.sample(.65, good_frame(both=False, opposing_tips=False, airborne=False, over_goal=True),
                     np.array([.39, 0.]), placement=True, floor_contact=True)
        return trial

    def test_physical_success_and_complete_loaded_side_transport_required(self):
        trial = self.trial()
        self.assertTrue(trial.report({"elapsed_s": 2.65, "is_success": True})["success"])
        self.assertFalse(trial.report({"elapsed_s": 2.60, "is_success": False})["success"])
        for frame in (good_frame(visible=False), good_frame(offset_m=.009), good_frame(opposing_tips=False),
                      good_frame(both=False, opposing_tips=False)):
            self.assertFalse(self.trial(frame).report({"elapsed_s": 2.65, "is_success": True})["success"])

    def test_gap_log_keeps_leading_trailing_and_exact_threshold(self):
        gaps = GapLog()
        for t, valid in [(0., False), (.25, True), (.35, False), (.55, True), (.65, False)]:
            gaps.sample(t, valid)
        result = gaps.report(.95)
        self.assertEqual([r["duration_s"] for r in result["intervals_ge_250ms"]], [.25, .30])
        self.assertEqual(result["longest_s"], .30)
        with self.assertRaises(ValueError):
            gaps.sample(.12, True)

    def test_world_fixed_camera_rays_are_observational(self):
        with TeacherTrainingPhysics() as env:
            env.reset(seed=864012)
            q, ctrl = env.data.qpos.copy(), env.data.ctrl.copy()
            measure = SideGeometry(env)
            frame = measure.measure(env._state())
            self.assertTrue(frame["visible"])
            self.assertFalse(frame["both"])
            self.assertTrue(np.array_equal(q, env.data.qpos))
            self.assertTrue(np.array_equal(ctrl, env.data.ctrl))


if __name__ == "__main__":
    unittest.main()
