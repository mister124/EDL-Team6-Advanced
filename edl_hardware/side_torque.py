"""Local, manual ARM-lite torque controls. Never invoked by the trial node."""
import argparse
import os
import time

from .guarded_arm_io import POLICY_TARGET_TOPIC, READY_TOPIC, driver_mode

# Only for verifying a manual service request, independent of policy timing.
MANUAL_CONFIRM_NS = 250_000_000
SERVICE = "/robot/set_torque"


def check_arm_graph(node):
    for topic in ("/top_cam", "/project/board_observations"):
        if node.count_publishers(topic) != 1:
            raise ValueError(f"expected one publisher on {topic}")
    for topic, endpoints in (
        (READY_TOPIC, node.get_publishers_info_by_topic(READY_TOPIC)),
        ("/real/joint_states", node.get_publishers_info_by_topic("/real/joint_states")),
        (POLICY_TARGET_TOPIC, node.get_subscriptions_info_by_topic(POLICY_TARGET_TOPIC)),
    ):
        if len(endpoints) != 1 or (endpoints[0].node_name, endpoints[0].node_namespace) != ("arm_io", "/"):
            raise ValueError(f"expected one /arm_io endpoint on {topic}")
    if node.count_publishers(POLICY_TARGET_TOPIC) or node.count_publishers("/joint_targets"):
        raise ValueError("stop other target senders before arming")
    drivers = node.get_node_names_and_namespaces()
    if drivers.count(("arm_io", "/")) != 1:
        raise ValueError("expected a single /arm_io")
    servers = []
    for name, namespace in drivers:
        services = node.get_service_names_and_types_by_node(name, namespace)
        if any(service == SERVICE for service, _ in services):
            servers.append((name, namespace))
    if servers != [("arm_io", "/")]:
        raise ValueError(f"unexpected torque service providers: {servers}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("status", "arm", "off", "preflight"))
    mode = parser.parse_args().mode
    if os.environ.get("ROS_LOCALHOST_ONLY") != "1":
        parser.error("use the local Jetson launcher")
    if mode in ("arm", "off"):
        print("Support the arm against gravity, clear the workspace and confirm local stop access.")
        if input(f"Type {mode} to request torque {'ON' if mode == 'arm' else 'OFF'}: ") != mode:
            return 2

    import rclpy
    from std_msgs.msg import Bool
    from std_srvs.srv import SetBool

    rclpy.init(args=[])
    node = rclpy.create_node("student_manual_torque")
    last = None

    def on_ready(msg):
        nonlocal last
        last = (msg.data, time.monotonic_ns())

    def ready():
        if last is not None and time.monotonic_ns() - last[1] < MANUAL_CONFIRM_NS:
            return last[0]
        return None

    try:
        node.create_subscription(Bool, READY_TOPIC, on_ready, 1)
        client = node.create_client(SetBool, SERVICE)
        if not client.wait_for_service(timeout_sec=4.):
            raise ValueError("no local torque service")
        if mode != "off":
            deadline = time.monotonic() + 2.
            while time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=.05)
            print("driver_ready =", ready(), "target_publishers =", node.count_publishers(POLICY_TARGET_TOPIC))
            print("driver_mode =", driver_mode(node))
            if mode == "status":
                return 0 if ready() is not None else 1
            check_arm_graph(node)
            if mode == "preflight":
                if ready() is not True:
                    raise ValueError("driver is not ready for a trial")
                return 0
            if ready() is not False:
                raise ValueError("expected fresh ready=false before arming; check hardware state")
        future = client.call_async(SetBool.Request(data=mode == "arm"))
        rclpy.spin_until_future_complete(node, future, timeout_sec=8.)
        if not future.done():
            raise ValueError("torque response missing; state unknown, check locally before retrying")
        response = future.result()
        print("service_success =", response.success, response.message)
        if not response.success:
            return 1
        last = None
        deadline = time.monotonic() + 2.
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=.05)
            if ready() == (mode == "arm"):
                print("driver_ready =", ready())
                return 0
        raise ValueError("readiness not confirmed; check physical state before any further action")
    except (ValueError, RuntimeError) as exc:
        print("Stopped:", exc)
        return 1
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
