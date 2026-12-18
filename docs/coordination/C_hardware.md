# C — 실제 관절·카메라·제어 정보

<a id="face-sensor-20261216"></a>

## 2026-12-16 면 착지 학생의 YOLO 입력 검증

**C-R2**에서는 [기존 YOLO11n](#vision-sensor-20261215) `runs/cube_yolo11n_20261211_025152/fit/weights/best.pt`를 유지했다. SHA256은 `fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d`이고 검출 클래스는 `0 blue_cube`다. 독립 합성 160장의 mAP50은 0.9883이다. [실행 절차](../practice/vision_student.md)와 [입력 구현](../../edl_advanced/setdown_sensor.py)에서 고정 상단 카메라 640×480, 모의 20 Hz, 입력 416, confidence 0.35, IoU 0.45, CUDA FP32를 사용했다. 수집은 최대 16장씩, 학생 제어는 1장씩 추론한다. OpenCV는 영상 전처리와 YOLO 상자 내부의 yaw 추정에 쓴다.

[시연 1,584회](B_training.md#face-student-20261216)에서 142,363프레임 중 상자 1개는 142,361개, 온전한 관측은 142,330개였다. 337개는 새 상자와 최대 150 ms의 각도 추적을 썼다. 유효하지 않은 33개는 지도 쌍에서 제외했다. 검증 144회의 12,346개 관측을 검출 기록·관절 FK·이전 행동·시각으로 다시 만들어 26개 값의 일치를 확인했다. 정답 대비 XYZ 거리 오차 중앙값과 p95는 1.38 mm와 3.89 mm, 90° 대칭 yaw 절대 오차는 1.18°와 3.40°다. 근거는 `runs/face_pairs_20261216_031313_350/episodes`의 JSON·NPZ와 `runs/checks/face_vision_20261216_031313_350/pairs_audit.json`이다. 실제 보정 오차는 별도 검증 대상이다.

### 동결 학생 100회씩의 실물 입력 형식 검사

[시뮬레이션 재생](../../edl_advanced/vision_preview.py)에서 관절 위치를 원래 범위와 대조했다. 아래 거부는 **모의 관절 측정치**가 한계를 벗어난 경우다. 이전 명령 이력을 유지한 채 기록된 개별 시점을 점검했다. 실물에서 거부 직후 펼쳐질 궤적을 확인한 것은 아니다.

| 새 모델 | 전체 시점 / 상자 1개 | yaw 추적 | 관측 유실로 유지 | 팔꿈치 상한 초과 | 손목 굽힘 하한 초과 | 행동·IK 확인 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 증류 | 8,663 / 8,663 | 7 | 569 | 554 | 245 | 7,295 |
| SAC | 8,517 / 8,517 | 4 | 574 | 571 | 242 | 7,130 |

두 모델 모두 100회 중 97회에서 팔꿈치, 84회에서 손목이 한계를 벗어났고 100회 모두 최소 한 번 거부됐다. 첫 거부 시각 중앙값은 0.95초다. 최대 초과는 증류 0.00825 rad, SAC 0.00750 rad다. 각각 한 회차씩 YOLO 상자는 있지만 유효 yaw가 없어 목표를 유지했다. 승인된 입력의 TorchScript와 원본 ZIP 사이 최대 행동 오차는 5.97×10⁻⁸ 미만이었다.

로컬 `runs/checks/face_vision_20261216_031313_350/{distilled,student_sac}/`에 `preview.json`, `actor.pt`, `blue_cube.pt`, `examples.npz`가 있다. 관절 범위를 늘리거나 측정치를 잘라내지 않았다. 모터 송신, 장비용 허용 목록 변경, Jetson 가동은 없었다.

### 별도 목표 여유 진단과 오프라인 인계

- [별도 모의 진단](A_environment.md#face-vision-20261216)은 seed 5815514201659316~5815514201659415의 같은 초기 자세와 첫 영상에서 동일한 SAC ZIP을 비교했다. [실행 절차](../practice/vision_student.md) 6번 결과는 로컬 `runs/face_margin_20261216_033436_349`에 있다. `results.json` SHA256은 `f40bad753e3a88867f598df32696ddd599620a5d09257dc6fd389368e921002a`다. 목표에 여유를 둔 조건에서 8,325프레임 모두 YOLO 상자 1개, yaw 추적 8회, 관측 유실 0회였다. 입력·행동·모의 IK 8,325건이 모두 통과했다. 기본 제어의 안전 착지 64회에서 61회로 줄어든 점을 함께 기록한다.
- 로컬 `runs/checks/face_vision_20261216_031313_350/camera_student_offline.zip`에 두 정책 ZIP, YOLO 가중치, TorchScript와 모의 입력 예제, 설정·평가·검증 결과를 보관했다. SHA256은 `e62c89828b7bcaa69017024dc2c8e7065a123a035b03152270d47b47f79c8bf7`이다. 압축본의 파일별 해시, SAC와 여유 실험의 actor 파라미터 일치, 세 설정별 100개 예제의 CPU 일괄 추론을 확인했다. 원본 대비 최대 절대 차이는 0.0000018 미만이다. 목표 여유는 IK 실험에만 들어 있다. 배포본과 실제 입력 검사, 보정·지연 검증 상태는 그대로다.

<a id="vision-sensor-20261215"></a>

## 2026-12-15 새 학생의 상단 YOLO 입력과 오프라인 관절 검사

[새 학생 두 개와 기존 학생의 비교](B_training.md#vision-scratch-20261215)에 같은 [카메라 처리](../../edl_advanced/setdown_sensor.py)를 사용했다. C-R2 최초 검출은 YOLO11n `0 blue_cube`다. 기존 평가에서 상자는 검출되지만 각도가 자주 유실되어, 기존 검출기를 유지하고 각도 추정과 학생 학습을 바꿨다. 가중치 `runs/cube_yolo11n_20261211_025152/fit/weights/best.pt` SHA256은 `fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d`다. 클래스와 독립 합성 160장 mAP50 0.9883을 확인했다. 이번에 YOLO 재학습은 하지 않았다.

- [실행 명령](../practice/vision_student.md)의 `setdown-pairs`와 `vision-eval`은 640×480 고정 top_view, 모의 20 Hz, Ultralytics 8.3.253, OpenCV 4.11.0, 입력 416, confidence 0.35, IoU 0.45, CUDA FP32를 사용한다. 시연 수집은 최대 16장씩, 제어는 매 시점 1장씩 추론했다. 검출 상자가 정확히 하나일 때만 관측을 만든다. OpenCV는 해당 ROI의 회전각을 계산한다.
- XYZ는 상자 중심과 판 보정, 손가락 중점 FK에서 추정한다. 직접 측정한 yaw가 사라지면 연속된 새 상자의 신뢰도 0.60 이상, XY 변화 15 mm 이하에서 최장 150 ms까지만 추적한다. 각도 추적으로 유효 시간을 연장하지 않는다. 두 시점 모두 손가락 높이 추정이 유효하면 관절 FK의 상대 회전을 반영한다. 위치가 없거나 추적 근거가 끊기면 새 행동을 보내지 않는다.
- `runs/vision_pairs_20261215_193135`의 시연 69,228프레임 중 상자 1개가 69,208개, 사용 가능 관측은 68,936개다. 그중 1,723개는 yaw 추적이다. 학습과 분리한 72회 6,292쌍에서 시뮬레이터 정답 대비 XYZ 거리 오차 중앙값/p95는 1.62/3.75 mm, 90° 대칭 yaw 절대 오차는 0.77/6.41°다. 이 값은 실제 카메라 보정 근거로 쓰지 않는다.

| 100회 제어 기록 | 상자 1개 / 제어 시점 | yaw 추적 | 마지막 목표 유지 | 관절 입력 거부 | 오프라인 행동·IK 확인 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 기존 학생 | 8,782 / 8,782 | 252 | 1,217 | 미검사 | 미검사 |
| 새 증류 | 9,757 / 9,757 | 235 | 1,647 | 228 | 7,882 |
| 새 증류 후 SAC | 9,676 / 9,676 | 274 | 1,278 | 1,008 | 7,390 |

[기록 재생 및 내보내기](../../edl_advanced/vision_preview.py)는 시뮬레이션의 동기식 관절과 카메라 추정값을 [로봇용 입력 형식](../../edl_hardware/policy_input.py)으로 변환했다. 증류 18회, SAC 23회에서 관절 범위를 한 번 이상 넘었다. 최대 초과는 각각 0.000601 rad와 0.001302 rad다. 거부된 입력은 보정하거나 재사용하지 않았다. 나머지 입력은 CPU에서 원본 행동과 일치했고 TorchScript와 ZIP의 최대 행동 차이는 5.97×10⁻⁸ 미만이다. 각 시점의 기록 재생이며, 거부 후 실제 제어 궤적을 재현한 결과는 아니다.

로컬 `runs/checks/vision_head_20261215_194122/{distilled,student_sac}/`에 `actor.pt`, `blue_cube.pt`, `preview.json`을 보관했다. 두 actor 모두 개발용이다. 기존 모터용 모델 허용 목록, 드라이버 한계 및 실물 보정은 그대로다. 실물 YOLO 노드와 모의 보정·추적 방식이 다르며, 동기식 XYZ·yaw, 관절 한계, Jetson 지연과 실제 운반은 검증하지 않았다. ROS나 모터 명령을 보내지 않았다. C-R1·R4·R7은 일부로 유지한다.

<a id="setdown-top-20261215"></a>

## 2026-12-15 C-R2 상단 YOLO로 증류 학생을 제어한 시뮬레이션

[256×224 학생](B_training.md#setdown-camera-eval-20261215)을 MuJoCo의 고정 `top_view` RGB 640×480, 20 Hz와 관절값 6개로 구동했다. 파란 큐브의 최초 검출은 YOLO11n `0 blue_cube` 한 클래스다. 가중치는 `runs/cube_yolo11n_20261211_025152/fit/weights/best.pt`, SHA256 `fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d`다. 동결 해시·클래스·[독립 검출 시험](#side-cube-yolo-frozen)을 확인했다. 입력 416, confidence 0.35, IoU 0.45, CUDA FP32, Ultralytics 8.3.253, torch 2.9.1+cu128, OpenCV 4.11.0.86을 사용했다.

[현장 코드](../../edl_hardware/board_observation.py)가 호출하는 기본 yaw와 [인접한 두 변을 추가로 확인하는 방식](#side-cube-yaw-20261212)을 비교했다. 검출 상자 안에서 OpenCV로 회전각을 계산했다. 작업판 보정과 집게 두 끝의 관절 FK로 XYZ를 추정했다. 위치나 각도가 없으면 마지막 관절 목표를 유지하고 새 관측을 기다렸다. 현재 설정대로 별도 250 ms 차단은 없고 과제 제한은 30초다. 정답 큐브 상태는 채점과 별도 대조군에만 썼다. 시뮬레이션용 카메라 보정과 높이 추정, 동기식 관절 입력을 사용했으며 Jetson의 파지각 보정·실시간 지연·모터 추종 및 실물 성공률은 미검증이다.

| 같은 배치 100회 | 단일 상자 검출 / 전체 프레임 | XYZ와 yaw 동시 유효 | 시간 초과 | 목표 밖 낙하 | [전체 성공](A_environment.md#setdown-camera-20261215) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 기본 yaw | 43,163 / 43,163 | 2,251 | 64 | 16 | 14 |
| 모서리 추가 yaw | 27,729 / 27,729 | 4,289 | 36 | 16 | 42 |

두 방식 모두 첫 관측 100개는 유효했다. 정지한 채 기다리는 프레임도 끝까지 집계하므로 시간 초과가 길수록 유효 프레임 비율이 낮아진다. 시간 초과 직전까지 이어진 회전각 유실 구간은 기본 15.25~29.90초, 모서리 추가 25.45~29.85초였다. 각 구간이 시작된 프레임을 같은 RGB 해시로 재현했다. 기본 64회는 모두 윤곽 채움률이 75% 미만이었다. 모서리 추가에서는 22회가 60% 미만, 13회는 인접한 두 변의 근거 부족, 1회는 변의 길이 비가 0.80 미만이었다. seed 2301706694439497의 0.20초에 같은 YOLO 상자에서 채움률 61.4%로 기본은 멈췄고 모서리 방식은 14.0°를 읽고 진행해 4.128초에 성공했다.

학생이 행동을 낸 프레임에서 XYZ 오차 중앙값/p95는 기본 1.64/4.70 mm, 모서리 추가 1.67/4.34 mm였다. 90° 대칭 yaw 절대오차는 각각 0.50/4.44°, 1.26/5.97°였다. 명령이 나온 프레임 집합은 서로 다르다. 저장된 실물 GIF 두 편의 별도 검출 시험은 두 방식 모두 상자 59/59, XY와 yaw 동시 유효는 기본 30/59, 모서리 추가 32/59였다. 이전 정책의 영상이며 동기화한 실물 관절값이 없어 이 학생을 구동하지 않았다.

Windows x64, RTX 5060, 프로젝트 Python 3.10.22, MuJoCo 3.11.0, 기준 커밋 `cf1a2e0`. [실행기](../../scripts/run_experiment.py)의 `cube-yolo-audit`에서 `--student --driver-guard --workers 6 --seed-start 2301706694439485 --episodes 100`을 공통으로 사용했다. 모서리 추가 실행에만 `--edge-supported-yaw`를 지정했다. 로컬 `runs/setdown_student_top100_20261215_165658`이 모서리 추가, 같은 이름 끝에 `_original`이 붙은 폴더가 기본이다. 각각 `protocol.json`, `camera_evaluation.json`, 회차별 JSON·상단 영상·실물 영상별 검출 기록과 `runs/process_logs`의 정상 종료 기록을 보관했다. [전체 채점과 비교 자료](B_training.md#setdown-camera-eval-20261215).

<a id="runtime-limits-20261212"></a>

## 12월 12일 임의 시간 상한 해제와 새 가중치 연결 준비

사용자 요청으로 기본 RuntimeLimits 및 제공 JSON의 관측/명령/관절/준비/전환/detector 시간 상한을 `null`로 변경했다. live → ContractReplay → driver 경로와 카메라 명령 모사에 적용된다. 새 SAC 학생 원본 로드를 지원하고, 단일 `blue_cube` YOLO의 별도 ROS 연결 노드를 준비했다. [가중치·설정·검사·실행 방법](../practice/runtime_limits.md). 이 설정은 유실 시 시간으로 자동 중단하지 않는다. 이전 250ms 동결 점수와 구분하며, 새 설정의 실물 추종·정지·전체 성공은 미검증이다. 실물 관절 범위·속도와 학습 제어/FK 기준·파지 관측 근거 및 수업 30초는 보존했다.

<a id="side-cube-yaw-20261212"></a>

## 12월 12일 동결 학생의 카메라 제어와 큐브 yaw 판정

상단 YOLO가 파란 큐브 하나를 검출해도, 상자 안 윤곽의 채움률 때문에 유효한 방향이 누락되어 접근 중 명령이 끊긴 회차가 있었다. 채움률은 작업판 좌표계로 변환한 윤곽 면적을 최소 외접 사각형 면적으로 나눈 값이다. 기존 판정은 75% 이상에서 각도를 채택한다. 새 판정은 60% 이상 75% 미만에서도 짧은 변과 긴 변의 길이 비가 0.80 이상이고, 서로 이웃한 두 변 각각에서 변 길이의 절반 이상을 연속 윤곽선이 뒷받침하면 같은 사각형의 각도를 채택한다. 변에서 허용하는 거리는 짧은 변 길이의 6%다. [YOLO 상자 안의 yaw 판정](../../scripts/hardware/estimate_cube_yaw.py)

| 동결 학생, 카메라·관절 제어 | 기존 전체 성공 | 개선판 전체 성공 | 목표 안 물리 배치, 기존 → 개선 |
| --- | ---: | ---: | ---: |
| 개발 seed 32980000–32980049 | 45/50 (90%) | 47/50 (94%) | 47/50 → 49/50 |
| 동결 후 새 seed 4618972083808568–4618972083808667 | 88/100 (88%) | 90/100 (90%) | 96/100 → 98/100 |

개발 50쌍과 새 100쌍에서 첫 RGB 해시와 관절값이 전후 일치했다. 개발 배치에서는 파지 전에 0.40초에 명령이 차단됐던 32980024와 32980035가 완전 해제와 2초 유지까지 통과했다. 개발 평가 후 코드를 동결하고 새 seed 묶음을 한 번 추출해 각 판정으로 한 번씩 평가했다. 새 배치에서는 0.55초에 차단됐던 4618972083808603과 0.45초에 차단됐던 4618972083808647이 성공으로 바뀌었다. 두 배치 모두 기존 성공 회차가 전부 유지됐다. 새 배치에서 90% 초과 기준인 91/100에는 1회 모자랐다. 실패 10회 중 8회는 목표 안에 놓았으나 양쪽 집게 끝의 하중 조건을 벗어났고 2회는 목표 밖에 떨어뜨렸다.

시뮬레이터 상태로 제어하며 카메라 입력을 관측만 한 개발 4,132프레임과 새 배치 8,206프레임에서는 RGB·관절·YOLO 상자·XYZ가 전후 일치했다. 기존에 채택한 yaw도 모두 일치했다. 개발에서 추가된 53프레임의 90° 대칭 각도 오차는 중앙값 0.75°, p95 3.53°, 최대 4.75°였다. 새 배치에서 추가된 80프레임은 중앙값 0.44°, p95 2.49°, 최대 3.24°였다.

Windows x64 학습 PC의 프로젝트 가상환경과 RTX 5060에서 `cube-yolo-audit`를 실행했다. 두 판정 모두 `--student --driver-guard --workers 6`을 썼고, 개선판에 `--edge-supported-yaw`를 적용했다. 입력은 기존 20 Hz 상단 YOLO11n의 `0 blue_cube` 상자, 상자 내부 yaw, 관절값 6개와 FK로 구성한 26D다. 새 관측 유실 시 마지막 관절 목표 유지와 250 ms 차단을 적용했다. 학생이 여섯 행동을 직접 정하며 보상·정책 갱신은 0회다. 실물 운반은 미검증이다. [동결 교사·학생 파일과 SHA256](B_training.md#side-grasp-frozen) · [검출기 파일·클래스·SHA256](#side-cube-yolo-frozen) · [평가 실행기](../../scripts/run_experiment.py)

학습 PC의 `runs/yaw_student_20261212_003211/`에 사전 등록 `registration.json`, 개발 비교 `development_edge_v1.json`, 코드 동결 `frozen.json`, 새 seed 원본 `holdout_seeds.json`과 짝비교 `holdout100_comparison.json`을 보관했다. `edge_v1/registered.json`에 실행 인수와 소스 해시가 있다. 개선판 yaw 파일 SHA256은 `e59e7122fad15004d59fd621f8f22a8340ef5bdb76798832da88449a66c60569`다. 이름 끝에 `_dev_original`, `_dev_edge_v1`, `_heldout100_original`, `_heldout100`이 붙은 실행 폴더에 회차별 검출·관절·명령·채점 기록과 영상이 있다.

<a id="side-cube-yolo-20261211"></a>

## 12월 11일 옆파지 실험용 상단 카메라 YOLO

<a id="side-cube-yolo-frozen"></a>

동결한 두 정책으로 미사용 50개 배치를 다시 실행했다. 단일 고정 `top_view` 영상의 YOLO 파란 큐브 상자, 상자 내부의 yaw, 관절값 6개와 FK로 만든 26D가 정책 입력이다. 두 정책의 첫 프레임 RGB 해시와 관절값은 50쌍 모두 일치했다. 위치·방향이 빠지면 마지막 관절 목표를 유지하고 250 ms에 후속 명령을 차단했다. 회차 종료까지 20 Hz로 계속 센싱했다. 실제 구동 명령을 보낸 횟수는 0이다.

| 미사용 50회, 카메라·관절 제어 | 옆파지 전체 성공 | 물리 배치 | 새 XYZ·yaw 사이 250 ms 이상 공백 | 최장 관측 공백 | 명령 차단 회차 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 교사 | 40/50 | 45/50 | 44개 구간, 44회차 | 30.00초 | 43/50 |
| 학생 | 42/50 | 47/50 | 46개 구간, 46회차 | 30.00초 | 45/50 |

두 정책 모두 XYZ 추정값만 보면 관측 간 최대 50 ms였다. 위치·방향 동시 유실은 yaw 누락에서 발생했다. seed 298278676452618에서는 처음부터 종료까지 30초간 yaw를 얻지 못해 두 모델 모두 첫 행동을 보내지 못했다. 성공하면서 차단된 교사 37회와 학생 38회는 모두 완전히 놓은 뒤 마지막 2초 유지 중에 차단됐다. 첫 누락 프레임에서 센 연속 유실이 250 ms 이상인 구간은 교사 44개, 학생 45개였다.

카메라·관절 단독 제어에서 두 정책이 함께 성공한 36회 중 첫 seed 298278676452613의 상단 영상도 별도로 재생했다. 두 모델 모두 4.046초에 끝났고, 원래 로그와 RGB·YOLO·관절·명령 기록이 각각 82프레임 전부 일치했다. 영상 경로와 SHA256은 비교 폴더의 `matched_camera_videos.json`에 있다.

`runs/side_grasp_camera_pair_20261211_061553/`의 `camera_comparison.json`, `verified_sensor_results.json`, `observation_gaps_ge_250ms.csv`에 회차별 결과와 유실의 시작·끝·길이·종료 시 미복구 여부가 있다. 같은 이름 끝에 `_teacher`, `_student`가 붙은 폴더에는 프레임별 RGB 해시·YOLO 상자·추정 XYZ/yaw·관절값·명령 상태와 실제 검출 프레임으로 만든 MP4가 있다. 같은 배치에서 시뮬레이터 정답 상태로 정책을 제어하면서 카메라를 관측만 한 결과는 교사 49/50, 학생 46/50이었다. 이때 최장 동시 관측 간격은 각각 1.590초와 1.798초였다. 새 정책의 실물 성공률과 실물 XYZ/yaw 유실은 동기화된 실기 센서 기록이 없어 미검증이다. [동결한 정책과 replay](B_training.md#side-grasp-frozen)

Windows x64 학습 PC의 RTX 5060에서 YOLO11n 검출기를 파란 큐브 한 클래스(`0 blue_cube`)로 30 epoch 미세조정했다. 초기값은 Ultralytics v8.3.0 배포 `yolo11n.pt`(SHA256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`)다. 새 가중치는 `runs/cube_yolo11n_20261211_025152/fit/weights/best.pt`, SHA256 `fc29cf029ba8679296dc55ef0af864b5fad834a80b39415baaa4a3d9ed36856d`다. 이 모델은 7주차의 파란 큐브·노란 큐브·손끝 3클래스 pose 모델과 출력 형식이 다르다. 새 모델의 Jetson 배포와 실제 정책 구동은 미검증이다. [기존 Jetson 모델과 클래스](#jetson-only-20261209)

고정 `top_view`에서 팔·큐브 자세, 색상, 노출, 크롭을 바꿔 훈련 768장, 검증 128장, 독립 시험 160장을 렌더했다. 장면 seed는 분할 간 겹치지 않는다. 실제 보이는 큐브 픽셀의 경계상자를 라벨로 썼고, 완전히 가려진 장면·다른 색 큐브·화면 밖 큐브를 배경 예시로 포함했다. 검출기는 RGB만 받는다. 독립 시험에는 라벨이 있는 이미지 124장이 있었다. 저장한 가중치를 다시 읽어 측정한 precision은 0.9985, recall은 0.9677, mAP50은 0.9883, mAP50–95는 0.8467이다. Ultralytics 8.3.253, torch 2.9.1+cu128, 입력 416, batch 8, seed 48123을 사용했다. 학습 폴더의 `protocol.json`, `dataset/scenes.json`, `fit/args.yaml`, `frozen.json`, `test_metrics.json`에 실행 설정·분할·해시·시험 결과를 보관했다. [데이터 생성](../../edl_advanced/cube_yolo_data.py) · [YOLO 학습](../../edl_advanced/train_cube_yolo.py)

훈련에서 제외한 12월 9일 실물 상단 영상 두 편을 같은 가중치로 재생했다. confidence 0.35, IoU 0.45로 먼저 YOLO 상자를 검출하고 그 ROI 안에서만 yaw를 계산했다. 작업판 XY에는 각 크롭의 네 격자점 보정을 썼다. 첫 영상은 팔이 검증점 하나를 덮어 다른 검증점 여섯 개를 사용했다. 이 보정 때문에 학습 후 첫 영상 분석이 중단됐고, 봉인된 동일 가중치를 별도 실행에서 재로딩해 두 영상 모두 분석했다.

| 실물 영상 | 큐브 1개 검출 | XY와 yaw 동시 유효 | 미검출·yaw 누락 프레임이 연속한 구간 중 250 ms 이상 | 새 XY·yaw 사이 최장 공백 |
| --- | ---: | ---: | --- | ---: |
| cube-approach | 23/23 | 6/23 | 0.70–1.10초, 1.20–2.50초 | 1.40초 |
| term-project-retry | 36/36 | 24/36 | 2.00–2.30초 | 0.40초 |

첫 누락 프레임부터 센 미관측 지속시간의 최댓값은 각각 1.30초, 0.30초다. 마지막 유효 프레임부터 센 새 관측 간격은 표의 마지막 열에 적었다. 다섯 프레임에서 사람이 읽은 상자와 YOLO 상자의 IoU는 0.903–0.924였다. 시간축은 GIF 표시 시각이다. 이 영상은 이전 PPO 회차이며 동기화된 원본 관절값과 물리 캡처 시각이 이 PC에 없어 새 정책의 실물 XYZ/yaw 유실 시간과 운반 성공률은 측정하지 못했다.

`runs/cube_yolo_gaps_20261211_030420/`의 `*_detections.json`에 프레임별 상자·XY·yaw·누락 구간, `*_yolo.mp4`에 검출 영상을 보관했다. 같은 폴더의 `camera_evaluation.json`에는 기존 740,000스텝 SAC를 시뮬레이션에서 고정 카메라 RGB와 측정 관절 6개로만 구동한 별도 진단이 있다. seed 67410600–67410602 세 회차 모두 마지막 유효 큐브 관측이 250 ms에 도달해 멈췄다. 이때 보드/FK 높이는 센서 추정값이며 회차별 오차 계산에만 시뮬레이터 정답을 썼다. [카메라 입력 검사](../../edl_advanced/cube_camera_audit.py)

옆파지 147,456스텝 SAC 후보에도 같은 검출기를 적용했다. 개발 seed 32980000–32980002 세 회차에서 시뮬레이터 상태를 정책에 주고 카메라 관측을 함께 기록하면 목표 안 2초 유지 3/3, 전체 자세 성공 1/3이었다. 고정 상단 RGB와 관절값 여섯 개로 정책을 다시 구동한 세 회차는 모두 목표 밖 낙하로 끝났다. 이때 유효 XYZ와 yaw가 새로 관측된 시각 사이의 최장 간격은 seed 순서대로 150/250/150 ms였다. 250 ms 이상인 구간은 두 번째 회차의 1.30–1.55초였다. 시뮬레이터 상태 구동에서 같은 지표는 400/250/250 ms였다. 프레임별 상자·각도·좌표·시간과 두 종류의 유실 기록은 `runs/cube_yolo_side_candidate_20261211_033849/`에 있다. 이 세 회차는 개발 중인 후보의 시뮬레이션 진단이다.

현장 드라이버는 새 관측이 빠지면 마지막 여섯 관절 목표를 유지한다. 마지막 유효 명령에서 250 ms가 지나면 그 회차의 후속 명령을 차단한다. 이 동작을 적용한 시뮬레이션에서 147,456스텝 후보의 같은 세 회차를 다시 측정했다. 세 회차 모두 차단됐고 옆파지 전체 성공은 0/3이었다. 회차 종료까지 RGB와 관절을 계속 기록한 결과 동시 XYZ·yaw 관측 공백은 1.85–3.96초, 1.30–3.34초, 0.25–30.00초였다. 각 공백은 종료 때까지 이어져 최장 실측값 2.11초, 2.04초, 29.75초는 하한이다. 같은 이미지·검출 상자·관절 명령 상태를 기록한 첫 회차 영상은 81프레임이다. 파일은 `runs/cube_yolo_guard_check_20261211_052225/`에 있다. [현장 드라이버](../../edl_hardware/guarded_arm_io.py) · [시뮬레이션 명령 유지](../../edl_advanced/camera_command_guard.py)

동일한 초기 자세를 반복 렌더할 때 4배 멀티샘플링에서 일부 그림자 경계의 RGB가 한 단계 달라졌다. 고정 상단 카메라의 보정·조명·그림자를 유지하고 픽셀당 한 표본으로 렌더했다. FP32 검출기로 개발 seed 3개를 CPU 워커 1개와 3개에서 각각 다시 실행한 결과, 두 제어 방식의 총 1,003프레임에서 RGB 해시·검출·관절·측정값이 모두 같았다. 카메라·관절 제어는 0/3이고 새 XYZ·yaw 사이 최장 간격은 각각 0.05초, 2.076초, 29.75초였다. 비교 파일은 `runs/cube_yolo_matched_rgb_20261211_053838_w3/serial_reproduction.json`이다. 최종 비교에서는 처리량 시험에서 정한 CPU 워커 6개가 MuJoCo와 정책을 실행하고 YOLO가 GPU에서 추론한다.

`runs/side_grasp_camera_pair_20261211_061553/protocol.json`에 최종 카메라 비교의 교사 선택 순서, YOLO·드라이버 모사 코드의 해시를 등록했다. 등록한 일곱 학습 중 개발 45/50 이상과 재로딩 결과 일치를 처음 달성한 교사를 선택한다. 해당 replay로 학습한 256×224 학생도 개발 45/50을 달성하면 두 정책과 검출기를 고정한 상태에서 같은 미사용 seed 50개를 사용한다. 등록 이력은 각 등록 폴더의 `registration_history.json`과 `side_grasp_camera_pair_20261211_043255/driver_guard_registration.json`에 있다. 교사 동결과 미사용 seed 추출 전에 명령 유지·차단 조건을 기록했다. 카메라·관절 단독 제어와 시뮬레이터 상태 제어 중 카메라 관측을 함께 기록한 결과에 각각 전체 성공 수, 250 ms 이상 유실 구간과 최장 간격을 저장한다. [카메라 비교 실행기](../../edl_advanced/side_grasp_sensor_pair.py)

<a id="yolo-detection-requirement"></a>

## 초기 객체 탐지 기준 — 2026-12-09 사용자 전달 공지

**YOLO 객체 탐지 필수. OpenCV 단독 객체 탐지 불가. YOLO + OpenCV 전처리·후처리 가능.** 이 공지는 특정 YOLO 버전이나 pose 모델만을 필수로 지정하지 않는다. 실제 과제에 필요한 큐브 검출 성능과 클래스 대응은 별도로 확인한다.

- 현재 `edl_hardware/week7_detector.py`는 수업 `YoloObjectDetector`를 상속해 검출 결과를 받는다. `board_observation.py`는 그 결과의 bbox/point가 있는 큐브만 처리하며, OpenCV 색상·윤곽선 처리는 검출 ROI 내부 yaw 추정 등의 후처리에 사용한다. 이 코드 연결은 현장 가중치 로드·정확도 검증 완료를 뜻하지 않는다.
- C-R2에는 실제 사용 YOLO 가중치 경로/SHA256, 모델 종류·클래스 대응, 메타데이터, 실행 명령/설정, 입력 영상과 검출 결과·미검출 근거를 기록한다. 기존 `yolo11n-pose.pt` 시작 가중치나 라벨 파일만으로 팀 큐브 검출 완료를 표시하지 않는다.
- 기존 OpenCV 격자 보정·YOLO ROI 내부 yaw 분석은 보조 처리 근거로 보존한다. OpenCV만 사용한 객체 검출 기록이 있다면 최종 YOLO 검출 검증과 구분하며, 가중치가 없을 때 OpenCV 단독 탐지로 우회하지 않는다.
- C-P4의 실제 모델·검출 출력은 [Jetson 단독 시험](#jetson-only-20261209)에서 확인했다. C-L3~C-L5에서 필요한 다점 보정과 공중 추적은 별도 검증 항목이다.

**영향:** 26D 관측·6D 행동·bounded 서명과 정책 가중치는 변경하지 않았다. 탐지기/보정 변경으로 실제 관측이 달라지면 C-R4/C-R6 및 A-L1에서 다시 검증하고 B와 정책 영향을 확인한다. 이 공지만으로 재학습 필요 또는 불필요를 확정하지 않는다.

**2026-12-06 연결 기준:** B의 기존 첫 파지 보정 두 후보는 규칙 보조 개발용이다. 모터 송신 없는 연결/실패 분석에는 출처를 표시해 사용할 수 있지만 최종 정책은 B-R8 행동 출처·학습 근거를 확인한다. C 연결 코드가 위치/높이로 자동 닫기·운반/놓기 단계를 대신 선택하지 않게 하고, 기존 제한·timeout·관측 유실 처리는 유지한다. [행동 출처 기준](../practice/rl_action_authority.md).


담당: **이효진**. 이 파일 하나를 갱신하고 담당 영역 변경을 검증한 뒤 main에 직접 공유한다. 공통 파일은 A가 취합한다. [공유 방법](README.md).

**아래 표는 현재 설치본·현장 실측을 기록하는 양식이다.** 과거 실습·수업 코드에서 복원한 값은 [수업 규격 근거](../practice/course_contract_evidence.md)를 우선 대조한다. 아래 미확정 표시는 그 과거 근거가 없다는 뜻이 아니라 현재 설치본/실측 결과의 미등록을 뜻한다. 예시나 시뮬레이션 값을 실제 측정 결과로 채우지 않는다. 장비에서 확인한 출력·코드·실행 명령을 해당 행에 추가한다.

<a id="lab-handoff-20261209"></a>

## 2026-12-09 실습실 인계

**현재까지 실제 로봇에서 B 정책 목표를 받아 팔이 접근하는 것과 송신 중단 후 정지한 상태를 확인했다.** 정책이 실제로 파지·상승·운반·해제·2초 유지까지 수행한 회차는 없다. 6A의 수동 파지, 6A-2의 실시간 관측 전환, 6B의 모의 서보 시험은 아래 실물 구동 결과와 구분한다.

| 단계 | 확인한 결과 | 남은 검증 |
| --- | --- | --- |
| Jetson ↔ 실습실 WSL | 직결 유선, ROS 2 Humble, Domain 6, Fast DDS로 실제 관절·640×480 카메라 수신. 랜선 연결 후 Jetson 발행기 재시작으로 수신 복구 | 다른 설치에서 같은 절차를 쓸 때 토픽과 시계 재확인 |
| 카메라 좌표 | 실습실 영상의 180° 회전을 보정한 뒤 보드 파지 기록의 카메라–FK XY 차이 중앙값은 13.1 mm였다(보정 전 161.1 mm). [YOLO 모델·클래스·해시](#jetson-only-20261209) | 시작·목표 영역의 독립 XY·yaw 오차. 판 윗면은 [현장 사용자 실측 0 mm](#arm-lite-retry-20261209) |
| 수동 파지와 공중 추정 | 동일 닫기 목표에서 빈 집게는 3회 모두 0.013806 rad, 큐브를 물었을 때는 0.225495–0.227029 rad. 파란 큐브를 물었을 때 원본 영상과 관절값 확보. 약 15 cm는 큐브 중심의 현장 추정 기준이며 공중 XYZ는 관절 FK 기반 | 독립 실제 큐브 중심 높이와 차이, 공중 파지 유지·유실 및 해제 검증 |
| 6A-2 관측 미리보기 | 보드 위 `on_board`와 실물 보드 파지 후 `held` 출력 확인. 보정 후 별도 실측 구간 재생에서 미리보기 목표 65건 승인. 해제 전 짧은 가림에 의한 중단을 수정하고 테스트에서 복구 확인 | 수정본으로 실물의 연속 `on_board → held → released` 확인 |
| 6B 실제 정책 구동 | 실물 드라이버가 B-R3 student 목표를 세 회차에서 각각 14건, 12건, 20건 수신했다. 두 번째 회차는 집게가 큐브를 가려 멈췄고, 마지막 회차는 새 큐브 관측이 수신되는 중에 계산에 사용한 영상이 만료돼 멈췄다. [첫 회차](#arm-lite-retry-20261209) · [두 번째 회차](#arm-lite-live-camera) · [마지막 회차와 실제 영상](#arm-lite-term-final) | 실물 파지·상승·운반·놓기와 2초 유지 |

**다음 작업.** 같은 프레임의 타임스탬프로 영상 수신·대기, YOLO 처리·결과 전달, 관절 목표 계산 지연을 나눠 잰다. Jetson의 `student-and-clearance.jsonl`과 `boards.jsonl`을 먼저 대조하고, 누락된 시각만 모터 송신 없이 추가로 기록한다. 각 구간과 전체 지연의 p95·최댓값, 250 ms 초과 횟수를 남긴다.

판별할 때는 영상의 원본 stamp로 로그를 맞춘다. 각 프레임에 영상 발행, 검출기 수신, YOLO 시작·종료, 관측 발행, 제어기 수신, 계산 시작·완료를 기록한다. 목표 계산 안에서는 관측 구성·PPO·IK·판 간격 검사의 완료 시각을 따로 찍는다. 독립 기록기의 수신 시각과 제어기의 수신 시각을 구분한다.

| 느린 구간 | 먼저 확인할 변경 |
| --- | --- |
| 영상 수신·대기 | 최신 1장만 처리하는 수정본이 실행 중인지 확인하고, 영상 녹화를 켠 경우와 끈 경우를 같은 조건으로 비교한다. 검출기 수신 전 지연과 수신 후 대기를 구분한다. |
| YOLO 처리·관측 전달 | YOLO 시작·종료 차이가 크면 실제 GPU 실행 여부와 첫 추론 이후 지연을 확인한다. 이후 설정을 바꿔도 같은 영상에서 검출 누락과 XY·yaw 오차가 늘지 않는지 대조한다. 후처리나 ROS 전달이 길면 해당 구간부터 줄인다. |
| 목표 계산 | 제어기 대기가 길면 새 계산에서 최신 유효 관측을 선택한다. IK가 길면 같은 입력으로 반복 횟수와 FK 계산을 확인하고, 판 간격 검사가 길면 결과를 보존하면서 중복 계산을 줄인다. 변경 전후 목표 승인·거부와 관절 한계·판 간격 판정을 대조한다. |

3차는 목표 계산 완료 시 영상이 265.3 ms로 만료됐고 근처 관측은 계속 수신됐다. 제어기 대기와 목표 계산을 먼저 계측한다. 근처 관측 수신 지연은 같은 프레임의 기록과 짝지은 값이 아니므로 265.3 ms에서 빼지 않는다.

**PC 오프라인 지연 비교 (2026-12-10).** Windows CPU에서 B-R3와 9주차 제공 YAML을 읽고 모델을 한 번 로드한 뒤 반복했다. 첫 동작은 제외했고 ROS·모터 송신·실물 시험의 별도 판 간격 검사는 포함하지 않았다. 현장값을 섞은 입력은 문서의 1차 송신 전 관절값과 3차 시작 큐브 XYZ에 데모 yaw를 조합했다.

| 입력 | 횟수 | 관측 구성 p95 | PPO p95 | 관절 목표 변환 p95 | 전체 p95 / 최대 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 데모 | 60 | 0.94 ms | 1.13 ms | 2.73 ms | 4.67 / 4.98 ms |
| 합성 16개 배치 | 160 | 0.74 ms | 0.89 ms | 2.16 ms | 3.65 / 4.18 ms |
| 현장값 혼합 | 60 | 0.98 ms | 1.32 ms | 31.99 ms | 33.78 / 36.21 ms |

280건 모두 승인됐다. 데모는 이동 배율 1.0, 현장값 혼합 입력은 1.0과 0.5를 거쳐 0.25에서 승인됐다. 하드웨어용 별도 IK 재시도는 0건이었다. Jetson에서는 실물 시험의 입력과 같은 프레임을 사용해 IK의 배율별 시간과 판 간격 검사 시간을 먼저 확인한다.

**수업 공지와 실행 장비.** `텀프/TERM_PROJECT.pdf`(2026-11-08) 1.4·2.1·2.2절에는 Jetson 단독 실행이나 관측 유효시간 250 ms를 요구하는 항목이 없다. 최종 정책을 불러와 추론 결과가 로봇 명령으로 이어지는지, 실물 동작과 관측·제어 대응이 안정적인지를 확인한다. 250 ms 관측 기준과 드라이버 타임아웃은 팀 시험 설정이며 별도 조건이다.

개발 중에는 Jetson 단독과 Jetson 카메라·YOLO/드라이버 + 실습실 PC 정책·IK 구성을 비교한다. 모터에 연결하지 않은 Jetson 수신기에서 영상 발행부터 목표 도착까지를 같은 Jetson 시계로 재고 p95와 250 ms 초과 횟수를 비교한다. 검사에는 정한 최종 정책·설정으로 4회를 진행하고 상위 3회 점수를 반영한다. 회차 중 사람 개입·정책 재시작은 해당 회차 0점이며 시험 중 정책·파라미터 변경은 금지된다. Advanced는 시작 후 30초 안에 파지·상승·운반·해제와 목표 영역 내 2초 유지를 마쳐야 한다.

**실물 재시험 참고.** Jetson 단독으로 첫 목표 송신과 정지까지 확인했다. 이번 ARM-lite의 판 윗면은 사용자 실측 0 mm이고, 보드 위 25 mm 큐브의 중심 Z는 +12.5 mm다. 시작점과 목표 영역의 큐브 중심·방향을 카메라값과 대조한다. 다음 구동 전에는 첫 목표를 읽기 전용으로 다시 확인한다. 파란 큐브 중심의 Advanced 시작 범위는 X 270–330 mm, Y −60–60 mm이며 열린 그리퍼가 큐브와 닿지 않은 자세에서 시작한다. [현장 측정 방법](C_jetson_checks.md#cube-reference) · [구동 절차](C_jetson_checks.md#guarded-policy-trial)

**팀 연결부.** B의 정책 가중치·26D/6D 서명은 변경하지 않았다. C는 YOLO와 관절값으로 관측을 만들고, bounded IK를 거쳐 B가 낸 목표를 Jetson으로 전달한다. 파지 상태 판단은 큐브 위치 추정에 쓰고, 팔·손목·그리퍼의 행동은 B 정책이 결정한다. 긴 학습이나 모델 재생성은 이번 작업에서 하지 않았다. 원본 ROS 메시지와 영상은 실습실 WSL의 `runs/c_lab/`에 있으며 Git에는 실행 코드·절차·검증 요약을 공유한다.

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| C-R1 | 수업 코드 사본·C의 관측/추론/명령 연결 코드 | 일부 | 수업 코드 분석 근거와 9주차 `arm_io` 후보·설정은 확보. Jetson–WSL 실시간 입력과 B-R3 26D/6D, 실제 접근 목표 전송 확인. 전체 실물 연속 제어는 미검증. [12/9 인계](#lab-handoff-20261209)  [새 SAC·YOLO 연결 및 임의 시간 상한 해제 준비](#runtime-limits-20261212). 새 설정의 현장 검증 대기 · [카메라 학생의 로봇 입력 형식·IK 오프라인 재생](#vision-sensor-20261215) · [면 착지 학생 오프라인 인계본·실기 미검증](#face-sensor-20261216) |
| C-R2 | YOLO 검출 가중치·메타데이터·기존 영상·검출 근거 | 확보 | 기존 JPG·라벨 51쌍, 검증 사진 10장, Jetson 모델·메타데이터·설정 해시 확보. ARM-lite 재배치 직후 서로 다른 촬영 시각 40개 중 23개에서 파란 큐브 검출. [모델 정보](#jetson-only-20261209) · [재시도 입력](#arm-lite-retry-20261209) · [새 파란 큐브 YOLO 학습·실제 영상·동결 정책의 50회 센서 검증](#side-cube-yolo-frozen) · [동결 검출기와 학생의 yaw 전후 평가](#side-cube-yaw-20261212) · [증류 학생의 YOLO11n 검출·기본/모서리 yaw·실물 영상 59프레임](#setdown-top-20261215) · [YOLO11n 가중치와 792회 시연·세 학생의 검출 근거](#vision-sensor-20261215) · [1,584회 YOLO11n 상자·메타데이터와 검출 근거](#face-sensor-20261216) |
| C-R3 | 현장 Jetson 실행본·driver·ROS/카메라 설정 기록 | 확보 | Orin NX, Ubuntu 22.04.5, L4T 36.3.0, ROS 2 Humble·Domain 6. CSI 카메라, 시리얼, 7·9주차 패키지, 보호 드라이버 및 ARM-lite 수업 CAD 대조. [Jetson 설치본](#jetson-only-20261209) · [제품 자료](#arm-lite-retry-20261209) |
| C-R4 | 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 | 일부 | 사용자 실측 판 윗면 0 mm, 보드 위 큐브 중심 +12.5 mm. 탑뷰 180° 보정 적용. 다점 XY·yaw와 공중 XYZ 오차 검증 대기. [실측과 관측](#arm-lite-retry-20261209) · [미사용 50회의 위치·yaw별 유실과 프레임별 추정 오차](#side-cube-yolo-frozen) · [시뮬레이션의 같은 프레임에서 yaw 추가 채택 53건과 각도 오차](#side-cube-yaw-20261212) · [시뮬레이션에서 학생이 사용한 XYZ·yaw 오차](#setdown-top-20261215) · [학습 분리 6,292쌍의 모의 XYZ·yaw 오차](#vision-sensor-20261215) · [분리한 12,346개 모의 입력의 XYZ·yaw 오차](#face-sensor-20261216) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
| C-R5 | 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측 | 일부 | 첫 회차는 마지막 목표 수신 249.7 ms 후 위치 유지, 어깨 굽힘 +22.06°. 마지막 회차는 275.6 ms 후 위치 유지, 팔꿈치 +16.52°. 종료 후 6축 모두 16회 연속 토크·움직임 0. [첫 회차](#arm-lite-retry-20261209) · [마지막 회차와 종료 실측](#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
| C-R6 | 실제 관측→정책 추론의 모터 송신 없는 검사 결과 | 일부 | 실측 판 높이로 계산한 마지막 구동 전 미리보기 66건 승인, 오래된 입력 7건 차단. [기존 회차](#jetson-retry-20261209) · [실물 관측](#arm-lite-retry-20261209) |
| C-R7 | XY 보정·Z/yaw·가림/stale 검사 준비 도구/절차 | 일부 | 수정한 검출기에서 영상 발행부터 관측 수신까지 p95 124.61 ms. 실물에서 큐브 가림에 따른 검출 유실과 명령 계산 중 입력 영상 만료를 각각 관측했다. 다음 작업은 같은 프레임 기준으로 영상 수신·YOLO·목표 계산 지연을 나눠 재는 것이다. [가림](#arm-lite-live-camera) · [계산과 수신 시각](#arm-lite-term-final) · [동결 정책의 XYZ·yaw 250 ms 이상 공백 44/46회, 각 최장 30초](#side-cube-yolo-frozen) · [기본 64회·모서리 36회 시간 초과 시 회전각 유실 재현](#setdown-top-20261215) · [150 ms 회전각 추적과 관측 유실 검사](#vision-sensor-20261215) · [새 학생 관측 유실과 관절 범위 진단](#face-sensor-20261216) |
| C-R8 | 제한된 실제 제어·전체 과제 시험 결과 | 일부 | B-R3 student가 세 회차에서 각각 14건, 12건, 20건의 목표를 보내 실제 팔을 움직였다. 세 회차 모두 파지 전에 정지했다. [첫 회차](#arm-lite-retry-20261209) · [접근 영상과 마지막 회차](#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C-P1 | 이전 | [수업 driver 후보·설정과 확보할 파일/실측 항목 정리](../practice/tasks/C.md#c-p1) | 개인 PC/노트북 | A-R2,A-R3 | C-R1 | [x] | 2026-12-05 Windows x64 정적 점검: 로컬 7·9주차 소스/설정 확인, 9주차 `arm_io` 우선 후보와 현장 확인 목록을 아래 기록. Jetson 실측·연결 코드는 미완료 |
| C-P2 | 이전 | [가짜 입력으로 ROS/관측·추론·명령 변환 코드 준비](../practice/tasks/C.md#c-p2) | 개인 PC/노트북; ROS 부분은 WSL/Linux | A-R1,A-R2,A-R4 | C-R1 | [ ] | 합성 입력·추론·목표 미리보기 통과. ROS 실기 연결은 현장 확인 대기 · [두 모델의 CPU 재생·관절 범위 거부 확인](#vision-sensor-20261215) · [기본 및 목표 여유 조건의 IK·관절 거부 검사](#face-sensor-20261216) |
| C-P3 | 이전 | [XY 보정·Z/yaw 구성과 가림/stale 검사 절차 준비](../practice/tasks/C.md#c-p3) | 개인 PC/노트북 | A-R2,A-R3,A-R4 | C-R7 | [ ] | 저장 사진과 합성 입력으로 바닥 XY·yaw 후보 및 유실 처리 확인. [미사용 50회 YOLO·관절 제어의 유실과 명령 차단 검사](#side-cube-yolo-frozen). 실제 중심 XYZ 및 yaw 오차는 현장 대기 · [증류 학생의 유실 구간과 명령 유지 검사](#setdown-top-20261215) · [상단 카메라의 회전각 유실과 제한 시간 확인](#vision-sensor-20261215) · [새 학생의 검출값·관절에서 검증 관측 재구성](#face-sensor-20261216) |
| C-P4 | 이전 | [보유 영상·검출 자료로 오프라인 검출 점검](../practice/tasks/C.md#c-p4) | 개인 PC/노트북; 원격 Jetson 접근은 가능할 때만 | C-R2 | C-R2 | [x] | Orin GPU에서 학습 완료 YOLO pose 모델로 저장 검증 사진 10장과 이번 실측 사진 2장 추론. 클래스별 검출·누락과 파일 SHA256 기록. [C-R2 실측](#jetson-only-20261209) · [새 파란 큐브 YOLO 학습·상단 영상 유실 실측](#side-cube-yolo-20261211) · [학생의 카메라 제어 개발 45/50 → 47/50, 새 배치 90/100](#side-cube-yaw-20261212) · [YOLO 검출과 증류 학생의 시뮬레이션 100쌍](#setdown-top-20261215) · [동일 YOLO와 새 카메라 학생의 100회 비교](#vision-sensor-20261215) · [면 착지 학생의 YOLO 검출과 오프라인 추론 검사](#face-sensor-20261216) |
| C-L1 | 현장 | [Jetson 환경·설치본·driver·카메라/토픽 확인](../practice/tasks/C.md#c-l1) | Jetson 1대 + 개인 노트북 터미널 | A-R3 | C-R3 | [x] | 실제 OS·L4T·ROS, CSI 카메라·YOLO, 설치 드라이버·설정과 관절·목표·준비 토픽 및 토크 API 확인. [C-R3 설치본](#jetson-only-20261209) |
| C-L2 | 현장 | [관절·시각 수집·수동 파지·속도/단절 처리 실측](../practice/tasks/C.md#c-l2) | Jetson 1대; C가 유일한 모터 조작자 | C-R3 | C-R5 | [ ] | 빈 집게·큐브 파지 3쌍, 팔꿈치 단축 이동 및 상단 화면 기준 손목 정렬을 실측했다. [팔꿈치](#jetson-elbow-stroke-20261209) · [손목 정렬](#arm-lite-horizontal-wrist) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
| C-L3 | 현장 | [카메라 XY 보정·Z/yaw 추정·좌표 오차 검증](../practice/tasks/C.md#c-l3) | Jetson 카메라 + 실습실 PC 또는 노트북 분석 | C-R2,C-R3 | C-R4 | [ ] | 180° 보정과 실측 판 윗면 0 mm 적용. YOLO 출력 Z는 null. 독립 다점 위치·공중 높이·yaw 검증 대기. [실측 범위](#arm-lite-retry-20261209) · [상단 영상 yaw 판정의 시뮬레이션 검증](#side-cube-yaw-20261212) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
| C-L4 | 현장 | [실제 관측→정책 추론 검사(모터 송신 없음)](../practice/tasks/C.md#c-l4) | Jetson 수집·추론 또는 실습실 PC 추론 | B-R3,C-R1,C-R4,C-R5 | C-R6 | [ ] | 실측한 판 위 큐브 중심 +12.5 mm와 실제 관절값으로 student 추론 66건 승인. 공중 위치 오차 검증 대기. [새 입력](#arm-lite-retry-20261209) |
| C-L5 | 현장 | [제한된 실제 명령부터 연결·전체 과제 반복 시험](../practice/tasks/C.md#c-l5) | Jetson 모터 제어·추론 또는 실습실 PC 추론 | B-R3,C-R4,C-R5,C-R6 | C-R8 | [ ] | 세 번의 실물 접근과 정지를 확인했다. 마지막에는 student 목표 20건을 수신했고, 다음 목표 계산을 마쳤을 때 입력 영상이 265.3 ms가 되어 파지 전에 멈췄다. [실제 영상과 측정](#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](../experiments/2026-12-18/README.md) |
<!-- TEAM_TASKS_END -->

## 1. 장비와 실행 환경

| 항목 | 실제 값/확인 증거 |
| --- | --- |
| 학교 PC 수업 기준 | Windows WSL2 Ubuntu 22.04 / ROS 2 Humble / ROS 연동 Python 3.10. 2주차 슬라이드·배포 practice.md와 10주차 보고서 근거. 현재 설치 상태의 재검사는 별도 |
| Jetson OS / Python / ROS / JetPack | Orin NX, Ubuntu 22.04.5 aarch64, Linux 5.15.136-tegra, Python 3.10.12, Humble. 설치된 BSP는 L4T R36.3.0, `nvidia-jetpack` 메타패키지는 설치되지 않음. |
| 카메라 종류·연결 장비·드라이버 | CSI sensor 0, 7주차 `top_camera_publisher`, 실제 `/top_cam` 640×480 bgr8. |
| 모터 장치·수업 workspace/패키지 | `/dev/ttyACM0`, 1 Mbps, STS3215 여섯 축. `~/week9`에 설치한 `week09_mujoco_ros`와 `edl_hardware.guarded_arm_io`. |
| 관절 Publisher 실행 명령 | 9주차 overlay 적용 후 프로젝트 루트에서 `python3 -m edl_hardware.guarded_arm_io`. 실제 `/real/joint_states` 발행. |
| 실제 제어 노드 실행·종료 방법 | [6B](C_jetson_checks.md#guarded-policy-trial). `/robot/set_torque`는 `std_srvs/srv/SetBool`. 시작 시 토크 해제. 종료 시 팔을 지지하고 토크 해제 결과를 확인한 뒤 드라이버를 종료한다. |
| PC↔Jetson 연결 | 실제 주소·ROS 환경 확인 필요. 토큰/비밀번호 제외 |

## 2. 관절

| 항목 | 실제 값/상태 | 필요한 근거 |
| --- | --- | --- |
| name / position 순서 | shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper | 실제 `/real/joint_states`, 설치 YAML, [실물 기록](#jetson-only-20261209) |
| 각도 단위 | rad. 한 바퀴 4096 tick, 중앙 2048 tick | 설치 `hardware_interface.py`의 `tick_to_rad` |
| 부호·원점 | 설치 YAML에서 여섯 축 모두 부호 +1, 오프셋 0 rad | 물리 영점과 축별 실제 방향은 독립 확인 대기 |
| 관절 범위·속도 제한 | 설치 YAML의 `limit_rad`, `max_vel_rad_s`. 속도 상한은 위 순서로 0.35, 0.35, 0.35, 0.45, 0.55, 0.60 rad/s | [설치본 식별](#jetson-only-20261209), 실제 속도 검증은 별도 |
| A 순서로 재배열 | 관절 이름 기준으로 대응 | `ordered_joint_positions`, [실측 정책 미리보기](#jetson-only-20261209) |

## 3. 카메라와 관측

| 항목 | 실제 값/상태 | 필요한 근거 |
| --- | --- | --- |
| 검출 프로그램·실행 명령 | 7주차 학습 가중치를 로드하는 `edl_hardware.week7_detector` | [실행 절차](C_jetson_checks.md), [실측 검출·미검출](#jetson-only-20261209) |
| 출력 형식·단위·기준 좌표 | `/project/board_observations` JSON의 `stamp_ns`, `frame_id=base_link`, `board_xy_m`, `yaw_rad`, `z_m=null` | [실측 원본 위치](#jetson-only-20261209) |
| cube XYZ(m) | 미확정 | 알려진 위치/높이와 측정값 비교 |
| cube yaw(rad) | 미확정 | 회전시킨 큐브의 출력 |
| camera→base_link 변환 | 구현/보정 확인 필요 | 변환 코드·보정 파일·오차 |
| 미검출/오래된 관측 처리 | 구현/확인 필요 | 가림·중단 시 실제 동작 |

픽셀 UV를 로봇 XYZ(m)로 바로 사용하지 않는다. XY만 얻는 경우 Z/yaw를 어떻게 구성할지 A/B에게 요청하고 합의한다.

`jetsonVision` 사진을 육안 확인하면 체커판과 빨간 기준점이 보인다. 수업 조건의 한 칸 60 mm, 빨간 점 `(0.270, 0.000)` m, 탑뷰 위쪽 +X/왼쪽 +Y를 이용해 **그 사진을 찍은 카메라·작업판 배치의 바닥면 XY 보정 후보**를 오프라인에서 구할 수 있다. 현재 사진/라벨에는 현장 검증점의 실측 좌표가 없으므로 후보 오차와 이후 카메라 설치의 일치 여부는 미확정이다. 바닥 평면 XY 후보만으로 공중 Z나 큐브 yaw가 생기지는 않는다.

### 저장 사진으로 구한 작업판 XY

640×480 원본에서 빨간 점 위치의 격자 교차를 (270,0) mm로 두고 한 칸을 60 mm로 계산했다. train/frame_20261028_061727_965583951.jpg에서 OpenCV cornerSubPix로 읽은 (u,v)는 (224.19,154.46), (373.86,153.06), (225.28,303.39), (373.91,302.48)이며 대응 XY(mm)는 순서대로 (330,120), (330,-120), (150,120), (150,-120)이다. 다음 행렬에서 (a,b,w) = H × (u,v,1), XY(m) = (a/w,b/w)이다.

```text
-0.00000417833782  -0.00121259243  0.517417129
-0.00160214212      0.00000613591  0.477937452
 0.0000212317910   -0.00004674665  1
```

val/frame_20261028_062231_446026412.jpg의 별도 교차점 9개에서 격자 규격 대비 평면 거리 오차 평균 0.78 mm, 최대 1.25 mm. train/frame_20261028_061641_503549863.jpg의 파란색·노란색 라벨 중심을 바닥에 투영하면 각각 (269.5,24.8), (208.4,-28.0) mm이다. 큐브 높이로 생기는 시차와 로봇 기준 설치 오차는 이 격자 검사에 포함되지 않는다.

Z 후보는 작업면에 똑바로 놓인 25 mm 큐브 중심에 대해 작업면 Z + 12.5 mm이다. 들어 올린 뒤에는 파지가 확인된 구간에서만 관절 FK와 측정한 손끝→큐브 중심 오프셋으로 추정하고 알려진 높이에서 검증한다. yaw 후보는 원본 영상에서 색으로 윗면을 분리한 뒤 모서리 양 끝을 작업판 좌표로 투영해 방향을 구하는 방법이다. 90도 대칭을 적용하고 알려진 각도에서 검증한다. 가림이나 파지 유실로 관측할 수 없는 표본은 무효로 둔다.

저장 사진용 [yaw 추정 코드](../../scripts/hardware/estimate_cube_yaw.py)는 라벨의 큐브 박스 안에서 색 윤곽을 찾고 바닥 XY로 변환한 뒤 최소 면적 사각형의 방향을 구한다. 출력은 90° 대칭을 적용한 [-45°, 45°) 범위다. 색 윤곽에는 옆면이 포함될 수 있다. train의 061641 사진은 파랑 −11.0°, 노랑 −18.7°였고, val의 062231 사진은 파랑 +16.1°, 가려진 노랑은 추정 보류였다. 두 결과를 원본 위에 겹쳐 확인했다. 기준각 대비 오차와 실시간 검출 박스 연결은 미확정이다.

저장소 루트에서 예시 재현 (Python, NumPy, OpenCV 사용):

```sh
python scripts/hardware/estimate_cube_yaw.py ../../jetsonVision/train/frame_20261028_061641_503549863.jpg ../../jetsonVision/labels/train/frame_20261028_061641_503549863.txt outputs/c_yaw/example.png
```

**미검출·영상 중단 검사.** [CubePixel](../../edl_hardware/camera_observation.py)은 큐브마다 하나씩 사용한다. 프레임별 검출 결과와 원본 영상 시각을 함께 넣고, 정책 입력을 읽을 때마다 같은 시계의 현재 시각으로 유효 기간을 확인한다. 미검출·추론 실패는 빈 값으로 갱신하고 오래된 좌표는 폐기한다. 7주차의 별도 detected 토픽에는 영상 시각이 없으므로 실시간 연결 시 같은 추론 프레임에서 시각과 결과를 함께 전달해야 한다. Windows에서 합성 입력 테스트 2개 통과. 0.25초는 기존 오프라인 규격 검사에 맞춘 시험값이며 현장 지연 기준은 미확정이다.

**7주차 검출기 연결.** Jetson에서 7주차 ROS 환경, 검출 가중치와 설정을 준비하고 카메라 발행기를 실행한 뒤, 저장소 루트에서 기존 검출기 대신 `python3 -m edl_hardware.week7_detector`를 실행한다. 제공 검출기의 프레임 콜백을 재사용한다. 추가 토픽 `/project/cube1/pixels`, `/project/cube2/pixels`는 PolygonStamped에 촬영 시각과 유효 픽셀 1개 또는 빈 배열을 담아 20 Hz로 발행하도록 구성했다. 수신 측은 토픽 자체가 끊기는 경우에도 촬영 시각을 검사해야 한다. PC에서 구문 검사 및 가짜 프레임 입력 테스트 총 3개 통과. ROS 토픽 실제 수신은 미확정.

## 4. 행동을 실제 명령으로 바꾸기

카메라 연결 추가 점검: 제공 검출기의 프레임과 bbox를 받아 `/project/board_observations`에 촬영 시각, 바닥 투영 XY(m), 추정 yaw(rad), 미확정 Z(null)를 발행하도록 연결했다. PC에서 저장 사진 51장의 라벨 박스를 검출기 출력 형식으로 바꿔 입력했다. 큐브 102개에서 XY 102개, yaw 87개를 산출했다. 나머지 yaw 15개는 null이다. 각도 정답이나 실제 검출 성능 검증은 남아 있다. 유실 관련 단위 테스트 3개 통과. [젯슨 현장 검증 목록](C_jetson_checks.md).


| 항목 | 실제 값/상태 |
| --- | --- |
| 제어 토픽/서비스·메시지 타입 | 보호 드라이버는 `/project/policy_joint_targets`의 `sensor_msgs/msg/JointState`를 구독하고 `/robot/set_torque`에 `std_srvs/srv/SetBool` 서비스를 제공한다. |
| 받는 값이 관절각/XYZ, 절대값/증분 중 무엇인지 | 정책 스트림은 이름이 있는 여섯 절대 관절각(rad)을 전달한다. |
| XYZ 요청→IK 변환 구현 위치 | `edl_hardware/bounded_ik.py`, 출력 범위 검사와 메시지 구성은 `edl_hardware/joint_target.py`. |
| 손목 증분·그리퍼 절대 목표의 의미/방향 | 미확정 |
| 실행 주기와 지연 | 미확정 |
| 관측 누락·제한 초과 시 명령 처리 | 구현/확인 필요 |
| 모터 명령 없는 추론 점검 모드 | [Jetson 단독 5B](C_jetson_checks.md#jetson-only-preview), [WSL 5A](C_jetson_checks.md#5a-wsl에서-jetson-입력을-받으며-정책-미리보기). |

## A/B에게 확인 요청

A는 [환경 규격](A_environment.md)과 실제 데이터의 차이·변환을, B는 [모델 정보](B_training.md)와 입력/출력 호환·재학습 영향을 검토한다. 확인한 항목부터 PR에 근거와 함께 답하고, 미확정 부분에 의존하지 않는 작업은 병행한다.

## C-P1 — 수업 driver 후보와 확보 자료 (2026-12-05)

- 점검 기기/범위: Windows x64 PowerShell, 개발용 `main`의 `b3d8c3c`에서 시작. 작업 전 수정 파일과 이 PC의 `python`/`ros2`/`colcon` 프로세스는 없었다. 이 저장소에는 `.venv`, `course_materials`, 추적 중인 `edl_hardware/`·`ros2/`·`scripts/hardware/`가 없다. WSL·Jetson·다른 PC에서 실행 중인 프로세스는 이 검사로 확인하지 못한다.
- 수업 소스 위치: 저장소 밖의 같은 `임베실` 폴더 아래 `9주차  제공파일/source_code/{arm_io.py,hardware_interface.py,joints.yaml}`, `7주차 제공파일/source_code/week07_vision_control/`, `6주차 수업자료/source_code/{arm_driver.py,kinematics.py,fk_solver.py,ik_solver.py}`. 원본은 수정하지 않았다. 9주차 두 Python 파일, 6주차 `arm_driver.py`, 7주차 검출 노드는 Python AST 구문 분석을 통과했다. 이는 ROS/SDK 실행 검사가 아니다.
- **우선 driver 후보:** 9주차 `arm_io.py` + 같은 주차 `hardware_interface.py`·`joints.yaml`. 수업 실습에서 실물·시뮬레이션 비교에 사용된 ROS 인터페이스이며 `/real/joint_states` (`JointState`) 발행, `/joint_targets` (`JointState`) 수신, `/robot/set_torque` (`SetBool`) 서비스를 제공한다. 제공 설정은 관절 순서 `shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper`, `/dev/ttyACM0`, 1,000,000 baud, 상태 20Hz, 제어 30Hz, heartbeat 10Hz다. 수업 실행법은 Jetson에서 ROS underlay와 `~/week9/install/setup.bash`를 source한 뒤 `ros2 run week09_mujoco_ros arm_io`; 실제 설치 경로·패키지·설정 일치는 C-L1에서 확인한다.
- 대안: 6주차 `arm_driver.py`는 `/joint_states`와 `/joint_targets`, 별도 토크 토픽을 사용하고 제공 설정에 명령 timeout/hold가 있다. 9주차 `arm_io.py`에는 동일한 명령 수신 timeout이 확인되지 않는다. 두 driver를 같은 서보 포트에 함께 실행하지 않는다. 4주차 publisher는 관절 읽기용이므로 정책의 모터 명령 driver로 선택하지 않는다. 선택 driver와 별개로 상위 정책 루프에서 미검출·오래된 관측 시 명령을 중단할 방법을 검증해야 한다.
- 비전 제공 코드: 7주차 `top_camera_publisher.py`·`yolo_object_detector.py`·`vision_common.py`, `config/vision.yaml`, `yolo_finetune.py`와 시작 가중치 `yolo11n-pose.pt`를 확보했다. 설정은 CSI sensor 0, 640×480 출력, 클래스 `cube1/cube2/tip`이고 검출 노드는 픽셀/검출 여부/신뢰도/박스를 발행한다. 사용자가 확인한 Jetson 반출 자료는 `jetsonVision`뿐이며 학습 완료 `vision_pose_best.pt`와 대응 `.vision.json`은 확보되지 않았다. 현재 자료로 학습을 다시 준비할 수 있지만 데이터 경로와 `vision.json`/`vision.yaml` 계약을 먼저 맞춰야 한다.
- 9주차 제공 코드 SHA-256: `arm_io.py` `C816E5BD915E7BFDA140CF0EB1CAB82B00882CA81837DAEF6BFF8E015E4AB97C`; `hardware_interface.py` `11108F59D2C991CDD25B3D8D5B67EE5A292809E0A9A7A16ABB693BB07EE8F318`; `joints.yaml` `1231C0D9CF3FB5463EDBEAB2017C4657AC4E8E6DC6D736CF43811CEC7F661958`. 설치본과 비교할 로컬 근거이며 Jetson 일치를 주장하지 않는다.

### 기능 1 — 사용할 실물 드라이버 결정 (제공 코드 기준)

**프로젝트 기본 선택: 9주차 `arm_io` + 같은 주차 `hardware_interface.py`·`joints.yaml`.** 9주차 실습에서 이미 쓴 실물·시뮬레이션 연동 인터페이스를 재사용한다. Jetson에 현재 설치된 드라이버가 무엇인지는 접근할 수 없어 미확정이다. 현장 확인 전에는 설치 완료나 실제 작동으로 표시하지 않는다.

| 제공 코드 | 실측 상태 발행 | 목표 구독 | 토크 인터페이스 | 명령 유실 시 제공 동작 |
| --- | --- | --- | --- | --- |
| 9주차 `arm_io` (기본 선택) | `/real/joint_states` (`sensor_msgs/msg/JointState`) | `/joint_targets` (`sensor_msgs/msg/JointState`, 전체 또는 일부 이름/절대 rad 목표) | `/robot/set_torque` (`std_srvs/srv/SetBool`) | 수신 timeout 없음. 마지막 목표를 유지하고 heartbeat 주기로 다시 씀 |
| 6주차 `arm_driver` (대안) | `/joint_states` (`sensor_msgs/msg/JointState`) | `/joint_targets` (`sensor_msgs/msg/JointState`, 6개 이름/절대 rad 목표 전체) | `/safety/torque_enable` (`std_msgs/msg/Bool`) | 제공 설정의 300 ms 명령 timeout 후 마지막 명령 자세 유지 |

9주차 설정의 관절 순서는 `shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper`, 장치 경로는 `/dev/ttyACM0`이다. 이는 설정값이며 현재 Jetson의 실제 포트·부호·영점·관절 범위 확인을 대신하지 않는다. 9주차에는 명령 수신 timeout이 없으므로 이후 정책 연결부에서 오래된 관측/명령을 중단하고 보류하는 규칙이 필요하다. 두 드라이버를 같은 서보 장치에 동시에 실행하지 않는다.

Jetson에서 **모터 명령 없이** 설치본·현재 실행본을 확인할 때 사용할 명령 (해당 경로가 없다면 그대로 오류를 기록):

```bash
ls -l ~/week9/week09_mujoco_ros/week09_mujoco_ros/arm_io.py ~/week9/week09_mujoco_ros/config/joints.yaml ~/week9/install/setup.bash
pgrep -af 'arm_io|arm_driver' || true
source ~/ros2_base/install/setup.bash
source ~/week9/install/setup.bash
ros2 pkg executables week09_mujoco_ros
ros2 node list
ros2 topic list -t
ros2 service list -t
```

`ros2 pkg executables`에 `week09_mujoco_ros arm_io`가 보이고 소스·설정 파일이 있으면 설치 후보를 확인한 것이다. 이미 `/arm_io`가 실행 중이면 `ros2 topic echo --once /real/joint_states sensor_msgs/msg/JointState`로 6개 이름과 실측값을 확인한다. 노드가 없다면 이 단계에서 새 드라이버를 켜지 않는다. 설치본 확인 후 9주차 제공 실습의 실행법은 Jetson에서 `source ~/ros2_base/install/setup.bash`, `source ~/week9/install/setup.bash`, 조별 ROS 환경 설정 후 `ros2 run week09_mujoco_ros arm_io`이며 **현재 장비에서 실행한 결과는 아직 없다.**

### 추가 자료 확인 — `jetsonVision` (2026-12-05)

- 저장소 밖 `임베실/jetsonVision`에 학습 JPG 41장, 검증 JPG 10장과 각각 같은 이름의 라벨 TXT 41/10개가 있다. 모든 JPG는 640×480이다. 라벨 51개는 각 파일에 `cube1`(0), `cube2`(1), `tip`(2) 한 줄씩 총 153개 객체이며 YOLO pose 8필드 형식과 파일명 대응의 정적 검사를 통과했다. 이는 라벨 위치 정확도나 실제 검출 성능 검사가 아니다.
- `vision.json`에는 `cube1=파란색`, `cube2=yello색`, `tip=원형 마커 중심`, keypoint `[1,3]`, 영상 `[640,480]`이 기록되어 있다. 제공 `vision.yaml`은 클래스 이름/순서는 같지만 설명 문구가 달라, 7주차 검출기의 계약 검사에서 원본 설정과 이 JSON을 그대로 짝지을 수 없다. 학습 당시 `vision.yaml`과 가중치의 실제 짝을 찾아야 한다.
- `dataset.yaml`의 `path`는 Jetson의 `/home/wen/week7/datasets/week7`, 하위 경로는 `images/train`, `images/val`이다. 현재 복사 폴더에는 `train/`, `val/`, `labels/train/`, `labels/val/`만 있고 `images/` 디렉터리가 없다. 이 복사본으로 재학습하려면 별도 작업 사본에서 YAML 경로/폴더 배치를 맞춰야 한다. 기존 데이터는 수정하지 않았다.
- 사용자가 확인한 Jetson 반출 자료는 이 폴더뿐이며 학습 완료 가중치 `vision_pose_best.pt`는 없다. 제공파일의 `yolo11n-pose.pt`는 학습 시작용이다. 사진·라벨과 `vision.json`만으로 7주차 검출 노드를 실행했다고 기록할 수 없다. 현재 데이터로 7주차 `yolo_finetune.py` 학습을 다시 준비하고 결과 모델·계약 파일을 검증할 때까지 C-P4 검출 검사는 미완료다.

### 현장에서 확인할 항목 (C-L1/C-L2)

1. Jetson OS/Python/ROS/JetPack, 실제 `~/week9` 또는 다른 workspace, 설치 패키지·소스/설정 경로, 서보 장치·카메라 연결 위치를 확인한다. 기존 모터 driver가 실행 중이면 중복 실행하지 않는다.
2. 실제 driver가 `arm_io`인지 확인하고 `/real/joint_states` 또는 선택 driver의 상태 토픽에서 6개 `name`/`position`과 시간정보를 수신한다. 토크 API와 `/joint_targets` 타입을 확인하되, C-L1에서는 모터 명령을 보내지 않는다.
3. 비전 가중치·메타데이터·영상의 실제 경로와 해상도/클래스/tip 기준을 확인하고, 큐브 검출의 픽셀·detected·timestamp 출력을 기록한다. 픽셀만으로 base_link XYZ/yaw를 확보한 것으로 처리하지 않는다.
4. C-L2에서 학교 안전 절차에 따라 관절 부호·영점, 그리퍼 파지 각도, 속도·지연·명령 유실 시 동작을 별도로 실측한다. 제공 YAML의 한계·주기는 실측 결과와 구분한다.

### 기능 3 — PC에서 정책 입력 구성

`edl_hardware/policy_input.py`가 이름·촬영 시각을 포함한 관절 기록과 선택한 큐브 중심 자세, 이전 행동 6개, 경과 시간을 A의 ContractReplay에 전달한다. 입력 JSON 예시는 demo_record()에 있다. 현재 카메라의 board_xy_m은 바닥 투영이므로 검증한 중심 center_xy_m 및 z_m, yaw_rad가 있어야 입력을 만든다. 누락·기한 초과는 예외로 거부한다.

Windows Python 3.11 프로젝트 가상환경에 requirements-simulation.txt 버전을 적용했다. 한글 경로에서 MuJoCo의 XML 열기가 실패해 같은 소스·설정·모델을 영문 임시 경로에 복사해 검증했다. 그 경로에서 `python -m edl_hardware.policy_input --demo` 결과 float32[26]. `python -m unittest discover -s tests -p test_hardware_policy_input.py -v` 2개 통과. 역순 관절 입력에서 A의 같은 합성 기록과 26개 값 일치, 중심 XY/Z/yaw 누락 및 오래된 기록 거부. 현장 입력 검사는 C_jetson_checks.md의 3번에 기록한다.

### 기능 4 — B-R3 학생 정책 추론

2026-12-07 C가 `B-R3_first_lift_student_ppo4096.zip`을 수신했다. 전달 ZIP과 내부 정책 SHA256을 B 기록과 대조했고 bounded 인터페이스 서명도 일치했다. Windows Python 3.11, PyTorch 2.9.1 CPU, Stable-Baselines3 2.9.2에서 확인했다. 기능 3과 같은 한글 경로 문제 때문에 소스·설정·모델을 영문 임시 경로에 복사하고 다음을 실행했다.

```text
python -m edl_hardware.policy_inference --bundle <ZIP 경로> --demo
```

합성 관측 26개에서 정규화 행동 6개가 나왔다. XYZ 증분 [0.9926, 0.9138, 0.9728], 손목 증분 [0.5219, 0.1636], 그리퍼 목표 0.9710이다. 행동 출처 검사 결과는 `learned_actor`, 저장된 PPO actor optimizer step은 80, `motor_commands_sent`는 false였다. 실측 관측으로 추론하는 C-L4는 [현장 확인 목록](C_jetson_checks.md)에 남겼다.

### 기능 5 — 관절 목표 변환

기능 4 실행에 `--driver-config <9주차 joints.yaml 경로>`를 추가하면 [관절 목표 미리보기](../../edl_hardware/joint_target.py)를 출력한다. 학습 때 사용한 bounded IK로 손끝 이동·손목·그리퍼 정책 출력을 절대 관절각으로 변환한다. 현재 관절과 출력은 모델·드라이버 범위를 모두 만족해야 한다. IK 실패 또는 출력 한계 초과 시 전체 목표를 보류한다. 실제 속도 제한은 9주차 드라이버가 적용하는 설정으로 현장에서 대조한다.

2026-12-07 영문 임시 복사본에서 실제 B-R3 ZIP과 9주차 제공 YAML로 PC 검사. IK 배율 1.0, 모델 FK 오차 3.39e-8 m, 관절 목표 [−0.0383, −0.7041, 1.4143, 0.0522, 0.0164, 0.5906] rad. 합성 조건에서 드라이버 이름 역순, 한계 초과, IK 실패 시 출력 보류 확인. 모터 송신 0회. 실측은 [현장 확인 목록](C_jetson_checks.md)에 남겼다.


### 공유 전 검사와 A/B 인계 (2026-12-08)

| 실행 명령 | 실제 결과 |
| --- | --- |
| `python -m unittest discover -s tests -p "test_hardware_*.py" -v` | Windows x64 프로젝트 Python 3.11.9, 영문 임시 소스 복사본에서 5개 통과(종료 0). 미검출·시각 만료, 관절 재정렬, 중심 좌표 누락 거부 확인 |
| `python -m edl_hardware.policy_input --demo` | 같은 복사본에서 float32[26] 출력(종료 0) |
| `python -m edl_hardware.policy_inference --bundle <B-R3 ZIP> --driver-config <9주차 joints.yaml> --demo` | 같은 복사본에서 B-R3 해시 및 서명 일치, learned_actor의 행동 6개, 관절 목표 미리보기 승인, 모터 송신 false(종료 0) |
| `python -m unittest discover -s tests -v` | 원래 경로에서 MuJoCo가 한글 경로 XML을 열지 못함. 영문 복사본 재실행에서 105개 검사 항목, 정책 녹화 모듈의 Pillow(PIL) 미설치 오류 1개, CUDA 건너뜀 1개(종료 1) |

- **A**는 기존 26D/6D 규격과 FK/IK를 그대로 쓰는 C 미리보기를 대조할 수 있다. 실측 base_link 좌표 및 관절 영점·부호 대조는 C-R4/C-R5 확보 후 진행한다. README·공통 규격의 수동 변경은 A 취합 범위다.
- **B**의 전달 ZIP을 수신했고 기존 학생 정책으로 합성 입력 추론을 확인했다. 정책·학습 설정이나 관측/행동 규격 변경은 없다. C-R6 실측 로그가 확보되면 정책 입력 호환과 재학습 필요 여부를 재검토한다.
- **C 현장 대기**는 Jetson 설치본·검출 가중치, 바닥과 공중의 큐브 중심 XYZ/yaw, 통신과 드라이버 정지 검증이다. 6번 실시간 제어 시제품은 작업 브랜치 `c/jetson-live-trial`에 분리한다는 기존 인계가 있었으나, 2026-12-09 `origin`에서 이 브랜치를 조회하지 못했다. 사용 가능한 작업본 위치 확인이 필요하다. [현장 확인 순서](C_jetson_checks.md#6-실물-제어로-넘어가는-조건).

### 2026-12-09 실시간 수신 유실 점검

Domain 6, 실습실 WSL에서 Jetson 관절·카메라 실시간 입력으로 노란 큐브 미리보기를 실행했다. 카메라 구독만 WSL에서 제거한 검사에서는 정상 미리보기 27건 뒤 카메라 시각 만료로 차단됐다. 관절 구독만 제거한 검사에서는 정상 미리보기 32건 뒤 관절 시각 만료로 차단됐다. 두 검사 동안 `/joint_targets` 발행자 수는 0이며, 로그의 `motor_commands_sent`는 모두 false였다. 로그는 실습실 WSL의 `runs/c_lab/6-dry-loss-*.jsonl`에 보존했다. 구독 제거 시험은 WSL 수신 유실을 재현한다. Jetson 모터 측 정지 동작은 현장 미검증이다.


### 2026-12-09 수동 그리퍼 각도와 파란 큐브 관측

같은 닫기 목표 `0.00 rad`에서 3쌍을 비교했다. 원본은 [Jetson 체크 문서 6A](C_jetson_checks.md#manual-gripper-check)의 `0137650`, `7438692`에 보존했다.

| 회차 | 빈 상태 (rad) | 큐브를 문 상태 (rad) |
| --- | ---: | ---: |
| 1 | 0.013806 | 0.225495 |
| 2 | 0.013806 | 0.225495 |
| 3 | 0.013806 | 0.227029 |

관찰한 범위 간 최소 간격은 0.211689 rad(12.13°)다. 보드 위에서 수동으로 확인한 자세의 결과이며 다른 배치, 들고 있는 동안의 파지 유지 및 해제 판정은 검증하지 않았다. 두 차례 추가 기록의 shoulder_lift는 −1.822~−1.824 rad로 설치 YAML 하한 −1.74533 rad를 넘었다.

현장 C가 파란 큐브를 물고 있다고 확인한 동시 수신 로그는 WSL의 `runs/c_lab/6-held-camera-1796802734187479246.json`이다. 69개 관절 샘플의 gripper는 모두 0.225495 rad였다. 파란 큐브는 65개 촬영 시각 중 63개에서 검출됐고, 바닥 투영 XY 중앙값은 (341.27, 21.21) mm, yaw 중앙값은 −5.77°, Z는 모두 null이었다. 파란 큐브의 손끝 기준 중심 오프셋을 얻으려면 실제 중심 XYZ와 손끝 모델의 실물 정렬 근거가 필요하다.


### 정책 목표 송신·Jetson 수신 연결 초안

기존 5A는 보드 위 추정 자세로 모터 송신 없는 미리보기를 제공한다. [6B](C_jetson_checks.md#guarded-policy-trial)의 명시적 정책 스트림은 중심 XYZ·yaw가 제공될 때 별도 정책 토픽으로 전체 6관절 목표를 보낸다. Jetson의 9주차 기반 드라이버는 기존 목표 토픽 대신 전용 정책 토픽을 받고, 250 ms 목표·관절 유실 및 30초 시험 한도에서 마지막 발행 관절 목표를 유지하며 추가 명령을 막는다. 이유는 종전 드라이버가 송신 중단 후에도 멀리 남은 목표까지 계속 움직일 수 있기 때문이다. 26D/6D 정책 계약, 모델 및 학습 설정은 변경하지 않았다. 마지막 발행 행동을 이전 행동으로 사용하며 물리 추종과 적용 주기의 정책 영향은 현장 검증이 필요하다.

격리 ROS Domain의 모의 서보로 B-R3 정책과 실제 9주차 노드 구현을 연결했다. 목표 10건이 전달됐고, 카메라 발행 중단 뒤 WSL 송신 종료와 Jetson 드라이버 차단을 확인했다. 실제 시리얼·모터 연결은 사용하지 않았다. 현재 큐브 공중 중심 관측 및 실측 shoulder_lift 한계 문제가 남아 C-R8은 미확보로 유지한다.


### 2026-12-09 들어 올린 파란 큐브 FK 미리보기

현장 C가 보드에서 약 15 cm 높이로 추정한 파란 큐브 파지 캡처(`runs/c_lab/6-raised-blue-grasp-1796804438093021366.json`)를 사용했다. 원본은 보존하고 관절·영상 시각 차 2.17 ms인 쌍의 사본에 집게 기준점과 큐브 중심이 같다는 가정으로 FK XYZ `[0.226518, -0.005245, 0.140257] m`를 채웠다. 기존 B-R3에서 관절 미리보기 승인, 모터 송신 없음. 단위 검사에서 관절값 변경에 따라 Z가 바뀌고, 열린 그리퍼·빈 그리퍼 각도와 카메라 유실을 차단했다. 재확인 때의 Jetson 실시간 입력은 파지 범위 밖이라 차단됐다. 공중의 독립 기준 좌표 및 실물 오차 확인은 남아 있다. [실시간 FK 미리보기](C_jetson_checks.md#6a-1-파란-큐브를-문-상태의-높이-미리보기)

같은 캡처에서 현장 C의 큐브 중심 높이 약 15 cm를 보드 기준으로 적용했다. 모델 보드 Z −0.0048496 m 및 수평 오프셋 0 가정으로 base_link Z 0.1451504 m, 집게 로컬 오프셋 [−0.00259878, 0.00414439, 0.00011615] m을 사용했다. WSL의 `6-raised-blue-grasp-1796804438093021366-approx-15cm*.json`에 입력·가정·추론 결과를 저장했다. B-R3 관절 목표 미리보기 승인, 모터 송신 없음. 실물 중심 실측은 아직 없다.


### 파란 큐브 관측 전환 미리보기

[6A-2](C_jetson_checks.md#blue-cube-transition-preview)에서 파란 큐브 한 개의 보드 위 → 파지 추정 → 보드 가까이 해제 후 위치 추정을 이어 붙였다. 움직이는 동안 그리퍼 각도가 임시 범위를 한 번 지나가는 것과 안정된 파지 각도를 구분하고, 공중 해제·빈 집게 각도·관측 끊김을 차단한다. 관측 생성만 바꿨고 26D/6D 서명, 학습된 행동 출처와 6B 송신 요건은 유지한다. 관절 FK의 15 cm 기준 및 파지·해제 조건의 실물 오차는 미확정이다.

15 cm 파지 실측의 저장 사본과 보드·해제 구간 모의 입력을 합친 리플레이에서 B-R3와 미리보기 목표까지 확인했다. Z는 보드 0.007650 m → 들린 기록 0.145150 m → 해제 후 보드 0.007650 m로 전환됐다. 모델은 5개 유효 프레임 모두 관절 목표 미리보기를 승인했다. 파지 확인·해제 후 안정 대기 2프레임은 차단됐다. 모터 송신은 0회다. 로그는 WSL `runs/c_lab/cube-pose-transition-replay-1796806136796883848.json`에 보관했다. 단일 실물 회차의 자동 전환 및 픽앤플레이스는 미검증이다.


### 실습실 Jetson 탑뷰 180° 방향 보정

`TERM_PROJECT.pdf` 3쪽 Advanced 그림은 로봇 베이스를 아래에 놓고 +X를 원점에서 빨간 점으로 향하게, +Y를 화면 왼쪽으로 표시한다. 12/9 실습실 `/top_cam`에서는 베이스가 위에, 검정 바구니가 오른쪽에 보인다. 따라서 현재 영상은 설명서 그림과 180° 회전돼 있다. WSL의 `--rotate-board-camera-180`은 보드 투영 XY를 `(x,y) → (0.540−x, −y)`로 변환한다. 기존 Jetson 발행기·원본 캡처·직접 보고된 중심 XYZ는 건드리지 않는다. 기존 검출기의 yaw는 90° 대칭 표현이라 180° 회전으로 값이 바뀌지 않는다. 26D/6D 형식과 B-R3 가중치는 그대로이며, 독립 다점 XY 및 공중 관측 오차로 정책 영향을 확인해야 한다.

큐브가 보드에 닿은 실측 파지 기록에서 카메라와 FK의 XY 차이 중앙값은 161.1 mm → 13.1 mm였다. 모터 송신 없는 재생에서 열린 집게의 초기 조건은 모의 입력, 이후 관절·카메라 쌍은 실물 기록을 사용했다. 보정 전 `on_board`에 머물렀고 보정 후 `held`로 전환됐다. 실시간 현장 반복과 목표 영역 보정은 별도 확인 항목이다.


### 6B 파란 큐브 관측 전환의 제어 경로 연결

현장 개발 시험의 명시적 `--blue-cube-transition-trial` 옵션에서 6A-2 추정값을 B-R3 입력으로 사용한다. 카메라 외에는 새로운 행동 제어 규칙을 넣지 않았다. 전환 대기에는 팔 관절을 마지막 발행 위치에서 유지하고 이전 정책 그리퍼 목표만 유지한다. 지속되는 전환 대기는 1초, 센서 또는 목표 유실은 250 ms에서 차단한다. Advanced 시작 영역을 송신 시작 전에 확인한다. 26D/6D와 모델은 기존과 동일하며, 실제 파지 유지·해제 판정·오차의 정책 영향은 미확정이다.

ROS 격리 도메인 216에서 저장한 상승 자세 및 모의 관측 단계로 시리얼 없는 모의 서보 시험을 실행했다. 보드 12건, 파지 17건, 해제 후 6건으로 총 35개 목표를 전달했다. 전환 대기 동안 팔 유지와 카메라 발행 중단 이후 송신·드라이버 차단을 확인했다. 단계별 관측을 모의로 넣은 시험이므로 정책의 실물 픽앤플레이스 성공을 뜻하지 않는다. 로그는 `runs/c_lab/6b-transition-mock-servo-1796808197729136171.jsonl`에 있다. 실제 하드웨어 적용 전 필요한 조건과 사용법은 [6B](C_jetson_checks.md#guarded-policy-trial)에 있다.


### 2026-12-09 첫 6B 개발 실물 시험과 보완

기존 B-R3 PPO actor가 시작 영역의 파란 큐브를 향해 실제 관절 목표를 보냈다. 사용자가 올린 WSL 로그는 `on_board`에서 wrist_flex 목표 1.658060 rad를 보낸 직후 `waiting for joint and camera observations`로 송신을 중단했다. 중단 후 WSL에서 새 목표 0건과 Jetson 준비 false를 확인했다. 큐브는 시작 영역에 남았고 완전 파지·상승·놓기는 확인되지 않았다. 중단 후 수신 로그는 `runs/c_lab/6b-first-field-stop-1796809737087712576.json`이다. 공식 평가와 별개인 개발 시험이다.

이전에는 수신 공백 첫 프레임에서 송신기가 영구 중단했다. 수정 후에는 일단 실제 발행 위치 유지 요청을 보낸다. 유실 중 목표 유효 시간을 연장하지 않으며 기존 250 ms 조건 안에서만 재개한다. 설치 wrist_flex 상한 1.658060 rad를 가장 가까운 서보 눈금으로 옮기면 1.658233 rad라는 중단 후 실측값이 나온다. 새 코드는 범위를 유지하면서 바깥으로 반올림되는 목표를 바로 안쪽의 엔코더 눈금으로 보낸다. 학습 정책과 관절 한계 수치는 그대로다.

모의 서보 ROS 재시험에서 순간 미검출 시 모든 관절 유지, 입력 복구 후 정책 재개, 장기 단절 시 정지했다. 로그는 `runs/c_lab/6b-transition-mock-servo-1796809910392855693.jsonl`이다. 수정본의 실물 재실행과 전체 수행은 미검증이다.


<a id="field-start-ik-20261209"></a>

### 6B 재실행 전 첫 IK 확인

재시작 중 카메라의 파란 큐브 위치는 약 (304, 24) mm로 Advanced 시작 범위 안이었고 Jetson 준비 신호도 true였다. 그런데 `runs/c_lab/6b-no-motion-1796810544890935838.json`의 초기 관절값을 B-R3와 bounded IK로 재생하니 `bounded_ik_rejected`가 나왔다. `shoulder_lift`가 약 −1.72 rad인 자세에서 모든 후보가 그 관절 하한에 걸렸다. 가장 작은 동작 후보의 손끝 오차는 약 4.71 mm였고, 현재 bounded IK 허용 기준은 3 mm다. 이후 `shoulder_lift`가 약 −0.84 rad로 바뀐 검사에서도 실시간 관측 12건 모두 첫 IK에서 거부됐다. 관절이 각각 범위 안이라는 검사와 첫 정책 행동의 IK 승인은 별개다.

참고할 실제 송신 전 자세는 아래와 같다. 기준 자료는 첫 실물 시험 직전의 읽기 전용 관절 확인이며, 같은 큐브 위치의 저장 관측에 이 값을 넣었을 때 첫 IK가 승인됐다. 이 표는 시작 자세를 비교하는 용도이며 전체 관절 이동을 명령하는 입력값이 아니다. 큐브가 작업면에 놓여 있고 그리퍼가 비어 있으며 접촉이 없는 과제 시작 조건을 먼저 확인한다.

| 관절 순서 | 첫 실물 시험 직전 실측 [rad] |
| --- | ---: |
| shoulder_pan | −0.041417 |
| shoulder_lift | −1.116738 |
| elbow_flex | 1.207243 |
| wrist_flex | 0.883573 |
| wrist_roll | −1.494097 |
| gripper | 0.728641 |

같은 WSL에서 6A-2를 실행해 `cube_pose_phase: on_board`, `joint_target_preview.accepted: true`, `motor_commands_sent: false`를 확인한다. 그 확인으로 첫 목표가 현재 자세에서 계산됨을 알 수 있다. 이후 별도 짧은 실물 시험에서 추종 및 정지 동작을 확인하고, 전체 시도에서는 도달 단계와 중단 사유를 C-R8에 갱신한다.


### 6B 시작 자세 IK 재시도

기존 IK는 야코비안으로 구한 관절 변화량을 먼저 계산한 뒤 한계에 맞춰 잘랐다. 한계에 걸린 관절과 나머지 관절의 결합을 반영하지 못하면 같은 정책 목표를 더 정확하게 맞출 수 있어도 거부할 수 있다. WSL 하드웨어 경로는 기존 풀이가 승인한 명령을 그대로 사용하고, 거부된 경우만 각 관절의 가능한 변화 범위 안에서 다시 푼다. 기존 이동 축소 단계, 0.18 rad 팔 관절 변화 한도, 모델·드라이버 관절 한계 및 FK 3 mm 기준은 유지한다. 학습 환경, B-R3 가중치와 26D/6D 서명은 변경하지 않았다. 이 변경으로 기존에 막혔던 입력에 새로운 유효 명령이 나올 수 있으므로 실물 추종은 별도로 확인한다.

WSL에서 B-R3를 사용한 모터 송신 없는 재생 결과. 두 번째 행은 이후 읽은 실제 관절값을 첫 사례의 저장 카메라 관측과 조합한 입력이다. 두 결과 모두 소프트웨어 확인이며 숨은 장애물과 실측 손끝 위치는 확인하지 않았다.

| 입력 자세 | 기존 FK 오차 | 재시도 FK 오차 | 재시도 결과 |
| --- | ---: | ---: | --- |
| `shoulder_lift` 약 −1.72 rad | 4.714 mm | 2.990 mm | 승인, 이동 배율 0.25 |
| `shoulder_lift` 약 −0.84 rad | 6.756 mm | 1.012 mm | 승인, 이동 배율 0.125 |

<a id="jetson-only-20261209"></a>

### 2026-12-09 Jetson 단독 실물 센서·정책 시험

Jetson `soda-desktop`의 원본은 프로젝트 아래 `runs/c_lab/jetson-readonly-20261209T103510Z-eR4tUy/`에 있다. 아래에서 파일명만 표기한 것은 이 폴더 기준이다. 실행 기준 커밋은 `fdda272174a1e1ebfb738bc3d458363665dd2641`이다. 6B 한 건 제한 추가 후 사용한 송신기 SHA256은 `5c6fa5468210af43ecb10785d3ff90eff824f45d8053799d6d134cedee9ca7d2`다.

| C-R2·C-R3 확인 항목 | Jetson에서 확인한 값 |
| --- | --- |
| 학습 완료 YOLO pose 모델 | `~/week7/week07_vision_control/models/vision_pose_best.pt`, SHA256 `88f11e4cb30dbcc50438d5c653a9cb68ec6549c036ec1481f6b4caa7618cf4f8`. 학습 결과 `~/week7/runs/week7_pose/weights/best.pt`와 해시 일치. |
| 계약·추론 설정 | 모델 옆 `vision_pose_best.vision.json` SHA256 `230147dcbbadfb83aa77980c049881607c2b1f2bf5a97b9c26e870af85ff62fd`. ID 0 파란 cube1, 1 노란 cube2, 2 tip. 큐브는 bbox 중심, tip은 키포인트 한 개. `config/vision.yaml` SHA256 `f50899fbb9fb59aab58e99d7d0c3b583e008812922c91cbeb6de34f6e624aec1`. confidence·keypoint confidence 0.35, IoU 0.45, GPU 0. |
| 실시간 검출 | 7주차 `.venv`, Ultralytics 8.3.253, CUDA Orin. [2번 검출기](C_jetson_checks.md) 명령으로 실제 `/top_cam` 입력 231장 수신. 서로 다른 촬영 시각의 보드 출력 40건 중 파란 큐브 유효 32건, 노란 큐브 0건. 보드 출력에는 검출 유효시간도 적용된다. 실제 영상 두 장을 같은 모델로 재추론해 파란 큐브 신뢰도 0.91648·0.89204, tip 0.66801·0.81604, 노란 큐브 미검출. `field.json`, `yolo-replay.json`, `live_input.png`, `recheck_input.png`. |
| 저장 검증 영상 | `~/week7/datasets/week7/images/val/` 10장. 클래스 3종이 라벨에 있는 영상에서 각 클래스가 9장씩 검출됐다. 누락된 파일은 cube1 `063001_052845992`, cube2 `062713_624543380`, tip `062341_980577178`. 파일별 SHA256·bbox·점·신뢰도는 `yolo-replay.json`에 있다. 수치는 클래스 출현 건수다. |
| 설치 드라이버 | `week09_mujoco_ros` 0.0.0, `arm_io.py` SHA256 `c816e5bd915e7bfda140cf0eb1cab82b00882ca81837daef6bff8e015e4ab97c`. 설치 `config/joints.yaml` SHA256 `1231c0d9cf3fb5463edbeab2017c4657ac4e8e6dc6d736cf43811cec7f661958`. 7주차 패키지는 4.0.0. 도메인 6·Fast DDS에서 실행. |

**C-R5 관절 재측정.** 드라이버 시작 전 STS3215 위치와 토크 레지스터를 직접 읽었다. `shoulder_lift`는 854 tick(−1.831573 rad)에서 1210 tick(−1.285476 rad)으로 바뀌었다. 설치 범위는 [−1.74533, +1.74533] rad다. 두 번째에 여섯 축 모두 설치 범위 안, 토크 레지스터 모두 0이었다. `encoders-1796812866201931081.json`에 전체 읽기 시각·여섯 각도·각 축 범위가 있다.

**C-R6 단독 추론.** 팀 B-R3 전달 ZIP·내부 정책 해시와 bounded 서명을 코드에서 대조했다. Jetson 프로젝트 `.venv`는 NVIDIA torch 2.4.0a0+3bcc3cddb5.nv24.07을 재사용하며 SB3 2.8.0, Gymnasium 1.2.3, MuJoCo 3.11.0을 쓴다. PC의 SB3 2.9.2는 torch 2.8 이상을 요구한다. 같은 합성 입력에서 행동 6개가 기존 PC 기록과 소수점 넷째 자리까지 일치했고, FK 오차는 3.39×10⁻⁸ m였다. 정책 재학습이나 26D/6D 변경은 없었다.

실시간 점검은 실제 도메인 6의 YOLO 보드 출력과 같은 Jetson에서 읽은 관절값을 로컬 전용 도메인 47로 전달해 6A-2 송신 없는 미리보기를 실행했다. `on_board` 상태에서 35건 승인, 첫 큐브 추정 중심 (295.77, 32.26, 7.65) mm, 첫 IK 배율 0.5였다. Z는 보드에 놓인 25 mm 큐브의 모델 기반 높이다. 로컬 수신에서 카메라·관절 전달을 각각 1초 보류했을 때 각 timestamp 만료가 기록됐고 전달 재개 후 미리보기가 돌아왔다. `live-preview.jsonl`, `live-sensors.jsonl`, `live-network.json`. 별도의 로컬 도메인 48에서 `--single-target` 송신기를 모의 수신기에 연결한 결과 첫 목표 후 34회 입력을 더 제공해도 실제 수신 메시지는 총 한 건이었다. `mock-single-target.json`.

**C-R8 실물 준비 결과.** 보호 드라이버 시작 직전 여섯 서보의 phase·동작 모드·토크 레지스터는 모두 0이었다. 첫 송신 대기는 `guarded Jetson driver not armed or readiness expired`에서 종료했다. 이 구간은 토크 ON 호출이 실행되기 전 차단돼 실물 정책 목표 0건이었다. 송신기 종료 후 실제 관절 토픽의 `shoulder_lift`는 −1.277806 rad, 준비 신호는 false, 두 목표 토픽의 발행자 수는 각각 0이었다. `driver-preflight.json`, `actual-sender.jsonl`, `actual-driver.log`, `no-pending-command.json`, `actual-bag/`. 단일 목표 옵션은 송신 횟수만 제한하며 기존 26D/6D·IK·관절 한계·수신기 만료 조건과 B-R3 가중치를 사용한다.

종료한 bag의 메타데이터와 SQLite를 대조했다. 실제 관절 메시지 11,179건, 보드 관측 10,602건, 준비 신호 11,180건, ROS 로그 291건이고 DB 무결성 검사는 `ok`였다. 보호 드라이버·시험용 검출기 종료 후 시리얼에서도 여섯 토크 레지스터가 전부 0, `shoulder_lift`가 −1.277806 rad임을 확인했다. 최종 6축 원본은 `end-state.json`이다.

프로젝트 `.venv`로 Jetson 호스트에서 `python -m unittest discover -s tests -v`를 실행했다. 139개 중 138개 통과, 선택 의존성 PyAV가 필요한 영상 검사 한 개를 건너뛰었다. 원본 로그는 `unit-tests-host.log`다.

<a id="jetson-servo3-20261209"></a>

### 2026-12-09 Jetson 단독 구동 시도와 3번 서보 점검

실행 커밋은 `18bcb7fb6e3226b02a0e37fc7d53ae130c1273eb`이다. 원본은 Jetson 프로젝트의 `runs/c_lab/jetson-motion-20261209T110258Z-hEo867/`에 있다. 이전 회차와 같은 B-R3 ZIP, YOLO 가중치, 설치 YAML과 보호 드라이버를 사용했다.

| 단계 | 실제 결과 | 원본 |
| --- | --- | --- |
| 센서·정책 | 시작 관절 6축 모두 설치 범위 안. `shoulder_lift` −1.277806 rad, 열린 집게 0.590583 rad. 파란 큐브 보드 투영을 180° 보정한 XY는 토크 요청 전 (295.54, 32.62) mm였다. 실물 도메인 6 미리보기 24건 승인, 카메라 시각 만료 2건 차단. | `field.json`, `first-preview.jsonl` |
| 토크·정책 목표 | 처음에는 ROS 발행자 식별 단계에서 서비스 호출 전 중단. 그래프 재확인 후 유일한 전용 송신기·구독자와 신선한 관측으로 `/robot/set_torque` ON을 1회 요청했다. 보호 드라이버가 `servo 3: torque ON 실패`를 반환하고 모든 축의 토크 해제를 실행했다. 송신기는 목표 0건, 수신 드라이버도 승인 0건이었다. | `one-target-result.json`, `single/result.json`, `single/sender.jsonl`, `driver.log` |
| 롤백 후 직접 읽기 | 드라이버 종료 후 시리얼에서 축별로 16회씩 토크·위치·목표·전압·온도·움직임·모드를 읽었다. 672회 읽기에서 통신/서보 상태 오류 0건. 여섯 토크 레지스터가 매번 0이었다. 3번 `elbow_flex`는 현재·목표 모두 2972 tick, 11.8 V, 34°C였다. | `servo-readback.jsonl` |
| 동작 판정 | bag의 준비 신호 3,460건이 모두 false. 서비스 실패 전 0.5초부터 이후 0.85초 사이 관절 메시지 25건에서 여섯 각도가 모두 일정했다. 실물 추종·파지·상승·운반·놓기는 이 회차에서 시작되지 않았다. SQLite 무결성과 메타데이터별 건수를 대조했다. | `trial-bag/`, `bag-summary.json` |

설치본 `hardware_interface.py`는 토크 ON 쓰기의 통신 반환값 `comm` 또는 서보 상태 `error`가 0이 아니면 같은 예외를 발생시킨다. 이 회차의 로그에는 그 두 숫자가 없고, 정지 후 측정한 11.8 V는 활성화 순간의 전압을 보여주지 않는다. 현장에서 팔을 지지한 상태로 모터 전원을 차단하고 3번 배선·커넥터와 기계 간섭을 점검한다. 전원장치 경고와 점검 결과는 원인 판별에 함께 사용한다.

<a id="jetson-retry-20261209"></a>

### 2026-12-09 Jetson 단독 재시도에서 단일 목표 추종과 정지 확인

Jetson 도메인 6에서 보호 드라이버가 B-R3의 목표 1건을 승인했다. 3번 팔꿈치의 토크 활성화가 이번에는 성공했다. 현장 담당자는 전원장치·팔꿈치 배선·간섭 점검과 정지 수단·팔 지지 준비를 확인했다. 손과 마우스가 작업판 밖으로 이동한 영상을 확인한 뒤 Jetson 시험 스크립트가 토크 서비스를 직접 조작했다. 지난 활성화 실패의 원인은 미확정이다.

- 실행 커밋 `f364b504bd4ba213d6e364d5ff49adb3621b0bed`. 원본 폴더는 Jetson의 `runs/c_lab/jetson-retry-20261209T111520Z-ck3cR1/`다. B-R3 전달 ZIP SHA256은 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`다. 보호 드라이버의 기존 활성화 호출과 롤백을 그대로 사용하고, 실패 시 반환 코드만 남기는 래퍼를 이 회차에서 실행했다.
- C-R2 초기 탐지는 7주차 GPU YOLO의 `models/vision_pose_best.pt`, SHA256 `88f11e4cb30dbcc50438d5c653a9cb68ec6549c036ec1481f6b4caa7618cf4f8`를 사용했다. 클래스는 0 파란 큐브, 1 노란 큐브, 2 손끝이며 탐지 임계값은 0.35였다. `field.json`에 실행 명령·설정·메타데이터 해시·관측을, `live_input.png`에 대응 영상을 보관했다. 초기 40개 촬영 시각 중 파란 큐브를 32개에서 검출했다.
- 실물 센서를 쓴 무송신 미리보기 67건이 승인됐고, 카메라 시각 만료 4건이 차단됐다. 작업판 영상을 확인하는 첫 준비 시도는 최종 관측·그래프 재검사에서 토크 요청 전에 멈췄다. 새 관측으로 재검사한 뒤 토크 ON을 한 번 요청했다. 요청 직전 큐브 XY는 (273.63, 34.90) mm였다. `first-preview.jsonl`, `single/result.json`, `single-with-fresh-observations/result.json`.

| 관절 | 토크 ON 직전 실측(rad) | 정책 목표(rad) | 위치 유지 후 안정 실측(rad) | 토크 OFF 후 실측(rad) |
| --- | ---: | ---: | ---: | ---: |
| shoulder_pan | −0.159534 | −0.187341 | −0.181010 | −0.181010 |
| shoulder_lift | −1.214913 | −1.360217 | −1.306952 | −1.306952 |
| elbow_flex | 1.449612 | 1.494426 | 1.492563 | 1.492563 |
| wrist_flex | 0.984816 | 1.009894 | 0.998621 | 0.998621 |
| wrist_roll | −0.632000 | −0.625575 | −0.632000 | −0.632000 |
| gripper | 0.590583 | 0.593778 | 0.590583 | 0.590583 |

정책 송신 1건과 드라이버 승인 1건을 각각 확인했다. 드라이버의 승인 로그부터 마지막 발행 위치를 유지한다는 로그까지 270.7 ms가 걸렸다. 유지 로그부터 토크 해제까지의 관절 표본 52개에서 어깨 각도의 관측 범위는 0.02454 rad였고, 어깨·팔꿈치의 마지막 변화는 유지 로그로부터 163 ms 뒤 표본에서 관측됐다. 준비 신호는 false → true → false였고, 송신기 종료와 토크 OFF 응답 뒤 시리얼로 여섯 축을 각각 16회 읽었다. 768개 레지스터 읽기의 통신·서보 상태 오류가 0건이었으며 모든 축에서 매번 토크 0, 움직임 0을 확인했다. 원본은 `driver.log`, `single-with-fresh-observations/sender.jsonl`, `after-readback.jsonl`, `bag-summary.json`이다.

토크 OFF 준비 구간의 `trial-bag/`은 녹화 중 DB 조회와 쓰기가 겹쳐 중단됐다. 종료 후 메타데이터를 복구하고 남은 메시지 8,943건을 확인했다. 실제 토크 ON 이전에 새로 시작해 정상 종료한 `motion-bag/`에는 관절 1,082건, 준비 신호 1,082건, 보드 관측 1,271건, ROS 로그 52건이 있다. 두 bag 모두 SQLite 무결성 검사와 토픽별 메타데이터 건수 대조를 통과했다.

시험 노드를 종료한 후 두 목표 토픽의 발행자·구독자는 모두 0개였고, `/dev/ttyACM0` 사용 프로세스도 없었다. 기존 `/top_cam` 발행기는 동작 중이었다. `endpoints-after.json`. 프로젝트 `.venv`의 Jetson 호스트 단위 검사는 139개 중 138개 통과했고 선택 의존성 PyAV가 필요한 영상 검사 1개를 건너뛰었다. `unit-tests-host.log`.

현장 답변으로 작업판 윗면의 `base_link` 기준 높이 실측이 없음을 확인했다. 설치된 `vision.yaml`에도 그 높이가 없고 카메라 원본 `z_m`은 null이다. 이번에 사용한 판 위 큐브 중심 Z +7.65 mm는 모델 추정값이다. 파지·상승·운반·놓기·2초 유지는 미검증으로 남겼다. [작업판과 25 mm 큐브의 기준 높이 측정](C_jetson_checks.md#cube-reference)

<a id="jetson-elbow-stroke-20261209"></a>

### 2026-12-09 빈 집게 상태에서 팔꿈치 실제 구동

실행 커밋은 `24b93cc`, Jetson 원본은 `runs/c_lab/jetson-pick-place-20261209T112923Z-Fn938A/`다. 현장 담당자가 집게에 걸림이 없고 위쪽 공간과 정지 수단이 확보됐다고 확인했다. 빈 집게에서 팔꿈치 한 축만 상승 방향으로 움직이도록 시험 명령을 보냈다. 보호 드라이버의 관절 한계·속도 제한·250 ms 송신 만료를 적용했고 ROS 입력 이름을 `/project/manual_test_joint_targets`로 지정했다. 이번 실물 시험의 명령은 작업자가 지정한 관절 시험 동작이다.

| 실물 측정 항목 | 결과 |
| --- | --- |
| 3번 팔꿈치 시작 → 목표 → 최종 엔코더 | 3021 → 2989 → 3009 tick. 목표 변화 −2.8125°, 실제 변화 −1.0547°. |
| 도달과 종료 | 동일 목표를 22회 송수신했다. 1.8초 이내에 허용 오차 0.010 rad에 들어오지 않아 복귀 명령을 보내기 전 종료했다. 서보의 저장 목표와 최종 위치 차이는 20 tick이었다. |
| 토크 해제 후 직접 읽기 | 축별 16회 모두 토크 0, 움직임 0. 3번 최종 위치는 16회 모두 3009 tick이었다. `operator-trace.jsonl`, `direct-test-driver.log`, `operator-result.json`, `stroke-end/after-readback.jsonl`. |

실물 구동 준비에 사용한 7주차 GPU YOLO 모델은 `vision_pose_best.pt`(SHA256 `88f11e4cb30dbcc50438d5c653a9cb68ec6549c036ec1481f6b4caa7618cf4f8`)다. 클래스 0 파란 큐브, 1 노란 큐브, 2 손끝이며 임계값은 0.35다. `field.json`에 실제 실행 경로·설정·메타데이터 해시·관측을 보관했다. 40개 촬영 시각 중 29개에서 파란 큐브를 검출했다. 관절과 20.7 ms 차이인 프레임에서 보정한 파란 큐브 XY는 (273.31, 35.02) mm, 카메라 Z는 null이었다.

**파지·운반 가능성의 시뮬레이션 비교.** 같은 큐브 XY·yaw와 B-R3 학습 정책으로 두 판 높이를 비교했다. 현장의 “약 0 mm”에는 실측 근거가 없어 가정으로만 썼다. 출발 관절 외에 물체의 움직임과 접촉은 MuJoCo에서 계산했다. 이 결과로 실물 큐브 이동이나 파지 성공을 판정하지 않았다.

| 시뮬레이션 출발 관절 | 판 윗면 −4.85 mm(기존 모델) | 판 윗면 0 mm(현장 추정) |
| --- | --- | --- |
| 이번 실측 관절값 | 0.30초 뒤 시뮬레이션 어깨값 −1.745477 rad가 설치 하한 −1.745330 rad를 넘어 다음 목표 검사를 중단했다. | 초기 `fixed_jaw_collision_01`과 판이 모델상 3.53 mm 겹쳐 진행을 중단했다. |
| 수업 시뮬레이터 기본 시작 자세 | 파지·상승·이동·놓기와 2초 유지까지 시뮬레이션 시간 8.108초에 완료했다. | 파지·상승 뒤 2.688초에 목표 밖으로 떨어졌다. |

비교 원본은 `checked-*/result.json`과 `simulation-reset-*/result.json`에 있다. 이번 회차의 실물 큐브 파지·상승·운반·놓기는 미실시다.

<a id="arm-lite-retry-20261209"></a>

### 2026-12-09 ARM-lite에서 B-R3 student로 파란 큐브에 접근

한백전자는 PhysicAI Arm 제품군의 6축 리더·팔로워, ROS 2, 카메라 기반 파지 실습을 설명한다. 사용설명서에는 팔 하나당 서보 6개와 체스판형 아크릴 작업판이 나온다. 이 현장의 Lite 표기는 수업 CAD 파일 `PhysicAI-ARM-Lite-260303.stl`에서 확인했다. Jetson 9주차 설치 설정은 STS3215 팔 관절 5개와 집게 1개, 4096 tick/회전, 1 Mbps, 제어 30 Hz·관절 발행 20 Hz다. [제조사 제품 설명](https://hanback.com/ko/archives/16570) · [사용설명서](https://physicai-arm.readthedocs.io/en/latest/1.%20Overview/) · [수업 모델](../../starter/week12/models/physicai_arm.xml)

현장 사용자가 알려준 작업판 윗면은 `base_link` 기준 0 mm다. 판 위 25 mm 큐브의 중심을 기존 모델 추정 +7.65 mm에서 +12.5 mm로 바로잡았다. YOLO의 탑뷰 XY에는 180° 보정을 적용했고, 카메라 원본 Z는 null이다. `runs/c_lab/arm-lite-retry-20261209T114936Z-b41f5M/ready/field.json`에서 서로 다른 영상 시각 40개 중 23개에 파란 큐브 검출이 있다. 판 위 기준 변경은 관측의 입력값에 반영했다. 정책 재학습은 수행하지 않았고 26D/6D 서명과 가중치는 기존 B-R3과 같다.

실물 구동 원본은 Jetson의 `runs/c_lab/student-verified-hold-20261209T121455Z-t1Bzci/`에 있다. `launch.json`은 실제 YOLO 모델·설정 경로와 드라이버 명령을 담고 있다. 7주차 GPU YOLO pose의 `vision_pose_best.pt` SHA256은 `88f11e4cb30dbcc50438d5c653a9cb68ec6549c036ec1481f6b4caa7618cf4f8`이다. 메타데이터 SHA256은 `230147dcbbadfb83aa77980c049881607c2b1f2bf5a97b9c26e870af85ff62fd`, `vision.yaml` SHA256은 `f50899fbb9fb59aab58e99d7d0c3b583e008812922c91cbeb6de34f6e624aec1`이다. 클래스 0은 파란 큐브, 1은 노란 큐브, 2는 손끝이다. 검출 및 키포인트 신뢰도 0.35, IoU 0.45, GPU 0을 사용했다. `frames/`와 `boards.jsonl`을 촬영 시각으로 대조할 수 있다.

| 실물 시험 항목 | 측정 결과 |
| --- | --- |
| 제어 주체 | B-R3 PPO student ZIP SHA256 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`, 내부 정책 SHA256 `255dfe9d53c199e08fe25bb63753f2f72297ca083b9ce40fb2aca990d5830393`. 송신 14건 모두 `learned_actor`, 수동 목표 발행자 0개. `motion/sender.jsonl`, `motion/result.json`. |
| 시작 관측과 경로 | 토크 ON 직전 파란 큐브 XY (272.73, 34.63) mm. 설치 속도 제한과 모델 집게 형상으로 매 목표의 이동 중 판 간격을 검사했다. 첫 목표의 계산 최솟값은 73.19 mm. `checked_student.py`, `student-and-clearance.jsonl`. |
| 실제 이동 | 첫 목표 수신부터 마지막 목표 수신까지 0.968초, 첫 목표부터 위치 유지까지 1.218초. 안정 시점 엔코더 변화는 어깨 회전 +1.23°, 어깨 굽힘 +22.06°, 팔꿈치 −12.83°, 손목 굽힘 +11.16°, 손목 회전 +15.73°, 집게 −10.20°. |
| 종료·영상 | 촬영 시각 만료로 접근 중 정지. 14건 모두 `on_board`였고 파지·상승·운반·놓기는 미완료다. 현장 받침 확인 후 토크 해제. `after-readback.jsonl`의 768개 레지스터 읽기에서 오류 0건, 6축 각각 16회 토크 0과 움직임 0. 상단 카메라 H.264 원본 구간 `student-motion.mp4`는 640×480, 3.7초다. `clip-sources.json`에 사용한 프레임 시각이 있다. |

구동 준비 중 기존 목표 쓰기가 4번 손목에서 한 차례 실패했다. 별도 계측 회차에서는 현재 자세 목표를 쓴 뒤 명시적 토크 ON 전 1번 축에서 토크 1을 읽어 전 축을 해제했다. 이후 정지 상태에서 여섯 축의 저장 목표와 현재 위치가 16회 연속 정확히 일치했다. 이번 실물 구동에서는 `python3 -m edl_hardware.preloaded_hold`로 그 값을 다시 검증하고 토크를 켰다. 이 경로는 시작 시 목표를 쓰지 않으며 위치·속도·가속도·모드·토크·정지 상태가 맞아야 한다. 종료 후 팔꿈치는 저장 2886 tick, 실제 2974 tick이었다. 준비 실패의 장비 내부 원인은 미확정이다. 원본은 `runs/c_lab/student-arm-lite-20261209T120455Z-arXauY/`와 `runs/c_lab/student-wrist-retry-20261209T121050Z-ZwDL0l/`에 있다.

<a id="arm-lite-live-camera"></a>

### 카메라 지연 수정 후 같은 student로 실물 재실행

수정 전 검출기는 영상 하나의 YOLO 추론이 끝나야 다음 DDS 영상을 읽었고, 보드 관측은 50 ms 타이머에서 발행했다. 수정본은 카메라 수신을 별도 콜백으로 옮기고 추론을 기다리는 영상은 최신 1장만 보관한다. 추론 직후 원본 촬영 시각으로 결과를 발행한다. 입력이 끊기면 타이머가 기존 만료 규칙을 적용한다. 같은 YOLO 가중치·임계값과 B-R3 student를 사용했다.

| 같은 Jetson에서 student 추론·영상 녹화를 동시 실행한 45초 | 기존 | 최종 수정본 |
| --- | ---: | ---: |
| 영상 발행 시각부터 추론 시작까지 p95 | 145.10 ms | 55.37 ms |
| 촬영 시각이 다른 첫 보드 결과 수신 건수 | 700 | 609 |
| 영상 발행부터 보드 수신까지 p95 / 최대 | 212.45 / 364.74 ms | 124.61 / 164.49 ms |
| 도착 시 이미 250 ms를 넘은 결과 | 19 | 0 |
| 다음 결과가 올 때 직전 영상의 나이가 250 ms를 넘은 구간 | 66 | 6 |

원본은 `runs/c_lab/arm-lite-camera-20261209T8VHVib/comparison.json`과 각 회차의 `detector-stages.jsonl`, `boards.jsonl`이다. 비교 시작은 첫 student 경로 계산 2초 후로 고정했다. 시각 기준은 수업 카메라 노드가 영상 발행 직전에 기록한 ROS stamp다. 실제 센서 노출 시작 시각은 계측하지 않았다.

실물 재실행 원본은 `runs/c_lab/student-camera-live-20261209TEJhUUI/`다. 첫 기동에서 2번 어깨 서보의 토크 응답 패킷 오류로 전 축을 해제했다. 다음 기동에서 원래의 출력 제한값을 저장하고 STS3215 휘발성 출력 제한을 0으로 확인한 상태에서 실측 위치를 목표로 준비했다. 토크 OFF를 확인한 뒤 기존 제한값을 복원하고, 목표와 실제 위치가 맞는 여섯 축에서 토크 ON을 확인했다. 팔 5축의 원래 제한은 각각 1000, 집게는 500이었다. `driver.log`에 시작 위치·제한·응답이 있다. [FEETECH STS 레지스터 정의](https://ftservo.github.io/ftservo-wiki/reference/parameter/memory-sts/)

큐브 시작 XY는 (300.04, 8.56) mm였다. `motion-retry/sender.jsonl`의 student 목표 12건 모두 실제 드라이버가 받았다. 첫 목표부터 위치 유지까지 0.967초였다. 엔코더 변화는 어깨 회전 +6.86°, 어깨 굽힘 +12.57°, 팔꿈치 −9.93°, 손목 굽힘 +15.38°, 손목 회전 −1.32°였다. 집게 각도는 0.600 rad를 유지했다. 마지막 목표 뒤 41 ms와 171 ms에 받은 영상의 YOLO 박스에는 yaw가 없었고 이후 두 영상에서 파란 큐브 검출도 사라졌다. 네 결과의 수신 나이는 64~84 ms였다. 상단 영상에는 집게가 큐브를 가리는 장면이 남아 있다. 전체 파지·상승·운반·놓기는 미완료다.

현장 받침 확인 후 토크를 해제했다. `after-readback.jsonl`에는 각 축 16회씩 864개 레지스터 읽기가 있으며 오류 0건, 모든 축에서 토크 0·움직임 0과 원래 출력 제한값을 확인했다. 실제 상단 영상은 `student-motion.mp4`(640×480, 3.4초)와 `student-motion.gif`, 원본 시각 목록은 `clip-sources.json`, 관절값은 `motion-retry/result.json`에 있다.

<a id="arm-lite-horizontal-wrist"></a>

### 현장 요청으로 집게를 상단 영상의 좌우 방향으로 정렬

Jetson의 `runs/c_lab/wrist-horizontal-20261209TCZKOl7/`에 `horizontal-before.jpg`, 토크 해제 뒤의 `horizontal-after.jpg`, 마지막 회전 구간의 `wrist-horizontal.mp4`(4.3초)를 보관했다. 먼저 손목 굽힘과 회전을 조정한 뒤 상단 영상에서 잔여 기울기를 보고 회전축을 조정했다. 마지막 회전 목표는 1.700 rad였고 토크 해제 후 회전은 1.691981 rad(+96.94°), 굽힘은 −1.618350 rad(−92.72°)였다. 좌우 정렬은 상단 영상에서 판단했다. 이 각도는 서보 엔코더값이며 영상 각도 측정값은 아니다.

요청자가 정한 수동 동작을 `/project/manual_test_joint_targets`로 실행했다. 첫 굽힘 목표와 실측 사이에는 0.026 rad 차이가 남았다. 두 번째 구동의 최종 위치 유지와 토크 해제는 `settled-result.json`에 기록했고, 이후 여섯 축에서 각각 16회 토크 0과 움직임 0을 읽었다. 이 회차는 C-L2 손목 조작 기록이다. 위의 B-R3 student 큐브 시험 성적에는 포함하지 않았다.

<a id="arm-lite-term-final"></a>

### 수평 정렬 후 B-R3 student의 세 번째 실물 큐브 시험

상단 화면에서 집게를 좌우로 맞춘 자세에서 같은 B-R3 PPO student를 실행했다. 첫 송신에 사용한 파란 큐브 중심은 `base_link` 기준 (305.91, −2.79, +12.50) mm였다. 최초 검출에는 7주차 YOLO 가중치 `vision_pose_best.pt`를 사용했다. 위치·손목·집게 명령은 모두 student가 선택했다. [YOLO 가중치와 클래스](#jetson-only-20261209) · [student 가중치와 인터페이스](#arm-lite-retry-20261209)

| 항목 | 실측 결과 |
| --- | --- |
| 송신과 실제 수신 | 송신기의 `target_sent` 20건과 실물 드라이버의 수신 20건이 일치했다. 전부 `learned_actor`였고 큐브 상태는 20건 모두 `on_board`였다. 첫 목표부터 마지막 목표까지 1.951초, 첫 목표부터 위치 유지까지 2.227초였다. |
| 관절 움직임 | 첫 목표 직전부터 위치 유지 0.5초 뒤까지 엔코더 변화는 어깨 회전 +2.64°, 어깨 굽힘 −5.89°, 팔꿈치 +16.52°, 손목 굽힘 +4.48°, 손목 회전 −8.70°, 집게 −0.62°였다. 파지·상승·운반·놓기는 완료하지 못했다. |
| 정지 원인 | 마지막 목표 전후에 기록기가 받은 다섯 관측에는 모두 큐브 XY와 yaw가 있었고, 영상 발행부터 수신까지 82.9–124.9 ms였다. 마지막 목표 수신 52.1 ms 뒤에도 더 최신 관측이 도착했다. 제어기가 진행 중이던 다음 목표 계산을 끝냈을 때 사용한 영상은 265.3 ms가 되어 250 ms 제한을 넘었다. 그 목표는 전송되지 않았고 드라이버는 마지막 수신 275.6 ms 뒤 위치 유지로 전환했다. |
| 실습 종료 | 현장에서 받침이 팔 무게를 지지하고 손을 뺀 뒤 토크를 해제했다. 드라이버 종료 후 각 서보를 16회씩 직접 읽었다. 864개 레지스터 읽기에서 오류 0건, 전 축의 토크와 움직임은 매회 0이었다. 출력 제한값은 시작과 동일하게 팔 5축 각각 1000, 집게 500이었다. 근거는 `motion/result.json`과 `after-readback.jsonl`이다. |

두 영상은 Jetson 상단 카메라 원본에서 팔과 큐브가 보이는 부분을 잘라낸 것이다. [집게가 큐브를 가리는 두 번째 회차 · 2.5초](media/arm-lite-20261209/cube-approach.gif) · [손목 정렬 뒤 다시 움직이는 세 번째 회차 · 3.8초](media/arm-lite-20261209/term-project-retry.gif)

세 번째 회차의 Jetson 원본은 `runs/c_lab/term-project-student-nz61cius/`에 있다. `motion/sender.jsonl`과 `driver.log`는 송수신, `student-and-clearance.jsonl`은 계산 완료 시각과 입력 영상 시각, `boards.jsonl`과 `joints.jsonl`은 독립 수신 기록이다. `published-clip-sources.json`에 공개 영상의 원본 프레임 시각을 보관했다.

### 2026-12-18 · Soda 작업판과 옆파지 관측 보정

보정본은 Jetson의 `~/edl_approach02/calibrated/`에 별도로 둔다. 기존 카메라와 검출기의 ROS 출력은 유지하고 보정본의 `side.sh`가 `preview`, `step`, `run`에서만 `--approach02-calibration`을 적용한다. 감지기에서 같은 보정을 중복 적용하지 않는다. 정책과 YOLO 파일, 26차원 입력 및 6차원 행동 형식, IK, 목표 (390, 0) mm, 집게 열림 기준 0.50 rad, 토크 제어 및 30초 제한은 유지한다. 정책 재학습은 하지 않았다.

**판 위 좌표.** 로봇이 영상 위쪽에 있는 640×480 배치, 빨간 기준점 (270, 0) mm, 격자 간격 60 mm를 전제로 한다. 기존 180° 변환 뒤 X가 270, 330, 390 mm이고 Y가 −60, 0, 60 mm인 교차점에서 가려진 빨간 점을 제외한 8곳으로 아핀 변환을 최소제곱 적합했다. 별도 영상 3장의 같은 점에서 XY 오차의 제곱평균제곱근은 약 11.2 mm에서 0.21~0.27 mm로 감소했다. 판의 평면 보정 결과다. YOLO 박스 중심과 큐브 바닥 중심의 차이, 높이에 따른 시차는 남는다. 카메라나 판을 옮기면 다시 측정한다.

**잡은 뒤의 Y.** 4회에서 파지 전 마지막 카메라 Y와 첫 관절 추정 Y의 차이는 +14.8~+27.5 mm였다. 관측 시각이 달라 과거 차이를 상수로 사용하지 않는다. 먼저 기존 좌표와 보정 좌표 모두에서 파지 허용 거리와 높이를 확인한다. 집게 각도 안정 구간에 카메라·관절 시각 차이가 200 ms 이내인 서로 다른 2~5쌍을 모은다. 보정된 카메라 Y에서 기존 FK Y를 뺀 값의 범위가 8 mm 이내이면 중앙값을 고정한다. 절댓값이 40 mm를 넘으면 차단한다. 이 값들은 이 배치에서의 임시 진단 기준이다. 잡은 시점의 기준 Y 방향을 집게 좌표계에 저장하고 현재 회전으로 다시 투영해 Y 성분만 반영한다. 잡은 동안 X와 Z는 기존 FK를 유지하며 놓은 뒤에는 판 보정만 사용한다.

**무송신 확인.** 현장 카메라, 검출기와 관절 상태가 발행 중이고 토크가 꺼진 상태에서 Jetson의 원래 폴더에서 실행한다.

```bash
bash calibrated/side.sh preview
```

`motor_commands_sent=false`, `calibration.profile=soda_approach02_20261218`, 새 촬영 시각과 `cube_center_xyz_m`을 확인한다. 큐브를 기준점에 둔 경우 XY가 약 (0.270, 0) m이어야 한다. 시작 위치가 실제와 다르거나 관측이 중단되면 동작 시험을 진행하지 않는다. Ctrl+C로 종료한다. `bash side.sh preview`는 원본으로 돌아가는 무송신 확인이다. 보정 로그는 `calibrated/runs/side_logs`에서 확인한다.

**진단 범위.** 같은 시작 XY 약 (291.9, 30.8) mm와 9개 각도(0, ±0.2, ±0.4, ±0.6, ±0.75 rad)에서 센서 대신 시뮬레이터 중심으로 파지 시 관측을 모사했다. 기존 FK와 Y 보정의 종료 시 절대 Y 오차 중앙값은 8.78 mm와 5.41 mm, 성공은 각각 5/9와 6/9였다. 이 수치는 하드웨어 정확도와 별개다. 기존 실행의 0.435 rad 목표와 0.50 rad 열림 확인 사이에서 대기한 문제는 이번 좌표 보정 범위 밖이다.

### Soda 카메라와 팔의 평면 좌표 정렬 · 2026-12-18

사용자가 같은 집게 끝을 네 교차점에 맞췄다. 각 자세에서 카메라 3장과 관절 표본 28~29개를 읽었다. 각 묶음에서 6축 값은 변하지 않았고, 각 촬영 시각과 가장 가까운 관절 시각의 차이는 최대 28.8 ms였다. 네 영상에서 보이는 중앙 격자 교차점 21건의 기존 카메라 보정 후 XY RMS는 0.29 mm였다. 한 교차점이 여러 영상에 나타날 수 있다. 이 수치는 판의 인쇄선 확인용이다.

판에 닿은 끝은 영상에서 팔에 가려졌다. 두 끝의 모델 높이와 영상에서 보이는 반대쪽 손가락을 대조해 고정 손가락으로 판단했다. `fixed_jaw_collision_01`에서 최저점보다 0.15 mm 이내에 있는 정점들의 평균을 접촉점으로 근사했다. 모델의 `gripperframe`과 이 접촉점은 서로 다르다. [재현 테스트](../../tests/test_soda_arm_xy.py)에 엔코더 원시 단위로 환산한 여섯 축과 세 점 적합, 별도 검증 절차를 기록했다.

| 위치 | 판 기준 XY (mm) | 정렬 전 접촉점 XY (mm) | 정렬 후 접촉점 XY (mm) | XY 거리 오차 변화 (mm) |
|---|---|---|---|---|
| A 빨간 점 | 270, 0 | 264.66, 13.56 | 272.30, −3.83 | 14.57 → 4.46 |
| B 검정 바구니 쪽 | 330, 60 | 314.10, 88.36 | 330.76, 64.15 | 32.51 → 4.22 |
| C 흰 바구니 쪽 | 330, −60 | 325.98, −35.60 | 326.94, −60.32 | 24.72 → 3.08 |
| D 목표점, 적합에서 제외 | 390, 0 | 376.69, 28.93 | 385.37, −2.69 | 31.85 → 5.35 |

A~C의 최소제곱 평면 강체 변환은 명목 팔 좌표를 −7.23756° 회전한 뒤 (+8.036, +16.068) mm 이동한다. 적합점 RMS는 25.04 → 3.97 mm다. 이 회전은 좌표계 사이의 유효 회전량이므로 서보에 입력하지 않는다. 접촉 추정 Z가 +11.38, +8.47, +8.50, −2.15 mm로 일정하지 않아 Z는 유지했다. 손으로 맞춘 위치 오차와 자세별 처짐이 포함될 수 있다. 팔이나 카메라 또는 판의 설치 상태가 바뀌면 다시 측정한다.

`--soda-arm-xy`는 기존 `--approach02-calibration`과 함께 사용한다. 관측용 순기구학, 파지 중 추정, 역기구학에서 각각 하드웨어 전용 복사본의 어깨부터 같은 변환을 적용한다. 기존 카메라 좌표와 목표점은 유지한다. 보정 전후 모두 파지 거리, Y 편차 및 표본 안정성 조건을 검사하고 실제 파지 때는 남은 Y 차이만 한 번 반영한다. 원본 모델, 서보 영점, 관절 한계, 26D/6D 규격, 학습 가중치와 동작 선택 주체는 그대로다. 정책을 재학습하지 않았다. 실제 파지와 놓기 정확도는 미검증이다.

Jetson에서 기존 카메라, YOLO 및 관절 데이터가 발행 중이고 토크 OFF가 확인된 상태로 무송신 검사를 한다.

```bash
cd ~/edl_approach02/calibrated
bash zero/side.sh preview
```

`status=preview`, `motor_commands_sent=false`, `calibration.arm_xy.profile=soda_arm_xy_20261218`과 `eef_board_xyz_m`를 확인한다. 이 값은 집게 좌표계 원점이다. 위 표는 고정 손가락 끝에 해당한다. 데이터가 없거나 실제와 어긋나면 구동을 보류한다. Ctrl+C로 종료한다. 같은 폴더의 `bash side.sh preview`는 종전 판 보정과 파지 Y 보정만 사용하는 비교 경로다.

## 2026-12-18 — approach02 관절 오차 보정 통합

Jetson의 `~/edl_approach02/calibrated/zero`에서 드라이버 시작 시 보정 모드를 선택한다. 기본 `bash side.sh driver`와 `bash side.sh driver --compensate`는 모두 실험용 중력·관절 마찰 보정을 사용한다. 보정 없이 비교하려면 `bash side.sh driver --baseline`을 사용한다. 보정 모드의 확인 문구는 `driver`다. 이미 실행 중인 드라이버의 모드는 바뀌지 않는다. 드라이버를 중복으로 실행하지 않는다. 장비에서 모드를 바꾸기 전에는 현장 절차에 따라 팔이 지지되고 토크가 실제로 해제된 상태를 확인한다.

`bash side.sh status`에서 `driver_ready`와 별개로 `driver_mode`를 확인한다. 실행 중인 드라이버에 보정 모드 표시가 없으면 `baseline`, 보정 모드가 표시되면 `gravity_friction`이다. 모드 표시는 계산 경로를 뜻하며 토크 상태나 실제 보정 효과를 보증하지 않는다. `bash side.sh preview`는 두 모드 모두에서 `arm_correction` 비교를 계산한다. 각 프레임의 측정 자세에서 해당 IK 목표까지 30 Hz로 이동한다고 가정해 축별 최대 엔코더 눈금 차이와 정지 시 차이를 표시한다. 연속 동작 검증은 포함하지 않는다.

AI 가중치(009bfaf6), 26D/6D 인터페이스, 영점 보정과 기존 토크 명령은 유지된다. 보정 모드에서 유효한 목표가 수신된 후에만 정적 중력 토크, 점성 마찰, 부드럽게 근사한 쿨롱 마찰을 가상 위치 이득으로 나눠 앞 다섯 축 목표에 반영한다. 명목 목표와 보정 후 명령은 각각 속도 제한을 거친다. 집게, 관절 범위, 관측 유실 시 유지, 파지 전환 중 팔 유지와 30초 제한은 그대로다. 한 눈금을 초과하는 보정 후보나 잘못된 입력으로 보정 계산이 실패하면 드라이버가 마지막 명령을 유지하고 새 목표 수신을 차단한다. 이 상태에서도 토크가 켜져 있을 수 있다.

현재 계수는 시뮬레이터 값이다. 219개 목표 재생에서 최대 X는 288.33 mm에서 288.53 mm로 변했고 모든 모드에서 판 접촉이 예측됐다. 실물 처짐과 파지 전 충돌 여유가 확인되지 않아 실물 시험은 보류한다. 25 mm 부족을 해결했다고 볼 수 없다. 보정 드라이버를 시작하지 않고 `bash side.sh check`에서 가짜 통신 장치로 검사할 수 있다.

### Approach02 early close experiment retired, 2026-12-18

Removed the optional distance-based veto and its diagnostic from PC and Jetson. The actor selects gripper actions under the existing driver and safety checks. No model changes. The experimental detector flagged three archived failures and five of 108 simulated approaches, including two successful lifts. No real-motion validation or learned-policy score claimed.
