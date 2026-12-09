from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from edl_hardware import preloaded_hold as hold


class PreloadedHoldTests(unittest.TestCase):
    def setUp(self):
        names = [f"joint{i}" for i in range(1, 7)]
        cfg = SimpleNamespace(joint_names=names, servo_id=dict(zip(names, range(1, 7))),
                              ticks_per_rev=4096, limit_rad=dict.fromkeys(names, (-1., 1.)))
        self.registers = {i: {hold.MODE: 0, hold.TORQUE: 0, hold.MOVING: 0,
                              hold.GOAL_POSITION: 2048+i, hold.GOAL_SPEED: 3000, hold.ACCELERATION: 30}
                          for i in range(1, 7)}
        self.packet = Mock(spec=["ReadPos", "read1ByteTxRx", "read2ByteTxRx", "write1ByteTxRx",
                                 "write2ByteTxRx", "WritePosEx"])
        self.packet.ReadPos.side_effect = lambda i: (2048+i, 0, 0)
        self.packet.read1ByteTxRx.side_effect = self.packet.read2ByteTxRx.side_effect = (
            lambda i, reg: (self.registers[i][reg], 0, 0))
        self.packet.write1ByteTxRx.side_effect = self.enable
        self.bus = SimpleNamespace(config=cfg, _controller=SimpleNamespace(packet_handler=self.packet),
                                   tick_to_rad=lambda _, tick: (tick-2048)*.001,
                                   disable_torque=Mock(side_effect=self.disable))

    def enable(self, servo, register, value):
        self.assertEqual((register, value), (hold.TORQUE, 1))
        self.registers[servo][register] = value
        return 0, 0

    def disable(self):
        for registers in self.registers.values():
            registers[hold.TORQUE] = 0

    def test_matching_stationary_goals_enable_six_axes(self):
        self.assertEqual(hold.enable_preloaded_hold(self.bus, 3000, 30), [i*.001 for i in range(1, 7)])
        self.assertEqual(self.packet.write1ByteTxRx.call_count, 6)
        self.bus.disable_torque.assert_not_called()

    def test_last_stale_goal_blocks_before_first_enable(self):
        self.registers[6][hold.GOAL_POSITION] += 1
        with self.assertRaisesRegex(RuntimeError, "servo 6"):
            hold.enable_preloaded_hold(self.bus, 3000, 30)
        self.packet.write1ByteTxRx.assert_not_called()

    def test_partial_enable_error_rolls_back(self):
        self.packet.write1ByteTxRx.side_effect = (
            lambda i, reg, value: (-6, 0) if i == 3 else self.enable(i, reg, value))
        with self.assertRaisesRegex(RuntimeError, "servo 3"):
            hold.enable_preloaded_hold(self.bus, 3000, 30)
        self.assertEqual([row[hold.TORQUE] for row in self.registers.values()], [0]*6)
        self.bus.disable_torque.assert_called_once()

    def test_unexpected_torque_fault_or_drift_blocks(self):
        self.registers[1][hold.TORQUE] = 1
        with self.assertRaisesRegex(RuntimeError, "servo 1"):
            hold.enable_preloaded_hold(self.bus, 3000, 30)
        self.packet.write1ByteTxRx.assert_not_called()
        self.packet.ReadPos.side_effect = [(2048+i, 0, 0) for i in range(1, 7)] + [(2050, 0, 0)]
        with self.assertRaisesRegex(RuntimeError, "changed before enable"):
            hold.enable_preloaded_hold(self.bus, 3000, 30)
        self.packet.write1ByteTxRx.assert_not_called()

    def configure_stale_goals(self):
        for i, registers in self.registers.items():
            registers.update({hold.TORQUE_LIMIT: 800+i, 65: 0, hold.GOAL_POSITION: 2100})
        def write(i, address, value):
            self.registers[i][address] = value
            return 0, 0
        self.packet.write2ByteTxRx.side_effect = self.packet.write1ByteTxRx.side_effect = write
        def stage(i, goal, speed, acceleration):
            self.assertTrue(all(reg[hold.TORQUE_LIMIT] == 0 for reg in self.registers.values()))
            self.registers[i].update({hold.GOAL_POSITION: goal, hold.TORQUE: 1})
            return 0, 0
        self.packet.WritePosEx.side_effect = stage

    def test_capped_preload_restores_original_limits_and_off_before_enable(self):
        self.configure_stale_goals()
        hold.stage_supported_pose(self.bus, 3000, 30)
        self.assertEqual(self.packet.WritePosEx.call_count, 6)
        for i, reg in self.registers.items():
            self.assertEqual((reg[hold.TORQUE], reg[hold.TORQUE_LIMIT], reg[hold.GOAL_POSITION]),
                             (0, 800+i, 2048+i))

    def test_unconfirmed_torque_off_keeps_zero_output_limits(self):
        self.configure_stale_goals()
        self.bus.disable_torque.side_effect = lambda: self.registers[5].update({hold.TORQUE: 1})
        with self.assertRaisesRegex(RuntimeError, "retaining zero"):
            hold.stage_supported_pose(self.bus, 3000, 30)
        self.assertTrue(all(reg[hold.TORQUE_LIMIT] == 0 for reg in self.registers.values()))
