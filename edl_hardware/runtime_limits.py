"""Explicit hardware timing profiles; training physics and joint limits stay separate."""

from dataclasses import asdict, dataclass, fields
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class RuntimeLimits:
    observation_max_age_s: float | None = None
    command_timeout_s: float | None = None
    joint_state_timeout_s: float | None = None
    command_max_age_s: float | None = None
    ready_timeout_s: float | None = None
    transition_timeout_s: float | None = None
    detector_max_age_s: float | None = None
    held_gripper_low_rad: float = .20
    held_gripper_high_rad: float = .25

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if value is None and field.name.endswith('_s'):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{field.name} must be a finite number")
            if field.name.endswith('_s') and value <= 0:
                raise ValueError(f"{field.name} must be positive or null to disable")
        if not .05 < self.held_gripper_low_rad < self.held_gripper_high_rad < .50:
            raise ValueError("held gripper window must lie between empty-closed .05 and open .50 rad")

    def ns(self, name):
        value = getattr(self, name)
        if value is None:
            return None
        result = round(value * 1_000_000_000)
        if result < 1:
            raise ValueError(f"{name} must be at least one nanosecond")
        return result

    def expired(self, name, elapsed_ns):
        limit = self.ns(name)
        return limit is not None and elapsed_ns >= limit

    def valid_age(self, name, age_ns):
        limit = self.ns(name)
        return age_ns >= 0 and (limit is None or age_ns <= limit)

    def report(self):
        return asdict(self)

    @property
    def gripper_window(self):
        return self.held_gripper_low_rad, self.held_gripper_high_rad


def load_runtime_limits(path=None):
    if path is None:
        return RuntimeLimits()
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError("runtime limits file must contain a JSON object")
    unknown = set(data) - {field.name for field in fields(RuntimeLimits)}
    if unknown:
        raise ValueError("unknown runtime limits: " + ", ".join(sorted(unknown)))
    return RuntimeLimits(**data)
