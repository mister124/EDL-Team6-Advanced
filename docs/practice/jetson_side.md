# approach02 실물 옆파지 시험 · wen@192.168.5.6

## 에이전트 확인

프로젝트 루트에서 다음과 같이 요청한다.

> side.sh와 runs/side_logs의 check, detector, driver, preview 로그를 대조해 줘. 모델과 설치 설정의 SHA256, 시간 상한 7개, 카메라 방향과 큐브 위치, 실제 입력 시각 증가와 IK 승인 여부를 확인하고 실측하지 않은 항목은 미확인으로 남겨 줘. 모터 명령은 보내지 마.

## 현장 작업자용

WSL은 SSH 터미널로만 쓴다. 정책은 runs/approach02/student.zip이고 YOLO는 기존 best.pt다. 이전 패키지와 별도 경로에 설치한다. 이 패키지는 24e4187에 Jetson 실행기를 추가한 사본이다. Jetson의 ROS 도메인은 6, 통신은 localhost 전용이다. 기존 카메라·검출기·드라이버·제어기를 현장 절차로 종료하고 중복 실행하지 않는다. 다른 도메인의 장치 점유도 확인한다.

**통신 단절 시 정지를 보장하지 않는다.** 현장 작업자가 물리적 정지 수단을 바로 사용할 수 있어야 한다. 팔의 낙하와 충돌에 대비해 지지하고 동작 범위를 비운다. SSH 종료, Ctrl+C, ready=false는 토크 해제 확인 수단이 아니다. 긴급 상황에서는 현장 비상정지 절차를 따른다. [OSHA 로봇 안전 참고 자료](https://www.osha.gov/enforcement/directives/std-01-12-002)

### 1. WSL에서 최초 한 번 설치

Windows PowerShell이라면 먼저 `wsl.exe -d Ubuntu-22.04`로 들어간다. 아래 명령은 SSH 표준입력으로 패키지를 전달한다. 비밀번호는 SSH 프롬프트에 입력한다.

```bash
cd /mnt/c/Users/user/Downloads/EDL-Team6-Advanced-main
ssh wen@192.168.5.6 'mkdir ~/edl_approach02 && cd ~/edl_approach02 && tar -xzf - && sha256sum --quiet -c SHA256SUMS && echo INSTALL_OK' < edl_approach02.tar.gz
```

INSTALL_OK가 필요하다. 폴더가 이미 있으면 덮어쓰지 않는다. 기존 설치의 경우 아래 명령으로 확인한다. 불일치나 누락 시 구동하지 않는다.

```bash
ssh wen@192.168.5.6 'cd ~/edl_approach02 && sha256sum --quiet -c SHA256SUMS && echo INSTALL_OK'
```

### 2. WSL 터미널 4개에서 각각 접속

```bash
ssh -t wen@192.168.5.6 'cd ~/edl_approach02 && exec bash -i'
```

이후 모든 명령은 Jetson 셸에서 실행한다. 먼저 4번 창에서 장치에 명령을 보내지 않는 검사를 실행한다.

```bash
bash side.sh check
```

CHECK OK, CUDA 장치와 blue_cube, approach02 테스트 통과(이전 모델 테스트 2개 생략), SAC, training_method에 approach02, policy_sha256=009bfaf618f0d91337cd671a9f878516e131feb3ea0debdea7fd8c7978782394, development_only=true, motor_commands_sent=false를 확인한다. 이 단계는 합성 입력이다. ~/ros2_base, ~/week7/.venv, ~/week7/install, ~/week9/install이 필요하다. YAML 해시 불일치 시 설치본과 보정을 재확인한다. 시간 설정 7개는 null이다. 수동 토크 요청 확인용 응답 대기와 30초 시험 한도는 별개다.

정책 Python은 현재 폴더의 .venv 또는 ~/EDL-Team6-Advanced/.venv를 사용한다. 다른 위치라면 4번 창에서 아래처럼 실제 경로를 지정하고 다시 검사한다.

```bash
export STUDENT_PYTHON="$HOME/edl_side_24e4187/.venv/bin/python"
bash side.sh check
```

정책 환경이 전혀 없을 때만 아래를 실행한다. Jetson 인터넷 및 Python 3.10 venv가 필요하다. 7주차 torch를 참조하며 설치 후 CHECK OK까지 확인한다. 실패하면 실물 단계로 넘어가지 않는다.

```bash
unset STUDENT_PYTHON
bash scripts/hardware/side_setup.sh
```

### 3. 창 1~3에서 순서대로 실행하고 유지

1번 창에서 카메라를 시작한다. 원본 640×480 발행을 확인한다. 점유 오류가 있으면 먼저 기존 발행기를 확인한다.

```bash
bash side.sh camera
```

2번 창에서 YOLO를 시작한다. 0번 클래스 blue_cube와 runtime_limits의 시간 항목 null을 확인한다. CUDA·클래스 오류가 있으면 중단한다.

```bash
bash side.sh detector
```

3번 창에서 팔이 지지되고 토크가 꺼져 있으며 직렬 포트가 비어 있을 때만 driver를 입력해 확인한다. 드라이버는 하드웨어에 접근한다. trial_limit_s=30과 시간 항목 null, 토크 OFF를 확인한다. 포트·서보 오류가 있으면 진행하지 않는다.

```bash
bash side.sh driver
```

### 4. 창 4에서 실측 입력 확인

```bash
bash side.sh status
bash side.sh preview
```

처음에는 driver_ready=False, target_publishers=0을 기대한다. 빈 집게를 열고 파란 큐브 하나를 시작 영역에 둔다. preview는 목표를 발행하지 않는다. 여러 프레임에서 camera_stamp_ns 증가, status=preview, motor_commands_sent=false, joint_target_preview.accepted=true, cube_pose_phase=on_board와 실물 위치를 대조한다. x는 0.270~0.330m, |y|는 0.060m 이하여야 한다. 확인 후 Ctrl+C로 preview만 종료한다. blocked, 좌표 불일치, 정지된 영상, IK 거부 시 진행하지 않는다.

[기존 6A 보정](../coordination/C_jetson_checks.md#blue-cube-transition-preview)을 가정했다. 카메라 180° 회전, 판 위 큐브 중심 Z 0.0125m, 집게 오프셋 (-0.00259878, 0.00414439, 0.00011615)m이다. 깊이 실측값이 아니다. 카메라·판·집게가 이 조건과 다르면 구동하지 않는다. 첫 입력은 해당 실행 시작 뒤 수집된 것이어야 한다. 이후 입력의 최대 나이는 검사하지 않는다.

### 5. 현장 감독하에 목표 하나만 시험

4번 창에서 한 줄씩 실행하고 요청 시 각각 arm, step을 입력한다. arm은 토크를 켠다. service_success=True와 driver_ready=True, 의도하지 않은 움직임이 없는 것을 확인한 뒤에만 step을 실행한다.

```bash
bash side.sh arm
bash side.sh step
```

single_target_complete=true는 목표 1개를 발행했다는 뜻이다. 이동 거리가 작거나 즉시 멈춘다는 뜻이 아니다. driver가 첫 목표를 수락한 뒤 최대 30초 동안 그 목표를 계속 추종할 수 있다. 목표가 발행되지 않은 대기 상태에는 이 한도가 시작되지 않는다. 오류나 예상 밖의 움직임은 현장에서 즉시 대응한다. 발행 종료 후 Ctrl+C로 정책을 끝내고 팔을 안전하게 지지한 상태에서 아래 명령으로 off를 확인 입력한다.

```bash
bash side.sh off
```

service_success=True와 현장 토크 OFF를 모두 확인한다. 응답 누락 시 실제 상태는 알 수 없다. 재시도 전에 현장에서 확인한다.

### 6. 한 목표 시험과 정지 확인을 통과한 경우에만 연속 시험

시작 자세와 큐브를 다시 확인하고 4단계 무송신 검사를 반복한다. 자동 홈 이동은 없다. 4번 창에서 arm 확인 후 별도로 run을 입력한다.

```bash
bash side.sh arm
bash side.sh run
```

target_sent는 ROS 발행 기록이다. 실제 추종이나 파지 성공은 별도로 확인한다. 30초가 되면 드라이버가 마지막 명령 위치를 유지하며 토크는 켜져 있다. halted 또는 blocked가 보이면 원인을 확인한다. 정상 종료는 Ctrl+C로 정책을 끝내고 팔을 지지한 뒤 진행한다.

```bash
bash side.sh off
```

토크 OFF를 직접 확인한 뒤 3, 2, 1번 창 순으로 Ctrl+C를 누른다. 연결이 끊기면 현장에서 상태를 확인하고 별도 SSH 셸로 다시 접속한다. 실행 중인 노드를 중복 시작하지 않는다.

### 7. 재검수

> runs/side_logs에서 이번 시험의 모델 해시와 runtime_limits, 프레임, 목표 발행 수, 차단 이유를 확인해 줘. 현장 토크 상태와 성공 여부는 별도 실측이 있으면 구분해서 기록해 줘.

```bash
ls -lt runs/side_logs
```

check, camera, detector, driver, preview 및 실제로 실행한 시험의 새 로그를 확인한다. status와 off는 터미널에만 출력된다.
