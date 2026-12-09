import unittest

import numpy as np

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.env import JOINTS
from edl_hardware.bounded_ik import HardwareBoundedIK
from edl_hardware.joint_target import preview_target


class HardwareBoundedIKTests(unittest.TestCase):
    def setUp(self):
        self.baseline = BoundedControlCandidate(reward_variant="improved")
        self.bridge = HardwareBoundedIK(reward_variant="improved")
        self.addCleanup(self.baseline.close)
        self.addCleanup(self.bridge.close)
        self.driver = {"joint_names": list(JOINTS),
                       "limit_rad": dict(zip(JOINTS, self.baseline.bounds.tolist()))}

    def test_retry_recovers_field_rejection_under_existing_limits(self):
        cases = [
            ([-.1533980788, -1.7180584824, 1.2271846303, 1.4051264017, -.6320000846, .5905826033],
             [1., .3009, .136, .6431, 1., 1.]),
            ([-.1549320596, -.8360195294, 1.0768545131, 1.3713788244, -.6335340654, .5905826033],
             [1., .2228, .9007, .5696, 1., 1.]),
        ]
        for positions, action in cases:
            with self.subTest(shoulder_lift=positions[1]):
                state = {"name": list(JOINTS), "position": positions}
                previous = preview_target(self.baseline, action, state, self.driver)
                recovered = preview_target(self.bridge, action, state, self.driver)
                self.assertEqual(previous["reason"], "bounded_ik_rejected")
                self.assertTrue(recovered["accepted"])
                self.assertLessEqual(recovered["fk_error_m"], .003)
                target = np.array(recovered["message"]["position"])
                self.assertTrue(np.all(target >= self.bridge.bounds[:, 0]))
                self.assertTrue(np.all(target <= self.bridge.bounds[:, 1]))
                self.assertTrue(np.all(np.abs(target[:3] - positions[:3]) <= .18 + 1e-12))

    def test_previously_accepted_target_is_identical(self):
        state = {"name": list(JOINTS),
                 "position": [-.04141748, -1.11673801, 1.20724288, .88357293, -1.49409729, .72864087]}
        action = [1., .8789, .7331, .8203, 1., 1.]
        previous = preview_target(self.baseline, action, state, self.driver)
        self.assertTrue(previous["accepted"])
        self.assertEqual(preview_target(self.bridge, action, state, self.driver), previous)
