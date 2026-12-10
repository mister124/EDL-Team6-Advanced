"""Pinhole calibration of the fixed MuJoCo overhead camera and the physical task goal."""

import math

import numpy as np

from .task import GOAL_HALF, GOAL_XY


SIZE = (640, 480)


def sim_plane_homography(env, z):
    """Pinhole inverse from pixels to the horizontal plane at z, in base_link metres."""
    camera = env.model.camera("top_view").id
    w, h = SIZE
    focal = h / (2 * math.tan(math.radians(env.model.cam_fovy[camera]) / 2))
    intrinsic = np.array([[focal, 0., (w-1)/2], [0., focal, (h-1)/2], [0., 0., 1.]])
    rotation = np.diag([1., -1., -1.]) @ env.data.cam_xmat[camera].reshape(3, 3).T
    relative = np.array([0., 0., z]) - env.data.cam_xpos[camera]
    return np.linalg.inv(intrinsic @ np.column_stack((rotation[:, :2], rotation @ relative)))


def goal_pixels(env):
    floor = float(env.data.geom_xpos[env.floor, 2] + env.model.geom_size[env.floor, 2])
    xy = GOAL_XY + GOAL_HALF * np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]])
    pixels = np.linalg.solve(sim_plane_homography(env, floor), np.column_stack((xy, np.ones(4))).T)
    return np.rint((pixels[:2] / pixels[2]).T).astype(int).tolist()
