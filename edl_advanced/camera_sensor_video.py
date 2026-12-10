"""Record the same blue-cube RGB frames passed to the frozen detector during a sensor trial."""

from contextlib import contextmanager
from fractions import Fraction

import av
from PIL import Image, ImageDraw

from .top_camera import SIZE, goal_pixels


@contextmanager
def sensor_video(output, env):
    if output is None:
        yield None
        return
    if output.exists():
        raise FileExistsError(output)
    with av.open(str(output), "w") as movie:
        tick = Fraction(str(env.model.opt.timestep))
        stream = movie.add_stream("libx264", rate=1 / (env.control["frame_skip"] * tick))
        stream.width, stream.height = SIZE[0], SIZE[1] + 32
        stream.pix_fmt = "yuv420p"
        stream.time_base = stream.codec_context.time_base = tick
        count = 0
        goal = None
        def capture(rgb, row, command):
            nonlocal count, goal
            canvas = Image.new("RGB", (stream.width, stream.height))
            canvas.paste(Image.fromarray(rgb))
            draw = ImageDraw.Draw(canvas)
            if goal is None:
                goal = [tuple(xy) for xy in goal_pixels(env)]
            draw.line(goal + goal[:1], fill="deepskyblue", width=2)
            detection = row["detection"]
            if detection["bbox_xyxy"]:
                draw.rectangle(detection["bbox_xyxy"], outline="orange", width=2)
            if detection["roi_corners_uv"]:
                corners = [tuple(xy) for xy in detection["roi_corners_uv"]]
                draw.line(corners + corners[:1], fill="lime", width=1)
            draw.text((8, SIZE[1]+10), f"SIM RGB + joints   {row['time_s']:.3f}s   YOLO {detection['count']}   "
                      f"yaw {'seen' if detection['yaw_rad'] is not None else 'missing'}   {command}   blue: 50 mm goal", fill="white")
            frame = av.VideoFrame.from_image(canvas)
            frame.pts, frame.time_base = env.physics_steps, tick
            for packet in stream.encode(frame):
                movie.mux(packet)
            count += 1
        yield capture
        for packet in stream.encode():
            movie.mux(packet)
    with av.open(str(output)) as movie:
        if sum(1 for _ in movie.decode(video=0)) != count:
            raise ValueError("Incomplete closed-loop camera recording")
