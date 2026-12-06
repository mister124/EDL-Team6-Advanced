from importlib.util import find_spec
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import gymnasium as gym
import numpy as np

from edl_advanced.env import ENVIRONMENT_VERSION
from edl_advanced.evaluate import evaluate_model
from scripts.record_policy import check_evaluated_policy, check_evaluation_source, digest, encode, recording_seeds, verify_replay
from edl_advanced import evaluate


class PolicyRecordingTests(unittest.TestCase):
    def test_provenance_checks_support_legacy_config_hash_and_require_evaluator_identity(self):
        evidence = {"evaluator_source_sha256": digest(Path(evaluate.__file__)), "environment_version": ENVIRONMENT_VERSION}
        check_evaluation_source(evidence, "expected-config")
        check_evaluation_source(dict(evidence, run_config_sha256="expected-config"), "expected-config")
        with self.assertRaisesRegex(ValueError, "configuration SHA256"):
            check_evaluation_source(dict(evidence, run_config_sha256="different"), "expected-config")
        with self.assertRaisesRegex(ValueError, "environment version"):
            check_evaluation_source(dict(evidence, environment_version="other"), "expected-config")
        with self.assertRaisesRegex(ValueError, "Evaluator SHA256"):
            check_evaluation_source(dict(evidence, evaluator_source_sha256="different"), "expected-config")
        with self.assertRaisesRegex(ValueError, "Policy review SHA256"):
            check_evaluation_source(dict(evidence, policy_review={}, policy_review_source_sha256="different"), "expected-config")
        del evidence["evaluator_source_sha256"]
        with self.assertRaisesRegex(ValueError, "produce a new JSON"):
            check_evaluation_source(evidence, "expected-config")

    def test_loaded_policy_must_match_both_recorded_training_counters(self):
        model = SimpleNamespace(num_timesteps=96, _n_updates=64)
        evidence = {"model_timesteps": 96, "gradient_updates": 64}
        check_evaluated_policy(model, evidence)
        for key in evidence:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "training counters"):
                check_evaluated_policy(model, dict(evidence, **{key: 1}))

    def test_final_mode_rejects_smoke_and_missing_or_reordered_trials(self):
        evidence = {"final_seed_evaluation": True, "smoke_model": False, "rl_policy_used": True,
                    "policy_review": {"final_action_gate_passed": True},
                    "episodes": 10, "trials": [{"seed": i} for i in range(10)]}
        self.assertEqual(recording_seeds(evidence, True, False), list(range(10)))
        with self.assertRaisesRegex(ValueError, "smoke policy"):
            recording_seeds(evidence, True, True)
        evidence["trials"].reverse()
        with self.assertRaisesRegex(ValueError, "seed order"):
            recording_seeds(evidence, True, False)
        evidence["trials"].pop()
        with self.assertRaisesRegex(ValueError, "all trials"):
            recording_seeds(evidence, True, False)

    def test_development_mode_reserves_final_seeds(self):
        evidence = {"final_seed_evaluation": False, "smoke_model": True, "rl_policy_used": True,
                    "episodes": 1, "trials": [{"seed": 0}]}
        with self.assertRaisesRegex(ValueError, "validation seeds"):
            recording_seeds(evidence, False, True)

    def test_hybrid_development_is_recordable_but_final_requires_new_review(self):
        evidence = {"final_seed_evaluation": False, "smoke_model": False, "rl_policy_used": False,
                    "learned_policy_used": True, "policy_review": {"final_action_gate_passed": False},
                    "episodes": 1, "trials": [{"seed": 20000}]}
        self.assertEqual(recording_seeds(evidence, False, False), [20000])
        evidence.update(final_seed_evaluation=True, episodes=10, trials=[{"seed": i} for i in range(10)])
        with self.assertRaisesRegex(ValueError, "fresh learned-action"):
            recording_seeds(evidence, True, False)
        evidence["rl_policy_used"] = True  # Old label alone is insufficient.
        del evidence["policy_review"]
        with self.assertRaisesRegex(ValueError, "fresh learned-action"):
            recording_seeds(evidence, True, False)

    def test_replay_cannot_hide_a_different_failure(self):
        expected = {"episodes": 1, "successes": 0, "trials": [
            {"seed": 20, "steps": 2, "success": False, "termination_reason": "time_limit"}]}
        actual = {**expected, "trials": [dict(expected["trials"][0], termination_reason="cube_invalid_height")]}
        with self.assertRaisesRegex(ValueError, "termination_reason"):
            verify_replay(expected, actual)

    @unittest.skipUnless(find_spec("av"), "optional PyAV recorder dependency")
    def test_mp4_keeps_partial_terminal_intervals_and_every_failure(self):
        import av

        class ShortEpisode(gym.Env):
            interface_signature = "test"
            model = SimpleNamespace(opt=SimpleNamespace(timestep=.002))
            control = {"frame_skip": 25}
            observation_space = action_space = gym.spaces.Box(-1., 1., shape=(1,))

            def reset(self, *, seed=None, options=None):
                self.physics_steps = 0
                return np.zeros(1), {"initial_cube_pose": [0., 0., 0.], "elapsed_s": 0., "termination_reason": ""}

            def step(self, action):
                self.physics_steps += 25 if self.physics_steps == 0 else 7
                done = self.physics_steps == 32
                info = {"elapsed_s": self.physics_steps * .002, "is_success": False,
                        "termination_reason": "cube_invalid_height" if done else "", "grasped": False,
                        "lifted": False, "hold_elapsed_s": 0., "cube_xyz": [0., 0., 0.]}
                return np.zeros(1), 0., done, False, info

            def render(self):
                return np.zeros((128, 320, 3), dtype=np.uint8)

        env = ShortEpisode()
        model = SimpleNamespace(interface_signature="test", environment_version=ENVIRONMENT_VERSION,
                                observation_space=env.observation_space, action_space=env.action_space,
                                predict=lambda obs, deterministic: (np.zeros(1), None))
        seeds = [20, 21]
        expected = evaluate_model(model, env, seeds)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.mp4"
            manifest = encode(path, model, env, seeds, "DEVELOPMENT", expected)
            with av.open(str(path)) as video:
                times = [float(frame.pts * frame.time_base) for frame in video.decode(video=0)]
        self.assertEqual(manifest["result"]["trials"], expected["trials"])
        self.assertEqual(manifest["result"]["successes"], 0)
        self.assertEqual(manifest["encoded_frames"], len(times))
        self.assertEqual(len(times), 6 + 60)
        np.testing.assert_allclose(times[:7], [0., .05, .064, .114, .164, .178, .228], atol=.0001)


if __name__ == "__main__":
    unittest.main()
