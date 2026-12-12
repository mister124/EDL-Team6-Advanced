from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced.camera_command_guard import GuardedCameraEnvironment
from edl_advanced.camera_student_data import before_events, replay_trial, training_data
from edl_advanced.compare_camera_students import compare
from edl_advanced.cube_camera_audit import sensor_trial
from edl_advanced.environment_factory import make_environment
from edl_advanced.train_teacher import write_json


class RecordingStudent:
    def __init__(self):
        self.inputs = []

    def predict(self, observation, deterministic=True):
        self.inputs.append(observation.copy())
        return np.array([.05, 0, 0, .02, 0, .7], np.float32), None


class CameraStudentDataTests(unittest.TestCase):
    def test_priority_window_uses_sensor_time_and_stops_after_event(self):
        times = [0, .05, .10, .30, .35, 1.25]
        np.testing.assert_array_equal(before_events(times, [.30]), [False, True, True, True, False, False])
        self.assertFalse(before_events(times, []).any())

    def test_development_overlap_is_rejected_before_loading_training_traces(self):
        plan = {"training_seed_start": 100, "episodes_per_batch": 100, "rounds": [["a"], ["b"]],
                "development_start": 175, "development_episodes": 50}
        with self.assertRaisesRegex(ValueError, "distinct"):
            training_data(plan, Path("unused"), 1, 1)

    def test_comparison_rejects_different_seed_blocks_before_scoring(self):
        with TemporaryDirectory() as tmp:
            baseline, candidate = Path(tmp)/"baseline", Path(tmp)/"candidate"
            for folder, seed in ((baseline, 100), (candidate, 101)):
                folder.mkdir()
                write_json(folder/"protocol.json", {"seed_start": seed})
            with self.assertRaisesRegex(ValueError, "seed_start"):
                compare(baseline, candidate)

    def test_replay_pairs_actor_input_and_truth_only_when_student_actually_acted(self):
        valid = {"board_xy_m": [.3, .01], "yaw_rad": .3}
        missing = {"board_xy_m": None, "yaw_rad": None}
        renderer = SimpleNamespace(render=lambda: np.zeros((8, 8, 3), np.uint8))
        live, replay = RecordingStudent(), RecordingStudent()
        with TemporaryDirectory() as tmp, GuardedCameraEnvironment(reward_variant="improved") as env, make_environment("bounded") as fk:
            env.max_physics_steps = 8*env.control["frame_skip"]
            with patch("edl_advanced.cube_camera_audit.color_scene"), patch(
                    "edl_advanced.cube_camera_audit.detect", side_effect=[valid]*2+[missing]*7):
                trace = sensor_trial(env, fk, renderer, None, live, 1195001, "camera_closed_loop",
                                     driver_guard=True, edge_supported_yaw=True, command_timeout_ns=250_000_000)
            path = Path(tmp)/"trace.json"
            write_json(path, trace)
            rows, summary = replay_trial(env, fk, replay, path)
        np.testing.assert_array_equal(rows["camera"], live.inputs)
        np.testing.assert_array_equal(replay.inputs, live.inputs)
        np.testing.assert_array_equal(rows["time_s"], [f["time_s"] for f in trace["frames"] if f["command_source"] == "actor"])
        np.testing.assert_array_equal(rows["camera"][:, 19:], rows["state"][:, 19:])
        self.assertFalse(np.array_equal(rows["camera"][:, 9:19], rows["state"][:, 9:19]))
        self.assertEqual(summary["policy_commands"], 2)
        self.assertEqual(summary["matched_frames"], 9)
        self.assertIsNotNone(trace["guard"]["latched_at_s"])
