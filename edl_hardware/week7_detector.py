"""Run from the project root with python3 -m edl_hardware.week7_detector."""
import os
import json

import rclpy
from geometry_msgs.msg import Point32, PolygonStamped
from std_msgs.msg import String
from week07_vision_control.vision_common import sample_frame
from week07_vision_control.yolo_object_detector import YoloObjectDetector

from .camera_observation import Week7Pixels
from .board_observation import observe_frame


class ProjectDetector(YoloObjectDetector):
    def __init__(self):
        super().__init__()
        age = self.declare_parameter("max_age_s", 0.25).value
        self.pixels = Week7Pixels(age)
        self.stamps = {}
        self.board = {}
        self.board_output = self.create_publisher(String, "/project/board_observations", 1)
        self.outputs = {
            name: self.create_publisher(PolygonStamped, f"/project/{name}/pixels", 1)
            for name in self.pixels.cubes
        }
        self.create_timer(0.05, self.publish_current)

    def _publish_detections(self, image, detections):
        stamp = image.header.stamp
        previous_frame = self.stamps.get("cube1")
        if previous_frame is None or (stamp.sec, stamp.nanosec) > (previous_frame.sec, previous_frame.nanosec):
            self.board = {}
            if detections:
                frame = sample_frame(self._bridge.imgmsg_to_cv2(image, desired_encoding="bgr8"), self._config)
                self.board = observe_frame(frame, detections)
        self.pixels.update(stamp, detections)
        for name in self.outputs:
            previous = self.stamps.get(name)
            if previous is None or (stamp.sec, stamp.nanosec) >= (previous.sec, previous.nanosec):
                self.stamps[name] = stamp
        super()._publish_detections(image, detections)

    def publish_current(self):
        now = self.get_clock().now().nanoseconds * 1e-9
        current = {}
        for name, publisher in self.outputs.items():
            message = PolygonStamped()
            message.header.frame_id = "top_camera_pixel"
            if name in self.stamps:
                message.header.stamp = self.stamps[name]
            point = self.pixels.cubes[name].read(now)
            current[name] = self.board.get(name) if point is not None else None
            if point is not None:
                message.polygon.points = [Point32(x=float(point[0]), y=float(point[1]))]
            publisher.publish(message)
        stamp = self.stamps.get("cube1")
        payload = dict(frame_id="base_link", stamp_ns=None if stamp is None else
                       stamp.sec * 1000000000 + stamp.nanosec, cubes=current)
        self.board_output.publish(String(data=json.dumps(payload, allow_nan=False)))


def main():
    os.environ["YOLO_AUTOINSTALL"] = "false"
    rclpy.init()
    try:
        node = ProjectDetector()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
