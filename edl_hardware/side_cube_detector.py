"""Publish board observations from the released one-class blue-cube YOLO model."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from threading import Lock

from .runtime_limits import load_runtime_limits

YOLO_SHA256 = 'fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d'


def verify_weights(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != YOLO_SHA256:
        raise ValueError('Expected the released one-class blue-cube YOLO weights')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--device', default='cpu', help='Use 0 for the verified Jetson CUDA environment')
    parser.add_argument('--runtime-limits', type=Path)
    args, ros_args = parser.parse_known_args()
    try:
        verify_weights(args.weights)
        limits = load_runtime_limits(args.runtime_limits)
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))

    import os
    os.environ['YOLO_AUTOINSTALL'] = 'false'
    import rclpy
    from rclpy.node import Node
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from cv_bridge import CvBridge
    from sensor_msgs.msg import Image
    from std_msgs.msg import String
    from ultralytics import YOLO
    from .board_observation import observe_frame

    detector = YOLO(str(args.weights), task='detect')
    if detector.names != {0: 'blue_cube'}:
        raise ValueError('Expected class 0 blue_cube; not a three-class pose detector')
    rclpy.init(args=ros_args)

    class SideDetector(Node):
        def __init__(self):
            super().__init__('side_cube_detector')
            self.bridge = CvBridge()
            self.lock = Lock()
            self.pending = None
            self.latest = None
            self.camera_group = MutuallyExclusiveCallbackGroup()
            self.output = self.create_publisher(String, '/project/board_observations', 1)
            self.work = self.create_guard_condition(self.process)
            qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
            self.create_subscription(Image, '/top_cam', self.receive, qos,
                                     callback_group=self.camera_group)
            self.create_timer(.05, self.refresh)

        def receive(self, message):
            with self.lock:
                self.pending = message
            self.work.trigger()

        def process(self):
            with self.lock:
                message, self.pending = self.pending, None
            if message is None:
                return
            stamp = message.header.stamp.sec * 1_000_000_000 + message.header.stamp.nanosec
            cubes = {}
            try:
                frame = self.bridge.imgmsg_to_cv2(message, desired_encoding='bgr8')
                if frame.shape[:2] != (480, 640):
                    raise ValueError('Legacy board calibration requires an unmodified 640x480 frame')
                result = detector.predict(frame, imgsz=416, conf=.35, iou=.45,
                                          device=args.device, verbose=False)[0]
                boxes = result.boxes
                if boxes is not None and len(boxes):
                    index = int(boxes.conf.argmax().item())
                    x1, y1, x2, y2 = boxes.xyxy[index].detach().cpu().tolist()
                    found = {'cube1': {'bbox': [x1, y1, x2, y2],
                                       'point': [(x1+x2)/2, (y1+y2)/2]}}
                    cubes = observe_frame(frame, found)
            except Exception as exc:
                self.get_logger().error(str(exc))
            self.latest = {'frame_id': 'base_link', 'stamp_ns': stamp,
                           'cubes': {'cube1': cubes.get('cube1'), 'cube2': None}}
            self.refresh()
            with self.lock:
                if self.pending is not None:
                    self.work.trigger()

        def refresh(self):
            if self.latest is None:
                return
            payload = deepcopy(self.latest)
            age = self.get_clock().now().nanoseconds - payload['stamp_ns']
            if not limits.valid_age('detector_max_age_s', age):
                payload['cubes'] = {'cube1': None, 'cube2': None}
            self.output.publish(String(data=json.dumps(payload, allow_nan=False)))

    node = SideDetector()
    executor = MultiThreadedExecutor(num_threads=2)
    print(json.dumps({'model_sha256': YOLO_SHA256, 'names': detector.names,
                      'runtime_limits': limits.report(), 'motor_commands_sent': False}), flush=True)
    try:
        rclpy.spin(node, executor=executor)
    except KeyboardInterrupt:
        pass
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
