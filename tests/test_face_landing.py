from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch
from stable_baselines3.common.logger import configure
from stable_baselines3.common.utils import FloatSchedule
from stable_baselines3.common.vec_env import DummyVecEnv

from edl_advanced import face_evaluation, train_face_setdown
from edl_advanced.env import load_config
from edl_advanced.face_landing import FaceEvaluation, FaceLanding, floor_corners
from edl_advanced.face_practice import FacePractice, landing_penalty, release_bonus
from edl_advanced.setdown_cuda import CudaUpdates
from edl_advanced.setdown_evaluation import DEV_SEED, grid_cases
from edl_advanced.teacher_setdown import SetdownEvaluation, SetdownPractice, SetdownTrace
from edl_advanced.train_setdown import initialize


def rotation(tilt=0., yaw=0.):
    a, b = np.deg2rad([tilt, yaw])
    c, s = np.cos(a), np.sin(a)
    x, y = np.cos(b), np.sin(b)
    return np.array([[x*c, -y, x*s], [y*c, x, y*s], [-s, 0., c]])


class LandingTests(unittest.TestCase):
    def setUp(self):
        self.trace = SetdownTrace()
        self.face = FaceLanding()

    def sample(self, i, *, tilt=0., yaw=0., held=True, count=0, height=0., touching=None):
        t = .002 * i
        state = dict(time_s=t, cube_xyz=np.array([.39, 0., .0125 + height]), cube_rotation=rotation(tilt, yaw),
                     clearance_m=height, joint_positions=[0., 0., 0., 0., 1.5, .1],
                     both_jaws_loaded=held, robot_contact=held, floor_contact=bool(count))
        self.trace.sample(state, dict(lifted_history=True, entire_supporting_face_in_goal=True))
        loaded = set(range(0, 2*count, 2))
        self.face.sample(state, self.trace, loaded if touching is None else touching, loaded)

    def land(self, before=3, at=3, prior_tilt=0.):
        for i in range(55):
            self.sample(i, height=(55-i)*.0001, tilt=prior_tilt if i == 14 else 0.)
        self.sample(55, count=before)
        self.sample(56, held=False, count=at)

    def report(self):
        return self.face.report(self.trace.report(dict(success=True, physical_placement=True,
                            side_lift=True, loaded_carry=True, carried_into_goal=True)))

    def test_safe_only_with_baseline_and_full_approach(self):
        self.land()
        self.sample(57, held=False, count=4)
        self.assertTrue(self.report()["success"])
        self.assertAlmostEqual(self.face.impact, .05)
        self.assertFalse(self.face.report({"success": False})["success"])
        self.assertEqual(release_bonus(self.face), 18.)
        self.assertEqual(landing_penalty(self.face), 0.)

    def test_release_must_have_three_distinct_loaded_corners_on_both_ticks(self):
        for before, at in ((1, 1), (2, 4), (4, 2)):
            with self.subTest(before=before, at=at):
                self.setUp()
                self.land(before, at)
                self.sample(57, held=False, count=4)
                report = self.report()
                self.assertTrue(report["legacy_success"])
                self.assertFalse(report["success"])
                self.assertEqual((report["loaded_before_release"], report["loaded_at_release"]), (before, at))
                self.assertLess(release_bonus(self.face), 18.)

    def test_pre_touch_excursion_and_incomplete_window(self):
        self.land(prior_tilt=5.2)
        self.assertFalse(self.face.level)
        self.assertFalse(self.report()["success"])
        self.setUp()
        self.sample(0, height=.0002)
        self.sample(1, height=.0001)
        self.sample(2, count=4)
        self.sample(3, count=4, held=False)
        self.assertTrue(self.report()["legacy_success"])
        self.assertFalse(self.report()["success"])

    def test_post_release_rotation_including_yaw_does_not_disappear_after_settling(self):
        self.land()
        self.sample(57, yaw=6., count=4, held=False)
        self.sample(58, count=4, held=False)
        self.assertTrue(self.face.level)
        self.assertAlmostEqual(self.face.rotation, 6.)
        self.assertFalse(self.report()["success"])
        self.assertGreater(landing_penalty(self.face), 0.)

    def test_late_contact_and_recontact_use_previous_physical_corner_speed(self):
        for before in (3, 4):
            with self.subTest(before=before):
                self.setUp()
                self.land(before, before)
                # Local vertex 6 moves down as the cube pitches about its Y axis.
                self.sample(57, held=False, count=3, tilt=-3.)
                self.sample(58, held=False, count=3, tilt=-.5)
                self.sample(59, held=False, count=4)
                self.assertTrue(self.face.level and self.face.supported)
                self.assertGreater(self.face.post_impact, .25)
                self.assertTrue(self.report()["legacy_success"])
                self.assertFalse(self.report()["success"])
                self.assertGreater(landing_penalty(self.face), 5.)

    def test_force_only_and_unique_corner_ids(self):
        with FaceEvaluation() as env:
            env.reset(seed=14)
            for _ in range(3):
                env.step(np.zeros(6, np.float32))
            state = env._state()
            contacts, loaded = floor_corners(env, state)
            self.assertEqual(len(loaded), 4)
            self.assertEqual(contacts, loaded)
            with patch("edl_advanced.face_landing.mujoco.mj_contactForce",
                       side_effect=lambda model, data, index, wrench: wrench.fill(1e-5)):
                self.assertEqual(floor_corners(env, state), (contacts, set()))


class FaceTeacherTests(unittest.TestCase):
    def test_no_action_observation_or_initial_curriculum_change(self):
        config = load_config()
        with SetdownEvaluation(reward_variant="improved") as old, \
                FaceEvaluation(reward_variant="improved") as new, \
                SetdownPractice(config) as base, FacePractice(config) as practice:
            self.assertEqual(new.interface_signature, old.interface_signature)
            self.assertTrue(np.array_equal(new.reset(seed=522)[0], old.reset(seed=522)[0]))
            for action in np.random.default_rng(13).uniform(-1., 1., (5, 6)).astype(np.float32):
                a, b = old.step(action), new.step(action)
                np.testing.assert_array_equal(a[0], b[0])
                self.assertEqual(a[1:], b[1:])
            for seed in range(200, 210):
                np.testing.assert_array_equal(base.reset(seed=seed)[0], practice.reset(seed=seed)[0])
                self.assertEqual(base.start_kind, practice.start_kind)
                a, b = base.step(action), practice.step(action)
                np.testing.assert_array_equal(a[0], b[0])
                np.testing.assert_array_equal(base.unwrapped.data.ctrl, practice.unwrapped.data.ctrl)
                np.testing.assert_array_equal(action, practice.unwrapped.previous_action)
                self.assertFalse(b[4]["strict_success"])

    def test_legacy_wins_cannot_pass_face_gates(self):
        def row(seed, pose):
            return dict(seed=seed, initial_cube_pose=pose, success=True, safe_landing_success=True,
                        three_point_release=True, level_landing=True, legacy_success=True,
                        first_release_s=.5, supported=True, opposing_grasp=True, side_lift=True,
                        carried_into_goal=True, correct_roll=True, supported_setdown=True,
                        physical_placement=True, side_success=True, physical_reason="success")

        for split, limit in (("development", 1), ("stress", 1), ("ordinary", 10)):
            cases = grid_cases(DEV_SEED, split == "stress")
            rows = [row(s, opts["cube_pose"]) for s, opts in cases]
            if split == "ordinary":
                rows = [dict(rows[i % 36], seed=i) for i in range(200)]
            for r in rows[:limit]:
                r.update(success=False, safe_landing_success=False)
            self.assertTrue(face_evaluation.summarize(rows, split)["passed"])
            rows[limit].update(success=False, safe_landing_success=False)
            result = face_evaluation.summarize(rows, split)
            self.assertEqual(result["legacy_success_rate"], 1.)
            self.assertFalse(result["passed"])
        rows[-1]["safe_landing_success"] = False
        with self.assertRaises(ValueError):
            face_evaluation.summarize(rows, "ordinary")

    def test_training_continues_until_same_frozen_candidate_qualifies(self):
        model = SimpleNamespace(num_timesteps=0)
        model.learn = lambda total_timesteps, **kw: setattr(model, "num_timesteps", model.num_timesteps + total_timesteps)
        vec = SimpleNamespace(num_envs=1, env_method=lambda *args: None)
        scorer = SimpleNamespace(submit=lambda fn, pool, directory, digest, smoke:
                                 SimpleNamespace(done=lambda: True, result=lambda: directory.name == "16"))
        with TemporaryDirectory() as tmp, patch.object(train_face_setdown, "checkpoint") as save, \
                patch.object(train_face_setdown, "finish") as finish, \
                patch.object(train_face_setdown.shutil, "disk_usage", return_value=SimpleNamespace(free=10**10)):
            save.side_effect = lambda run, m, v: (run / str(m.num_timesteps), "digest")
            train_face_setdown.learn(Path(tmp), model, vec, 8, False, None, scorer)
            self.assertEqual(save.call_count, 2)
            finish.assert_called_once_with(Path(tmp), Path(tmp)/"16", "digest", 24)

    @unittest.skipUnless(torch.cuda.is_available(), "CUDA required to check graph replay against SB3")
    def test_cuda_matches_sac_at_learning_rate_changes(self):
        def run(fast):
            with FaceEvaluation() as env, TemporaryDirectory() as tmp:
                vector = DummyVecEnv([lambda: env])
                model = initialize(SimpleNamespace(workers=1, smoke=True), vector, env, 131213, None)
                model.set_logger(configure(folder=tmp, format_strings=[]))
                rng = np.random.default_rng(1512)
                for _ in range(50):
                    model.replay_buffer.add(rng.normal(size=26), rng.normal(size=26), rng.uniform(-1, 1, 6),
                                            rng.normal(size=1), np.zeros(1), [{}])
                learner = CudaUpdates(model) if fast else model
                for rate in (.00025, .00012, .00006):
                    model.learning_rate, model.lr_schedule = rate, FloatSchedule(rate)
                    learner.train(5, 256)
                if fast:
                    self.assertEqual(learner.replays, 12)
                self.assertEqual(model._n_updates, 15)
                return [p.detach().cpu() for p in (*model.policy.parameters(), model.log_ent_coef)]
        with torch.cuda.stream(torch.cuda.Stream()):
            reference, actual = run(False), run(True)
        for a, b in zip(reference, actual, strict=True):
            torch.testing.assert_close(a, b, rtol=1e-5, atol=1e-5)


if __name__ == "__main__":
    unittest.main()
