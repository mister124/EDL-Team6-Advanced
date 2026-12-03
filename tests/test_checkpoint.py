import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import torch

from edl_advanced.checkpoint import RecoverableSAC, RecoveryWriter, read_recovery, restore_random_state
from edl_advanced.evaluate import resolve_policy_device


class PolicyDeviceTests(unittest.TestCase):
    def test_requested_cuda_cannot_silently_fall_back_to_cpu(self):
        with patch("torch.cuda.is_available", return_value=False):
            self.assertEqual(resolve_policy_device("cpu"), torch.device("cpu"))
            with self.assertRaisesRegex(ValueError, "CUDA requested but unavailable"):
                resolve_policy_device("cuda")

    @unittest.skipUnless(torch.cuda.is_available(), "requires a CUDA-capable test machine")
    def test_cuda_checkpoint_continues_the_policy_rng_sequence(self):
        from edl_advanced.environment_factory import make_environment

        env = make_environment("bounded")
        try:
            with tempfile.TemporaryDirectory() as directory, torch.random.fork_rng(devices=[torch.cuda.current_device()]):
                model = RecoverableSAC("MlpPolicy", env, buffer_size=32, policy_kwargs={"net_arch": [8]}, device="cuda")
                run = Path(directory)
                RecoveryWriter(run, env, 1, "baseline", True).save(model)
                saved, _ = read_recovery(run / "resume/latest.json")
                expected = torch.rand(8, device=model.device)
                restore_random_state(saved, env, model)
                self.assertTrue(torch.equal(torch.rand(8, device=model.device), expected))
        finally:
            env.close()


class RecoveryIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(prefix='edl-checkpoint-test-')
        self.root=Path(self.temporary.name)
        self.slot=self.root/'b';self.slot.mkdir()
        files={}
        for name in ('policy.zip','replay_buffer.pkl','rng.pkl'):
            path=self.slot/name;path.write_bytes(name.encode())
            files[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        state=self.slot/'state.json'
        state.write_text(json.dumps({'files':files,'timesteps':64}),encoding='utf-8')
        self.pointer=self.root/'latest.json'
        self.pointer.write_text(json.dumps({'slot':'b','state_sha256':hashlib.sha256(state.read_bytes()).hexdigest()}),encoding='utf-8')

    def tearDown(self):
        resolved=self.root.resolve()
        self.assertEqual(resolved.parent,Path(tempfile.gettempdir()).resolve())
        self.assertTrue(resolved.name.startswith('edl-checkpoint-test-'))
        self.temporary.cleanup()

    def test_partial_inactive_slot_does_not_destroy_active_snapshot(self):
        inactive=self.root/'a';inactive.mkdir()
        (inactive/'state.json').write_text('{partial',encoding='utf-8')
        directory,state=read_recovery(self.pointer)
        self.assertEqual(directory,self.slot.resolve())
        self.assertEqual(state['timesteps'],64)

    def test_state_tamper_is_rejected(self):
        (self.slot/'state.json').write_text('{}',encoding='utf-8')
        with self.assertRaises(ValueError):read_recovery(self.pointer)

    def test_replay_tamper_is_rejected(self):
        (self.slot/'replay_buffer.pkl').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):read_recovery(self.pointer)


if __name__=='__main__':unittest.main()
