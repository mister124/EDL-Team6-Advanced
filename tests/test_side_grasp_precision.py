from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from edl_advanced.side_grasp import PoseTrial
from edl_advanced.side_grasp_coverage import SideCoveragePractice
from edl_advanced.side_grasp_precision import SidePrecisionPractice, opposing_face_distance
from edl_advanced.task import CUBE_HALF


class SideGraspPrecisionTests(unittest.TestCase):
    def test_free_choice_of_opposing_lateral_faces_and_jaw_order(self):
        tips = np.array([[CUBE_HALF, .002, 0.], [-CUBE_HALF, -.002, 0.]])
        self.assertEqual(opposing_face_distance(tips, 2), 0.)
        self.assertEqual(opposing_face_distance(tips[::-1], 2), 0.)
        self.assertEqual(opposing_face_distance(tips[:, [1,0,2]], 2), 0.)
        self.assertGreater(opposing_face_distance(tips, 0), .01)
        self.assertGreater(opposing_face_distance(tips[[0,0]], 2), .01)

    def test_empty_training_failure_ends_after_the_actor_command(self):
        wrapper = object.__new__(SidePrecisionPractice)
        wrapper.env = SimpleNamespace(initial_pose=[.30,0.,0.])
        wrapper.start_kind = "empty"
        wrapper.trial = PoseTrial()
        wrapper.trial.bad["loaded_off_opposing_tips"] = .4
        wrapper.coverage = Mock()
        wrapper.previous_face_potential = 3.
        action = np.arange(6)
        obs = np.zeros(26)
        with patch.object(SideCoveragePractice, "step", return_value=(obs, 2., False, False, {})) as original:
            observed,reward,done,truncated,info = wrapper.step(action)
        self.assertIs(original.call_args.args[0], action)
        self.assertIs(observed, obs)
        self.assertEqual(reward, -36.)
        self.assertTrue(done)
        self.assertFalse(truncated)
        self.assertEqual(info["termination_reason"], "training_pose_violation")
        wrapper.coverage.observe.assert_called_once_with(wrapper.env.initial_pose, False)
