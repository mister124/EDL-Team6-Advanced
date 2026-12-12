import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from edl_advanced.camera_command_guard import CameraCommandGuard
from edl_advanced.contract_replay import ContractReplay, simulation_snapshot
from edl_hardware.camera_observation import CubePixel
from edl_hardware.guarded_arm_io import guarded_driver, TRIAL_NS
from edl_hardware.live_policy_preview import check_observation_stamps, ObservationUnavailable
from edl_hardware.policy_inference import load_verified_policy, SIDE_STUDENT_SHA, CEM06_SHA, APPROACH02_SHA
from edl_hardware.runtime_limits import RuntimeLimits, load_runtime_limits
from edl_hardware.side_cube_detector import verify_weights
from test_hardware_guarded_arm_io import Encoder, SimulatedCourseDriver


class RuntimeLimitTests(unittest.TestCase):
    def test_default_profile_has_no_custom_deadlines(self):
        limits = RuntimeLimits()
        for key, value in limits.report().items():
            if key.endswith('_s'):
                self.assertIsNone(value)
                self.assertFalse(limits.expired(key, 10**18))
                self.assertTrue(limits.valid_age(key, 10**18))
                self.assertFalse(limits.valid_age(key, -1))
        profile = Path(__file__).resolve().parents[1] / 'configs/hardware_runtime.json'
        self.assertEqual(load_runtime_limits(profile), limits)

    def test_explicit_limits_and_invalid_settings(self):
        limits = RuntimeLimits(observation_max_age_s=.5, command_timeout_s=1.)
        self.assertTrue(limits.valid_age('observation_max_age_s', 500_000_000))
        self.assertFalse(limits.valid_age('observation_max_age_s', 500_000_001))
        self.assertTrue(limits.expired('command_timeout_s', 1_000_000_000))
        for value in (-1., 0., float('nan'), float('inf'), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                RuntimeLimits(command_timeout_s=value)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'limits.json'
            path.write_text(json.dumps({'observation_max_age_seconds': 1.}))
            with self.assertRaisesRegex(ValueError, 'unknown'):
                load_runtime_limits(path)

    def test_replay_default_removes_age_only_not_invalid_input(self):
        sample = simulation_snapshot()
        sample['joint_state']['stamp_s'] -= 2.
        sample['cube']['stamp_s'] -= 2.
        replay = ContractReplay()
        self.addCleanup(replay.close)
        result = replay.inspect(sample)
        self.assertIsNone(result['max_age_s'])
        legacy = ContractReplay(max_age_s=.25)
        self.addCleanup(legacy.close)
        with self.assertRaisesRegex(ValueError, 'stale'):
            legacy.inspect(sample)
        sample['joint_state']['stamp_s'] = sample['now_s'] + 1.
        with self.assertRaisesRegex(ValueError, 'future'):
            replay.inspect(sample)

    def test_live_stamps_and_pixels_default_off_but_misses_invalidate(self):
        joint = {'header': {'stamp': {'sec': 10, 'nanosec': 0}}}
        board = {'stamp_ns': 10_000_000_000}
        check_observation_stamps(joint, board, 12_000_000_000)
        with self.assertRaises(ObservationUnavailable):
            check_observation_stamps(joint, board, 12_000_000_000, max_age_ns=250_000_000)
        pixel = CubePixel(None)
        pixel.update_frame(10., [1., 2.])
        self.assertEqual(pixel.read(12.), (1., 2.))
        pixel.update_frame(12.1, None)
        self.assertIsNone(pixel.read(12.1))

    def test_simulation_guard_default_off_and_explicit_protocol(self):
        guard = CameraCommandGuard()
        self.assertEqual(guard.update(0, True), 'actor')
        self.assertEqual(guard.update(2_000_000_000, True), 'actor')
        legacy = CameraCommandGuard(timeout_ns=250_000_000)
        legacy.update(0, True)
        self.assertEqual(legacy.update(250_000_000, True), 'latched_hold')

    def test_live_driver_no_custom_timeout_but_trial_and_joint_bounds_remain(self):
        now = [1_000_000_000]
        cls = guarded_driver(SimulatedCourseDriver, SimpleNamespace, steady_clock=lambda: now[0])
        cfg = SimpleNamespace(joint_names=['arm', 'gripper'],
                              limit_rad={'arm': (-1., 1.), 'gripper': (0., 1.)},
                              sign={'arm': 1, 'gripper': 1})
        driver = cls(Encoder(), cfg)
        driver.wall = now[0]
        driver._on_set_torque(SimpleNamespace(data=True), SimpleNamespace())
        driver._read_and_publish()
        now[0] += 1_000_000_000
        driver.wall = now[0]
        stamp = SimpleNamespace(sec=1, nanosec=500_000_000)
        msg = SimpleNamespace(header=SimpleNamespace(stamp=stamp, frame_id=''),
                              name=['arm', 'gripper'], position=[.5, .5])
        driver._on_target(msg)
        self.assertIsNotNone(driver._started)
        now[0] += 2_000_000_000
        driver.wall = now[0]
        driver._control_step()
        self.assertFalse(driver._latched)
        driver._measured = [2., .5]
        driver._control_step()
        self.assertTrue(driver._latched)
        driver._latched = False
        driver._measured = [.1, .5]
        now[0] = driver._started + TRIAL_NS
        driver._control_step()
        self.assertTrue(driver._latched)


class ReleasedStudentTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('EDL_APPROACH02_PATH'), 'requires approach02/student.zip')
    def test_approach02_checkpoint(self):
        model, review, _, signature = load_verified_policy(Path(os.environ['EDL_APPROACH02_PATH']))
        self.assertEqual(review['policy_sha256'], APPROACH02_SHA)
        self.assertEqual(review['algorithm'], 'SAC')
        self.assertIn('approach02', review['training_method'])
        self.assertTrue(review['development_only'])
        self.assertFalse(review['policy_review']['final_action_gate_passed'])
        self.assertEqual(model.interface_signature, signature)
        self.assertEqual(model.approach_training['parent_sha256'], CEM06_SHA)

    @unittest.skipUnless(os.environ.get('EDL_CEM06_PATH'), 'requires CEM06 candidate-27-1')
    def test_cem06_checkpoint(self):
        model, review, _, signature = load_verified_policy(Path(os.environ['EDL_CEM06_PATH']))
        self.assertEqual(review['policy_sha256'], CEM06_SHA)
        self.assertEqual(review['algorithm'], 'SAC')
        self.assertIn('CEM06', review['training_method'])
        self.assertTrue(review['development_only'])
        self.assertFalse(review['policy_review']['final_action_gate_passed'])
        self.assertEqual(model.interface_signature, signature)
        self.assertEqual(model.release_finetuning['parent_sha256'], SIDE_STUDENT_SHA)

    @unittest.skipUnless(os.environ.get('EDL_SIDE_YOLO_PATH'), 'requires downloaded released YOLO')
    def test_actual_released_yolo_hash_and_bad_file(self):
        verify_weights(os.environ['EDL_SIDE_YOLO_PATH'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'bad.pt'
            path.write_bytes(b'not a model')
            with self.assertRaises(ValueError):
                verify_weights(path)

    @unittest.skipUnless(os.environ.get('EDL_SIDE_STUDENT_PATH'), 'requires downloaded released student')
    def test_actual_released_sac_loads_without_forging_rl_training(self):
        model, review, config, signature = load_verified_policy(Path(os.environ['EDL_SIDE_STUDENT_PATH']))
        self.assertEqual(review['policy_sha256'], SIDE_STUDENT_SHA)
        self.assertEqual(review['algorithm'], 'SAC')
        self.assertTrue(review['development_only'])
        self.assertFalse(review['policy_review']['final_action_gate_passed'])
        self.assertEqual(model.observation_space.shape, (26,))
        self.assertEqual(model.action_space.shape, (6,))
        self.assertEqual(signature, model.interface_signature)
        self.assertEqual(config['control']['ik_max_error_m'], .003)


if __name__ == '__main__':
    unittest.main()
