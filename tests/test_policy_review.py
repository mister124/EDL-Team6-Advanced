from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from stable_baselines3 import SAC
from stable_baselines3.sac.policies import SACPolicy

from edl_advanced.environment_factory import make_environment
from edl_advanced.first_lift_policy import FirstLiftPolicy
from edl_advanced.placement_policy import PlacementPolicy
from edl_advanced.policy_review import require_learned_actions, review_policy


class CustomPolicy(SACPolicy):
    """Even an apparently harmless unreviewed subclass cannot self-certify."""


class PolicyReviewTests(unittest.TestCase):
    def setUp(self):
        self.env = make_environment("bounded")
        self.addCleanup(self.env.close)

    def model(self, policy="MlpPolicy", **kwargs):
        model = SAC(policy, self.env, device="cpu", seed=42, buffer_size=10,
                    policy_kwargs={"net_arch": [8], **kwargs})
        # Synthetic counters for validation of the gate, not measured RL results.
        model.num_timesteps = 96
        model._n_updates = 64
        return model

    def test_stock_actor_passes_structural_gate_without_claiming_training_or_course_approval(self):
        report = require_learned_actions(self.model())
        self.assertTrue(report["rl_policy_used"])
        self.assertEqual(report["policy_action_authority"], "learned_actor")
        self.assertFalse(report["policy_review"]["training_provenance_verified"])
        self.assertFalse(report["policy_review"]["course_approval_verified"])

    def test_zero_updates_custom_subclass_and_demo_markers_do_not_pass(self):
        empty = self.model()
        empty._n_updates = 0
        demo = self.model()
        demo.placement_metadata = {"additional_sac_updates": 0}
        for model in (empty, demo, self.model(CustomPolicy)):
            with self.subTest(policy=type(model.policy).__name__), self.assertRaisesRegex(ValueError, "Final evaluation"):
                require_learned_actions(model)
        self.assertEqual(review_policy(self.model(CustomPolicy))["policy_action_authority"], "unreviewed_custom")

    def test_rule_assisted_actors_remain_development_even_inside_sac_archives(self):
        for policy, kwargs in [(PlacementPolicy, {}), (FirstLiftPolicy, {"align_open_hand": True}),
                               (FirstLiftPolicy, {"limit_grasp_yaw": True})]:
            with self.subTest(policy=policy.__name__, kwargs=kwargs):
                model = self.model(policy, **kwargs)
                obs, _ = self.env.reset(seed=42008)
                before = model.predict(obs, deterministic=True)[0]
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "policy.zip"
                    model.save(path)
                    restored = SAC.load(path, device="cpu")
                report = review_policy(restored)
                self.assertTrue(report["learned_policy_used"])
                self.assertFalse(report["rl_policy_used"])
                self.assertTrue(report["policy_review"]["task_rule_assistance"])
                self.assertIn("geometry_threshold_switches_grasp_and_placement_heads", report["policy_review"]["task_rules"])
                if policy is FirstLiftPolicy:
                    self.assertIn("cube_face_and_height_thresholds_override_gripper_closure", report["policy_review"]["task_rules"])
                with self.assertRaisesRegex(ValueError, "rule_assisted"):
                    require_learned_actions(restored)
                np.testing.assert_array_equal(before, restored.predict(obs, deterministic=True)[0])

    def test_instance_override_of_stock_actor_is_not_silently_accepted(self):
        model = self.model()
        model.actor.get_action_dist_params = lambda obs: None
        self.assertEqual(review_policy(model)["policy_action_authority"], "unreviewed_custom")
        with self.assertRaises(ValueError):
            require_learned_actions(model)

    def test_final_cli_rejects_assisted_archive_before_any_rollout_or_output(self):
        from edl_advanced.evaluate import main

        for policy in (PlacementPolicy, FirstLiftPolicy, CustomPolicy):
            with self.subTest(policy=policy.__name__), tempfile.TemporaryDirectory() as directory:
                run = Path(directory)
                output = run / "must_not_exist.json"
                (run / "policy_final.zip").write_bytes(b"trusted-load-is-mocked-in-this-test")
                snapshot = {"config": self.env.config, "interface": self.env.interface_spec(),
                            "interface_signature": self.env.interface_signature,
                            "effective": {"controller": "bounded", "reward_variant": "baseline", "smoke": False}}
                (run / "run_config.json").write_text(json.dumps(snapshot), encoding="utf-8")
                with patch("sys.argv", ["evaluate", "--run-dir", str(run), "--final", "--output", str(output)]), \
                        patch("edl_advanced.evaluate.verify_run_sources"), \
                        patch("stable_baselines3.SAC.load", return_value=self.model(policy)), \
                        patch("edl_advanced.evaluate.evaluate_model") as rollout:
                    with self.assertRaisesRegex(ValueError, "Final evaluation"):
                        main()
                    rollout.assert_not_called()
                self.assertFalse(output.exists())

    def test_bounded_command_does_not_choose_grip_or_motion_from_cube_pose_or_task_stage(self):
        for action in (np.array([.2, -.1, .1, .1, -.2, -1.], dtype=np.float32),
                       np.array([0., 0., 0., 0., 0., 1.], dtype=np.float32)):
            commands = []
            for pose, lifted in [([.27, -.06, -.7], False), ([.33, .06, .7], True)]:
                self.env.reset(seed=42008, options={"cube_pose": pose})
                self.env.monitor.lifted = lifted
                self.env.task_state["placement_candidate"] = lifted
                commands.append(self.env._command(action))
            np.testing.assert_allclose(commands[0], commands[1], atol=1e-12, rtol=0)
            expected_grip = self.env.control["gripper_range_rad"][0 if action[-1] == -1 else 1]
            self.assertAlmostEqual(commands[0][-1], expected_grip)
            self.assertEqual(self.env.physics_steps, 0)


if __name__ == "__main__":
    unittest.main()
