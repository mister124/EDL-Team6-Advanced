import copy
import unittest

import numpy as np

from edl_advanced.contract_replay import ContractReplay, simulation_snapshot
from edl_hardware.policy_input import build_input, demo_record


class PolicyInputTest(unittest.TestCase):
    def setUp(self):
        self.replay = ContractReplay(max_age_s=.25)
        self.addCleanup(self.replay.close)
        self.record = demo_record()

    def test_shuffled_names_match_reference(self):
        obs = build_input(self.replay, **self.record)
        self.assertEqual((obs.shape, obs.dtype), ((26,), np.float32))
        expected = self.replay.inspect(simulation_snapshot())["observation"]
        np.testing.assert_array_equal(obs, expected)

    def test_same_nanosecond_does_not_round_into_the_future(self):
        self.record["now_s"] = 120.05
        self.record["joint_state"]["header"]["stamp"] = {"sec": 120, "nanosec": 50_000_000}
        self.record["board"]["stamp_ns"] = 120_050_000_000
        self.assertEqual(build_input(self.replay, **self.record).shape, (26,))

    def test_unavailable_camera_fields_and_stale_data(self):
        for field in ("center_xy_m", "z_m", "yaw_rad"):
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                cube = record["board"]["cubes"]["cube1"]
                cube["board_xy_m"] = cube["center_xy_m"]
                cube[field] = None
                with self.assertRaises(ValueError):
                    build_input(self.replay, **record)
        self.record["now_s"] += 1
        with self.assertRaisesRegex(ValueError, "stale"):
            build_input(self.replay, **self.record)
