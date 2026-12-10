"""Privileged side-grasp measurements. The bounded controller and actor never receive these signals."""

import numpy as np
import mujoco

from .task import CUBE_HALF, GOAL_HALF, GOAL_XY


PROTOCOL = {
    "camera": "top_view", "sample": "reset and every control frame (50 ms, last frame may be shorter)",
    "top_grid": "25 centers of equal-area tiles on the most upward-facing cube face",
    "min_visible_tiles": 13, "min_adjacent_visible_corners": 2,
    "corner_inset_fraction_of_half_size": .06, "min_motor_center_offset_m": .025,
    "max_tip_contact_distance_m": .018, "min_side_normal_component": .60,
    "min_side_coordinate_fraction": .65, "min_matching_normal_force_fraction_per_jaw": .50,
    "min_loaded_transport_m": .025, "min_lift_clearance_m": .001,
    "required_phases": "visible offset approach, opposing distal grasp, loaded airborne transport into goal, release, physical hold",
    "gap_threshold_s": .25, "wrist_angle_gate": None,
}

# Perimeter order allows two adjacent landmarks to identify an edge. Corners are
# slightly inset to avoid silhouette ray/triangle ties.
GRID = np.array([(x, y) for x in (-.8, -.4, 0., .4, .8) for y in (-.8, -.4, 0., .4, .8)]
                + [(-.94, -.94), (.94, -.94), (.94, .94), (-.94, .94)]) * CUBE_HALF
VISIBLE_GROUPS = np.array([1, 1, 1, 0, 0, 0], dtype=np.uint8)


class SideGeometry:
    def __init__(self, env):
        self.env = env
        model = env.model
        self.camera = model.camera("top_view").id
        if model.cam_bodyid[self.camera] != 0:
            raise ValueError("The overhead camera must be fixed to the world")
        self.palm = next(i for i in env.robot_geoms
                         if model.geom_bodyid[i] == model.body("gripper").id and model.geom_group[i] == 2
                         and model.geom_dataid[i] == model.mesh("sts3215_03a_v1").id)
        self.geom_ids = np.empty(len(GRID), np.int32)
        self.distances = np.empty(len(GRID))
        self.wrench = np.empty(6)

    def top_samples(self, center, rotation, top):
        env = self.env
        data = env.data
        side_axes = [axis for axis in range(3) if axis != top]
        surface = center + np.sign(rotation[2, top]) * CUBE_HALF * rotation[:, top]
        directions = surface + GRID @ rotation[:, side_axes].T - data.cam_xpos[self.camera]
        camera_xyz = directions @ data.cam_xmat[self.camera].reshape(3, 3)
        height = -camera_xyz[:, 2] * np.tan(np.deg2rad(env.model.cam_fovy[self.camera] / 2))
        in_frame = (abs(camera_xyz[:, 1]) < height) & (abs(camera_xyz[:, 0]) < height * 640 / 480)
        lengths = np.linalg.norm(directions, axis=1)
        rays = np.ascontiguousarray(directions / lengths[:, None])
        mujoco.mj_multiRay(env.model, data, data.cam_xpos[self.camera], rays.ravel(), VISIBLE_GROUPS,
                           True, -1, self.geom_ids, self.distances, None, len(GRID), 2.)
        return in_frame & (self.geom_ids == env.cube) & (abs(self.distances - lengths) < .0001)

    def side_contacts(self, center, rotation, top):
        env = self.env
        loads = np.zeros((2, 3, 2))
        total = np.zeros(2)
        for index, contact in enumerate(env.data.contact):
            if contact.geom1 == env.cube:
                other, normal = contact.geom2, contact.frame[:3]
            elif contact.geom2 == env.cube:
                other, normal = contact.geom1, -contact.frame[:3]
            else:
                continue
            if other in env.fixed:
                jaw, tip = 0, env.eef
            elif other in env.moving:
                jaw, tip = 1, env.tip
            else:
                continue
            mujoco.mj_contactForce(env.model, env.data, index, self.wrench)
            force = max(float(self.wrench[0]), 0.)
            total[jaw] += force
            if np.linalg.norm(contact.pos - env.data.site_xpos[tip]) > PROTOCOL["max_tip_contact_distance_m"]:
                continue
            local = (contact.pos - center) @ rotation / CUBE_HALF
            outward = normal @ rotation
            for axis in range(3):
                if (axis != top and abs(local[axis]) >= PROTOCOL["min_side_coordinate_fraction"]
                        and np.sign(local[axis]) * outward[axis] >= PROTOCOL["min_side_normal_component"]):
                    loads[jaw, axis, int(local[axis] > 0)] += force
        if np.any(total <= 1e-5):
            return False, 0.
        fractions = loads / total[:, None, None]
        opposing = float(np.minimum(fractions[0], fractions[1, :, ::-1]).max())
        return True, opposing

    def measure(self, state):
        env = self.env
        center, rotation = state["cube_xyz"], state["cube_rotation"]
        top = int(np.argmax(abs(rotation[2])))
        seen = self.top_samples(center, rotation, top)
        tiles, corners = seen[:25], seen[25:]
        edge = bool(np.any(corners & np.roll(corners, 1)))
        offset = float(np.linalg.norm(env.data.geom_xpos[self.palm, :2] - center[:2]))
        both, side_fraction = self.side_contacts(center, rotation, top)
        return {"tiles": int(tiles.sum()), "corners": int(corners.sum()), "edge": edge,
                "visible": bool(tiles.sum() >= PROTOCOL["min_visible_tiles"] and edge),
                "offset_m": offset, "both": both, "side_force_fraction": side_fraction,
                "opposing_tips": bool(side_fraction >= PROTOCOL["min_matching_normal_force_fraction_per_jaw"]),
                "airborne": bool(not state["floor_contact"] and state["clearance_m"] >= PROTOCOL["min_lift_clearance_m"]),
                "over_goal": bool(np.max(abs(center[:2] - GOAL_XY)) <= GOAL_HALF)}


class GapLog:
    """Half-open invalid intervals on a monotonic clock, including leading and trailing gaps."""
    def __init__(self):
        self.start = None
        self.intervals = []
        self.last_time = None

    def sample(self, t, valid):
        if not np.isfinite(t) or (self.last_time is not None and t < self.last_time):
            raise ValueError("Gap timestamps must be finite and monotonic")
        self.last_time = t
        if valid and self.start is not None:
            self.intervals.append((self.start, t))
            self.start = None
        elif not valid and self.start is None:
            self.start = t

    def report(self, end):
        if self.last_time is not None and end < self.last_time:
            raise ValueError("End precedes last sample")
        intervals = self.intervals + ([(self.start, end)] if self.start is not None else [])
        rows = [{"start_s": round(a, 9), "end_s": round(b, 9), "duration_s": round(b-a, 9)} for a, b in intervals]
        return {"intervals_ge_250ms": [r for r in rows if r["duration_s"] >= .25],
                "longest_s": max((r["duration_s"] for r in rows), default=0.)}


class PoseTrial:
    def __init__(self):
        self.gaps = GapLog()
        self.bad = {}
        self.grasp = self.lift = self.carried = self.arrived = False
        self.lift_xy = None
        self.phases = {}

    def sample(self, t, frame, xy, *, placement, floor_contact):
        self.gaps.sample(t, frame["visible"])
        if placement:
            phase = "released_hold"
        elif self.lift and frame["over_goal"]:
            phase = "placing"
        elif self.lift or (frame["airborne"] and frame["both"]):
            phase = "transport"
        elif frame["both"] or self.grasp:
            phase = "grasp"
        else:
            phase = "approach"
        stats = self.phases.setdefault(phase, {"samples": 0, "min_visible_tiles": 25, "min_visible_corners": 4,
                                               "min_palm_offset_m": float("inf"), "opposing_tip_samples": 0})
        stats["samples"] += 1
        stats["min_visible_tiles"] = min(stats["min_visible_tiles"], frame["tiles"])
        stats["min_visible_corners"] = min(stats["min_visible_corners"], frame["corners"])
        stats["min_palm_offset_m"] = min(stats["min_palm_offset_m"], frame["offset_m"])
        stats["opposing_tip_samples"] += int(frame["opposing_tips"])
        if placement:
            return
        def fail(reason):
            self.bad.setdefault(reason, t)
        if not frame["visible"]:
            fail("top_face_or_edge_occluded")
        if frame["offset_m"] < PROTOCOL["min_motor_center_offset_m"]:
            fail("motor_over_cube")
        if frame["both"] and not frame["opposing_tips"]:
            fail("loaded_off_opposing_tips")
        if self.lift and not self.arrived and not (frame["both"] and frame["opposing_tips"]):
            fail("lost_grip_before_goal")
        if self.lift and floor_contact and not frame["over_goal"]:
            fail("set_down_before_goal")
        self.grasp |= frame["opposing_tips"]
        if frame["airborne"] and frame["opposing_tips"]:
            if self.lift_xy is None:
                self.lift_xy = np.array(xy)
            self.lift = True
            progress = np.linalg.norm(self.lift_xy - GOAL_XY) - np.linalg.norm(xy - GOAL_XY)
            self.carried |= bool(progress >= PROTOCOL["min_loaded_transport_m"])
            self.arrived |= bool(self.carried and frame["over_goal"])

    def report(self, info):
        return {"success": bool(info["is_success"] and self.arrived and not self.bad),
                "physical_placement": bool(info["is_success"]), "opposing_grasp": self.grasp,
                "side_lift": self.lift, "loaded_carry": self.carried, "carried_into_goal": self.arrived,
                "first_violation_s": self.bad, "phases": self.phases,
                "sim_visibility_gaps": self.gaps.report(info["elapsed_s"])}
