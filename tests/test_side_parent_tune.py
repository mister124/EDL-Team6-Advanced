import unittest
import numpy as np

from edl_advanced.side_parent_tune import reward_terms
from edl_advanced.task import GOAL_XY


def state(xy=None, loaded=False, floor=True):
    return dict(joint_positions=np.array([0., 0., 0., 0., 0., .6]),
                cube_xyz=np.r_[GOAL_XY if xy is None else xy, .02],
                both_jaws_loaded=loaded, floor_contact=floor)


class RewardTests(unittest.TestCase):
    def test_early_close_penalizes_request_without_rewriting_action(self):
        before = state()
        action = np.array([.1, .2, .3, .4, .5, -1.])
        saved = action.copy()
        terms = reward_terms(before, before, action, before["cube_xyz"] + .1, [-.05, .6])
        self.assertEqual(terms["early_close_request"], 1)
        np.testing.assert_array_equal(action, saved)
        self.assertEqual(reward_terms(before, before, action, before["cube_xyz"], [-.05, .6])["early_close_request"], 0)

    def test_goal_progress_is_not_penalized_by_world_direction(self):
        before = state(GOAL_XY + [.04, 0.], loaded=True)
        after = state(GOAL_XY + [.03, 0.], loaded=True)
        terms = reward_terms(before, after, np.ones(6), before["cube_xyz"], [-.05, .6])
        self.assertAlmostEqual(terms["loaded_retreat_m"], 0.)
        reverse = reward_terms(after, before, np.ones(6), before["cube_xyz"], [-.05, .6])
        self.assertAlmostEqual(reverse["loaded_retreat_m"], .01)

    def test_airborne_loss_excludes_supported_release(self):
        before = state(loaded=True, floor=False)
        action = np.ones(6)
        lost = state(loaded=False, floor=False)
        supported = state(loaded=False, floor=True)
        self.assertEqual(reward_terms(before, lost, action, before["cube_xyz"], [-.05, .6])["airborne_contact_loss"], 1)
        self.assertEqual(reward_terms(before, supported, action, before["cube_xyz"], [-.05, .6])["airborne_contact_loss"], 0)
