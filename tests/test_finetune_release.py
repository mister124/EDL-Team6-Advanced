import unittest
from unittest.mock import patch

from edl_advanced.finetune_release import ReleaseTrace, goal_met, load_student
from edl_advanced.validate_release import metrics


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.trace = ReleaseTrace()
        self.trial = dict(physical_placement=True, success=True, side_lift=True, loaded_carry=True, carried_into_goal=True)

    def sample(self, t, h, loaded=False, touching=False):
        self.trace.sample(dict(time_s=t, clearance_m=h, floor_contact=h <= 0,
                               both_jaws_loaded=loaded, robot_contact=loaded or touching),
                          dict(lifted_history=True, entire_supporting_face_in_goal=True))

    def test_drop_cannot_earn_hold_bonus(self):
        self.sample(0., .012, True)
        self.sample(.002, .012)
        self.sample(.048, 0.)
        result = self.trace.score(self.trial)
        self.assertEqual(result["release_m"], .012)
        self.assertFalse(result["soft_success"])
        self.trace = ReleaseTrace()
        self.sample(0., .0001, True)
        self.sample(.002, 0.)
        supported = self.trace.score(self.trial)
        self.assertGreaterEqual(supported["reward"] - result["reward"], 45.)

    def test_contact_chatter_then_supported(self):
        self.sample(0., .004, touching=True)
        self.sample(.002, .004, True)
        self.sample(.050, 0., True)
        self.sample(.052, 0.)
        self.assertTrue(self.trace.score(self.trial)["soft_success"])
        self.trial["success"] = False
        self.assertFalse(self.trace.score(self.trial)["soft_success"])

    def test_hard_landing_while_held(self):
        self.sample(0., .002, True)
        self.sample(.002, 0., True)
        self.sample(.004, 0.)
        self.assertFalse(self.trace.score(self.trial)["soft_success"])

    @patch("torch.cuda.is_available", return_value=False)
    def test_no_cpu_fallback(self, _):
        with self.assertRaisesRegex(RuntimeError, "CUDA required"):
            load_student(None)


    def test_regrasp_does_not_erase_drop(self):
        self.sample(0., .020, True)
        self.sample(.002, .019, touching=True)
        self.sample(.008, .018, touching=True)
        self.sample(.010, .017, True)
        self.sample(.5, 0., True)
        self.sample(.502, 0.)
        result = self.trace.score(self.trial)
        self.assertEqual(result["release_m"], .019)
        self.assertFalse(result["soft_success"])

    def test_low_release_with_fast_impact(self):
        self.sample(0., .0009, True)
        self.sample(.002, .0008)
        self.sample(.004, 0.)
        result = self.trace.score(self.trial)
        self.assertLess(result["release_m"], .001)
        self.assertGreater(result["landing_m_s"], .1)
        self.assertFalse(result["soft_success"])

    def test_missing_release_not_credited_or_averaged_as_zero(self):
        missing = {**self.trial, **self.trace.score(self.trial)}
        self.sample(0., .0001, True)
        self.sample(.002, 0.)
        placed = {**self.trial, **self.trace.score(self.trial)}
        dropped = dict(placed, release_m=.014, supported=False, soft_success=False)
        report = metrics([missing, placed, dropped])
        self.assertEqual(report["episodes"], 3)
        self.assertEqual(report["releases"], 2)
        self.assertEqual(report["low_placement"], 1)
        self.assertEqual(report["above_1mm"], 1)
        self.assertAlmostEqual(report["mean_mm"], 7.)

    def test_confirmation_requires_every_low_placement_and_preserves_side_count(self):
        good = dict(physical_placement=True, success=True, release_m=0.)
        batch = [good] * 100
        self.assertTrue(goal_met(batch, batch))
        self.assertFalse(goal_met(batch[:99], batch[:99]))
        for change in (dict(release_m=.0011), dict(release_m=None),
                       dict(physical_placement=False), dict(success=False)):
            self.assertFalse(goal_met(batch, [dict(good, **change)] + batch[1:]))
