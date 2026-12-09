# C 실습실 실행 순서

**2026-12-09 초기 탐지 조건:** YOLO로 객체를 탐지해야 한다. OpenCV만으로 객체를 탐지하는 방식은 불가하며, OpenCV 영상 전처리·YOLO 검출 결과 후처리는 가능하다. 아래 실행에서 실제 YOLO 가중치 로드·클래스 대응·검출 출력을 C-R2에 기록한다. 미확보이면 색상/윤곽선 단독 탐지로 대체하지 않는다. [상세 기준](C_hardware.md#yolo-detection-requirement).

첫 방문의 목표는 **Jetson에서 관절·카메라를 읽고, PC에서 실측 한 건으로 정책 행동과 관절 목표를 확인하는 것**이다. 지금 main에서는 5번에서 관절 목표를 화면에 표시한다. 6번은 현장 준비 조건을 확인하는 단계다. 이미 WSL로 캡처를 받았다면 [3A의 큐브 자세 확인](#cube-reference)부터 이어간다. 수업 절차는 **7주차 제공파일의 `practice.md` 2·8절**, **9주차 제공파일의 `practice.md` 1.3·5·7절**을 사용한다. 확인한 실제 값은 [C 담당 기록](C_hardware.md)에 남긴다.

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

<a id="cube-reference"></a>

## 3A. 작업판에서 큐브 중심·방향을 재고 Jetson에서 캡처하기

**Z·yaw는 Jetson 터미널에서 직접 재는 값이 아니다.** 작업판에서 기준값을 만들고 Jetson으로 관절·카메라 기록을 받는다. 이미 옮긴 12월 8일 bag의 해당 시각에 파란 큐브의 카메라 yaw 후보는 `0.7802005326 rad`(약 44.7°), 바닥 투영 XY는 `[0.28330985, 0.04827418] m`였다. 당시 배치를 독립적으로 확인할 기록이 없다면 1단계부터 **새 캡처**를 만든다. 이전 bag과 JSON은 보존한다.

1. **작업판의 기준부터 찾는다.** 실습판과 7주차 캘리브레이션을 대조한다. 기존 기록의 배치에서는 빨간 기준점이 `(270, 0) mm`, 탑뷰 위쪽이 +X, 왼쪽이 +Y, 체커판 한 칸이 60 mm였다. 현장 배치에서 기준점·축·칸 크기가 일치하는지 확인한다. 카메라가 회전했으면 화면 방향만 보고 축을 정하지 않는다. 일치하면 2단계로 간다. 기준을 확인할 수 없으면 판과 로봇 설치를 조교에게 대조하고 그 전에는 좌표를 입력하지 않는다. [기존 보정 근거](C_hardware.md#저장-사진으로-구한-작업판-xy)

2. **큐브를 판에 놓고 기준값을 적는다.** 첫 점검은 파란 큐브를 쓰고 한 변을 확인한 X축과 평행하게 맞춘다. 빨간 점에서 큐브 바닥 면 중심까지 X·Y 방향 오프셋을 자로 잰다. 위 배치가 확인됐다면 중심 좌표(mm)는 `X = 270 + 부호 있는 X 오프셋`, `Y = 부호 있는 Y 오프셋`이다. 축에 평행한 정사각형의 기준 yaw는 90° 대칭으로 `0 rad`다. 별도의 각도로 시험할 때는 각도기로 맞추고 X에서 +Y 방향을 양으로 기록한다.

   **Z를 재기 전에 Jetson에서 7주차 설정을 확인한다.** ROS 노드를 띄우지 않아도 된다.

   ```bash
   cd ~/week7/week07_vision_control
   grep -niE 'board|plane|height|base_link|extrinsic|homography|(^|[^[:alnum:]_])z([^[:alnum:]_]|$)' config/vision.yaml
   ```

   현재 설치의 **`base_link` 기준 보드 윗면 Z**가 좌표계와 단위까지 명시돼 있으면 그 값을 쓴다. `height: 480` 같은 영상 해상도와 평면 XY 변환용 `homography`는 보드 높이로 쓰지 않는다. 출력이 없거나 영상·XY 설정만 나오면 아래 방법으로 높이를 확인한다. `No such file or directory`가 나오면 2번에서 검출기에 넘긴 실제 `config_path`의 파일을 확인한다.

   Z는 **로봇 모델의 `base_link` 원점 높이에서 판 표면까지의 부호 있는 높이 차**로 판 높이를 재고, 판에 평평히 놓인 25 mm 큐브라면 12.5 mm를 더한다. 판이 원점보다 아래면 판 높이는 음수다. 로봇 받침 겉면을 원점 높이로 쓰려면 수업 도면이나 설치 모델에서 같은 높이인지 확인한다. 판 높이가 확인되지 않으면 Z를 비워 두고 원점 높이부터 확인한다. 측정 메모는 mm와 도로 남겨도 되며 JSON에 넣을 때 mm를 1000으로 나누고 각도는 rad로 바꾼다. 사진에 기준점·큐브와 자가 보이면 재검토에 쓸 수 있다. 위 방법으로 구한 Z는 판 위 정지 상태에 적용한다.

3. **Jetson D에서 관절과 검출기 메시지를 파일로 남긴다.** 1~2번의 발행기가 떠 있고 ROS Domain이 같은 상태에서, 큐브와 로봇을 그대로 두고 아래를 실행한다. bag도 보관하려면 D에서 새 폴더를 만든 다음, 같은 ROS 환경을 적용한 별도 Jetson 터미널에서 아래 녹화를 먼저 시작한다.

   ```bash
   CAPTURE="$HOME/edl-c-capture-$(date +%Y%m%d-%H%M%S)"
   mkdir "$CAPTURE"
   printf '%s\n' "$CAPTURE"
   ```

   녹화 터미널에 D가 출력한 경로를 붙여 넣는다. 두 구독 로그가 나온 뒤 D의 다음 명령을 실행한다. 출력이 끝나면 녹화를 Ctrl+C로 종료한다. 구독 로그가 빠지면 1~2번의 발행기와 ROS Domain을 확인한다.

   ```bash
   read -r -p 'D가 출력한 캡처 폴더: ' CAPTURE
   ros2 bag record -o "$CAPTURE/bag" /real/joint_states /project/board_observations
   ```

   **D에서 이어서 실행한다.**

   ```bash
   timeout 15s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState > "$CAPTURE/joint_state.yaml" &
   JOINT_ECHO_PID=$!
   timeout 15s ros2 topic echo --once /project/board_observations std_msgs/msg/String | tee "$CAPTURE/board_observations.yaml"
   wait "$JOINT_ECHO_PID"
   cat "$CAPTURE/joint_state.yaml"
   ```

   관절 출력에 `header.stamp`, 이름·위치 6개가 있어야 하고, 카메라 출력 `data` 안에는 `frame_id: base_link`에 해당하는 값, `stamp_ns`, 선택한 큐브의 `board_xy_m`과 `yaw_rad`가 있어야 한다. 검출 출력이 `null`이면 큐브 가림과 2번 발행 상태를 확인한 뒤 다시 읽는다. 두 시각이 0.25초보다 멀면 정지 상태에서 다시 받는다. 카메라 yaw와 기준 yaw를 비교할 때는 90° 대칭을 적용한다. 카메라 Z가 `null`인 동안은 2단계에서 검증한 판 위 중심 Z를 쓴다.

4. **PC의 프로젝트 루트에서 새 스냅샷을 만든다.** 먼저 복사본을 만든 후 에디터에서 열어 3번의 JSON 형식에 이번 메시지와 기준값을 넣는다. 새 관절·검출 YAML과 bag을 묶어 전송할 때는 위 GitHub 전송 절차의 폴더를 이번 `$CAPTURE`에 해당하는 이름으로 바꾸고, 전송 브랜치와 PC 추출 폴더도 새 이름을 사용한다.

   **Ubuntu/WSL Bash**

   ```bash
   cp -i runs/c_lab/c_snapshot.json runs/c_lab/c_snapshot_measured.json
   ls -l runs/c_lab/c_snapshot_measured.json
   ```

   **Windows PowerShell**

   ```powershell
   if (-not (Test-Path runs/c_lab/c_snapshot_measured.json)) {
       Copy-Item runs/c_lab/c_snapshot.json runs/c_lab/c_snapshot_measured.json
   }
   Get-Item runs/c_lab/c_snapshot_measured.json
   ```

   `joint_state`의 이름·위치·시각을 이번 출력으로 교체하고 `board.stamp_ns`에 이번 촬영 시각을 넣는다. `board.cubes.cube1`의 `center_xy_m`, `z_m`, `yaw_rad`에 2단계에서 확인한 기준값을 넣는다. `now_s`는 `max(관절 sec + nanosec / 1e9, stamp_ns / 1e9)`이다. 새 캡처의 Jetson 설치 YAML이 기존과 다르면 새 파일도 전송하고 4~5번의 `--driver-config`를 이번 설치본으로 바꾼다. 파일을 찾지 못하면 위 PC 전송 경로부터 확인한다. 중심 X·Y·Z, yaw, 관측 시각을 대조한 뒤 4~5번으로 간다.

## 4~5. PC에서 정책 추론과 관절 목표 확인

아래 명령은 **PC의 프로젝트 루트**에서 실행한다. 예시는 ZIP, 실측 JSON과 설치 YAML을 `runs/c_lab/`에 복사해 둔 경우다. Windows에서는 MuJoCo가 한글 경로의 모델 파일을 열지 못할 수 있으므로 영문 경로의 프로젝트 사본을 사용한다. 새 PC나 WSL에서는 [공통 실습 안내](../practice/ai_task_workflow.md)와 저장소의 의존성 파일에 맞춰 별도 Python 환경을 준비한다. 이번 Windows 검증은 MuJoCo 3.11.0, CPU PyTorch 2.9.1, Stable-Baselines3 2.9.2를 사용했다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m edl_hardware.policy_inference --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --input runs/c_lab/c_snapshot_measured.json --driver-config runs/c_lab/joints.yaml
```

**Ubuntu/WSL Bash**

이 실습 PC에서는 기존 `/home/user/week11/codex-sac-env.f1Yolf/bin/python`으로 CPU PyTorch 2.9.1, MuJoCo 3.11.0, Stable-Baselines3 2.9.2를 확인했다. 해당 환경을 쓸 때 아래 첫 줄을 유지한다. 다른 WSL에서 프로젝트 `.venv`에 의존성이 준비돼 있으면 첫 줄을 `C_PYTHON=.venv/bin/python`으로 바꾼다.

```bash
C_PYTHON=/home/user/week11/codex-sac-env.f1Yolf/bin/python
"$C_PYTHON" -c 'import torch, mujoco, stable_baselines3; print(torch.__version__, mujoco.__version__, stable_baselines3.__version__)'
"$C_PYTHON" -m edl_hardware.policy_inference --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --input runs/c_lab/c_snapshot_measured.json --driver-config runs/c_lab/joints.yaml
```

- [ ] `observation_shape: [26]`, `action` 6개, `action_authority: learned_actor`, `motor_commands_sent: false` 확인.
- [ ] `joint_target_preview.accepted`가 true이면 이름과 절대 관절각(rad) 6개를 확인. false이면 `reason`과 빈 `message`를 기록.
- [ ] 실측 관절 부호·영점과 손끝 FK가 실제 방향과 맞는지 확인. 누락·오래된 관측, IK 실패, 각도 한계 초과는 원인을 기록하고 값은 그대로 보존.


### 5A. WSL에서 Jetson 입력을 받으며 정책 미리보기

Jetson의 1~2번 관절·카메라 발행기를 켠 상태에서 **큐브를 보드 위에 정지**시킨다. Jetson과 WSL PC는 같은 ROS Domain과 동기화된 시계를 사용한다. 랜선을 먼저 연결한 뒤 Jetson 발행기를 시작한다. 다음 명령은 ROS 2 Humble이 설치된 **실습실 WSL Bash**에서 실행한다. 전용 ROS 환경과 같은 PC의 추론 Python을 함께 사용한다.

```bash
source /opt/ros/humble/setup.bash
read -r -p 'Jetson에서 사용 중인 ROS Domain ID: ' ROS_DOMAIN_ID
export ROS_DOMAIN_ID ROS_LOCALHOST_ONLY=0 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
timeout 8s ros2 topic list --no-daemon --spin-time 4 -t
timeout 8s ros2 topic info /joint_targets --no-daemon --spin-time 4 -v
C_PYTHON=/home/user/week11/codex-sac-env.f1Yolf/bin/python
"$C_PYTHON" -m edl_hardware.live_policy_preview \
  --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip \
  --driver-config runs/c_lab/joints.yaml \
  --stationary-cube-center-z 0.0125 \
  --rotate-board-camera-180
```

`/real/joint_states`와 `/project/board_observations`가 보이면 `status: preview`, `cube_pose_source: stationary_floor_assumption`, `motor_commands_sent: false`를 확인한다. 이 ARM-lite에서 사용자가 실측한 판 윗면은 `base_link` 기준 0 mm다. 높이 인자는 판에 놓인 25 mm 큐브의 **중심**인 0.0125 m이고, XY는 검출기의 바닥 투영값을 사용한다. 다른 설치에서는 해당 판 윗면의 실측값에 0.0125 m를 더한다. [장비와 실측 기록](C_hardware.md#arm-lite-retry-20261209)

실습실 Jetson의 카메라 영상에서 로봇 베이스가 위에 보이면 `--rotate-board-camera-180`을 사용한다. 설명서 3쪽 그림에서는 베이스가 아래에 있고 +X는 베이스에서 빨간 점을 향한다. 위쪽에 베이스가 있는 영상에서는 화면 아래가 +X, 오른쪽이 +Y다. 이 옵션은 이전 검출기의 투영 좌표만 빨간 점 `(0.270, 0.000) m` 중심으로 180° 회전한다. 이미 올바른 방향의 입력에는 옵션을 붙이지 않는다. 각각의 출력은 새 카메라 프레임과 최신 관절값을 이용한 첫 스텝 미리보기다. 실제 전송 행동이 없으므로 이전 행동과 경과 시간은 0으로 둔다. 이 옵션은 판에 정지시킨 큐브의 점검에 사용한다.

큐브를 가리거나 카메라·관절 발행을 중단하면 `status: blocked`가 출력되고 미리보기가 멈춘다. 같은 ROS Domain에서 토픽이 보이지 않으면 Jetson 연결과 WSL ROS 네트워크부터 확인한다. 5A는 WSL 시각보다 최대 250 ms 앞선 입력을 잠시 보관했다가 그 시각이 지난 뒤 사용한다. 관절·카메라 관측 각각의 최대 나이는 250 ms다. `waiting for joint and camera observations` 또는 `stale or future`가 지속되면 발행기, 양쪽 시계와 센서 지연을 확인한다. `selected cube or yaw unavailable`이 뜨면 파란 큐브가 보이는지 확인하거나, 노란 큐브로 점검하려면 Python 명령 끝에 `--cube cube2`를 붙인다. 이 프로그램이 실행 중일 때도 별도 터미널의 `ros2 topic info /joint_targets -v`에 이 프로그램의 발행기가 없어야 한다. Ctrl+C로 끝낸다. 공중 큐브 관측과 실제 장비의 정지 동작은 6번의 별도 확인 항목이다.

<a id="jetson-only-preview"></a>

### 5B. 실습 Jetson 한 대에서 정책 미리보기

1. **Jetson 프로젝트에서 설치 환경과 정책 파일을 확인한다.** 카메라·검출기는 2번의 7주차 환경을 사용한다. 정책은 같은 Jetson의 프로젝트 `.venv`에서 실행한다.

   ```bash
   cd ~/EDL-Team6-Advanced
   source ~/ros2_base/install/setup.bash
   source ~/week9/install/setup.bash
   export ROS_DOMAIN_ID=6 ROS_LOCALHOST_ONLY=0 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
   .venv/bin/python -c 'import gymnasium, mujoco, stable_baselines3, torch; print(gymnasium.__version__, mujoco.__version__, stable_baselines3.__version__, torch.__version__)'
   sha256sum runs/c_lab/B-R3_first_lift_student_ppo4096.zip
   ```

   실습 장비에서 확인한 버전은 순서대로 1.2.3, 3.11.0, 2.8.0, 2.4.0a0+3bcc3cddb5.nv24.07이다. ZIP 해시는 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`다. 경로나 해시가 다르면 해당 파일·Jetson 환경부터 대조한다. [설치본·정책 대조 결과](C_hardware.md#jetson-only-20261209)

2. **파란 큐브가 판 위에 있고 집게가 열린 상태에서 같은 장비의 실측을 받는다.** 1~2번 또는 6B의 보호 드라이버에서 관절을 발행하고, 카메라·검출기에서 보드 관측을 발행하는 상태로 실행한다. 이 실습실의 180° 카메라 방향을 적용한다.

   ```bash
   DRIVER_YAML="$(ros2 pkg prefix --share week09_mujoco_ros)/config/joints.yaml"
   OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m edl_hardware.live_policy_preview \
     --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --driver-config "$DRIVER_YAML" \
     --blue-cube-transition-preview 0.0125 --rotate-board-camera-180 \
     --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615
   ```

   정상은 `status=preview`, `cube_pose_phase=on_board`, `joint_target_preview.accepted=true`, `motor_commands_sent=false`다. `blocked`면 실제 관절 범위·큐브 가시성·두 센서의 250 ms 유효시간을 확인한다. 첫 목표를 확인한 뒤 Ctrl+C로 종료한다. 현장 추종은 아래 6B 절차를 따른다.

## 6. 실물 제어로 넘어가는 조건

그리퍼의 빈 상태와 큐브를 문 상태를 비교하려면 [6A 수동 그리퍼 점검](#manual-gripper-check)을 사용한다.

1. **9주차 실습 결과를 재사용한다.** 같은 로봇·설치 YAML·드라이버에서 관절 부호·영점·그리퍼·속도·정지 수단을 이미 확인했고 결과가 남아 있으면, 해당 근거를 사용한다. 아래는 **Jetson D에서 읽기만 하는 명령**이다. 1번의 ROS 환경을 적용하고 실행한다.

   ```bash
   ros2 node list
   ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
   ros2 topic info /joint_targets -v
   ros2 service type /robot/set_torque
   ```

   관절값 6개, 목표 토픽의 드라이버 구독, `std_srvs/srv/SetBool`을 확인한다. 목표 발행기가 이미 있으면 출처와 용도를 확인한다. 장비, 영점, 설정 또는 정지 수단이 달라졌으면 달라진 항목만 현장 실습 절차로 다시 확인한다.

2. **정지 캡처로 실측 추론을 먼저 확인한다.** 3A와 4~5번에서 `observation_shape: [26]`, `action_authority: learned_actor`, `motor_commands_sent: false`와 목표 미리보기 판정이 필요하다. `cube Z or yaw unavailable`면 3A의 이번 Z·yaw를 확인한다. `validated cube center_xy_m required`면 기준 중심 XY를 확인한다. 미리보기가 거부되면 `reason`을 보존하고 해당 원인을 해결한 다음 다시 검사한다.

3. **연속 관측·명령 정지 처리를 확인한다.** 라이브 추론에는 바닥에 놓인 큐브뿐 아니라 들어 올린 큐브의 중심 XYZ·yaw도 필요하다. 카메라 가림, 촬영 중단, 관절 끊김, 통신 단절, IK 거부 시 새 명령을 보내지 않고 Jetson에서 제어를 안전하게 종료하는 동작을 확인한다. 송신 PC 종료만으로는 9주차 드라이버가 마지막 목표를 계속 유지할 수 있다. 모터 송신을 연결하기 전에 현장 조작자가 학교 절차에 따른 정지 수단을 확인한다.

   [6B 정책 스트림과 Jetson 드라이버](#guarded-policy-trial)에 실행 코드와 현장 시작 조건이 있다. 파란 큐브의 관절 기반 공중 위치는 추정이며 실제 위치 오차와 실물 정지 동작은 미검증이다.

4. **현장 담당자가 짧은 추종을 확인한 뒤 전체 시험을 진행한다.** 앞 단계가 통과한 작업본으로, C가 확인한 범위에서 짧은 추종부터 시험한다. 어긋난 방향, 관측 유실, 거부된 IK 또는 예상 밖 움직임이 나오면 학교 절차로 정지하고 원인을 확인한다. 이어서 접근 → 파지 → 상승 → 운반 → 놓기 → 완전 해제 → 2초 유지를 시험한다. 30초 제한과 각 단계 결과를 기록한다. 오늘 실물 시험이 막히면 막힌 단계와 로그를 남긴다. 데모 실행 결과는 데모로 기록한다. 실물 시험에는 사용 커밋·정책 해시·설정·로그와 시도별 성공/실패를 남겨 [C-R8](C_hardware.md)에 반영한다.

5. **마지막으로 결과를 검토한다.** 에이전트에 4~5번 출력, 실측 JSON·bag 경로, 6번에서 검증한 항목과 오류를 전달해 C-R4/C-R6/C-R8 근거를 확인한다. PC에서는 위 4~5번 명령을 다시 실행해 `observation_source: recorded_input`과 `motor_commands_sent: false`를 확인한다. 새 실측 입력이 없으면 데모 결과만 기록하고 실제 성공 체크를 비워 둔다.

<a id="manual-gripper-check"></a>

### 6A. 그리퍼만 열고 닫아 파지 각도 비교하기

**Jetson D에서 실행한다.** 터미널 A의 9주차 `arm_io`를 사용한다. 아래 열기 `0.80 rad`와 닫기 `0.00 rad`는 수업 게임패드 실습의 그리퍼 목표각이다. 이번에는 팔을 들어 올리지 않고, 빈 상태와 보드 위 큐브를 문 상태의 각도를 비교한다.

1. **드라이버와 목표 토픽을 확인한다.** 팔 위치를 손으로 맞춰야 하면 실습 절차에 따라 토크가 꺼진 상태에서 무게를 받쳐 놓고 맞춘다. 이후 안정된 자세와 정지 수단을 확인한다. D는 A와 같은 ROS 환경을 사용한다.

   ```bash
   timeout 6s ros2 topic info /joint_targets --no-daemon --spin-time 3 -v
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
   ```

   목표 토픽에 `arm_io` 구독과 발행자 0개가 보이고 관절값 6개가 나오면 다음으로 간다. 목표 발행기가 이미 있으면 출처를 확인하고 중복 명령을 정리한다. 드라이버가 없으면 1번부터 확인한다. A의 드라이버가 떠 있고 팔이 안정된 자세에 있으면, 작업 공간에서 손을 뺀 상태로 D에서 토크를 켠다. 이 서비스는 현재 자세를 첫 목표로 삼아 **팔 전체의 토크**를 켠다.

   ```bash
   timeout 6s ros2 service call /robot/set_torque std_srvs/srv/SetBool '{data: true}'
   ```

   `success=True`와 현재 자세를 유지한다는 메시지가 나오면 2번으로 간다. 서비스가 보이지 않거나 `success=False`면 A의 드라이버 로그와 D의 ROS 환경을 확인하고 목표를 보내지 않는다. 토크가 켜진 상태에서는 팔을 손으로 옮기지 않는다.

   종료 시 팔이 토크 해제로 내려앉지 않도록 실습실 절차에 맞게 안정시킨 뒤 아래를 실행한다.

   ```bash
   timeout 6s ros2 service call /robot/set_torque std_srvs/srv/SetBool '{data: false}'
   ```

   `success=True`와 토크를 해제했다는 메시지를 확인한다. 실패하면 A 로그를 확인하고 실습실 정지 절차를 따른다.

2. **집게만 연다.** 실습 절차에 따라 토크를 켜 둔 상태에서 실행한다.

   ```bash
   timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.80]}'
   ```

   A에 `Accepted real-arm target: gripper=0.800 rad`가 표시되고 집게만 열리면 다음으로 간다. 토크가 꺼져 목표를 무시했다는 로그가 나오거나 예상과 다르게 움직이면 명령을 반복하지 말고 현장 정지 절차와 상태를 확인한다.

3. **빈 집게를 닫고 각도를 읽는다.** 큐브와 손이 집게 사이에 없는 상태에서 첫 명령을 실행한다. 집게가 멈추면 두 번째 명령으로 관절값 한 건을 받는다.

   ```bash
   timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
   ```

   A에 `gripper=0.000 rad` 명령 승인 로그가 보이고 관절 메시지를 받으면, `name`에서 `gripper`와 같은 순서의 `position`을 빈 상태 각도로 기록한다. 명령 거부 또는 시간 초과가 나면 A의 로그와 D의 ROS Domain을 확인한다.

4. **다시 열고 큐브를 놓은 뒤 같은 닫기 명령으로 비교한다.** 2번으로 집게를 연다. 팔이 정지하면 노란 큐브를 보드 위에서 열린 집게 사이에 맞춘다. 손을 작업 공간에서 뺀 뒤 3번의 닫기·조회 명령을 같은 순서로 실행한다. 큐브가 잡힌 상태에서 읽은 각도를 기록하고 곧바로 아래 명령으로 집게를 연다.

   ```bash
   timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.80]}'
   ```

   집게가 열리고 큐브가 보드에 남는 것을 확인한다. 물지 못했으면 그 결과를 그대로 남기고, 목표각을 더 작게 설정하기 전에 집게와 큐브의 배치를 확인한다. 시험을 마친 뒤에는 팔을 안정시키고 실습실 종료 절차를 따른다.

5. **두 각도를 비교한다.** 빈 상태와 큐브를 문 상태의 관절 메시지 또는 각도, 큐브가 물렸는지 본 결과를 에이전트에 전달해 기록한다. 같은 조건의 반복값이 구분되는지 확인한다. 이 결과는 각도를 파지 판단에 쓸 수 있는지 보는 자료다. 다시 읽으려면 3번의 `ros2 topic echo --once` 명령으로 `gripper` 위치가 포함된 메시지 한 건을 확인한다.

-- 3 result
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802020
    nanosec: 847804952
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09510680884890975
- -1.8285050991596843
- 1.5493205957644975
- 0.923456434307156
- -1.4940972874006144
- 0.01380582709097077
velocity: []
effort: []
---

--4 result
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802127
    nanosec: 145123858
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09357282806102411
- -1.8193012144323704
- 1.547786614976612
- 0.923456434307156
- -1.4940972874006144
- 0.22549517581918926
velocity: []
effort: []
---

second try
--3
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802679
    nanosec: 797331331
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09510680884890975
- -1.8239031567960273
- 1.5462526341887264
- 0.923456434307156
- -1.4940972874006144
- 0.01380582709097077
velocity: []
effort: []
---

--4
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802712
    nanosec: 896426794
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09357282806102411
- -1.8223691760081417
- 1.5462526341887264
- 0.923456434307156
- -1.4940972874006144
- 0.22549517581918926
velocity: []
effort: []
---

third
--3
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
Waiting for at least 1 matching subscription(s)...
Waiting for at least 1 matching subscription(s)...
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802888
    nanosec: 295338076
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09510680884890975
- -1.8239031567960273
- 1.5462526341887264
- 0.923456434307156
- -1.4940972874006144
- 0.01380582709097077
velocity: []
effort: []
---

--4
wen@soda-desktop:~/edl-c-capture$    timeout 6s ros2 topic pub --once /joint_targets sensor_msgs/msg/JointState '{name: [gripper], position: [0.00]}'
   timeout 6s ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState
publisher: beginning loop
publishing #1: sensor_msgs.msg.JointState(header=std_msgs.msg.Header(stamp=builtin_interfaces.msg.Time(sec=0, nanosec=0), frame_id=''), name=['gripper'], position=[0.0], velocity=[], effort=[])

header:
  stamp:
    sec: 1796802923
    nanosec: 195296004
  frame_id: ''
name:
- shoulder_pan
- shoulder_lift
- elbow_flex
- wrist_flex
- wrist_roll
- gripper
position:
- 0.09510680884890975
- -1.8239031567960273
- 1.5462526341887264
- 0.923456434307156
- -1.4940972874006144
- 0.2270291566070749
velocity: []
effort: []
---



### 6A-1. 파란 큐브를 문 상태의 높이 미리보기

**캡처를 다시 만들 필요 없이** 저장한 15 cm 부근 파지 기록으로 오프라인 검사가 가능하다. 실시간으로 확인할 때는 현장 조작자가 파란 큐브를 물고 있음을 확인한 뒤, 5A의 ROS 환경을 적용한 **WSL**에서 이 명령을 실행한다.

```bash
C_PYTHON=/home/user/week11/codex-sac-env.f1Yolf/bin/python
"$C_PYTHON" -m edl_hardware.live_policy_preview \
  --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip \
  --driver-config runs/c_lab/joints.yaml \
  --held-blue-cube-preview \
  --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615
```

`cube_pose_source: held_cube_fk_estimate`, `cube_center_xyz_m`의 세 번째 값(Z), `motor_commands_sent: false`를 확인한다. 예시 오프셋은 해당 파지 캡처에서 보드 윗면부터 큐브 중심까지 약 15 cm라고 보고, 수평 오프셋은 0으로 둔 미리보기 값이다. 모델 보드 높이를 사용했으며 독립 실측 보정값과 구분한다. 오프셋은 집게와 함께 회전하고, yaw는 카메라 추정값을 사용한다. 옵션을 생략하면 집게 기준점과 큐브 중심이 같다고 가정한다. 원본 카메라 메시지의 Z는 계속 `null`이다. 큐브가 보이지 않거나, 각도가 임시 범위 0.20–0.25 rad를 벗어나거나, 관절·영상이 만료되면 미리보기를 차단한다. 이 각도 범위는 파지 확인을 대신하지 않는다. `--jetson-target-stream` 및 판 위 Z 추정 옵션과 함께 사용할 수 없다. 실측 오차가 확인되기 전에는 이 결과를 모터 제어에 사용하지 않는다.

<a id="blue-cube-transition-preview"></a>

### 6A-2. 보드 위·파지 중·해제 후 관측 전환 미리보기

Jetson A·B·C를 켜 두고 **파란 큐브가 보드 위에 있고 그리퍼가 열린 상태**에서, 5A의 ROS 환경을 적용한 WSL로 실행한다. 이 모드는 기존 정책을 실행해 관절 목표를 화면에 표시한다. 팔과 그리퍼를 직접 구동하는 송신 옵션과 함께 실행할 수 없다.

```bash
C_PYTHON=/home/user/week11/codex-sac-env.f1Yolf/bin/python
"$C_PYTHON" -m edl_hardware.live_policy_preview \
  --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip \
  --driver-config runs/c_lab/joints.yaml \
  --blue-cube-transition-preview 0.0125 \
  --rotate-board-camera-180 \
  --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615
```

현재 실습실에서 쓰는 영상 방향 보정은 5A 설명을 따른다.

`cube_pose_phase`는 보드 위 `on_board`, 파지 추정 후 `held`, 해제 후 `released`를 표시한다. 큐브가 보드 위에 있을 때는 카메라 XY와 보드 위 중심 Z를 쓴다. 보드 위에서 집게와 큐브가 가까우며 그리퍼 각도가 100 ms 동안 안정되면 관절 FK와 집게 오프셋으로 XYZ를 추정한다. 보드 가까이에서 집게가 열린 뒤 영상 XY가 150 ms 동안 안정되면 보드 기준 위치로 돌아간다. 카메라 yaw는 전 구간에서 사용한다.

`blocked`는 파지 각도나 해제 후 위치가 아직 안정되지 않았거나, 입력 또는 자세가 유효하지 않다는 뜻이다. 파지·해제 중 영상이 잠깐 가려지면 목표 미리보기를 멈춘다. 마지막 유효한 관절·영상 짝으로부터 250 ms 안에 관측이 돌아오면 같은 시험을 이어가며, 해제 후 영상이 안정되는 시간은 다시 센다. 250 ms 이상 유실되거나, 빈 집게처럼 닫히거나, 공중에서 열리면 시험을 차단한다. 새 시험은 큐브가 보드 위에 있고 집게가 열린 상태에서 시작한다. 각도·거리·시간 조건 및 15 cm 기준 오프셋은 개발용 추정에 사용하며, 자동 파지 유지와 실제 접촉·착지는 현장 미검증이다.

<a id="guarded-policy-trial"></a>

### 6B. 정책 스트림과 Jetson 드라이버

**6B에는 파란 큐브용 현장 개발 시험 경로가 있다.** 보드에서는 카메라 XY와 판 높이, 파지 후에는 관절 FK를 사용한다. 15 cm 기준으로 잡은 오프셋과 그리퍼 각도에 의존하는 추정값이다. 최종 실물 시험 전 현장 담당자가 좌표·높이 오차, 충돌 없는 시작·이동 공간, 정지 수단, 짧은 추종·유실 시 실제 동작을 확인한다. 그 작업 전에는 5A와 6A-2 미리보기를 사용한다. 기존 6A 수동 확인은 기존 `arm_io`에서 가능하다.

1. **Jetson A와 WSL에서 최신 작업본을 맞춘다.** Jetson의 정책용 드라이버와 WSL의 송신기는 같은 커밋의 코드를 사용한다. Jetson 인터넷이 끊겨 있다면 연결 가능한 때 최신 작업본을 받아 둔다. 현장 작업자가 기존 9주차 드라이버를 학교 절차에 따라 종료한 후 같은 ROS 환경이 적용된 A에서 실행한다. 두 드라이버가 같은 시리얼 장치를 동시에 열지 않도록 한다.

   ```bash
   source ~/ros2_base/install/setup.bash
   source ~/week9/install/setup.bash
   cd ~/EDL-Team6-Advanced
   python3 -m edl_hardware.preloaded_hold --stage-supported-pose
   ```

   이 명령은 현장의 STS3215 ARM-lite에 사용했다. 시작 로그에 `/project/policy_joint_targets` 구독과 토크 OFF가 표시된다. 현장에서는 토크 OFF에서도 무게가 지지되는 안정된 시작 자세와 비어 있는 이동 경로를 확인한다. 토크 서비스 요청 시 드라이버는 6축의 출력을 0으로 제한한 상태에서 현재 위치를 준비하고, 토크 OFF와 원래 출력 제한 복원을 확인한 뒤 정확히 일치하는 목표에서 활성화한다. 확인에 실패하면 드라이버 로그에 축과 원인이 남는다. 모듈 오류는 1번의 설치 경로부터 확인한다. 준비가 끝나면 `/project/policy_driver_ready`가 true다. [실물 실행 및 복원 기록](C_hardware.md#arm-lite-live-camera)

2. **현장 준비 후 WSL에서 파란 큐브 개발 시험을 시작한다.** 파란 큐브를 보드의 Advanced 시작 영역 X 270–330 mm, Y ±60 mm에 놓고 그리퍼는 열린 상태로 시작한다. 5A와 같은 ROS 환경과 Python을 사용한다. 평소 수동 검증 자세는 시작 영역 밖일 수 있다. 준비되지 않았으면 같은 명령에서 `--jetson-target-stream`을 빼는 대신 [6A-2 미리보기](#blue-cube-transition-preview) 명령을 사용한다.

   ```bash
   C_PYTHON=/home/user/week11/codex-sac-env.f1Yolf/bin/python
   "$C_PYTHON" -m edl_hardware.live_policy_preview \
     --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip \
     --driver-config runs/c_lab/joints.yaml \
     --blue-cube-transition-trial 0.0125 \
     --rotate-board-camera-180 \
     --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615 \
     --jetson-target-stream
   ```

   `target_sent`는 B 정책에서 얻은 6관절 목표를 ROS로 발행했다는 뜻이다. `transition_wait` 중 신선한 관측이 유지되면 Jetson은 팔 관절을 마지막 위치에서 유지하고 **이전 정책이 이미 선택한 그리퍼 목표만** 계속 적용한다. 새 그리퍼 각도를 생성하지 않는다. 전환 대기가 1초를 넘기면 Jetson에서 추가 진행을 차단한다. `blocked` 또는 `halted`가 나오면 원인을 확인한다. WSL의 목표 계산은 기존 IK가 실패하면 같은 한계 안에서 재시도하며, `bounded_ik_rejected`가 남으면 해당 자세에서는 목표를 보내지 않는다. 실제 추종은 관절값과 현장 관찰로 대조한다. 기존 완전한 중심 XYZ 관측을 사용할 경우에는 `--jetson-target-stream`만 붙이는 별도 경로도 있다.

   **Jetson 단독 첫 추종은 한 목표로 제한할 수 있다.** [5B](#jetson-only-preview)를 통과하고 보호 드라이버·정지 수단·안전한 토크 해제 자세를 현장에서 확인한다. 5B에서 사용한 같은 터미널 환경과 `DRIVER_YAML`을 사용한다.

   ```bash
   OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m edl_hardware.live_policy_preview \
     --bundle runs/c_lab/B-R3_first_lift_student_ppo4096.zip --driver-config "$DRIVER_YAML" \
     --blue-cube-transition-trial 0.0125 --rotate-board-camera-180 \
     --gripper-to-cube-offset-m -0.00259878 0.00414439 0.00011615 \
     --jetson-target-stream --single-target
   ```

   준비 신호와 신선한 관측·시작 영역·IK 검사를 통과하면 `target_sent`와 `single_target_complete=true`가 한 번 출력된다. 이후 송신이 멈추면 기존 드라이버가 250 ms 만료 후 마지막으로 발행한 위치 목표를 유지한다. 드라이버 승인 로그·실측 관절 변화·준비 신호 해제를 확인하고 팔을 안정시킨 뒤 토크를 해제한다. `blocked`만 나오면 Ctrl+C로 송신기를 종료하고 원인을 확인한다. 이 한 건은 제한된 추종 시험으로 기록한다.

   **토크 ON에서 `servo 3: torque ON 실패`가 나오면** 3번은 설치 YAML의 팔꿈치 `elbow_flex`다. 송신기를 종료하고 보호 드라이버의 토크 해제 응답을 확인한다. 현장에서는 전원장치의 경고 표시를 먼저 기록한다. 팔을 받침으로 지지하고 실습실 절차로 모터 전원을 차단한 뒤, 팔꿈치 케이블 양끝의 플러그·끼인 배선·링크에 닿는 물체를 확인한다. 파손이나 탄 냄새가 있으면 전원을 끈 채 조교에게 알린다. 설치 드라이버는 통신 오류와 서보 상태 경보에 같은 문구를 출력한다. 활성화 순간의 원인은 그때의 통신 결과와 상태 코드로 대조한다. [실제 실패와 정지 후 측정](C_hardware.md#jetson-servo3-20261209)

   이전 단일 목표 시험은 큐브 중심의 모델 추정값 +7.65 mm를 사용했다. 이후 이 장비에서 판 윗면을 0 mm로 실측해 판 위 큐브 중심을 +12.5 mm로 갱신했다. 수정한 YOLO로 실물 student 목표 12건이 전달됐고 집게가 큐브를 가리는 구간에서 방향값 유실로 멈췄다. [단일 목표의 6축 기록](C_hardware.md#jetson-retry-20261209) · [최근 실물 시험](C_hardware.md#arm-lite-live-camera) · [높이 측정 방법](#cube-reference)

3. **유실 및 종료 결과를 확인한다.** 진행 중 필수 관측이 비면 즉시 관절 위치 유지를 요청하고 새 목표의 발행을 중단한다. 짧게 끊긴 뒤 기존 유효 시간 안에 관측이 돌아오면 재개하며, 위치 유지 요청은 만료 시각을 갱신하지 않는다. IK 결과가 유효하지 않으면 정책 송신을 종료한다. Jetson은 유효한 목표나 실제 관절 읽기가 250 ms 동안 끊기거나 첫 목표 후 30초가 지나면 이미 발행한 마지막 위치 목표를 유지하며 추가 진행을 차단한다. 토크를 유지하므로 학교에서 확인한 실물 정지 및 종료 절차를 적용한다. 재개는 현장 조작자가 팔을 안정시킨 후 토크를 해제하고 다시 준비하는 새 시험으로 취급한다. 이번 단일 목표의 실제 지연과 잔여 움직임은 위 6축 기록에서 확인할 수 있다.
