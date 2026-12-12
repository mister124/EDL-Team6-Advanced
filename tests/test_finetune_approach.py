import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced.finetune_approach import ApproachEnv, approach_cost, setup
from edl_advanced.finetune_release import PlacementEnv


class TestApproach(unittest.TestCase):
    def test_penalty_distinguishes_command_and_motion(self):
        self.assertEqual(approach_cost(False, False, .60, .55), 0.)
        self.assertGreater(approach_cost(False, True, .20, .55), 0.)
        self.assertGreater(approach_cost(True, False, .55, .23), 0.)

    def test_geometry_only_affects_scoring(self):
        env = ApproachEnv()
        base = PlacementEnv()
        self.addCleanup(env.close)
        self.addCleanup(base.close)
        for e in (env, base):
            e.reset(options={"cube_pose": [.32, .05, 0.]})
        self.assertTrue(env.far(env._state()))
        action = np.zeros(6, dtype=np.float32)
        action[5] = -.20
        np.testing.assert_allclose(env._command(action), base._command(action))
        self.assertTrue(env.early_target)
        self.assertFalse(env.early)
        env.reset(seed=2)
        self.assertFalse(env.early_target)
        self.assertIsNone(env.first_target)

    @patch("torch.cuda.is_available", return_value=False)
    def test_cuda_required(self, _):
        with self.assertRaisesRegex(RuntimeError, "CUDA required"):
            setup()
