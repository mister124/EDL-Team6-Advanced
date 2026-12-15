from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced.camera_command_guard import GuardedCameraEnvironment
from edl_advanced.cube_camera_audit import MODES, sensor_trial
from edl_advanced.environment_factory import make_environment
from edl_advanced.setdown_camera_replay import CameraSetdown, replay_shadow, score_pair
from edl_advanced.train_teacher import write_json


class SetdownCameraReplayTests(unittest.TestCase):
    def setUp(self):
        self.actor = SimpleNamespace(predict=lambda obs, deterministic: (np.zeros(6, np.float32), None))
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.run = Path(stack.enter_context(TemporaryDirectory()))
        self.fk = stack.enter_context(make_environment("bounded"))
        self.env = stack.enter_context(CameraSetdown(reward_variant="improved"))
        self.env.max_physics_steps = 3 * self.env.control["frame_skip"]

    def record(self, mode):
        valid = {"board_xy_m": [.3, .01], "yaw_rad": .3}
        missing = {"board_xy_m": [.3, .01], "yaw_rad": None}
        renderer = SimpleNamespace(render=lambda: np.zeros((8, 8, 3), np.uint8))
        with GuardedCameraEnvironment(reward_variant="improved") as env, \
                patch("edl_advanced.cube_camera_audit.color_scene"), \
                patch("edl_advanced.cube_camera_audit.detect", side_effect=[valid, missing, valid, valid]):
            env.max_physics_steps = self.env.max_physics_steps
            return sensor_trial(env, self.fk, renderer, None, self.actor, 555, mode, driver_guard=True)

    def pair(self, change_start=False):
        pair = []
        for mode in MODES:
            trace = self.record(mode)
            first = trace["frames"][0]
            if change_start and mode == "sim_state_shadow":
                first["rgb_sha256"] = "different"
            write_json(self.run / f"{mode}_555.json", trace)
            pair.append({**{key: trace[key] for key in ("seed", "reason", "elapsed_s", "guard")},
                         "success": trace["side_pose"]["success"],
                         "initial_sensor_input": {k: first[k] for k in ("joints_rad", "rgb_sha256")}})
        return pair

    def test_replays_hold_and_state_without_changing_physics(self):
        pair = self.pair()
        self.assertEqual(pair[0]["guard"]["hold_controls"], 1)
        scored = score_pair(self.run, self.env, self.fk, self.actor, pair)
        for mode in MODES:
            self.assertEqual(scored[mode]["frames"], 4)
            self.assertFalse(scored[mode]["success"])
            self.assertFalse(scored[mode]["supported_setdown"])
            self.assertIsNone(scored[mode]["first_release_s"])

    def test_rejects_mismatched_initial_frames(self):
        with self.assertRaisesRegex(ValueError, "initial sensor inputs"):
            score_pair(self.run, self.env, self.fk, self.actor, self.pair(change_start=True))

    def test_state_replay_checks_intermediate_joints(self):
        trace = self.record("sim_state_shadow")
        trace["frames"][2]["joints_rad"][0] += .001
        with self.assertRaisesRegex(ValueError, "joints"):
            replay_shadow(self.env, self.actor, trace)
