#!/usr/bin/env bash
# Optional replacement only if the previous Jetson policy venv is unavailable.
set -eo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
[[ $(uname -m) == aarch64 ]] || { echo 'Jetson aarch64 required'; exit 2; }
if [[ -e .venv || -L .venv ]]; then
    echo "Existing .venv left untouched. Verify STUDENT_PYTHON first."
    exit 1
fi
source "$HOME/ros2_base/install/setup.bash"
vision="$HOME/week7/.venv/bin/python"
"$vision" -c 'import torch, sys; assert sys.version_info[:2] == (3, 10) and torch.cuda.is_available(); print(torch.__version__, torch.__file__)'
/usr/bin/python3 -m venv --system-site-packages .venv
py=.venv/bin/python
# Read the existing NVIDIA wheel in place. Never replace Jetson torch via pip.
site=$("$py" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
"$vision" -c 'import sysconfig; print(sysconfig.get_path("purelib"))' > "$site/jetson_vision.pth"
"$py" -m pip install --only-binary=:all: 'numpy==1.26.4' 'mujoco==3.11.0' 'gymnasium==1.2.3' \
    'PyYAML>=6,<7' 'matplotlib>=3.5,<3.11' 'pandas>=1.5,<3' 'cloudpickle>=2'
"$py" -m pip install --no-deps 'stable-baselines3==2.8.0'
"$py" -c 'import torch, rclpy, stable_baselines3; print(torch.__version__, torch.__file__)'
bash side.sh check
