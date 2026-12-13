from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced import distill_setdown as distill
from edl_advanced import setdown_evaluation as scoring
from edl_advanced.distill_teacher import METHOD
from edl_advanced.teacher_setdown import SetdownEvaluation
from scripts.run_experiment import setdown_student_args


class SetdownStudentTests(unittest.TestCase):
    def test_replay_distillation_requires_checkpoint_and_valid_run(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            manifest = Path(tmp) / "checkpoint.json"
            argv = ["--run-name", "student", "--teacher", str(manifest)]
            with self.assertRaises(SystemExit):
                setdown_student_args(argv)
            manifest.touch()
            self.assertEqual(setdown_student_args(argv).teacher, manifest.resolve())
            for bad in (["--workers", "0"], ["--seed", "0"], ["--run-name", ".."], ["--device", "cpu"]):
                with self.assertRaises(SystemExit):
                    setdown_student_args(argv + bad)

    def test_known_and_post_freeze_starts_are_disjoint(self):
        receipt = dict(policy_sha256="teacher", stress_seed=1 << 48, ordinary_seed=1 << 49)
        batches = distill.evaluation_cases(receipt, "teacher", 1 << 50)
        self.assertEqual({k: len(v) for k, v in batches.items()},
                         {"development": 36, "stress": 180, "ordinary": 200, "fresh": 200})
        self.assertEqual(batches["stress"], scoring.grid_cases(1 << 48, True))
        for name, start in (("ordinary", 1 << 49), ("fresh", 1 << 50)):
            self.assertEqual(batches[name], [(start + i, {}) for i in range(200)])
        with self.assertRaisesRegex(ValueError, "different policy"):
            distill.evaluation_cases(receipt, "changed", 1 << 50)
        with self.assertRaisesRegex(ValueError, "overlap"):
            distill.evaluation_cases(receipt, "teacher", (1 << 49) + 199)

    def test_comparison_checks_robot_start_as_well_as_cube(self):
        cases = [(77, dict(arm_offset=[.01, -.02]))]
        row = dict(seed=77, initial_cube_pose=[.3, 0., .2], arm_offset=[.01, -.02], success=True)
        teacher = dict(interface_signature="fixed", trials=[row], successes=1, policy_sha256="teacher")
        student = dict(teacher, trials=[dict(row, success=False)], successes=0, policy_sha256="student")
        self.assertEqual(distill.compare(cases, teacher, student)["teacher_only_success_seeds"], [77])
        student["trials"][0]["arm_offset"] = [0., 0.]
        with self.assertRaisesRegex(ValueError, "arm offset"):
            distill.compare(cases, teacher, student)
        cases[0][1]["cube_pose"] = [.31, 0., .2]
        with self.assertRaisesRegex(ValueError, "cube pose"):
            distill.compare(cases, teacher, teacher)

    def test_reloaded_student_must_match_teacher_and_supervised_method(self):
        student = SimpleNamespace(imitation_training={"teacher_sha256": "other", "method": METHOD})
        with patch.object(distill, "PairedEvaluation"), patch.object(distill.torch, "set_num_threads"), \
                patch.object(distill, "checked_actor", side_effect=[object(), student]) as check, \
                patch.multiple(distill, evaluation=None, teacher_actor=None, student_actor=None, create=True):
            with self.assertRaisesRegex(ValueError, "different teacher"):
                distill.init_pair({}, "teacher.zip", "teacher", "student.zip", "student")
            self.assertEqual(check.call_args_list[0].kwargs, {})
            self.assertEqual(check.call_args_list[1].kwargs, {"student": True})

    def test_paired_trial_matches_original_strict_evaluator(self):
        # End a stationary trial after one step, using real contact physics and both scoring paths.
        def truncated(step):
            def single_step(action):
                obs, reward, done, _, info = step(action)
                return obs, reward, done, True, info
            return single_step

        actor = SimpleNamespace(predict=lambda obs, deterministic: (np.zeros(6, np.float32), None))
        with SetdownEvaluation(reward_variant="improved") as original, \
                distill.PairedEvaluation(reward_variant="improved") as paired, \
                patch.object(scoring, "evaluation_env", original, create=True), \
                patch.object(scoring, "cached", ("hash", actor), create=True):
            for env in (original, paired):
                env.step = truncated(env.step)
            for seed, options in (scoring.grid_cases(1 << 48, True)[0], (1 << 49, {})):
                expected = scoring.run_trial((None, "hash", seed, options))
                self.assertEqual(paired.trial(actor, seed, options), expected)
                self.assertFalse(expected["success"])
                np.testing.assert_array_equal(original.reset(seed=seed)[0], paired.reset(seed=seed)[0])
