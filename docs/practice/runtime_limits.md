# 새 옆파지 학생·YOLO와 임의 시간 제한 해제

## Codex·에이전트로 작업

프로젝트 루트를 열고 다음을 요청한다.

```text
docs/practice/runtime_limits.md를 읽고 실제 실행본을 확인해줘.
student_256x224.zip과 best.pt는 side-grasp-yolo-20261212 Release 원본을 쓰고 SHA256을 확인해줘.
팀이 정한 관측 나이·명령 공백·관절 읽기·준비 신호·전환 대기 시간 상한은 기본 비활성화다.
runtime_limits 로그와 실행 중인 detector/정책/driver의 설정이 같은지 확인해줘.
모터 송신 없이 실제 입력의 관측·SAC 로드·목표 계산부터 점검하고 누락된 실측은 대신 만들지 마.
새 YOLO는 blue_cube 한 클래스 detect 모델이다. 이전 3클래스 pose 설정에 이름만 바꿔 넣지 마.
실물 성공이나 과거 250ms 평가 점수를 이번 설정의 검증 결과로 표시하지 마.
```

## 사용자가 직접 확인

### 변경 내용과 남아 있는 조건

`configs/hardware_runtime.json`과 `RuntimeLimits()`의 시간 항목은 모두 `null`이다. 프로필을 지정하지 않아도 동일하게 비활성화된다. 문서만 바꾼 것이 아니라 라이브 입력·내부 ContractReplay·driver·검출 결과 및 카메라 명령 모사 경로에 반영했다.

| 항목 | 이전 | 현재 기본 |
| --- | --- | --- |
| 관절/영상 관측 최대 나이 | 250ms | 상한 없음 |
| 새 정책 명령이 없는 시간 | 250ms | 상한 없음 |
| driver 관절 읽기 만료 | 250ms | 상한 없음 |
| 수신 명령 timestamp 나이 | 250ms | 상한 없음 |
| 준비 신호 만료 | 250ms | 상한 없음 |
| 파지·해제 전환 대기 상한 | 1초 | 상한 없음 |
| detector 결과 최대 나이 | 250ms | 상한 없음 |

이제 **통신이 멈췄다는 이유만으로 시간에 따라 자동 정지하지 않는다.** 실제 위치·영상의 신선도를 보장하는 변경도 아니다. 30초 시험 종료, 명시적 유지 요청, driver 준비 해제·잘못된 관절값 등 다른 조건은 별도로 작동한다. 새 설정의 실물 추종·정지 거리·성공률은 미검증이다.

데이터 누락·미검출·yaw 없음·NaN·미래 timestamp·중복 명령은 여전히 거부한다. 관측이 없는 곳에 좌표를 만들거나 timestamp를 현재 시각으로 바꾸지 않는다. 실제 관절 범위·driver 속도 제한, 학습 때의 관절 변화 한도 0.18rad·FK 3mm·작업 공간은 보존했다. 이것들은 시간을 늘리는 변경과 다르며 변경 시 모델/규격 재검증이 필요하다.

**파지 각도 판정 0.20~0.25rad는 유지한다.** 이는 서보 이동 한계가 아니라 집게가 물체를 잡았는지 판단해 공중 XYZ를 만드는 실측 조건이다. `held_gripper_low_rad`/`held_gripper_high_rad`로 별도 보정할 수 있지만, 새 실측 없이 범위를 넓혀 빈 집게를 파지로 인정하지 않는다. 모든 각도·판정 조건을 제거한 변경은 아니다.

시간 제한을 다시 쓰려면 JSON의 해당 `null`을 양수 초 단위 값으로 바꾸고 각 프로세스에 `--runtime-limits <동일 파일>`을 지정한다. `0`, 음수, 무한대·NaN은 오류다. 무제한은 `null`로만 표시한다. 7주차 detector는 ROS 파라미터 `max_age_s:=0.0`이 무제한이며 현재 기본값도 0이다.

### 1. 가중치와 코드 확인 — 개인 PC 또는 Jetson

[Release](https://github.com/mister124/EDL-Team6-Advanced/releases/tag/side-grasp-yolo-20261212)의 원본 두 개를 `runs/models/side_grasp_20261212/`에 준비하고 `SHA256SUMS.txt`와 비교한다. 디렉터리는 전달 위치 예시이며 파일이 이미 있다는 뜻이 아니다.

PowerShell:

```powershell
Get-FileHash runs/models/side_grasp_20261212/student_256x224.zip -Algorithm SHA256
Get-FileHash runs/models/side_grasp_20261212/best.pt -Algorithm SHA256
```

Ubuntu/macOS Bash·zsh:

```bash
python3 -c 'import hashlib,pathlib; r=pathlib.Path("runs/models/side_grasp_20261212"); [print(hashlib.sha256((r/n).read_bytes()).hexdigest(), n) for n in ("student_256x224.zip","best.pt")]'
```

정상: 학생 `4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705`, YOLO `fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d`. 다르면 중단한다. 학생은 PPO가 아닌 SAC 형식의 지도 증류 actor다. 최종 RL-only 평가 gate를 임의로 통과시키지 않았고 `development_only: true`로 표시한다.

### 2. 단일 파란 큐브 YOLO 실행 — ROS·CUDA가 준비된 Jetson

기존 카메라 발행기는 유지하고 **기존 detector를 종료한 뒤** 하나의 detector만 실행한다. 640×480 원본 입력과 현장 작업판 보정이 맞아야 한다. 기존 학교 ROS·Ultralytics 환경을 적용한 터미널에서 실행한다. PC CPU용 torch로 Jetson 환경을 덮어쓰지 않는다.

```bash
python3 -m edl_hardware.side_cube_detector \
  --weights runs/models/side_grasp_20261212/best.pt --device 0 \
  --runtime-limits configs/hardware_runtime.json
```

정상: `names`에 `0: blue_cube`, `runtime_limits`의 시간 항목에 `null`, `motor_commands_sent: false`. `/project/board_observations`의 원본 영상 stamp와 cube1 XY/yaw를 확인한다. cube2는 지원하지 않는다. 초기 탐지는 YOLO이며 OpenCV는 YOLO ROI 내부 후처리에만 쓴다. 이 노드는 기존 작업판 평면 보정 후보를 재사용하며 독립 실물 XYZ 정확도를 보장하지 않는다. 모델·CUDA·ROS·해상도 오류 또는 yaw 없음이면 원인부터 해결한다.

### 3. 새 SAC로 무송신 미리보기 — 실제 관절과 카메라 수신 장비

기존 5A/6A의 실제 좌표 준비 절차를 따른다. 실제 중심 XYZ가 들어오는 경우 다음을 사용한다. `runs/c_lab/joints.yaml`은 실제 설치본을 복사해 대조한 파일이어야 한다.

```bash
python3 -m edl_hardware.live_policy_preview \
  --bundle runs/models/side_grasp_20261212/student_256x224.zip \
  --driver-config runs/c_lab/joints.yaml \
  --runtime-limits configs/hardware_runtime.json
```

정상: `algorithm: SAC`, 해당 학생 SHA, `development_only: true`, `motor_commands_sent: false`. 임의 시간 만료로는 거부하지 않지만, 중심 XYZ/yaw가 없거나 IK·관절 범위가 맞지 않으면 차단된다. detector의 `z_m: null`을 실측 Z로 오인하지 않는다. 판 위/파지 추정 개발 옵션은 [기존 6A 절차](../coordination/C_jetson_checks.md#blue-cube-transition-preview)의 한계를 그대로 적용한다. 옵션과 가중치 파일이 있다는 사실만으로 전체 실물 실행이 준비됐다고 표시하지 않는다.

정책 driver를 현장에서 선택할 때는 기존 `arm_io`를 학교 절차로 정리한 후 기존 실행 명령에 같은 프로필을 전달한다. 이 명령은 실물 driver이므로 관측 전용 단계에서 실행하지 않는다.

```bash
python3 -m edl_hardware.guarded_arm_io --runtime-limits configs/hardware_runtime.json
```

시작 로그의 시간 항목이 모두 `null`, `trial_limit_s`가 30인지 확인한다. 위 정책 미리보기는 모터 송신 옵션을 넣지 않았으며 실제 구동은 기존 현장 절차와 별도다.

### 4. 에이전트 검수

```text
내가 사용한 Release 가중치 SHA·코드 커밋·실제 driver YAML·각 프로세스의 runtime_limits 로그를 대조해줘.
명시한 시간 상한만 제거됐는지, 잘못된 데이터·미검출·관절 한계·30초 조건이 구분돼 있는지 검사해줘.
실제 모터 송신/실측이 없는 항목은 미검증으로 남기고 C 담당 문서와 README를 근거대로 갱신해줘.
과거 250ms 점수는 동결된 이전 조건의 결과로 보존하고 현재 무제한 설정의 성능으로 재사용하지 마.
```

사용자는 원본 로그에서 `runtime_limits`와 `motor_commands_sent`를 다시 확인한다. 기존 250ms 평가·영상은 해당 소스 커밋에 귀속된다. 새 기본값으로 다시 평가하면 다른 실험이며 원래 점수를 덮어쓰지 않는다.
