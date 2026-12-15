from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import torch
from stable_baselines3.common.vec_env import DummyVecEnv

from edl_advanced.contract_replay import ContractReplay
from edl_advanced.env import load_config
from edl_advanced.face_evaluation import summarize
from edl_advanced.face_landing import FaceTraining
from edl_advanced.setdown_pairs import check_files, face_cases
from edl_advanced.teacher_pose_coverage import EmptyPoseCoverage
from edl_advanced.train_teacher import sha256
from edl_advanced.vision_distill import load_data
from edl_advanced.vision_evaluation import FaceCameraSetdown, MarginProbe, candidates, tighter_targets, trial
from edl_advanced.vision_practice import FaceVisionPractice
from edl_advanced.vision_preview import verify_frames
from edl_advanced.vision_sac import HeadConstraint, MAX_LOGIT_RMS, prefit_critics, warmup_steps
from edl_advanced.vision_student import CameraSAC, SAC_SETTINGS, fine_tune
from edl_hardware.bounded_ik import HardwareBoundedIK
from scripts.run_experiment import setdown_pairs_args, vision_eval_args


class FaceVisionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(torch.set_num_threads, torch.get_num_threads())
        torch.set_num_threads(1)

    def test_each_grid_cell_has_all_drivers_in_fit_and_holdout(self):
        plan = list(face_cases(16260000, 44, 3))
        self.assertEqual(plan, list(face_cases(16260000, 44, 3)))
        self.assertEqual(len({c["seed"] for c in plan}), 1584)
        for check, size in [(False, 10), (True, 1)]:
            subset = [case for case in plan if case["check"] == check]
            counts = Counter((EmptyPoseCoverage.cell(c["options"]["cube_pose"]), c["driver"]) for c in subset)
            self.assertEqual(len(counts), 36 * 3)
            for (_, driver), count in counts.items():
                self.assertEqual(count, size * (2 if driver == 0 else 1))
            self.assertEqual({c["gain"] != 1. for c in subset}, {True, False})
            self.assertEqual({c["blur_sigma"] > 0. for c in subset}, {True, False})

    def test_reject_duplicate_teacher_changed_policy_and_self_comparison(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            root = Path(tmp)
            ckpt, policy = root / "checkpoint.json", root / "policy.zip"
            ckpt.touch()
            policy.touch()
            (root / "frozen.json").touch()
            with self.assertRaises(SystemExit):
                setdown_pairs_args(["--run-name", "train", "--teacher", str(ckpt),
                                    "--behavior-teachers", str(ckpt), "--detector-run", tmp])
            with self.assertRaises(SystemExit):
                vision_eval_args(["--run-name", "test", "--student-run", tmp, "--reference-run", tmp])
            with self.assertRaises(SystemExit):
                vision_eval_args(["--run-name", "test", "--student-run", tmp, "--margin-preview", "--full"])
            record = dict(teacher=str(ckpt), checkpoint_sha256=sha256(ckpt), teacher_sha256=sha256(policy))
            check_files([record])
            policy.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "policy changed"):
                check_files([record])

    def test_different_camera_reference_is_not_comparable(self):
        current = {"camera": "a", "config": {}, "interface_signature": "s"}
        previous = dict(current, camera="b")
        with patch("edl_advanced.vision_evaluation.frozen_models", side_effect=[(current, {}), (previous, {})]):
            with self.assertRaisesRegex(ValueError, "Reference camera"):
                candidates("student", None, "old")

    def test_labels_are_regenerated_from_one_teacher_on_truth_never_applied_actions(self):
        with FaceCameraSetdown() as env, TemporaryDirectory() as tmp:
            teacher = CameraSAC("MlpPolicy", env, seed=3, device="cpu", **dict(SAC_SETTINGS, buffer_size=8))
            root = Path(tmp)
            (root / "episodes").mkdir()
            path = root / "episodes/7.npz"
            trace = path.with_suffix(".json")
            trace.write_text("[]")
            truth = np.zeros((2, 26), np.float32)
            camera = truth.copy()
            camera[:, 9] = .2
            applied = np.ones((2, 6), np.float32)
            outputs, _ = teacher.predict(truth, deterministic=True)

            def sample(labels):
                np.savez(path, camera=camera, truth=truth, applied=applied, label=labels, frame=[0, 1],
                         loaded=[False, True], placed=[False, False])
                row = dict(seed=7, pairs=2, frames=2, check=False, sha256=sha256(path), trace_sha256=sha256(trace))
                return load_data(root, dict(episodes=[row], pairs=2, check_pairs=0), teacher)

            loaded = sample(outputs)
            self.assertNotIn("truth", loaded)
            np.testing.assert_array_equal(loaded["camera"], camera)
            with self.assertRaises(AssertionError):
                sample(applied)

    def test_slow_slip_is_charged_once_and_unsafe_hold_revokes_bonus(self):
        with patch("edl_advanced.vision_practice.TopCamera"), FaceVisionPractice(load_config(), {}) as env:
            self.assertIsInstance(env.env, FaceTraining)
            with patch.object(env, "sense", return_value=(np.ones(26, np.float32), {"yaw_age_ns": 0})):
                obs, _ = env.reset(seed=22, options={})
                np.testing.assert_array_equal(obs, np.ones(26))
                action = np.linspace(-.1, .1, 6, dtype=np.float32)
                env.step(action)
                np.testing.assert_array_equal(env.unwrapped.previous_action, action)
            offsets = [np.array([i * .0004, 0., 0.]) for i in range(6)]
            terms = [env.stability(None, offsets[0], False, 0.)]
            terms += [env.stability(a, b, False, 0.) for a, b in zip(offsets, offsets[1:])]
            self.assertEqual(sum(t["slip"] for t in terms), 0.)
            self.assertAlmostEqual(sum(t["peak_slip"] for t in terms), -.4)
            self.assertEqual(env.stability(offsets[-1], offsets[-1], False, 0.)["peak_slip"], 0.)
            env.bonus_hold = .5
            terms = env.stability(offsets[-1], None, True, 1.)
            self.assertEqual((terms["drop"], terms["stable"]), (-12., -2.))
            self.assertIsNone(env.reference_offset)

    def test_guard_holds_still_count_towards_both_landing_scores(self):
        with FaceCameraSetdown() as env:
            env.max_physics_steps = 2 * env.control["frame_skip"]
            camera, actor = MagicMock(), MagicMock()
            camera.render.return_value = np.zeros((8, 8, 3), np.uint8)
            camera.detect.return_value = [{}]
            camera.observe.return_value = None, {"count": 0, "yaw_age_ns": None}
            result, frames = trial(env, camera, actor, 982, {})
            actor.predict.assert_not_called()
            self.assertEqual(len(frames), result["guard"]["hold_controls"])
            report = summarize([result], "paired")
            self.assertEqual((report["episodes"], report["legacy_success_rate"], report["safe_landing_rate"]),
                             (1, 0., 0.))

    def test_margin_diagnostic_limits_targets_only_and_preserves_measurement_and_hold(self):
        with MarginProbe() as env, FaceCameraSetdown() as standard:
            obs, _ = env.reset(seed=35)
            expected, _ = standard.reset(seed=35)
            np.testing.assert_array_equal(obs, expected)
            original = env.bounds
            with self.assertRaisesRegex(ValueError, "interrupted"):
                with tighter_targets(env):
                    self.assertAlmostEqual(original[2, 1] - env.bounds[2, 1], .002)
                    self.assertAlmostEqual(env.bounds[3, 0] - original[3, 0], .065)
                    raise ValueError("interrupted")
            self.assertIs(env.bounds, original)
            env.tighter = True
            action = np.linspace(-.15, .15, 6, dtype=np.float32)
            env.step(action)
            target = env.data.ctrl[env.actuators].copy()
            env.hold_last_setpoint()
            np.testing.assert_array_equal(env.data.ctrl[env.actuators], target)
            np.testing.assert_array_equal(env.previous_action, action)
            self.assertIs(env.bounds, original)
            self.assertEqual(env.peak_excess, 0.)

    def test_preview_fixture_skips_hold_and_rejected_joint_position(self):
        replay = ContractReplay()
        self.addCleanup(replay.close)
        with HardwareBoundedIK(config=load_config(), reward_variant="improved") as ik:
            ik.reset(seed=42)
            sensor = dict(count=1, xyz_m=[.31, 0., .0125], used_yaw_rad=0., yaw_age_ns=0)
            frame = dict(t=.1, q=ik.data.qpos[ik.qadr].tolist(), action=[0.] * 6, source="actor", sensor=sensor)
            rejected = dict(frame, q=[10.] * 6, t=.05)
            model = MagicMock()
            model.predict.return_value = np.zeros(6, np.float32), None
            counts, errors = Counter(), []
            example = verify_frames([dict(source="observation_hold", action=None), rejected, frame],
                                    model, lambda x: x.new_zeros((1, 6)), replay, ik, counts, errors)
            self.assertEqual(counts["holds"], 1)
            self.assertEqual(sum(counts.values()), 3)
            self.assertEqual(errors, [0.])
            self.assertEqual((example[0].shape, example[1].shape), ((26,), (6,)))

    def test_critic_prefit_excludes_timeout_terminals_and_preserves_actor(self):
        vector = DummyVecEnv([FaceCameraSetdown, FaceCameraSetdown])
        self.addCleanup(vector.close)
        model = CameraSAC("MlpPolicy", vector, seed=32, device="cpu", **dict(
            SAC_SETTINGS, batch_size=16, buffer_size=64, learning_starts=16, gradient_steps=2))
        model.actor.latent_pi.requires_grad_(False)
        actor = [p.detach().clone() for p in model.actor.parameters()]
        critics = [p.detach().clone() for p in model.critic.parameters()]
        for i in range(8):
            obs = np.full((2, 26), i * .1, np.float32)
            model.replay_buffer.add(obs, obs, obs[:, :6], np.array([1., -1.]), np.array([i == 7, i == 7]),
                                    [{}, {"TimeLimit.truncated": True}])
        data, report = prefit_critics(model, 4)
        self.assertEqual((report["terminal_rows"], report["replay_rows"], model._n_updates), (1, 16, 0))
        self.assertTrue(all(torch.equal(p, q) for p, q in zip(model.actor.parameters(), actor)))
        self.assertFalse(all(torch.equal(p, q) for p, q in zip(model.critic.parameters(), critics)))
        guard = HeadConstraint(model.actor, data)
        self.assertEqual(guard.project()["scale"], 1.)
        with torch.no_grad():
            model.actor.mu[0].bias.add_(.1)
        self.assertAlmostEqual(guard.project()["scale"], MAX_LOGIT_RMS / .1)
        self.assertAlmostEqual(guard.project()["unconstrained_max_axis_logit_rms"], MAX_LOGIT_RMS)
        for workers in range(1, 17):
            steps = 512 * workers
            warmup = warmup_steps(steps, workers)
            self.assertTrue(0 < warmup < steps and warmup % (8 * workers) == 0)

    def test_prefit_counts_cannot_replace_complete_replay_count(self):
        def sensor_env():
            env = FaceVisionPractice(load_config(), {})
            env.sense = lambda info: (np.ones(26, np.float32) * .2, {"yaw_age_ns": 0})
            return env

        with patch("edl_advanced.vision_practice.TopCamera"):
            vector = DummyVecEnv([sensor_env, sensor_env])
        self.addCleanup(vector.close)
        model = CameraSAC("MlpPolicy", vector, seed=91, device="cpu", **dict(
            SAC_SETTINGS, batch_size=8, buffer_size=64, learning_starts=16, gradient_steps=2))
        with patch("edl_advanced.vision_student.PREFIT_UPDATES", 2), redirect_stdout(StringIO()):
            report = fine_tune(model, SimpleNamespace(steps=32, workers=2), face=True)
        self.assertEqual(report["critic_prefit"]["replay_rows"], 16)
        self.assertNotIn("replay_rows", report)
        self.assertEqual((model.replay_buffer.size() * vector.num_envs, model._n_updates), (32, 2))
        self.assertGreater(report["max_actor_parameter_change"], 0.)
