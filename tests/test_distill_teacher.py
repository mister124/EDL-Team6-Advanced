import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import torch
from torch import nn

from edl_advanced import distill_teacher as kd


class DistillationTests(unittest.TestCase):
    @staticmethod
    def actor(width):
        model = nn.Module()
        model.latent_pi = nn.Sequential(nn.Linear(26, 12), nn.ReLU(), nn.Linear(12, width), nn.ReLU())
        model.mu = nn.Sequential(nn.Linear(width, 6), nn.Hardtanh(-2, 2))
        return model

    def test_feature_and_logit_fit_learns_fresh_actor_and_supports_narrower_width(self):
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(273)
            teacher = self.actor(8).double()
            original = {key: value.clone() for key, value in teacher.state_dict().items()}
            fit = torch.randn(320, 26).clamp(-1, 1)
            check = torch.randn(71, 26).clamp(-1, 1)
            expected = kd.deterministic_mean(teacher, check.double()).float()
            for width in (4, 8):
                with self.subTest(width=width), patch.object(kd, "BOX_PROBES", 64), patch.object(kd, "FEATURE_PROBES", 32):
                    student = self.actor(width)
                    before = (kd.deterministic_mean(student, check) - expected).square().mean()
                    result = kd.fit_features(teacher, student, fit, width, torch.Generator().manual_seed(7))
                    output = kd.deterministic_mean(student, check)
                    self.assertLess((output - expected).square().mean().item(), before.item())
                    self.assertEqual(len(result["retained_second_features"]), width)
                    if width == 8:
                        torch.testing.assert_close(output, expected, rtol=1e-5, atol=1e-7)
            for key, value in teacher.state_dict().items():
                self.assertTrue(torch.equal(value, original[key]))

    def test_paired_equal_totals_still_identify_lost_and_gained_layouts(self):
        def report(outcomes):
            return {"trials": [{"seed": 20+i, "initial_cube_pose": [i], "success": v}
                               for i, v in enumerate(outcomes)], "successes": sum(outcomes),
                    "interface_signature": "same", "policy_sha256": "test"}
        teacher, student = report([True, False]), report([False, True])
        comparison = kd.paired(teacher, student)
        self.assertEqual(comparison["same_success_outcome"], 0)
        self.assertEqual(comparison["teacher_only_success_seeds"], [20])
        self.assertEqual(comparison["student_only_success_seeds"], [21])
        student["trials"][0]["initial_cube_pose"] = [99]
        with self.assertRaisesRegex(ValueError, "identical starting layouts"):
            kd.paired(teacher, student)

    def test_changed_teacher_or_replay_is_rejected_before_training(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(kd, "verify_run_sources"):
            run = Path(tmp)
            policy = run / "policy_final.zip"
            policy.write_bytes(b"original policy")
            digest = kd.sha256(policy)
            ckpt = run / "checkpoints" / "20"
            ckpt.mkdir(parents=True)
            (ckpt / "replay.pkl").write_bytes(b"changed replay")
            (run / "run_config.json").write_text(json.dumps({
                "effective": {"controller": "bounded", "smoke": False},
                "interface": {"control_candidate": "bounded_ik_post_fk_candidate_v1"}}))
            (run / "metrics.json").write_text(json.dumps({
                "checkpoint": "checkpoints/20", "steps_completed": 20, "policy_sha256": digest}))
            (ckpt / "checkpoint.json").write_text(json.dumps({
                "steps": 20, "sha256": {"policy.zip": digest, "replay.pkl": "old"}}))
            with self.assertRaisesRegex(ValueError, "replay hash"):
                kd.teacher_inputs(policy)
            policy.write_bytes(b"other policy")
            with self.assertRaisesRegex(ValueError, "sealed"):
                kd.teacher_inputs(policy)
