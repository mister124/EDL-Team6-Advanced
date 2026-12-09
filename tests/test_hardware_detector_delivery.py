import json
from threading import Lock
import unittest
from unittest.mock import Mock, patch

from edl_hardware.camera_observation import Week7Pixels


class DetectorDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from edl_hardware import week7_detector
        except ModuleNotFoundError as exc:
            if exc.name not in {"rclpy", "geometry_msgs", "sensor_msgs", "std_msgs",
                                "cv_bridge", "ament_index_python", "week07_vision_control"}:
                raise
            raise unittest.SkipTest("requires the ROS 2 Week 7 runtime") from exc
        cls.module = week7_detector

    def test_only_camera_runs_in_a_separate_receive_group(self):
        module = self.module
        node = object.__new__(module.ProjectDetector)
        node._camera_group = Mock()
        callback = Mock()
        with patch.object(module.YoloObjectDetector, "create_subscription") as create:
            node.create_subscription(module.Image, "/top_cam", callback, 5)
            create.assert_called_once_with(module.Image, "/top_cam", node._receive_image, 5,
                                           callback_group=node._camera_group)
            node.create_subscription(module.String, "/another_topic", callback, 5)
            create.assert_called_with(module.String, "/another_topic", callback, 5)

    def test_inference_consumes_only_the_newest_pending_frame(self):
        node = object.__new__(self.module.ProjectDetector)
        node._frame_lock = Lock()
        node._frame_ready = Mock()
        node._pending_image = None
        first, second, third = object(), object(), object()
        node._receive_image(first)
        node._receive_image(second)
        node._on_image = Mock(side_effect=lambda image: node._receive_image(third))
        node._process_latest_image()
        node._on_image.assert_called_once_with(second)
        node._on_image.side_effect = None
        node._process_latest_image()
        node._process_latest_image()
        self.assertEqual(node._on_image.call_count, 2)
        node._on_image.assert_called_with(third)

    def test_result_is_immediate_and_silence_expires_the_original_stamp(self):
        module = self.module
        node = object.__new__(module.ProjectDetector)
        node.pixels = Week7Pixels(0.25)
        node.stamps = {}
        node.board = {}
        node.outputs = {name: Mock() for name in node.pixels.cubes}
        node.board_output = Mock()
        node.refresh_timer = Mock()
        node.get_clock = Mock()
        node.get_clock.return_value.now.return_value.nanoseconds = 10_030_000_000
        node._bridge = Mock()
        node._config = Mock()
        image = module.Image()
        image.header.stamp.sec = 10
        cube = {"board_xy_m": [0.27, 0.03], "yaw_rad": 0.1, "z_m": None}
        with patch.object(module, "sample_frame"), patch.object(module, "observe_frame",
                         return_value={"cube1": cube}), patch.object(module.YoloObjectDetector,
                         "_publish_detections"):
            node._publish_detections(image, {"cube1": {"point": [4, 5]}})
        node.refresh_timer.reset.assert_called_once()
        result = json.loads(node.board_output.publish.call_args.args[0].data)
        self.assertEqual(result["stamp_ns"], 10_000_000_000)
        self.assertEqual(result["cubes"]["cube1"], cube)
        node.get_clock.return_value.now.return_value.nanoseconds = 10_251_000_000
        node.publish_current()
        expired = json.loads(node.board_output.publish.call_args.args[0].data)
        self.assertEqual(expired["stamp_ns"], result["stamp_ns"])
        self.assertIsNone(expired["cubes"]["cube1"])


if __name__ == "__main__":
    unittest.main()
