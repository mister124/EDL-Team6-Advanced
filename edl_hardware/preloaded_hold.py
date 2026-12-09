"""Guarded ARM-lite driver for a stationary arm whose stored goals match its encoders."""

import logging
import sys


LOG = logging.getLogger(__name__)

# STS3215 register addresses, as named in scservo_sdk.sms_sts.
MODE, TORQUE, ACCELERATION = 33, 40, 41
GOAL_POSITION, GOAL_SPEED, MOVING = 42, 46, 66
TORQUE_LIMIT = 48  # STS3215 SRAM, in 0.1% units


def checked_read(response, servo, field):
    value, comm, error = response
    if comm != 0 or error != 0:
        raise RuntimeError(f"servo {servo}: {field} read failed (comm={comm}, status={error})")
    return value


def write_register(packet, servo, address, value, width):
    write = packet.write1ByteTxRx if width == 1 else packet.write2ByteTxRx
    read = packet.read1ByteTxRx if width == 1 else packet.read2ByteTxRx
    comm, error = write(servo, address, value)
    if comm or error or checked_read(read(servo, address), servo, str(address)) != value:
        raise RuntimeError(f"servo {servo}: register {address} write or readback failed")


def stage_supported_pose(bus, speed, acceleration):
    """Preload the measured pose with motor output capped at zero on a supported STS3215 arm."""
    packet = bus._controller.packet_handler
    positions = {}
    limits = {}
    for name in bus.config.joint_names:
        servo = bus.config.servo_id[name]
        current = checked_read(packet.ReadPos(servo), servo, "position")
        low, high = bus.config.limit_rad[name]
        if not (0 <= current < bus.config.ticks_per_rev and low <= bus.tick_to_rad(name, current) <= high):
            raise RuntimeError(f"servo {servo}: position outside configured limits")
        for address in (MODE, TORQUE, MOVING, 65):
            if checked_read(packet.read1ByteTxRx(servo, address), servo, str(address)) != 0:
                raise RuntimeError(f"servo {servo}: mode, torque, movement or status prevents staging")
        limit = checked_read(packet.read2ByteTxRx(servo, TORQUE_LIMIT), servo, "output limit")
        if not 0 < limit <= 1000:
            raise RuntimeError(f"servo {servo}: invalid starting output limit {limit}")
        positions[servo], limits[servo] = current, limit
    LOG.info("supported starting ticks=%s original SRAM torque limits=%s", positions, limits)
    touched = []
    try:
        for servo in positions:
            touched.append(servo)
            write_register(packet, servo, TORQUE_LIMIT, 0, 2)
        for servo, target in positions.items():
            if (checked_read(packet.read2ByteTxRx(servo, TORQUE_LIMIT), servo, "output limit") != 0
                    or checked_read(packet.read1ByteTxRx(servo, TORQUE), servo, "torque") != 0
                    or checked_read(packet.ReadPos(servo), servo, "position") != target):
                raise RuntimeError(f"servo {servo}: position or output inhibit changed")
            comm, error = packet.WritePosEx(servo, target, speed, acceleration)
            if comm or error:
                raise RuntimeError(f"servo {servo}: hold write failed (comm={comm}, status={error})")
            # This unit can set its torque bit on a position write. Keep its zero
            # output ceiling until both the torque switch and the measured hold are verified.
            write_register(packet, servo, TORQUE, 0, 1)
            if (checked_read(packet.read2ByteTxRx(servo, TORQUE_LIMIT), servo, "output limit") != 0
                    or checked_read(packet.read2ByteTxRx(servo, GOAL_POSITION), servo, "goal") != target
                    or checked_read(packet.ReadPos(servo), servo, "position") != target):
                raise RuntimeError(f"servo {servo}: capped hold verification failed")
    finally:
        bus.disable_torque()
        for servo in positions:
            if checked_read(packet.read1ByteTxRx(servo, TORQUE), servo, "torque") != 0:
                raise RuntimeError("torque-off unconfirmed; retaining zero output limits")
        for servo in touched:
            write_register(packet, servo, TORQUE_LIMIT, limits[servo], 2)
            if checked_read(packet.read1ByteTxRx(servo, TORQUE), servo, "torque") != 0:
                bus.disable_torque()
                raise RuntimeError(f"servo {servo}: torque changed during limit restoration")


def enable_preloaded_hold(bus, speed, acceleration):
    packet = bus._controller.packet_handler
    config = bus.config
    positions = []
    verified = {}
    try:
        # Writing a goal during arming was followed by an early torque-on read on the lab unit.
        # Only use an existing hold. A mismatch requires another stationary setup.
        for name in config.joint_names:
            servo = config.servo_id[name]
            current = checked_read(packet.ReadPos(servo), servo, "position")
            goal = checked_read(packet.read2ByteTxRx(servo, GOAL_POSITION), servo, "goal")
            mode = checked_read(packet.read1ByteTxRx(servo, MODE), servo, "mode")
            torque = checked_read(packet.read1ByteTxRx(servo, TORQUE), servo, "torque")
            moving = checked_read(packet.read1ByteTxRx(servo, MOVING), servo, "moving")
            rate = checked_read(packet.read2ByteTxRx(servo, GOAL_SPEED), servo, "speed")
            acc = checked_read(packet.read1ByteTxRx(servo, ACCELERATION), servo, "acceleration")
            q = bus.tick_to_rad(name, current)
            low, high = config.limit_rad[name]
            LOG.info("hold check servo=%d position=%d goal=%d mode=%d torque=%d moving=%d speed=%d acc=%d",
                     servo, current, goal, mode, torque, moving, rate, acc)
            if (not 0 <= current < config.ticks_per_rev or goal != current or not low <= q <= high
                    or mode != 0 or torque != 0 or moving != 0 or rate != speed or acc != acceleration):
                raise RuntimeError(f"servo {servo}: stored hold does not match the stationary setup")
            positions.append(q)
            verified[servo] = current

        for servo, goal in verified.items():
            current = checked_read(packet.ReadPos(servo), servo, "position")
            if current != goal:
                raise RuntimeError(f"servo {servo}: position changed before enable")
            comm, error = packet.write1ByteTxRx(servo, TORQUE, 1)
            if comm != 0 or error != 0:
                raise RuntimeError(f"servo {servo}: torque enable failed (comm={comm}, status={error})")
            if checked_read(packet.read1ByteTxRx(servo, TORQUE), servo, "torque") != 1:
                raise RuntimeError(f"servo {servo}: torque enable not confirmed")
            LOG.info("torque on confirmed servo=%d hold=%d", servo, goal)
    except BaseException:
        bus.disable_torque()
        raise
    return positions


def main():
    from week09_mujoco_ros import arm_io
    from . import guarded_arm_io

    stage_current = "--stage-supported-pose" in sys.argv
    if stage_current:
        sys.argv.remove("--stage-supported-pose")

    class PreloadedHoldBus(arm_io.FeetechBus):
        def enable_torque_at_current_pose(self, speed, acceleration):
            if stage_current:
                stage_supported_pose(self, speed, acceleration)
            return enable_preloaded_hold(self, speed, acceleration)

    logging.basicConfig(level=logging.INFO)
    arm_io.FeetechBus = PreloadedHoldBus
    guarded_arm_io.main()


if __name__ == "__main__":
    main()
