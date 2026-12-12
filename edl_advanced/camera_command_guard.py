"""Simulate the guarded driver's response to fresh camera observations and missing frames."""

from .control_candidate import BoundedControlCandidate


class CameraCommandGuard:
    def __init__(self, *, timeout_ns=None):
        if timeout_ns is not None and (type(timeout_ns) is not int or timeout_ns <= 0):
            raise ValueError('timeout_ns must be positive or None')
        self.timeout_ns = timeout_ns
        self.last_command_ns = None
        self.latched_ns = None
        self.commands = 0
        self.holds = 0

    def update(self, now_ns, fresh):
        # The driver checks expiration before accepting the next incoming target.
        if self.latched_ns is None and self.last_command_ns is not None:
            if self.timeout_ns is not None and now_ns - self.last_command_ns >= self.timeout_ns:
                self.latched_ns = now_ns
        if self.latched_ns is not None:
            self.holds += 1
            return "latched_hold"
        if not fresh:
            self.holds += 1
            return "observation_hold"
        self.last_command_ns = now_ns
        self.commands += 1
        return "actor"

    def report(self, end):
        latch = None if self.latched_ns is None else self.latched_ns * 1e-9
        return {"policy_commands": self.commands, "hold_controls": self.holds,
                "command_timeout_ns": self.timeout_ns,
                "latched_at_s": latch, "observation_after_latch_s": 0. if latch is None else round(end-latch, 9)}


class GuardedCameraEnvironment(BoundedControlCandidate):
    holding_setpoint = False

    def hold_last_setpoint(self):
        self.holding_setpoint = True
        try:
            # Keep the actual previous policy action in the 26D history during a command gap.
            return self.step(self.previous_action)
        finally:
            self.holding_setpoint = False

    def _command(self, action):
        if self.holding_setpoint:
            return self.data.ctrl[self.actuators].copy()
        return super()._command(action)
