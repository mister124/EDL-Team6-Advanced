from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch
from stable_baselines3 import PPO

from edl_advanced.env import load_config
from edl_advanced.environment_factory import make_environment
from edl_advanced.policy_review import load_run_policy, require_learned_actions, review_policy
from edl_advanced.student_data import PLAN
from edl_advanced.train_student import TrainingLayouts


class DirectStudentTests(unittest.TestCase):
    def test_ppo_review_requires_a_stock_actor_with_real_optimizer_steps(self):
        env = make_environment("bounded")
        self.addCleanup(env.close)
        model = PPO("MlpPolicy", env, n_steps=8, batch_size=8, n_epochs=1, seed=742, device="cpu",
                    policy_kwargs={"activation_fn": torch.nn.ReLU, "net_arch": [8]})
        self.assertEqual(review_policy(model)["policy_action_authority"], "learned_actor")
        # Imitation uses its own optimizer. Merely advancing stored counters cannot pass the RL check.
        model.num_timesteps, model._n_updates = 8, 1
        with self.assertRaises(ValueError):
            require_learned_actions(model)
        model.learn(8)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "student.zip"
            model.save(path)
            restored = load_run_policy(path, {"effective": {"method": "distillation, DAgger, PPO"}}, "cpu")
        report = require_learned_actions(restored)["policy_review"]
        self.assertEqual(report["ppo_actor_optimizer_steps"], 1)
        self.assertFalse(report["task_rule_assistance"])
        original_forward = restored.policy.action_net.forward
        restored.policy.action_net.forward = lambda z: original_forward(z)
        with self.assertRaises(ValueError):
            require_learned_actions(restored)

    def test_training_reset_streams_are_separate_and_step_receives_the_student_action(self):
        config = load_config()
        worker = TrainingLayouts(config, 1, 4)
        ordinary = make_environment("bounded", config=config, reward_variant="improved")
        self.addCleanup(worker.close)
        self.addCleanup(ordinary.close)
        for seed in [PLAN["rl_seed_start"] + 1, PLAN["rl_seed_start"] + 5]:
            obs, _ = worker.reset(seed=742)
            np.testing.assert_array_equal(obs, ordinary.reset(seed=seed)[0])
            action = np.array([.2, -.1, .1, -.3, .3, .71], np.float32)
            left, right = worker.step(action), ordinary.step(action)
            np.testing.assert_array_equal(left[0], right[0])
            self.assertEqual(left[1:4], right[1:4])
        self.assertEqual(len(worker.used_poses), 2)
        splits = [set(range(start, start + size)) for start, size in
                  (PLAN[key] for key in ("demonstrations", "dagger_1", "dagger_2", "validation", "holdout"))]
        self.assertEqual(sum(map(len, splits)), len(set.union(*splits)))
        self.assertTrue(set(range(10)).isdisjoint(set.union(*splits)))
