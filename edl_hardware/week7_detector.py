"""Run from the project root with python3 -m edl_hardware.week7_detector."""
import os
import json
from threading import Lock

import rclpy
from geometry_msgs.msg import Point32, PolygonStamped
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from sensor_msgs.msg import Image
from std_msgs.msg import String
from week07_vision_control.vision_common import sample_frame
from week07_vision_control.yolo_object_detector import YoloObjectDetector

from .camera_observation import Week7Pixels
from .board_observation import observe_frame


class ProjectDetector(YoloObjectDetector):
    def create_subscription(self, msg_type, topic, callback, qos_profile, **kwargs):
        # The course initializer creates the camera subscription. Keep its transport
        # history for fragmented images, but drain it independently of YOLO.
        if msg_type is Image and topic == "/top_cam":
            callback = self._receive_image
            kwargs["callback_group"] = self._camera_group
        return super().create_subscription(msg_type, topic, callback, qos_profile, **kwargs)

    def __init__(self):
        self._camera_group = MutuallyExclusiveCallbackGroup()
        self._frame_lock = Lock()
        self._pending_image = None
        super().__init__()
        self._frame_ready = self.create_guard_condition(self._process_latest_image)
        age = self.declare_parameter("max_age_s", 0.0).value
        if age == 0:
            age = None
        self.pixels = Week7Pixels(age)
        self.stamps = {}
        self.board = {}
        self.board_output = self.create_publisher(String, "/project/board_observations", 1)
        self.outputs = {
            name: self.create_publisher(PolygonStamped, f"/project/{name}/pixels", 1)
            for name in self.pixels.cubes
        }
        self.refresh_timer = self.create_timer(0.05, self.publish_current)

    def _receive_image(self, image):
        with self._frame_lock:
            self._pending_image = image
        self._frame_ready.trigger()

    def _process_latest_image(self):
        with self._frame_lock:
            image, self._pending_image = self._pending_image, None
        if image is not None:
            try:
                self._on_image(image)
            finally:
                with self._frame_lock:
                    if self._pending_image is not None:
                        self._frame_ready.trigger()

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
        # Publish at inference completion with the original image stamp. During camera
        # silence the timer still publishes the expired or missing observations.
        self.publish_current()
        self.refresh_timer.reset()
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
        executor = MultiThreadedExecutor(num_threads=2)
        try:
            rclpy.spin(node, executor=executor)
        except KeyboardInterrupt:
            pass
        finally:
            executor.shutdown()
            node.destroy_node()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
