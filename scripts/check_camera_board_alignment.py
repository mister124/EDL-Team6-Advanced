"""Measure printed board intersections in MuJoCo top_view and an archived Jetson crop."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from edl_advanced.env import AdvancedEnv


CLIP = Path("docs/coordination/media/arm-lite-20261209/term-project-retry.gif")
# Physical labels in base_link millimetres. The red board reference is (270, 0).
FIT = ((150, -60), (150, 120), (270, -60), (270, 120))
HELD_OUT = ((210, -60), (210, 60), (210, 120), (270, 60), (330, -60), (330, 60), (330, 120))


def read_corner(gray, u, v):
    """Refine a manually identified grid crossing from its two opposing intensity steps."""
    radius = 4
    patch = gray[v-radius:v+radius+1, u-radius:u+radius+1]
    if patch.shape != (9, 9):
        raise ValueError(f"Grid crossing near {(u, v)} is outside the image")
    pixel = []
    for stripe, center in ((patch, u), (patch.T, v)):
        # Away from the crossing, the two sides have opposite black/white transitions.
        profile = stripe[:3].mean(axis=0) - stripe[-3:].mean(axis=0)
        if profile[0] * profile[-1] >= 0 or min(abs(profile[0]), abs(profile[-1])) < 20:
            raise ValueError(f"Expected a visible checkerboard crossing near {(u, v)}")
        weights = np.maximum(np.diff(profile) * np.sign(profile[-1] - profile[0]), 0)
        offset = np.average(np.arange(len(weights)) + 0.5, weights=weights)
        pixel.append(float(center - radius + offset))
    return pixel


def fit_homography(pixels, board_xy_m):
    """Fit the eight free coefficients of the pixel-to-plane projective transform."""
    rows = []
    for (u, v), (x, y) in zip(pixels, board_xy_m, strict=True):
        rows.extend(((u, v, 1, 0, 0, 0, -x*u, -x*v), (0, 0, 0, u, v, 1, -y*u, -y*v)))
    coeffs = np.linalg.solve(rows, board_xy_m.ravel())
    return np.append(coeffs, 1.).reshape(3, 3)


def measure(frame, columns, rows, extra=(), *, held_out=HELD_OUT):
    # Pixel hints are picked from the actual images, independently of the fitted matrix.
    gray = np.asarray(frame.convert("L").filter(ImageFilter.GaussianBlur(0.8)), dtype=float)
    pixels = {(x, y): read_corner(gray, columns[y], rows[x]) for x, y in (*FIT, *held_out, *extra)}
    transform = fit_homography([pixels[xy] for xy in FIT], np.asarray(FIT) / 1000.)

    def project(xy):
        a, b, w = transform @ [*pixels[xy], 1.]
        projected = np.array([a, b]) * (1000. / w)
        return dict(reference_xy_mm=xy, pixel_uv=pixels[xy], estimated_xy_mm=projected.tolist(),
                    error_mm=float(np.linalg.norm(projected - xy)))

    checks = [project(xy) for xy in held_out]
    errors = [point["error_mm"] for point in checks]
    return dict(image_size_px=frame.size, pixel_to_base_plane_xy_m=transform.tolist(),
                fit=[dict(reference_xy_mm=xy, pixel_uv=pixels[xy]) for xy in FIT], held_out=checks,
                mean_xy_error_mm=float(np.mean(errors)), max_xy_error_mm=max(errors),
                extra_checks=[project(xy) for xy in extra])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write a new JSON file with per-point results and both matrices")
    args = parser.parse_args()

    with AdvancedEnv(render_mode="rgb_array") as env:
        env.reset(seed=42)
        frame = Image.fromarray(env.render())
    if frame.size != (640, 480):
        raise ValueError("The top_view landmarks were identified on a 640x480 render")
    sim = measure(frame, {-60: 260, 0: 297, 60: 333, 120: 370},
                  {150: 154, 210: 190, 270: 227, 330: 264, 390: 300}, extra=((390, 0),))

    with Image.open(ROOT / CLIP) as clip:
        if clip.size != (165, 265):
            raise ValueError("The Jetson landmarks were identified on the published 165x265 crop")
        real = measure(clip, {-60: 37, 60: 112, 120: 149}, {150: 110, 210: 159, 270: 209, 330: 259})

    for name, result in (("MuJoCo top_view", sim), ("Jetson clip frame 0", real)):
        print(f"{name}: {len(result['held_out'])} held-out board points, "
              f"XY mean {result['mean_xy_error_mm']:.2f} mm, max {result['max_xy_error_mm']:.2f} mm")
    if args.output:
        report = dict(frame_id="base_link", printed_reference_xy_mm=[270, 0], grid_pitch_mm=60,
                      sim=dict(camera="top_view", reset_seed=42, **sim),
                      real=dict(source=CLIP.as_posix(), frame_index=0,
                                sha256=hashlib.sha256((ROOT / CLIP).read_bytes()).hexdigest(), **real))
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
