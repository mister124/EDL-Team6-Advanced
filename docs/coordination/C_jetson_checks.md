# C 실습실 실행 순서

첫 방문의 목표는 **Jetson에서 관절·카메라를 읽고, PC에서 실측 한 건으로 정책 행동과 관절 목표를 확인하는 것**이다. 지금 main에서는 5번에서 관절 목표를 화면에 표시한다. 6번은 현장 준비 조건을 확인하는 단계다. 수업 절차는 **7주차 제공파일의 `practice.md` 2·8절**, **9주차 제공파일의 `practice.md` 1.3·5·7절**을 사용한다. 확인한 실제 값은 [C 담당 기록](C_hardware.md)에 남긴다.

## 0. 출발 전에 파일 챙기기

| 위치 | 필요한 파일 |
| --- | --- |
| Jetson `~/week7/` | 7주차 `source_code`의 내용물. `~/week7/week07_vision_control/setup.py`가 있어야 한다. |
| Jetson `~/week7/week07_vision_control/models/` | 실습에서 학습한 `vision_pose_best.pt`와 짝이 되는 `vision_pose_best.vision.json`. 학습할 때 사용한 `vision.yaml`은 같은 패키지의 `config/`에 둔다. |
| Jetson `~/week9/week09_mujoco_ros/` | 기존 실습 ROS 패키지. 이 폴더의 `setup.py`, `package.xml`과 안쪽 `week09_mujoco_ros/arm_io.py`, `week09_mujoco_ros/hardware_interface.py`, `config/joints.yaml`을 확인한다. |
| Jetson `~/EDL-Team6-Advanced/` | 현재 C 작업본의 `edl_hardware/`, `scripts/` 폴더. 예를 들어 `~/EDL-Team6-Advanced/edl_hardware/week7_detector.py`와 `~/EDL-Team6-Advanced/scripts/hardware/estimate_cube_yaw.py`가 있어야 한다. |
| PC 영문 경로의 프로젝트 폴더 | 현재 C 작업본 전체, `starter/`, `configs/`, `edl_advanced/`, Python 환경 및 B의 `B-R3_first_lift_student_ppo4096.zip`. |

Jetson 홈에 이미 클론한 `~/EDL-Team6-Advanced/`를 사용한다. 이 저장소는 `~/week7/`, `~/week9/`와 같은 홈 폴더 아래에 둔다. 다른 이름으로 클론했다면 터미널 C의 `cd` 경로에 실제 저장소 폴더를 지정한다. 공유된 C 코드는 최신 main에서 받을 수 있다. Jetson에는 Linux에서 빌드한 실습 패키지와 기존 7주차 venv를 사용한다. Windows의 `.venv`나 `install/`은 PC 전용이다. B의 PPO ZIP은 PC에 둔다. 7주차 `yolo11n-pose.pt`는 학습 시작 가중치이며, 큐브 검출에 필요한 학습 완료 파일은 별도로 확인한다.

## 1. Jetson 관절 상태부터 확인

**Jetson 터미널 A**에서 실행한다. 첫 줄에서 조에 배정된 ROS Domain 숫자를 입력한다. 터미널 B·C·D에서도 같은 세 환경 변수를 설정한다.

```bash
read -r -p '배정받은 ROS Domain ID: ' ROS_DOMAIN_ID
export ROS_DOMAIN_ID
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
source ~/ros2_base/install/setup.bash
python3 -c "import rclpy, yaml, sensor_msgs, std_srvs, vassar_feetech_servo_sdk; print('ROS/SDK OK')"
ls -l /dev/ttyACM0
test -r /dev/ttyACM0 && test -w /dev/ttyACM0 && echo 'serial permission OK'
source ~/week9/install/setup.bash
ros2 pkg executables week09_mujoco_ros
ros2 node list
```

정상은 `ROS/SDK OK`, 시리얼 권한 확인, 실행 목록의 `week09_mujoco_ros arm_io`다. 이미 `/arm_io`가 떠 있으면 중복 실행하지 않는다. 장치나 권한·SDK가 빠지면 오류를 기록하고 9주차 1.3절을 확인한다. 빌드만 빠졌고 소스 배치가 끝났다면 아래처럼 복구한다. 패키지 뼈대가 없으면 위 표의 배치와 9주차 5.1~5.3절부터 완료한다.

```bash
cd ~/week9
colcon build --symlink-install --base-paths ./week09_mujoco_ros --packages-select week09_mujoco_ros
source ~/week9/install/setup.bash
ros2 pkg executables week09_mujoco_ros
```

**터미널 A**에서 드라이버를 실행해 둔다. 로봇은 조교의 실습 절차에 맞게 안정된 자세로 둔다.

```bash
ros2 run week09_mujoco_ros arm_io
```

**Jetson 터미널 D**에서 위와 같은 세 환경 변수와 ROS underlay를 적용한 뒤 확인한다.

```bash
ros2 topic echo --once /real/joint_states
ros2 topic info /joint_targets -v
```

`header.stamp`, `name` 6개, `position` 6개가 보여야 한다. 목표 토픽은 드라이버가 구독하는지만 확인한다. 이 단계에서는 토크를 켜거나 목표를 보내지 않는다.

## 2. 카메라와 검출기 실행

**Jetson 터미널 B**에 같은 세 ROS 환경 변수를 먼저 적용한다. 기존 7주차 환경과 모델 파일을 확인한다.

```bash
source ~/ros2_base/install/setup.bash
source ~/week7/.venv/bin/activate
cd ~/week7
ls week07_vision_control/config/vision.yaml
ls week07_vision_control/models/vision_pose_best.pt week07_vision_control/models/vision_pose_best.vision.json
python3 -c "import rclpy, cv2, cv_bridge, torch, ultralytics; print('Vision imports OK')"
```

파일이 없으면 먼저 Jetson의 기존 실습 폴더와 백업에서 찾는다. 파일명이나 메타데이터 불일치로 모델 로딩이 거절되면 같은 학습에서 나온 모델·메타데이터·설정을 맞춘다. 카메라/검출 패키지의 `install/setup.bash`가 없으면 같은 터미널에서 빌드한다.

```bash
colcon build --base-paths week07_vision_control --symlink-install --packages-select week07_vision_control
source ~/week7/install/setup.bash
ros2 pkg executables week07_vision_control
```

**터미널 B**에서 카메라만 띄운다. 전체 7주차 launch는 검출기도 같이 띄우므로 여기서는 개별 실행한다.

```bash
source ~/week7/install/setup.bash
ros2 run week07_vision_control top_camera_publisher --ros-args \
  -p config_path:="$HOME/week7/week07_vision_control/config/vision.yaml"
```

**Jetson 터미널 C**에 같은 ROS 환경 변수를 적용하고, 아래 명령으로 C 검출기를 켠다.

```bash
source ~/ros2_base/install/setup.bash
source ~/week7/.venv/bin/activate
source ~/week7/install/setup.bash
cd ~/EDL-Team6-Advanced
ls edl_hardware/week7_detector.py
python3 -m edl_hardware.week7_detector --ros-args \
  -p config_path:="$HOME/week7/week07_vision_control/config/vision.yaml" \
  -p model_path:="$HOME/week7/week07_vision_control/models/vision_pose_best.pt"
```

**터미널 D**에서 토픽을 조회한다.

```bash
ros2 topic list -t
ros2 topic hz /top_cam
```

주기가 출력되면 Ctrl+C로 조회를 끝내고 아래를 실행한다.

```bash
ros2 topic echo /project/board_observations
```

- [ ] `/top_cam`은 640×480이며, 큐브가 보이면 `stamp_ns`, `board_xy_m`, `yaw_rad`를 확인한다. 현재 `z_m`은 `null`이다.
- [ ] 알려진 위치와 방향에 큐브를 놓아 XY 오차(mm), yaw 오차(90° 대칭, 도)를 기록한다. 작업면 높이를 base_link 기준으로 별도 측정한다. 바닥에 세워 놓은 25 mm 큐브의 중심은 작업면보다 12.5 mm 위다. 공중 Z는 별도 검증으로 남긴다.
- [ ] 큐브를 가리거나 터미널 B의 영상 송신을 중단했을 때 해당 값이 `null`이 되는지, 복구 후 새 촬영 시각이 찍히는지 확인한다. 0.25초는 시험 설정이다. 검출 노드가 꺼져 토픽이 끊기는 경우 수신 측에서 만료 처리하는 작업은 6번에 남겨 둔다.

## 3. 실측 한 건을 만들고 PC로 옮기기

로봇과 큐브를 정지 상태에 둔다. **터미널 D**에서 짧은 구간의 두 토픽을 같이 기록한다. 같은 Jetson에서 기록하면 관절과 영상 시각을 비교할 수 있다.

```bash
mkdir -p ~/edl-c-capture
cd ~/edl-c-capture
ros2 bag record /real/joint_states /project/board_observations
```

두 토픽의 구독 로그를 확인한 뒤 몇 초 후 Ctrl+C. 생성된 폴더 이름과 함께, 터미널 A에서 실제 설치된 설정의 사본을 챙긴다.

```bash
cp -i "$(ros2 pkg prefix --share week09_mujoco_ros)/config/joints.yaml" ~/edl-c-capture/joints.yaml
ls ~/edl-c-capture
```

bag을 재생하기 전에 **A 창(관절 드라이버)과 C 창(검출기)**에서 Ctrl+C로 실행 중인 프로그램을 멈춘다. 이렇게 하면 실시간 값이 녹화된 값과 섞이지 않는다. B 창(카메라)은 이 단계에 필요 없으므로 함께 종료해도 된다. **터미널 창은 열어 둔다.** 같은 창에서 아래 명령을 실행하면 앞서 적용한 ROS 환경을 그대로 쓸 수 있다.

**A 창**에서 관절값 조회를 먼저 켠다.

```bash
ros2 topic echo /real/joint_states sensor_msgs/msg/JointState
```

**C 창**에서 큐브 결과 조회를 먼저 켠다.

```bash
ros2 topic echo /project/board_observations std_msgs/msg/String
```

재생 전까지 A·C 창에 출력이 없어도 정상이다. `Could not determine the type for the passed topic`이 뜨면 위 명령처럼 토픽 이름 뒤에 메시지 타입을 적었는지 확인한다.

**D 창**에서 녹화가 끝난 뒤 실제 bag 폴더 이름을 확인하고 재생한다. 아래 마지막 인자는 `ls`에 표시된 폴더 이름으로 바꾼다.

```bash
cd ~/edl-c-capture
ls
ros2 bag play rosbag2_2026_12_08-23_16_58
```

재생이 시작되면 A 창에 관절 이름·각도, C 창에 큐브 관측이 나온다. 재생이 끝날 때까지 값이 없다면 D 창에서 `ros2 bag info rosbag2_YYYY_MM_DD-HH_MM_SS`를 실행해 각 토픽의 `Count`가 0보다 큰지 확인한다. 메시지가 기록돼 있다면 A·C·D 창의 ROS Domain ID가 같은지 확인하고 다시 재생한다.

아래 블록은 Jetson에서 기록한 관절값과 타임스탬프를 JSON 형식으로 옮긴 것이다. 기록이나 rosbag 전송은 이 상태에서 할 수 있다. 4~5번에서 실측값으로 추론하려면 큐브 중심 XY·Z와 yaw를 확인해 `null`을 채운 뒤, 코드 블록의 내용만 별도 JSON 파일에 저장하고 `--input`에 그 경로를 지정한다. `c_snapshot.json`은 아래 명령에서 사용하는 예시 이름이다.

```json
{
  "joint_state": {
    "header": {"stamp": {"sec": 1796789932, "nanosec": 23612574}},
    "name": [
      "shoulder_pan", "shoulder_lift", "elbow_flex",
      "wrist_flex", "wrist_roll", "gripper"
    ],
    "position": [
      0.09510680884890975,
      -1.560058461279697,
      1.5447186534008406,
      0.9188544919434991,
      -1.4925633066127288,
      -0.018407769454627694
    ]
  },
  "board": {
    "frame_id": "base_link",
    "stamp_ns": 1796789931963518715,
    "cubes": {
      "cube1": {"center_xy_m": null, "z_m": null, "yaw_rad": null}
    }
  },
  "cube_name": "cube1",
  "now_s": 1796789932.023612574,
  "elapsed_s": 0.0,
  "previous_action": [0, 0, 0, 0, 0, 0]
}
```

이 기록의 두 시각 차이는 약 60 ms다. 당시 검출기의 바닥 투영 XY는 X 약 0.28331 m, Y 약 0.04827 m로 기록됐다. 큐브 중심 XY·Z와 yaw는 미확정으로 남긴다.

관절 이름 6개와 같은 순서의 위치 6개(rad), 두 원본 시각을 복사한다. 오프라인 검사에서는 `now_s`에 두 시각 중 늦은 값을 초 단위로 넣는다. 두 시각의 차가 0.25초를 넘으면 더 가까운 기록을 고른다. `elapsed_s` 및 `previous_action`의 0은 첫 스텝을 가정한 1회 점검용이다. 노란 큐브를 선택했다면 `cube1` 두 곳을 `cube2`로 수정한다. 카메라의 바닥 투영 좌표 `board_xy_m`과 큐브 중심 `center_xy_m`은 높이 때문에 차이가 날 수 있다. 첫 실행에는 알려진 위치에 놓고 측정한 중심을 기록하고, 자동 관측의 정확도는 별도로 비교한다. bag과 설치 YAML, 작성한 JSON은 아래 절차로 PC에 옮긴다.

### Jetson에서 GitHub로 보내기

녹화를 Ctrl+C로 끝낸 뒤 `~/edl-c-capture/`에 rosbag 폴더와 `joints.yaml`이 있는지 확인한다. `c_snapshot.json`을 작성했다면 같은 폴더에 둔다. 큐브 중심 XYZ·yaw가 아직 미확정이면 원본 rosbag과 YAML을 먼저 보낼 수 있다. 폴더에 이번 프로젝트에서 공유할 파일만 있는지 확인한다.

**Jetson 터미널**에서 아래 명령을 실행한다. `1209`는 예시다. 같은 이름의 브랜치가 이미 있으면 새 이름을 정하고 아래 Jetson과 PC 명령에 모두 적용한다. 브랜치 생성에 실패하면 다음 명령을 실행하기 전에 이름과 현재 브랜치를 확인한다.

```bash
cd ~/EDL-Team6-Advanced
git status --short --branch
git switch -c c/jetson-capture-1209
mkdir -p captures
tar -czf captures/jetson-capture-1209.tar.gz -C "$HOME" edl-c-capture
tar -tzf captures/jetson-capture-1209.tar.gz
```

목록에 rosbag의 `metadata.yaml`과 데이터 파일, `joints.yaml`이 보이면 묶음 하나를 커밋하고 전송한다.

```bash
git add -- captures/jetson-capture-1209.tar.gz
git diff --cached --name-only
git commit --only -m "data: add C Jetson capture" -- captures/jetson-capture-1209.tar.gz
git push -u origin c/jetson-capture-1209
```

push 출력에 `c/jetson-capture-1209`가 표시되면 PC로 이동한다. 권한 오류가 나면 Jetson의 GitHub 쓰기 권한과 인증을 확인한다. 파일 크기 때문에 거절되면 필요한 짧은 rosbag만 골라 묶음을 다시 만든다. 팀 `main`의 추론 입력 폴더 `runs/`는 Git에서 제외되므로 전송용 묶음은 전용 브랜치의 `captures/`에 둔다.

### PC에서 캡처 받기

**실습 PC WSL 또는 노트북의 기존 프로젝트 루트**에서 실행한다. `git worktree`는 받은 브랜치를 옆 폴더에 열어 준다. 아래 명령은 현재 프로젝트 폴더에서 계속 실행한다.

**Ubuntu/WSL Bash**

```bash
git fetch origin
git worktree add --detach ../jetson-capture-1209 origin/c/jetson-capture-1209
mkdir -p runs/c_lab
tar -xzf ../jetson-capture-1209/captures/jetson-capture-1209.tar.gz -C runs/c_lab
cp -i runs/c_lab/edl-c-capture/joints.yaml runs/c_lab/joints.yaml
ls runs/c_lab/edl-c-capture
```

**Windows PowerShell**

```powershell
git fetch origin
git worktree add --detach ../jetson-capture-1209 origin/c/jetson-capture-1209
New-Item -ItemType Directory -Force runs/c_lab | Out-Null
tar.exe -xzf ../jetson-capture-1209/captures/jetson-capture-1209.tar.gz -C runs/c_lab
if (-not (Test-Path runs/c_lab/joints.yaml)) {
    Copy-Item runs/c_lab/edl-c-capture/joints.yaml runs/c_lab/joints.yaml
}
Get-ChildItem runs/c_lab/edl-c-capture
```

목록에 rosbag 폴더와 `joints.yaml`이 보이면 전송이 끝난다. 원격 브랜치를 찾지 못하면 Jetson의 push 결과와 브랜치 이름을 확인한다. `runs/c_lab/joints.yaml`이 이미 있다면 이번에 받은 YAML과 대조한 뒤 사용할 파일을 정한다. 4~5번 실행 전에는 이번 실측의 `c_snapshot.json`과 B의 정책 ZIP을 `runs/c_lab/`에 둔다. rosbag 원본은 `runs/c_lab/edl-c-capture/`에서 확인할 수 있다.

## 4~5. PC에서 정책 추론과 관절 목표 확인

아래 명령은 **PC의 프로젝트 루트**에서 실행한다. 예시는 ZIP, 실측 JSON과 설치 YAML을 `runs/c_lab/`에 복사해 둔 경우다. Windows에서는 MuJoCo가 한글 경로의 모델 파일을 열지 못할 수 있으므로 영문 경로의 프로젝트 사본을 사용한다. 새 PC나 WSL에서는 [공통 실습 안내](../practice/ai_task_workflow.md)와 저장소의 의존성 파일에 맞춰 별도 Python 환경을 준비한다. 이번 Windows 검증은 MuJoCo 3.11.0, CPU PyTorch 2.9.1, Stable-Baselines3 2.9.2를 사용했다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m edl_hardware.policy_inference --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --input runs/c_lab/c_snapshot.json --driver-config runs/c_lab/joints.yaml
```

**Ubuntu/WSL Bash**

```bash
.venv/bin/python -m edl_hardware.policy_inference --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --input runs/c_lab/c_snapshot.json --driver-config runs/c_lab/joints.yaml
```

- [ ] `observation_shape: [26]`, `action` 6개, `action_authority: learned_actor`, `motor_commands_sent: false` 확인.
- [ ] `joint_target_preview.accepted`가 true이면 이름과 절대 관절각(rad) 6개를 확인. false이면 `reason`과 빈 `message`를 기록.
- [ ] 실측 관절 부호·영점과 손끝 FK가 실제 방향과 맞는지 확인. 누락·오래된 관측, IK 실패, 각도 한계 초과는 원인을 기록하고 값은 그대로 보존.


## 6. 실물 제어로 넘어가는 조건

1. 9주차 실습 절차에 따라 C가 작은 수동 동작으로 관절 부호·영점·그리퍼·속도·정지 수단을 확인하고 기록한다.
2. 연속 실측 큐브 중심 XY·Z·yaw 출력이 필요하다. 현재 7주차 기반 노드는 바닥 투영 XY, yaw 후보 및 미확정 Z를 제공한다. 바닥과 공중에서 각각 독립 기준으로 중심 오차를 확인한다.
3. 실측 입력으로 추론과 IK를 확인하고, 가림·영상 중단·통신 단절에 대한 정지 조건을 실습실에서 대조한다. 9주차 드라이버는 송신 PC나 네트워크가 끊겨도 마지막 목표를 유지할 수 있으므로 Jetson 쪽 정지 수단을 확인한다.
4. 위 조건을 충족한 후 C가 짧은 추종부터 시험한다. 실제 파지·상승·운반·해제·2초 유지 기록을 C-R8에 남긴다. 실시간 제어 시제품과 실행 초안은 작업 브랜치에 있다.
