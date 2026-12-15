import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from edl_advanced import compare_face_setdown as compare
from edl_advanced.face_landing import FaceEvaluation, floor_corners
from edl_advanced.setdown_evaluation import DEV_SEED, grid_cases
from edl_advanced.train_teacher import write_json


class FaceComparisonTests(unittest.TestCase):
    def test_explicit_comparison_reuses_every_pose_and_rejects_altered_protocol(self):
        with FaceEvaluation() as env, TemporaryDirectory() as tmp:
            cases = compare.fresh_cases(env, [])
            protocol = Path(tmp) / "protocol.json"
            spec = dict(ordinary_paired_cases=cases, rules=compare.face.PROTOCOL,
                        interface_signature=env.interface_signature, config=env.config)
            write_json(protocol, spec)
            self.assertEqual(cases, compare.fresh_cases(env, [], protocol))
            cases[-1]["initial_cube_pose"][1] += .0001
            protocol.write_text(json.dumps(spec), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "pose differs"):
                compare.fresh_cases(env, [], protocol)

    def test_fresh_ordinary_poses_are_paired_and_prior_seeds_or_poses_are_rejected(self):
        with FaceEvaluation() as env, TemporaryDirectory() as tmp, \
                patch.object(compare.secrets, "randbits", return_value=1234):
            cases = compare.fresh_cases(env, [])
            self.assertEqual(len({r["seed"] for r in cases}), 200)
            self.assertEqual(len({tuple(r["initial_cube_pose"]) for r in cases}), 200)
            rows = [dict(case, arm_offset=[0., 0.]) for case in cases]
            compare.verify_pairs(rows, cases)
            for bad in (rows[1:], rows[::-1], [dict(rows[0], arm_offset=[0., .01]), *rows[1:]],
                        [dict(rows[0], initial_cube_pose=rows[1]["initial_cube_pose"]), *rows[1:]]):
                with self.assertRaises(ValueError):
                    compare.verify_pairs(bad, cases)
            prior = Path(tmp) / "ordinary.json"
            for row in (dict(cases[0], seed=1), dict(cases[0], initial_cube_pose=[.31, 0., 0.])):
                prior.write_text(json.dumps({"trials": [row]}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    compare.fresh_cases(env, [prior])

    def test_selection_uses_all_legacy_wins_and_checks_frozen_policy_hash(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            write_json(run / "run_config.json", {"protocol": compare.face.PROTOCOL,
                       "effective": {"workers": 6, "smoke": False, "method": compare.METHOD}})
            for step in (1, 2):
                folder = run / "checkpoints" / str(step)
                folder.mkdir(parents=True)
                rows = [dict(seed=seed, initial_cube_pose=opts["cube_pose"], arm_offset=[0., 0.],
                             success=False, safe_landing_success=False, legacy_success=True,
                             three_point_release=False, level_landing=True, first_release_s=1.,
                             supported=True, opposing_grasp=True, side_lift=True, carried_into_goal=True,
                             correct_roll=True, supported_setdown=True, physical_placement=True,
                             side_success=True, physical_reason="success")
                        for seed, opts in grid_cases(DEV_SEED, False)]
                rows[-1]["legacy_success"] = step == 2
                result = compare.face.summarize(rows, "development")
                write_json(folder / "development.json", {**result, "trials": rows, "policy_sha256": "reported"})
                write_json(folder / "checkpoint.json", {})
            state = {"steps": 2, "updates": 3, "sha256": {"policy.zip": "different"}}
            with patch.object(compare, "verify_parent", return_value=state) as verify:
                with self.assertRaisesRegex(ValueError, "differs"):
                    compare.selected_runs([run], None)
                verify.assert_called_once()
                self.assertEqual(verify.call_args.args[0], folder / "checkpoint.json")
                with self.assertRaisesRegex(ValueError, "differs"):
                    compare.selected_runs([run], None, steps=[1])
                self.assertEqual(verify.call_args.args[0].parent.name, "1")

    def test_first_contact_diagnostic_does_not_change_physics(self):
        with FaceEvaluation() as expected, compare.ContactEvaluation() as measured:
            for env in (expected, measured):
                env.reset(seed=1234)
                # Trigger only the monitoring path on a cube settling from its reset pose.
                env.monitor.grasped = env.monitor.lifted = True
            first = None
            for _ in range(2):
                a, b = [env.step(np.zeros(6, np.float32)) for env in (expected, measured)]
                np.testing.assert_array_equal(a[0], b[0])
                self.assertEqual(a[1:], b[1:])
                if first is None:
                    first = measured.first_contacts
                self.assertEqual(first, measured.first_contacts)
                self.assertEqual(expected.landing.report({"success": False}),
                                 measured.landing.report({"success": False}))
                if a[2] or a[3]:
                    break
            self.assertEqual(first, 4)
            self.assertEqual(len(floor_corners(measured, measured._state())[0]), 4)
            measured.reset(seed=1234)
            self.assertIsNone(measured.first_contacts)


if __name__ == "__main__":
    unittest.main()
