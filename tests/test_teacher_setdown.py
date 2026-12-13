from collections import Counter
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced.control_candidate import BoundedControlCandidate
from edl_advanced.env import load_config
from edl_advanced.setdown_evaluation import DEV_SEED, grid_cases, summarize
from edl_advanced.teacher_setdown import SetdownEvaluation, SetdownPractice, SetdownTrace
from edl_advanced.teacher_pose_coverage import EmptyPoseCoverage
from edl_advanced.train_setdown import ParallelRollouts, learn
from scripts.run_experiment import setdown_args
from scripts.training_status import setdown_status


class SetdownTraceTests(unittest.TestCase):
    def setUp(self):
        self.trace = SetdownTrace()
        self.trial = dict(success=True, physical_placement=True, side_lift=True,
                          loaded_carry=True, carried_into_goal=True)

    def sample(self, t, h, *, loaded=True, roll=1.5, floor=None, inside=True, touching=False, lifted=True):
        self.trace.sample(dict(time_s=t, clearance_m=h, floor_contact=h <= 0. if floor is None else floor,
                               both_jaws_loaded=loaded, robot_contact=loaded or touching,
                               joint_positions=[0., 0., 0., 0., roll, .1]),
                          dict(lifted_history=lifted, entire_supporting_face_in_goal=inside))

    def land(self):
        self.sample(.050, .0001)
        self.sample(.052, 0.)
        self.sample(.054, 0., loaded=False)

    def test_loaded_floor_then_release_needs_original_side_and_physical_success(self):
        self.land()
        self.assertTrue(self.trace.report(self.trial)["success"])
        self.assertFalse(self.trace.report(dict(self.trial, success=False))["success"])
        self.sample(.060, .002)
        self.assertFalse(self.trace.report(self.trial)["success"])

    def test_first_substep_air_release_cannot_be_repaired_by_hold(self):
        self.sample(.002, .0002)
        self.sample(.004, .0001, loaded=False, touching=True)
        self.sample(.006, 0., loaded=False)
        self.land()
        result = self.trace.report(self.trial)
        self.assertTrue(result["soft_success"])  # A 1 mm tolerance alone would miss this case.
        self.assertFalse(result["success"])
        self.assertEqual(result["first_release_s"], .004)
        self.assertAlmostEqual(result["release_m"], .0001)

    def test_contact_noise_without_release_and_impact_limit(self):
        self.sample(.002, .0001, loaded=False, touching=True)
        self.sample(.004, .0001)
        self.land()
        self.assertTrue(self.trace.gentle)
        self.trace = SetdownTrace()
        self.sample(.048, .003)
        self.land()
        self.assertTrue(self.trace.supported)
        self.assertFalse(self.trace.gentle)

    def test_unload_at_first_floor_tick_without_prior_support_fails(self):
        self.sample(.002, .0001)
        self.sample(.004, 0., loaded=False)
        self.assertFalse(self.trace.supported)
        self.trace = SetdownTrace()
        self.sample(.002, 0., inside=False)
        self.sample(.004, 0., loaded=False)
        self.assertFalse(self.trace.supported)

    def test_roll_is_measured_at_grasp_and_during_approach(self):
        for roll, loaded in ((-1.55, True), (.1, True), (-.3, False)):
            with self.subTest(roll=roll):
                self.trace = SetdownTrace()
                self.sample(.002, .0001, loaded=loaded, roll=roll, lifted=loaded)
                self.land()
                result = self.trace.report(self.trial)
                self.assertTrue(result["supported_setdown"])
                self.assertFalse(result["correct_roll"] or result["success"])


class SetdownPracticeTests(unittest.TestCase):
    def test_no_actor_action_override_or_evaluation_physics_change(self):
        with BoundedControlCandidate(reward_variant="improved") as original, \
                SetdownEvaluation(reward_variant="improved") as measured, SetdownPractice(load_config()) as practice:
            obs, info = original.reset(seed=11322)
            np.testing.assert_array_equal(measured.reset(seed=11322)[0], obs)
            options = {"cube_pose": info["initial_cube_pose"]}
            np.testing.assert_array_equal(practice.reset(seed=11322, options=options)[0], obs)
            self.assertEqual(original.interface_signature, measured.interface_signature)
            for action in np.random.default_rng(11322).uniform(-1., 1., (10, 6)).astype(np.float32):
                reference = original.step(action)
                actual = measured.step(action)
                training = practice.step(action)
                np.testing.assert_array_equal(reference[0], actual[0])
                self.assertEqual(reference[1:], actual[1:])
                np.testing.assert_array_equal(training[0], reference[0])
                np.testing.assert_array_equal(practice.unwrapped.previous_action, action)
                np.testing.assert_array_equal(practice.unwrapped.data.ctrl, original.data.ctrl)
                self.assertFalse(training[4]["strict_success"])
                if training[2] or training[3]:
                    break

    def test_reset_curriculum_contacts_and_only_empty_failures_update_coverage(self):
        with SetdownPractice(load_config()) as practice:
            kinds = set()
            for seed in range(200, 240):
                _, info = practice.reset(seed=seed)
                kinds.add(info["curriculum_start"])
                env = practice.unwrapped
                if practice.start_kind in ("placing", "carrying"):
                    self.assertTrue(env.trace.correct_roll and info["lifted"])
                    self.assertFalse(env._state()["floor_contact"])
                else:
                    self.assertFalse(env._state()["robot_contact"])
                practice.elapsed_steps = 219
                _, _, done, truncated, info = practice.step(np.zeros(6, np.float32))
                self.assertTrue(done or truncated)
                self.assertFalse(info["strict_success"])
                if len(kinds) == 4:
                    break
            self.assertEqual(kinds, {"empty", "near", "placing", "carrying"})
            self.assertTrue(practice.coverage.trials.any())
            self.assertFalse(practice.coverage.wins.any())
            saved = practice.saved_coverage()
            practice.configure_practice(500_000, saved)
            self.assertEqual(saved, practice.saved_coverage())
            self.assertAlmostEqual(practice.full_fraction, .85)

    def test_stress_starts_are_empty_reproducible_and_balanced(self):
        cases = grid_cases(1 << 48, True)
        self.assertEqual(cases, grid_cases(1 << 48, True))
        self.assertEqual(len(grid_cases(DEV_SEED, False)), 36)
        self.assertEqual(len(cases), 180)
        with SetdownEvaluation() as env:
            cells = Counter()
            for seed, options in cases:
                _, info = env.reset(seed=seed, options=options)
                self.assertFalse(info["grasped"] or info["lifted"] or env._state()["robot_contact"])
                self.assertIn("arm_offset", options)
                cells[EmptyPoseCoverage.cell(info["initial_cube_pose"])] += 1
            self.assertEqual((len(cells), set(cells.values())), (36, {5}))

    def test_placing_practice_without_prior_travel_never_counts_as_full_success(self):
        with SetdownPractice(load_config()) as practice:
            for seed in range(200, 240):
                obs, info = practice.reset(seed=seed)
                if practice.start_kind == "placing":
                    break
            self.assertEqual(practice.start_kind, "placing")
            env = practice.unwrapped
            env.trace.release = (.05, 0., 0., True, True)
            env.trace.support_before_release = True
            practice.trial.bad["lost_grip_before_goal"] = .05
            info.update(is_success=True, hold_elapsed_s=2., termination_reason="success")
            with patch.object(env, "step", return_value=(obs, 0., True, False, info)):
                result = practice.step(np.zeros(6, np.float32))
            self.assertTrue(result[4]["practice_skill_reached"])
            self.assertFalse(result[4]["strict_success"])

    def test_gate_rejects_concentrated_failures_incomplete_or_repeated_trials(self):
        rows = [dict(seed=seed, initial_cube_pose=opts["cube_pose"], success=True, first_release_s=.5,
                     supported=True, opposing_grasp=True, side_lift=True, carried_into_goal=True,
                     correct_roll=True, supported_setdown=True, physical_placement=True, side_success=True,
                     physical_reason="success") for seed, opts in grid_cases(1 << 48, True)]
        for row in rows[::20]:
            row["success"] = False
        self.assertTrue(summarize(rows, "stress")["passed"])
        rows[1]["success"], rows[20]["success"] = False, True
        self.assertFalse(summarize(rows, "stress")["passed"])
        ordinary = [dict(rows[0], seed=i, success=i >= 10) for i in range(200)]
        self.assertTrue(summarize(ordinary, "ordinary")["passed"])
        self.assertFalse(summarize(ordinary[1:], "ordinary")["passed"])
        self.assertFalse(summarize(ordinary, "smoke")["passed"])
        ordinary[10]["success"] = False
        self.assertFalse(summarize(ordinary, "ordinary")["passed"])
        ordinary[10].update(success=True, seed=11)
        self.assertFalse(summarize(ordinary, "ordinary")["passed"])


class SetdownRunnerTests(unittest.TestCase):
    def test_live_checkpoint_is_separate_from_last_scored_policy(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            for steps in (10, 20):
                directory = run / "checkpoints" / str(steps)
                directory.mkdir(parents=True)
                (directory / "checkpoint.json").write_text(json.dumps(
                    {"steps": steps, "updates": steps // 2, "sha256": {"policy.zip": str(steps)}}))
            report = dict(policy_sha256="10", episodes=36, successes=15, success_rate=15/36,
                          air_releases=2, counts={}, passed=False)
            (run / "checkpoints/10/development.json").write_text(json.dumps(report))
            result = {"status": "running"}
            setdown_status(run, result, {"target_percent": 95, "exit_code": None})
            self.assertEqual(result["status"], "running")
            self.assertEqual(result["latest_checkpoint"]["steps"], 20)
            self.assertEqual(result["validation"]["steps"], 10)
            self.assertEqual(result["validation"]["reports"]["development"]["successes"], 15)

    def test_no_bc_or_other_actor_initialization(self):
        with redirect_stderr(StringIO()):
            for bad in (["--init-actor-from", "student.zip"], ["--seed", "0"], ["--workers", "0"],
                        ["--interval", "10"], ["--device", "cpu"]):
                with self.assertRaises(SystemExit):
                    setdown_args(["--run-name", "test", *bad])

    def test_optimizer_runs_during_physics_preserving_exploration_samples(self):
        dist = SimpleNamespace(exploration_mat=11, exploration_matrices=12)
        calls = []

        def train(gradient_steps, batch_size):
            calls.append(gradient_steps)
            dist.exploration_mat, dist.exploration_matrices = 20, 21

        model = SimpleNamespace(learning_starts=3, num_timesteps=0, train=train, batch_size=256,
                                actor=SimpleNamespace(action_dist=dist))
        vector = object.__new__(ParallelRollouts)
        vector.learner, vector.num_envs = model, 3
        with patch("stable_baselines3.common.vec_env.SubprocVecEnv.step_wait"):
            for step in (0, 3, 6):
                model.num_timesteps = step
                vector.step_wait()
        self.assertEqual(calls, [2, 1])
        self.assertEqual((dist.exploration_mat, dist.exploration_matrices), (11, 12))

    def test_failed_checkpoint_extends_and_only_frozen_qualifier_is_selected(self):
        model = SimpleNamespace(num_timesteps=0)
        model.learn = lambda total_timesteps, **kwargs: setattr(model, "num_timesteps", model.num_timesteps + total_timesteps)
        vector = SimpleNamespace(num_envs=1, env_method=lambda *args: None)
        scoring = SimpleNamespace(submit=lambda fn, pool, directory, digest, smoke:
                                  SimpleNamespace(done=lambda: True, result=lambda: directory.name == "16"))
        with TemporaryDirectory() as tmp, patch("edl_advanced.train_setdown.checkpoint") as save, \
                patch("edl_advanced.train_setdown.finish") as finish, \
                patch("edl_advanced.train_setdown.shutil.disk_usage", return_value=SimpleNamespace(free=10**10)):
            save.side_effect = lambda run, model, vec: (run / str(model.num_timesteps), "sealed")
            learn(Path(tmp), model, vector, 8, False, None, scoring)
            self.assertEqual(save.call_count, 2)
            finish.assert_called_once_with(Path(tmp), Path(tmp) / "16", "sealed", 24)


if __name__ == "__main__":
    unittest.main()
