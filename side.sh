#!/usr/bin/env bash
# Run each process in its own foreground SSH terminal on the lab Jetson.
set -eo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
fail() { echo "$*" >&2; exit 1; }
mode=${1:-help}
case "$mode" in
    check|camera|detector|driver|status|center|preview|arm|step|run|off) ;;
    *) echo "bash side.sh check|camera|detector|driver|status|center|preview|arm|step|run|off"; exit 2 ;;
esac
corrected=1
jaw=1
if [[ $mode == driver && $# == 2 ]]; then
    case "$2" in
        --compensate) corrected=1 ;;
        --baseline) corrected=0 ;;
        *) fail 'driver accepts --compensate or --baseline' ;;
    esac
elif [[ ($mode == preview || $mode == step || $mode == run) && $# == 2 && $2 == --no-jaw-calibration ]]; then
    jaw=0
elif [[ $# != 1 ]]; then
    fail 'driver accepts --compensate or --baseline, preview/step/run accept --no-jaw-calibration'
fi
[[ $(uname -m) == aarch64 && -r /etc/nv_tegra_release ]] || fail 'Use one mode on the Jetson.'
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-6}" ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
unset FASTRTPS_DEFAULT_PROFILES_FILE FASTDDS_DEFAULT_PROFILES_FILE ROS_DISCOVERY_SERVER ROS_STATIC_PEERS
export SKIP_DEFAULT_XML=1 PYTHONDONTWRITEBYTECODE=1 YOLO_AUTOINSTALL=false
source "$HOME/ros2_base/install/setup.bash"
week9() {
    source "$HOME/week9/install/setup.bash"
    export ROS_LOCALHOST_ONLY=1
}
# Keep manual OFF independent of model, GPU, log space and calibration checks.
if [[ $mode == off || $mode == status ]]; then
    week9
    exec /usr/bin/python3 -m edl_hardware.side_torque "$mode"
fi
mkdir -p runs/side_logs
log=$(mktemp "runs/side_logs/$(date +%Y%m%d_%H%M%S)_${mode}_XXXXXX.log")
echo "Log: $log"
exec > >(tee -a "$log") 2>&1
echo "24e4187 + approach02/student.zip | soda_approach02_20261218 | soda_arm_xy_20261218 | domain=$ROS_DOMAIN_ID | $mode"
models=runs/releases/side-grasp-yolo-20261212
bundle=runs/approach02/student.zip
weights=$models/best.pt
limits=configs/hardware_runtime.json
verify() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
verify bbedb08287b256c9e1ebf30ca046cec557e78bab293178cb8e8745dddc0f35db "$limits"
verify 009bfaf618f0d91337cd671a9f878516e131feb3ea0debdea7fd8c7978782394 "$bundle"
verify fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d "$weights"
vision() (
    source "$HOME/week7/.venv/bin/activate"
    source "$HOME/week7/install/setup.bash"
    export ROS_LOCALHOST_ONLY=1
    cfg=$HOME/week7/week07_vision_control/config/vision.yaml
    verify f50899fbb9fb59aab58e99d7d0c3b583e008812922c91cbeb6de34f6e624aec1 "$cfg"
    case "$mode" in
        camera) exec ros2 run week07_vision_control top_camera_publisher --ros-args -p config_path:="$cfg" ;;
        detector) exec python3 -u -m edl_hardware.side_cube_detector --device 0 --weights "$weights" --runtime-limits "$limits" ;;
        check)
            python3 - "$weights" <<'PY'
import sys, torch, cv_bridge, rclpy
from ultralytics import YOLO
from edl_hardware.board_observation import observe_frame
if not torch.cuda.is_available():
    raise SystemExit("Week 7 CUDA unavailable")
model = YOLO(sys.argv[1], task="detect")
if model.names != {0: "blue_cube"} or model.task != "detect":
    raise SystemExit("Wrong detector")
print(torch.cuda.get_device_name(0), model.names)
PY
            ;;
    esac
)
case "$mode" in
    camera|detector) vision; exit ;;
    check) vision ;;
esac
week9
share=$(ros2 pkg prefix --share week09_mujoco_ros)
joints=$share/config/joints.yaml
verify 1231c0d9cf3fb5463edbeab2017c4657ac4e8e6dc6d736cf43811cec7f661958 "$joints"
confirm() {
    [[ -t 0 ]] || fail 'Interactive terminal required.'
    read -r -p "Type $mode to confirm: " reply
    [[ $reply == "$mode" ]] || fail 'Cancelled.'
}
py=${STUDENT_PYTHON:-$PWD/.venv/bin/python}
if [[ ! -x "$py" && -z "${STUDENT_PYTHON:-}" ]]; then py=$HOME/EDL-Team6-Advanced/.venv/bin/python; fi
case "$mode" in
    driver)
        [[ -c /dev/ttyACM0 && -r /dev/ttyACM0 && -w /dev/ttyACM0 ]] || fail 'Check /dev/ttyACM0'
        command -v fuser >/dev/null || fail 'Missing fuser (psmisc)'
        if fuser /dev/ttyACM0; then fail 'Port busy'; fi
        echo 'Arm supported, torque OFF, no other driver, local stop available.'
        if [[ $corrected == 1 ]]; then
            [[ -x "$py" ]] || fail 'Missing student environment'
            echo 'EXPERIMENTAL gravity + joint friction. Simulation coefficients only. Real motion unverified.'
            echo 'Confirm locally only after checking clearances, support and stop controls.'
            confirm
            export CUDA_VISIBLE_DEVICES="" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
            exec "$py" -u -m edl_hardware.preloaded_hold --stage-supported-pose --runtime-limits "$limits" --correction-config "$joints"
        fi
        echo 'driver_mode = baseline'
        confirm
        exec /usr/bin/python3 -u -m edl_hardware.preloaded_hold --stage-supported-pose --runtime-limits "$limits" ;;
    arm) exec /usr/bin/python3 -m edl_hardware.side_torque arm ;;
esac
[[ -x "$py" ]] || fail 'Set STUDENT_PYTHON or use bash scripts/hardware/side_setup.sh'
export CUDA_VISIBLE_DEVICES="" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ $mode == center ]]; then
    exec "$py" -u -m edl_hardware.jaw_center
fi
base=(--bundle "$bundle" --driver-config "$joints" --runtime-limits "$limits")
if [[ $mode == check ]]; then
    /usr/bin/python3 -c 'import rclpy, sensor_msgs, std_srvs, week09_mujoco_ros.arm_io, edl_hardware.preloaded_hold, edl_hardware.side_torque'
    "$py" -c 'import rclpy, sensor_msgs, edl_hardware.live_policy_preview'
    EDL_APPROACH02_PATH="$bundle" EDL_SIDE_YOLO_PATH="$weights" \
        "$py" -m unittest discover -s tests -p test_hardware_runtime_limits.py -v
    "$py" -m unittest discover -s tests -p test_approach02_calibration.py -v
    "$py" -m unittest discover -s tests -p test_soda_arm_xy.py -v
    "$py" -c 'import week09_mujoco_ros.arm_io, edl_hardware.arm_error_correction'
    "$py" -m unittest discover -s tests -p test_arm_error_correction.py -v
    "$py" -m unittest discover -s tests -p test_jaw_center.py -v
    "$py" -m edl_hardware.policy_inference "${base[@]}" --demo
    echo 'CHECK OK (synthetic input only)'
    exit
fi
# The original FK offset is the baseline for the per-grasp lateral correction.
pose=(--new-session-inputs --rotate-board-camera-180 --approach02-calibration --soda-arm-xy
      --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615)
if [[ $jaw == 1 ]]; then
    echo 'EXPERIMENTAL measured jaw XY enabled before contact, max actor input shift 3 mm. Real motion unverified.'
    pose+=(--jaw-calibration)
else
    echo 'Measured jaw XY disabled'
fi
case "$mode" in
    preview) pose+=(--blue-cube-transition-preview 0.0125 --compare-arm-correction) ;;
    step|run)
        echo 'REAL MOTION. Verify preview, lab calibration, open gripper, clear area and local stop.'
        echo 'No communication timeout. Driver holds after 30s from first accepted target, torque stays ON.'
        confirm
        /usr/bin/python3 -m edl_hardware.side_torque preflight
        pose+=(--blue-cube-transition-trial 0.0125 --jetson-target-stream)
        if [[ $mode == step ]]; then pose+=(--single-target); fi ;;
    *) fail 'Unexpected mode' ;;
esac
exec "$py" -u -m edl_hardware.live_policy_preview "${base[@]}" "${pose[@]}"
