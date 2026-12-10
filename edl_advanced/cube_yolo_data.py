"""Independently seeded synthetic camera scenes and simulator-rendered YOLO training labels."""

import math

import cv2
import mujoco
import numpy as np
from PIL import Image

from .teacher_curriculum import _reset_arm
from .teacher_physics import TeacherTrainingPhysics


SPLITS = {"train": (4341000, 768), "val": (4343000, 128), "test": (4345000, 160)}
SIZE = (640, 480)


def color_scene(renderer, env, cube_rgb, arm_rgb=None):
    renderer.update_scene(env.data, camera="top_view")
    for geom in renderer.scene.geoms[:renderer.scene.ngeom]:
        if geom.objtype != mujoco.mjtObj.mjOBJ_GEOM:
            continue
        if geom.objid == env.cube:
            geom.rgba[:3] = cube_rgb
        elif arm_rgb is not None and geom.objid in env.robot_geoms and max(geom.rgba[:3]) > .40:
            geom.rgba[:3] = arm_rgb


def sim_plane_homography(env, z):
    """Pinhole inverse from pixels to the horizontal plane at z, in base_link metres."""
    camera = env.model.camera("top_view").id
    w, h = SIZE
    focal = h / (2 * math.tan(math.radians(env.model.cam_fovy[camera]) / 2))
    intrinsic = np.array([[focal, 0., (w-1)/2], [0., focal, (h-1)/2], [0., 0., 1.]])
    rotation = np.diag([1., -1., -1.]) @ env.data.cam_xmat[camera].reshape(3, 3).T
    relative = np.array([0., 0., z]) - env.data.cam_xpos[camera]
    return np.linalg.inv(intrinsic @ np.column_stack((rotation[:, :2], rotation @ relative)))


def pose_scene(env, rng, seed):
    env.reset(seed=seed)
    data = env.data
    center = data.geom_xpos[env.cube].copy()
    center[:2] = rng.uniform([.205, -.118], [.421, .118])
    center[2] += rng.choice([0., rng.uniform(.004, .055)], p=[.60, .40])
    yaw = rng.uniform(-np.pi, np.pi)
    data.qpos[env.cube_qadr:env.cube_qadr+7] = [*center, np.cos(yaw/2), 0., 0., np.sin(yaw/2)]
    mujoco.mj_forward(env.model, data)
    draw = rng.random()
    if draw < .72:
        side = np.arctan2(center[1], center[0]) + rng.choice([0., -.5*np.pi, .5*np.pi]) + rng.uniform(-.12, .12)
        target = center + [-.015*np.cos(side), -.015*np.sin(side), .005]
        target += rng.uniform([-.015, -.015, -.002], [.015, .015, .032])
        _reset_arm(env, target, side, rng.uniform(.035, .60))
    elif draw < .90:
        data.qpos[env.qadr] = np.clip(data.qpos[env.qadr]+rng.normal(0., .36, 6), env.bounds[:, 0], env.bounds[:, 1])
        mujoco.mj_forward(env.model, data)
    return center, yaw


def make_scene(env, renderer, seed):
    rng = np.random.default_rng(seed)
    center, yaw = pose_scene(env, rng, seed)
    blue = rng.random() >= .12
    color = (rng.uniform(.015, .10), rng.uniform(.10, .35), rng.uniform(.50, .98)) if blue else (.80, .68, .04)
    arm = rng.uniform(.40, .85, 3) if rng.random() < .75 else None
    color_scene(renderer, env, color, arm)
    rgb = renderer.render().copy()
    renderer.enable_segmentation_rendering()
    segmentation = renderer.render()
    renderer.disable_segmentation_rendering()
    mask = (segmentation[:, :, 0] == env.cube) & (segmentation[:, :, 1] == mujoco.mjtObj.mjOBJ_GEOM)
    # A fixed workspace crop is also used by the archived camera recorder. Draw a
    # crop independently of the object's position, so cropped-out targets remain negatives.
    x, y, w, h = 0, 0, *SIZE
    if rng.random() < .52:
        x, y = int(rng.integers(145, 235)), int(rng.integers(35, 120))
        w, h = int(rng.integers(163, 288)), int(rng.integers(230, 355))
    rgb = rgb[y:y+h, x:x+w]
    mask = mask[y:y+h, x:x+w]
    # Match the variation in black level, exposure and compression of the lab camera.
    rgb = np.clip(rgb.astype(np.float32) * rng.uniform(.53, 1.02) + rng.uniform(0., 55.)
                  + rng.normal(0., rng.uniform(.1, 5.), (*rgb.shape[:2], 1)), 0., 255.).astype(np.uint8)
    if rng.random() < .3:
        rgb = cv2.GaussianBlur(rgb, (3, 3), rng.uniform(.3, .85))
    rows, cols = np.nonzero(mask)
    bbox = None
    if blue and len(rows) >= 20:
        bbox = [int(cols.min()), int(rows.min()), int(cols.max()+1), int(rows.max()+1)]
    return rgb, bbox, {"seed": seed, "cube_blue": blue, "cube_visible_pixels": len(rows),
                       "crop_xywh": [x, y, w, h], "cube_center_xyz_m": center.tolist(), "yaw_rad": float(yaw)}


def dataset(root):
    from .train_teacher import write_json
    from .env import load_config
    import yaml

    env = TeacherTrainingPhysics(config=load_config(), reward_variant="improved")
    try:
        with mujoco.Renderer(env.model, height=SIZE[1], width=SIZE[0]) as renderer:
            manifest = {}
            for split, (start, count) in SPLITS.items():
                images, labels = root / "images" / split, root / "labels" / split
                images.mkdir(parents=True, exist_ok=False)
                labels.mkdir(parents=True, exist_ok=False)
                rows = []
                for seed in range(start, start+count):
                    rgb, box, meta = make_scene(env, renderer, seed)
                    h, w = rgb.shape[:2]
                    Image.fromarray(rgb).save(images / f"{seed}.jpg", quality=90)
                    text = ""
                    if box:
                        left, top, right, bottom = box
                        text = (f"0 {(left+right)/(2*w):.8f} {(top+bottom)/(2*h):.8f} "
                                f"{(right-left)/w:.8f} {(bottom-top)/h:.8f}\n")
                    (labels / f"{seed}.txt").write_text(text, encoding="ascii")
                    rows.append({**meta, "bbox_xyxy": box})
                manifest[split] = rows
                print(f"{split}: {count} independent scenes, {sum(bool(r['bbox_xyxy']) for r in rows)} labelled", flush=True)
            write_json(root / "scenes.json", manifest)
            path = root / "cube.yaml"
            path.write_text(yaml.safe_dump({"path": root.resolve().as_posix(),
                            **{split: "images/"+split for split in SPLITS}, "names": {0: "blue_cube"}}), encoding="utf-8")
            return path
    finally:
        env.close()
