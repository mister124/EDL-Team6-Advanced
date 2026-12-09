import json
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import continue_teacher as follow


class TeacherContinuationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.goal = self.root / "goal.json"
        self.report = self.root / "score.json"
        self.policy = self.root / "policy.zip"
        self.policy.write_bytes(b"unit test checkpoint")

    def report_for(self, successes):
        trials = [{"seed": 100 + i, "success": i < successes, "termination_reason": "success" if i < successes else "time_limit",
                   "grasped": i < successes, "lifted": i < successes, "hold_elapsed_s": 2. if i < successes else 0.,
                   "elapsed_s": 10. if i < successes else 30.} for i in range(50)]
        return {"episodes": 50, "successes": successes, "trials": trials, "policy_sha256": follow.digest(self.policy),
                "learned_policy_used": True, "rl_policy_used": True, "simulation_state_observation": True,
                "policy_action_authority": "learned_actor",
                "policy_review": {"final_action_gate_passed": True, "task_rule_assistance": False}}

    def write_report(self, data):
        self.report.write_text(json.dumps(data), encoding="utf-8")

    def test_only_fifty_verified_trials_at_threshold_publish_first_receipt(self):
        self.write_report(self.report_for(44))
        self.assertFalse(follow.record_if_met(self.report, self.policy, self.goal, 100))
        self.assertFalse(self.goal.exists())
        self.write_report(self.report_for(45))
        self.assertTrue(follow.record_if_met(self.report, self.policy, self.goal, 100))
        winner = self.goal.read_bytes()
        self.assertEqual(follow.load(self.goal)["successes"], 45)
        runner_up = self.root / "second.json"
        runner_up.write_text(json.dumps(self.report_for(49)), encoding="utf-8")
        self.assertTrue(follow.record_if_met(runner_up, self.policy, self.goal))
        self.assertEqual(winner, self.goal.read_bytes())

    def test_rejects_an_incomplete_placement_wrong_bank_aided_model_and_wrong_bytes(self):
        for key, value in (("grasped", False), ("lifted", False), ("hold_elapsed_s", 1.9),
                           ("elapsed_s", 30.5), ("termination_reason", "time_limit"), ("seed", 101)):
            with self.subTest(key=key):
                data = self.report_for(45)
                data["trials"][0][key] = value
                self.write_report(data)
                with self.assertRaises(ValueError):
                    follow.verify_score(self.report, self.policy)
        data = self.report_for(50)
        self.write_report(data)
        with self.assertRaises(ValueError):
            follow.verify_score(self.report, self.policy, expected_seed=200)
        data["policy_review"]["task_rule_assistance"] = True
        self.write_report(data)
        with self.assertRaises(ValueError):
            follow.verify_score(self.report, self.policy)
        self.write_report(self.report_for(50))
        self.policy.write_bytes(b"different checkpoint")
        with self.assertRaises(ValueError):
            follow.verify_score(self.report, self.policy)
        self.assertFalse(self.goal.exists())

    def test_end_of_budget_extends_last_seal_and_uses_new_seed_and_name(self):
        manifest = self.root / "checkpoints/480000/checkpoint.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"steps":480000}', encoding="utf-8")
        metrics = {"steps_completed": 480000, "checkpoint": "checkpoints\\480000"}
        settings = {"workers": 4, "seed": 71211, "device": "cuda", "interval": 40000}
        for profile in ("progress", "contact"):
            name, cmd, parent = follow.resume_command("python", "teacher", self.root, metrics,
                                                     dict(settings, profile=profile), 240000)
            self.assertEqual(name, "teacher_to_720000")
            self.assertEqual(parent, manifest)
            self.assertEqual(cmd[cmd.index("--resume-from") + 1], str(manifest.resolve()))
            self.assertEqual(cmd[cmd.index("--seed") + 1], "71216")
            self.assertEqual(cmd[cmd.index("--steps") + 1], "720000")
            self.assertEqual("--profile" in cmd, profile == "contact")
        with self.assertRaises(ValueError):
            follow.resume_command("python", "teacher", self.root, dict(metrics, steps_completed=479000), settings, 240000)
        self.assertIn("--revisit-states", follow.resume_command("python", "teacher", self.root, metrics,
                                                               settings, 240000, revisit_on_extension=True)[1])
        self.assertIn("--revisit-states", follow.resume_command("python", "teacher", self.root, metrics,
                                                               dict(settings, revisit_states=True), 240000)[1])
        established = dict(settings, revisit_states=True)
        self.assertNotIn("--full-task-practice", follow.resume_command("python", "teacher", self.root, metrics,
                         established, 240000, full_task_after=720000)[1])
        self.assertIn("--full-task-practice", follow.resume_command("python", "teacher", self.root, metrics,
                      established, 240000, full_task_after=480000)[1])
        full = dict(established, full_task_practice=True)
        self.assertNotIn("--balance-empty", follow.resume_command("python", "teacher", self.root, metrics,
                         full, 240000, balance_empty_after=720000)[1])
        self.assertIn("--balance-empty", follow.resume_command("python", "teacher", self.root, metrics,
                      full, 240000, balance_empty_after=480000)[1])
        with self.assertRaises(ValueError):
            follow.resume_command("python", "teacher", self.root, metrics, established, 240000, balance_empty_after=1)
        with self.assertRaises(ValueError):
            follow.resume_command("python", "teacher", self.root, metrics, dict(settings, profile="contact"),
                                  240000, revisit_on_extension=True)

    def test_reads_a_report_being_published(self):
        with patch.object(Path, "read_text", side_effect=["{", '{"episodes":50}']), patch.object(follow.time, "sleep"):
            self.assertEqual(follow.load(self.report), {"episodes": 50})

    def test_reward_only_ppo_continues_in_ppo_decisions(self):
        manifest = self.root / "checkpoints/65536/checkpoint.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"steps":65536}')
        metrics = {"steps_completed": 65536, "checkpoint": "checkpoints/65536"}
        settings = {"method": "online PPO on counterfactual physical returns", "workers": 2, "seed": 71616,
                    "interval": 8192, "device": "cpu"}
        name, cmd, _ = follow.resume_command("python", "ppo", self.root, metrics, settings, 65536)
        self.assertEqual(name, "ppo_to_131072")
        self.assertIn("teacher-physics-ppo", cmd)
        self.assertNotIn("--profile", cmd)
        _, command, _ = follow.resume_command("python", "sac", self.root, metrics,
                    dict(settings, method="online SAC on counterfactual physical returns"), 65536)
        self.assertIn("teacher-physics-sac", command)

    def test_completed_run_opens_fresh_batches_and_resumes_last_checkpoint_until_target(self):
        runs = self.root / "runs"
        (runs / "process_logs").mkdir(parents=True)
        def finished(name, steps, seed):
            run = runs / name
            last = run / f"checkpoints/{steps}"
            last.mkdir(parents=True)
            (last / "checkpoint.json").write_text(json.dumps({"steps": steps}))
            (run / "metrics.json").write_text(json.dumps({"steps_completed": steps, "checkpoint": f"checkpoints/{steps}"}))
            settings = {"method": "online SAC, physical reward and reset curriculum", "smoke": False, "seed": seed,
                        "profile": "contact", "workers": 2, "device": "cpu", "interval": 40000}
            (run / "run_config.json").write_text(json.dumps({"effective": settings, "demonstrations": 0, "supervised_updates": 0}))
            (run / "policy_best.zip").write_bytes(self.policy.read_bytes())

        finished("teacher", 480000, 900)
        def evaluate(command, **kwargs):
            start = int(command[command.index("--seed-start") + 1])
            data = self.report_for(44 if start == 100 else 45)
            for row in data["trials"]:
                row["seed"] += start - 100
            Path(command[command.index("--output") + 1]).write_text(json.dumps(data))

        def resume(command, **kwargs):
            self.assertEqual(command[command.index("--seed") + 1], "903")
            self.assertEqual(command[command.index("--steps") + 1], "720000")
            self.assertEqual(Path(command[command.index("--resume-from") + 1]).parent.name, "480000")
            finished("teacher_to_720000", 720000, 903)

        args = Namespace(checkout=self.root, goal=self.goal, run_name="teacher", increment=240000, challenge_seed=100,
                         revisit_on_extension=False)
        with patch.object(follow.subprocess, "run", side_effect=evaluate) as evaluate_mock, \
                patch.object(follow.subprocess, "Popen", side_effect=resume) as resume_mock, patch("builtins.print"):
            follow.follow(args)
        self.assertEqual(evaluate_mock.call_count, 2)
        resume_mock.assert_called_once()
        goal = follow.load(self.goal)
        self.assertEqual(goal["successes"], 45)
        self.assertEqual(Path(goal["report"]).name, "budget_development_150.json")
