from types import SimpleNamespace
import unittest

import numpy as np
import torch

from edl_advanced.teacher_episode_search import apply_parameters, generation, score_episode


class EpisodeSearchTests(unittest.TestCase):
    def test_perturbation_folds_into_existing_affine_output_and_zero_restores_parent(self):
        rng = np.random.default_rng(21)
        layer = torch.nn.Linear(8, 6)
        model = SimpleNamespace(actor=SimpleNamespace(mu=torch.nn.Sequential(layer)))
        w, b = (p.detach().numpy().copy() for p in (layer.weight, layer.bias))
        center, directions = rng.normal(size=8), rng.normal(size=(3, 8))
        basis = (w, b, center, directions)
        params = rng.normal(size=(6, 4))
        hidden = rng.normal(size=(32, 8))
        apply_parameters(model, basis, params)
        expected = hidden @ w.T + b + params[:, 0] + (hidden - center) @ directions.T @ params[:, 1:].T
        np.testing.assert_allclose(layer(torch.tensor(hidden).float()).detach().numpy(), expected, atol=3e-6)
        apply_parameters(model, basis, np.zeros_like(params))
        np.testing.assert_array_equal(layer.weight.detach().numpy(), w)
        np.testing.assert_array_equal(layer.bias.detach().numpy(), b)

    def test_population_and_retest_use_paired_resets_and_preserve_incumbent_on_ties(self):
        groups = []
        class Pool:
            def map(self, _, work):
                work = list(work)
                groups.append([tuple(seeds.tolist()) for _, seeds, _ in work])
                return [[{"steps": 3, "success": False, "score": 0.} for _ in seeds] for _, seeds, _ in work]
        initial = dict(incumbent=np.ones((6, 4)), mean=np.zeros((6, 4)), spread=np.full((6, 4), .3))
        after, record = generation(Pool(), np.random.default_rng(77), initial, False)
        self.assertEqual(record["winner"], 0)
        np.testing.assert_array_equal(after["incumbent"], initial["incumbent"])
        self.assertEqual([len(set(group)) for group in groups], [1, 1])
        self.assertFalse(set(groups[0][0]).intersection(groups[1][0]))
        self.assertEqual(record["controls"], (12 * 6 + 3 * 10) * 3)

    def test_empty_hand_rollout_uses_every_native_action_and_physical_success(self):
        actions = []
        wanted = np.arange(6, dtype=float) / 6.
        class Raw:
            def reset(self, seed):
                self.ticks = 0
                return np.full(26, seed), {}
            def _state(self):
                return {"both_jaws_loaded": self.ticks == 1}
            def step(self, action):
                actions.append(action.copy())
                self.ticks += 1
                done = self.ticks == 2
                return np.zeros(26), 0., done, False, dict(lifted=True, grasped=True,
                    cube_xyz=[.39, 0., .01], is_success=done, hold_elapsed_s=2. if done else 0.,
                    termination_reason="success" if done else "")
        model = SimpleNamespace(predict=lambda _, deterministic: (wanted, None))
        partial = score_episode(Raw(), model, 23, 1)
        self.assertFalse(partial["success"])
        self.assertEqual(partial["reason"], "training_cutoff")
        completed = score_episode(Raw(), model, 24, 3)
        self.assertEqual((completed["steps"], completed["success"], completed["hold_s"]), (2, True, 2.))
        self.assertGreater(completed["score"], partial["score"] + 100.)
        np.testing.assert_array_equal(actions, np.tile(wanted, (3, 1)))
