from collections import Counter
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import torch

from edl_advanced.env import load_config
from edl_advanced.policy_review import require_learned_actions, review_policy
from edl_advanced.setdown_camera_replay import CameraSetdown
from edl_advanced.setdown_pairs import cases
from edl_advanced.setdown_sensor import YawTracker, detector_evidence
from edl_advanced.teacher_pose_coverage import EmptyPoseCoverage
from edl_advanced.train_teacher import sha256, write_json
from edl_advanced.vision_distill import distill, verify_pairs
from edl_advanced.vision_evaluation import batches, trial
from edl_advanced.vision_practice import VisionPractice, stability_terms
from edl_advanced.vision_preview import bridge_record
from edl_advanced.vision_student import CameraSAC, SAC_SETTINGS
from edl_advanced.contract_replay import ContractReplay
from edl_hardware.policy_input import build_input
from scripts.run_experiment import setdown_pairs_args, vision_eval_args, vision_student_args


class VisionStudentTests(unittest.TestCase):
    def test_whole_episodes_cover_all_bins_and_splits(self):
        plan = list(cases(15260000, 22))
        self.assertEqual(plan, list(cases(15260000, 22)))
        self.assertEqual(len(set(c["seed"] for c in plan)), 792)
        for check, count in [(False, 20), (True, 2)]:
            subset = [c for c in plan if c["check"] == check]
            cells = Counter(EmptyPoseCoverage.cell(c["options"]["cube_pose"]) for c in subset)
            self.assertEqual((len(cells), set(cells.values())), (36, {count}))
            self.assertGreater(len(set(c["noise_std"] for c in subset)), 1)
            self.assertEqual({"arm_offset" in c["options"] for c in subset}, {True, False})
        splits = batches(True, 1)
        self.assertEqual([len(v) for v in splits.values()], [36, 180, 200])
        self.assertEqual(len({s for rows in splits.values() for s, _ in rows}), 416)

    def test_no_sac_or_dagger_overlap_with_teacher_seeds(self):
        with TemporaryDirectory() as tmp, CameraSetdown() as env:
            root = Path(tmp)
            write_json(root / "cases.json", list(cases(900, 2)))
            write_json(root / "run_config.json", {"effective": {"seed": 900, "rounds": 2},
                       "config": env.config, "interface_signature": env.interface_signature})
            write_json(root / "manifest.json", {"config_sha256": sha256(root / "run_config.json"),
                       "cases_sha256": sha256(root / "cases.json"), "episodes": [{}] * 72})
            with self.assertRaisesRegex(ValueError, "overlap"):
                verify_pairs(root, env, [971])

    def test_cli_rejects_warm_start_overwrite_paths_and_non_executable_budgets(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            for file in ("manifest.json", "frozen.json", "checkpoint.json"):
                (Path(tmp) / file).touch()
            argv = ["--run-name", "vision", "--pairs", tmp]
            self.assertEqual(vision_student_args(argv).rounds, 2)
            for option in (["--initial-student", "old.zip"], ["--run-name", ".."], ["--steps", "513"], ["--seed", "9"],
                           ["--workers", "0"], ["--rounds", "-1"], ["--device", "cpu"]):
                with self.assertRaises(SystemExit):
                    vision_student_args(argv + option)
            with self.assertRaises(SystemExit):
                setdown_pairs_args(["--run-name", "test", "--teacher", str(Path(tmp) / "checkpoint.json"),
                                    "--detector-run", tmp, "--rounds", "1"])
            with self.assertRaises(SystemExit):
                vision_eval_args(["--run-name", "test", "--student-run", tmp, "--full", "--episodes", "1"])

    def test_camera_fails_closed_without_frozen_detector_evidence(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "fit/weights/best.pt"
            file.parent.mkdir(parents=True)
            file.write_bytes(b"test-only")
            write_json(root / "frozen.json", {"sha256": sha256(file), "classes": {"0": "blue_cube"}})
            write_json(root / "test_metrics.json", {"weights_sha256": sha256(file), "count": 1,
                       "metrics": {"metrics/mAP50(B)": .5}})
            self.assertEqual(detector_evidence(root)["sha256"], sha256(file))
            file.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "YOLO"):
                detector_evidence(root)

    def test_yaw_requires_fresh_single_box_and_expires_from_measurement(self):
        tracker = YawTracker()
        def update(ms, angle=None, x=0., conf=.8, count=1, rotation=None):
            return tracker.update(ms * 1_000_000, dict(count=count, confidence=conf), np.array([x, 0., 0.]),
                                  angle, rotation)
        self.assertEqual(update(0), (None, None))
        update(50, .1, rotation=np.eye(3))
        turn = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
        self.assertAlmostEqual(update(100, rotation=turn)[0], .1 + np.pi / 2)
        self.assertEqual(update(200), (.1, 150_000_000))
        self.assertEqual(update(201), (None, None))
        for kwargs in (dict(conf=.4), dict(x=.016), dict(count=0), dict(count=2)):
            update(300, .1)
            self.assertIsNone(update(350, **kwargs)[0])
            self.assertIsNone(update(400)[0])

    def test_drop_slip_deadband_and_revocable_hold(self):
        start = np.zeros(3)
        self.assertEqual(stability_terms(start, start, False, 0., 0.), dict(drop=0., slip=0., stable=0.))
        self.assertEqual(stability_terms(None, start, True, 1., 0.), dict(drop=-12., slip=0., stable=-4.))
        self.assertAlmostEqual(stability_terms(start, np.array([0., 0., .0015]), False, 0., 0.)["slip"], -.4)
        self.assertEqual(stability_terms(None, None, False, 0., 2.)["stable"], 8.)

    def test_offline_bridge_uses_camera_center_and_original_action_history(self):
        replay = ContractReplay()
        self.addCleanup(replay.close)
        replay.env.reset(seed=2345)
        q = replay.env.data.qpos[replay.env.qadr].tolist()
        sensor = dict(count=1, xyz_m=[.32, -.04, .0125], used_yaw_rad=.12, yaw_age_ns=50_000_000)
        frame = dict(t=.15, q=q, source="actor", sensor=sensor)
        action = [.2, -.4, .3, -.1, .6, .7]
        obs = build_input(replay, **bridge_record(frame, action))
        np.testing.assert_allclose(obs[19:25], action)
        np.testing.assert_allclose(obs[17:19], [np.sin(.48), np.cos(.48)])
        np.testing.assert_allclose(obs[9:12], (np.array(sensor["xyz_m"]) - [.28, 0., .085]) / [.18, .18, .115])
        for changes in ({"count": 2}, {"used_yaw_rad": None}, {"xyz_m": None}, {"yaw_age_ns": 150_000_001}):
            with self.assertRaises(ValueError):
                bridge_record(dict(frame, sensor={**sensor, **changes}), action)

    def test_training_exposes_only_sensor_and_never_bootstraps_from_a_gap(self):
        with patch("edl_advanced.vision_practice.TopCamera"), VisionPractice(load_config(), {}) as env:
            camera = np.linspace(-1, 1, 26, dtype=np.float32)
            with patch.object(env, "sense", side_effect=[(camera, {}), (None, {"yaw_age_ns": None})]):
                obs, info = env.reset(seed=101, options={})
                np.testing.assert_array_equal(obs, camera)
                self.assertFalse(info)
                action = np.linspace(-.2, .2, 6, dtype=np.float32)
                end, _, done, truncated, info = env.step(action)
                np.testing.assert_array_equal(env.unwrapped.previous_action, action)
                np.testing.assert_array_equal(end, np.zeros(26))
                self.assertTrue(done and not truncated)
                self.assertEqual(info["termination_reason"], "training_pose_gap")
            with patch.object(env, "sense", return_value=(None, {})), self.assertRaisesRegex(RuntimeError, "initial"):
                env.reset(seed=102)

    def test_evaluation_holds_through_missing_detection_without_calling_actor(self):
        with CameraSetdown() as env:
            env.max_physics_steps = 3 * env.control["frame_skip"]
            camera = MagicMock()
            camera.render.return_value = np.zeros((5, 5, 3), np.uint8)
            camera.detect.return_value = [{}]
            obs = np.full(26, .2, np.float32)
            camera.observe.side_effect = [(x, {"count": int(x is not None), "yaw_age_ns": None})
                                          for x in (obs, None, obs)]
            actor = MagicMock()
            actor.predict.return_value = np.zeros(6, np.float32), None
            result, frames = trial(env, camera, actor, 11901, {})
            self.assertEqual([f["source"] for f in frames], ["actor", "observation_hold", "actor"])
            self.assertEqual(result["guard"]["hold_controls"], 1)
            self.assertEqual(actor.predict.call_count, 2)
            for call in actor.predict.call_args_list:
                np.testing.assert_array_equal(call.args[0], obs)

    def test_imitation_changes_random_actor_only_and_sac_keeps_gate_closed(self):
        self.addCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)
        with CameraSetdown() as env:
            model = CameraSAC("MlpPolicy", env, seed=222, device="cpu", **dict(
                SAC_SETTINGS, learning_starts=0, buffer_size=32, batch_size=8, gradient_steps=1))
            model.imitation_training = {"teacher_sha256": "test"}
            old = [p.detach().clone() for p in model.critic.parameters()]
            x = torch.rand(192, 26) * 2 - 1
            samples = dict(camera=x, label=x[:, :6] * .6, check=torch.arange(192) >= 128,
                           loaded=torch.arange(192) % 2 == 0, placed=torch.zeros(192, dtype=torch.bool))
            report = distill(model.actor, samples, 222, updates=32)
            self.assertEqual(report["fit_rows"], 128)
            self.assertGreater(report["selected"]["step"], 0)
            self.assertTrue(all(torch.equal(p, q) for p, q in zip(model.critic.parameters(), old)))
            model.actor.latent_pi.requires_grad_(False)
            frozen = model.actor.latent_pi[0].weight.detach().clone()
            head = model.actor.mu[0].weight.detach().clone()
            model.learn(8)
            self.assertTrue(torch.equal(frozen, model.actor.latent_pi[0].weight))
            self.assertFalse(torch.equal(head, model.actor.mu[0].weight))
            self.assertTrue(review_policy(model)["policy_review"]["positive_sac_counters"])
            with self.assertRaises(ValueError):
                require_learned_actions(model)
