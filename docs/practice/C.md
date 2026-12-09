# C 실습 — Jetson·ROS 2·카메라

**2026-12-09 탐지 조건:** 초기 객체 탐지는 **YOLO 필수**, **OpenCV 단독 탐지 불가**. OpenCV 영상 전처리·YOLO 검출 ROI 후처리는 가능하다. 실제 가중치·클래스·실행/검출 결과를 C-R2에 기록하며, 미확보이면 OpenCV 단독 탐지로 대체하지 않는다. [상세 기준](../coordination/C_hardware.md#yolo-detection-requirement).

학교 PC의 수업 기준은 **Windows WSL2 Ubuntu 22.04 · ROS 2 Humble · Python 3.10**이다. Jetson도 Ubuntu/Linux의 수업 ROS 환경을 사용했지만 정확한 Ubuntu·JetPack 버전은 아직 기록되지 않았다. PC의 `/opt/ros/humble/setup.bash`와 Jetson의 `~/ros2_base/install/setup.bash`를 구분한다. [수업 근거](course_contract_evidence.md)의 배포 기준과 현재 설치 상태를 대조하며 기존 Jetson NVIDIA 환경을 보존한다.

> **전체 순서:** [팀 진행표](team_workflow.md)를 기준으로 진행한다. 먼저 C-1~C-8 중 장비·기존 기능 확인만 수행하고, 담당 정보를 main에 직접 공유하고 관련 규격 확인 후 연결 구현을 진행한다. [Codex 요청문](codex_requests.md)은 현재 단계에 맞춰 사용한다.

담당: 이효진. [공통 준비](../../practice.md)를 먼저 진행한다. 본 안내의 ROS 명령은 **Jetson Ubuntu 또는 PC의 Ubuntu/WSL Bash**에서 실행한다. Windows PowerShell에서 실행하지 않는다.


**공유할 파일:** [C 담당 정보](../coordination/C_hardware.md). 점검 결과와 필요한 질문은 이 파일에 갱신한다. 별도 메모장 실습일지와 날짜별 보고서 생성은 선택이다. [main commit·push·pull 방법](../coordination/README.md)을 따른다.

## C-1. 오늘 실행 가능한 범위

이 저장소에는 아직 Advanced 카메라 추정 노드·실제 정책 제어 노드가 없다. 오늘은 기존 4주차 패키지를 이용한 관절 상태 수신, 카메라 상태 확인, 공통 규격 확정까지 진행한다. 미구현 노드를 실행하는 가짜 명령은 제공하지 않는다.

Jetson은 기존 학교 ROS/SDK 환경을 유지한다. A/B용 `.venv`나 requirements를 Jetson에 설치하지 않는다. 모터 장치에 접근하는 기존 노드가 실행 중인지 확인하고, 같은 장치에 두 개의 드라이버를 동시에 실행하지 않는다. 이후 모터 명령은 C가 담당한다.

## C-2. main 작업과 공유 파일

본인 노트북 개발 저장소에서 [협업 안내](../coordination/README.md)에 따라 작업을 보존하고 최신 main을 받는다.

```bash
git switch main
git pull --ff-only origin main
```

[C 담당 파일](../coordination/C_hardware.md)에 실제 관절·카메라·제어 값과 실행 명령을 갱신한다. 새 실제 연결은 `edl_hardware/`, `ros2/`, `scripts/hardware/` 영역에 작성한다. 현재 완성된 패키지를 뜻하지 않는 예약 경로다. A/B 코드·공통 설정은 해당 담당자에게 수정 요청한다. 검증된 변경은 main에 직접 push하고 Jetson은 실행·확인용으로 유지한다. 날짜별 기록은 선택이다.

## C-3. Jetson 장비 확인 — Jetson 터미널

```bash
hostname
hostname -I
uname -m
python3 --version
ls -l /dev/ttyACM* /dev/video* 2>/dev/null
```

IP, 아키텍처, Python, 모터/카메라 장치 목록을 기록한다. 장치가 없으면 연결·전원부터 확인한다. `/dev/video*`가 없다고 모든 종류의 카메라가 미연결인 것은 아니다. 실제 사용 카메라의 수업 SDK도 확인한다.

학교 PC/Jetson에서 카메라가 실제로 어디에 연결되어 있는지 정한다. IP·사용자명·ROS workspace 경로는 장비마다 다르므로 여기만 실제 값으로 확인해야 한다.

## C-4. ROS underlay 설정 — 새 터미널마다

Jetson:

```bash
if [ -f "$HOME/ros2_base/install/setup.bash" ]; then
  source "$HOME/ros2_base/install/setup.bash"
elif [ -f /opt/ros/humble/setup.bash ]; then
  source /opt/ros/humble/setup.bash
else
  echo "학교 ROS 설치 경로를 확인한 뒤 해당 setup.bash를 source하세요."
fi
command -v ros2
```

PC Ubuntu/WSL(학교 Humble 환경이 준비된 경우):

```bash
source /opt/ros/humble/setup.bash
command -v ros2
```

기대 결과: ros2 실행 경로 출력. 실패하면 학교 설치 환경을 먼저 복원하고 다음 단계로 넘어가지 않는다.

양쪽의 **ROS를 사용할 모든 터미널**에서:

```bash
export ROS_DOMAIN_ID=6
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
```

## C-5. 기존 수업 패키지 overlay 연결

이 Git 저장소는 ROS workspace가 아니다. 각 장비의 기존 `week04_pc_jetson_comm` 패키지를 설치한 workspace를 사용한다. 예전 workspace가 `~/week4`인지 실제로 확인한다.

다음은 **양쪽 장비에서 각각** 실행한다. 입력 요청이 나오면 해당 장비의 workspace 절대 경로를 입력한다.

```bash
printf '%s' "수업 ROS workspace 절대 경로: "
IFS= read -r EDL_ROS_WS
if [ -f "$EDL_ROS_WS/install/setup.bash" ]; then
  source "$EDL_ROS_WS/install/setup.bash"
else
  echo "install/setup.bash가 없습니다. 기존 수업 workspace/빌드 상태를 먼저 확인하세요."
fi
ros2 pkg prefix week04_pc_jetson_comm
```

패키지 경로가 나와야 다음 진행. 패키지가 없다면 수업 원본의 4주차 실습을 먼저 완료해야 한다. 이 저장소에는 해당 패키지 완성본이 포함되어 있지 않다. 없는 패키지를 이 저장소 루트에서 colcon build하는 것으로 해결되지 않는다.

## C-6. 네트워크 확인

PC/Jetson을 같은 유선망에 연결한다. PC Ubuntu/WSL에서 실제 Jetson IP를 입력한다.

```bash
printf '%s' "Jetson IP: "
IFS= read -r EDL_JETSON_IP
ping -c 3 "$EDL_JETSON_IP"
```

실패하면 케이블·IP 대역을 먼저 확인한다. ping 성공은 ROS 발견까지 보장하지 않는다. WSL에서만 문제가 나면 학교 4주차 practice.md의 mirrored networking/방화벽 설정을 확인한다. 이미 준비된 환경에서는 WSL 재시작을 반복하지 않는다.

## C-7. 관절 상태 읽기

**Jetson 터미널 1:** 기존 제조사 bringup/다른 직렬 드라이버가 같은 장치를 사용하지 않는지 확인한다. 이미 정상 상태 Publisher가 실행 중이면 중복 launch하지 않고 수신 확인부터 한다. 수업 4주차 패키지는 상태 읽기용이며, 실제 설치본도 그 버전인지 확인한다.

```bash
ros2 launch week04_pc_jetson_comm jetson_bringup.launch.py
```

이 터미널은 유지한다. **PC Ubuntu/WSL 터미널 2:** C-4/C-5 설정 후:

```bash
ros2 node list
ros2 topic list
ros2 topic info /joint_states
ros2 topic echo /joint_states --once
```

기대 결과: JointState 메시지의 이름·위치 배열 수신. 여섯 관절의 이름/순서가 [규격표](contract.md)와 대응하는지 확인한다. 실제 순서가 다르면 이름으로 재배열하는 구현이 필요하다.

서비스가 있는 경우:

```bash
ros2 service type /get_joint_state
ros2 service call /get_joint_state std_srvs/srv/Trigger '{}'
```

기대 결과: Trigger 타입과 관절 상태 응답. 대기만 계속되면 Ctrl+C 후 패키지·Domain ID·QoS·네트워크를 확인한다.

## C-8. 카메라와 실제 제어 — 준비 작업

카메라의 수업 제공 검출 프로그램을 기존 동작 환경에서 실행한다. 장비/패키지명이 아직 확정되지 않아 공통 실행 명령은 제공하지 않는다. C가 실제 사용한 명령과 위치를 C 담당 파일에 갱신한다.

| 확인/구현할 항목 | 오늘 기록할 값 |
| --- | --- |
| 카메라 연결 장비·프로그램 | 장비명, 패키지, 실행 명령 |
| 검출 데이터 | 색상, 픽셀 좌표, 깊이/회전 추정 가능 여부 |
| 좌표 변환 | camera → base_link 변환/보정 방법, 단위 |
| 물체 Z/yaw | 추정 방법 또는 관측 규격 변경 필요 여부 |
| 제어 인터페이스 | 기존 학교 제어 노드·토픽/서비스·메시지 타입 |
| 제한·누락 처리 | 관절 한계, 속도 제한, 오래된/누락 관측 처리 |

카메라 픽셀을 m 단위 XYZ로 그대로 사용하지 않는다. 정책 출력 6개를 관절 목표 6개로 직접 보내지도 않는다. 현재 행동은 EEF 이동·손목 증분·그리퍼 목표가 섞인 규격이다.

아직 실제 정책 실행 연결이 없으므로 기존 수업 제어로 확인한 결과와 다음 구현 작업을 구분해서 기록한다. C가 만들 실제 관측 노드와 제어 연결 코드는 A/B와 규격 확인 후 담당 영역에 구현·검증하고 main에 공유한다. [취합 안내](integration.md)로 이동한다.
