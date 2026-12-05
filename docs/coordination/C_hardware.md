# C — 실제 관절·카메라·제어 정보

담당: **이효진**. 이 파일 하나를 갱신하고 담당 영역 변경을 검증한 뒤 main에 직접 공유한다. 공통 파일은 A가 취합한다. [공유 방법](README.md).

**아래 표는 현재 설치본·현장 실측을 기록하는 양식이다.** 과거 실습·수업 코드에서 복원한 값은 [수업 규격 근거](../practice/course_contract_evidence.md)를 우선 대조한다. 아래 미확정 표시는 그 과거 근거가 없다는 뜻이 아니라 현재 설치본/실측 결과의 미등록을 뜻한다. 예시나 시뮬레이션 값을 실제 측정 결과로 채우지 않는다. 장비에서 확인한 출력·코드·실행 명령을 해당 행에 추가한다.

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| C-R1 | 수업 코드 사본·C의 관측/추론/명령 연결 코드 | 일부 | C-P1 수업 소스·driver 후보 기록. C-P2 일부: `edl_hardware/vision_gate.py`의 픽셀/검출 유실·stale 입력 게이트와 mock 검사 4개 통과. ROS 수신·26D·추론·명령 변환은 미구현 |
| C-R2 | 검출 가중치·메타데이터·기존 영상 또는 검증된 대체 검출기 | 일부 | `임베실/jetsonVision`에 640×480 JPG 51장, 짝이 맞는 YOLO pose 라벨 51개, `dataset.yaml`, `vision.json` 확보. 학습된 `vision_pose_best.pt`와 그 파일명에 대응하는 `.vision.json`은 현재 작업 폴더에 없음. Jetson/다른 PC의 가중치 보유 여부 미확인 |
| C-R3 | 현장 Jetson 실행본·driver·ROS/카메라 설정 기록 | 미확보 | 실습실에서 현재 설치본·실행/종료 명령·기기 버전·토픽/타입 확인. 비밀번호/토큰 제외 |
| C-R4 | 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 | 미확보 | 픽셀 출력만으로 대체하지 않음. 기준 위치·회전/높이와 비교한 보정값·오차·시각 필요 |
| C-R5 | 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측 | 미확보 | 같은 시계 기준의 관절 기록, 영점/부호 차이, 실제 파지 각도·속도·주기·지연·단절 처리 확인 필요 |
| C-R6 | 실제 관측→정책 추론의 모터 송신 없는 검사 결과 | 미확보 | 선정 모델·관측·IK/제한·미검출/stale 처리를 실제 장비에서 대조하고 사용 커밋/서명 기록 |
| C-R7 | XY 보정·Z/yaw·가림/stale 검사 준비 도구/절차 | 미확보 | C-P3 결과. 코드/파일 형식·합성 또는 기록 데이터 검사·현장 측정 계획 필요. 실측 C-R4와 구분 |
| C-R8 | 제한된 실제 제어·전체 과제 시험 결과 | 미확보 | C-L5 결과. 실제 명령/추종·전체 단계·성공/실패·로그·종료 처리·사용 코드/모델 근거 필요 |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C-P1 | 이전 | [수업 driver 후보·설정과 확보할 파일/실측 항목 정리](../practice/tasks/C.md#c-p1) | 개인 PC/노트북 | A-R2,A-R3 | C-R1 | [x] | 2026-12-05 Windows x64 정적 점검: 로컬 7·9주차 소스/설정 확인, 9주차 `arm_io` 우선 후보와 현장 확인 목록을 아래 기록. Jetson 실측·연결 코드는 미완료 |
| C-P2 | 이전 | [가짜 입력으로 ROS/관측·추론·명령 변환 코드 준비](../practice/tasks/C.md#c-p2) | 개인 PC/노트북; ROS 부분은 WSL/Linux | A-R1,A-R2,A-R4 | C-R1 | [ ] | 미등록 |
| C-P3 | 이전 | [XY 보정·Z/yaw 구성과 가림/stale 검사 절차 준비](../practice/tasks/C.md#c-p3) | 개인 PC/노트북 | A-R2,A-R3,A-R4 | C-R7 | [ ] | 미등록 |
| C-P4 | 이전 | [보유 영상·검출 자료로 오프라인 검출 점검](../practice/tasks/C.md#c-p4) | 개인 PC/노트북; 원격 Jetson 접근은 가능할 때만 | C-R2 | C-R2 | [ ] | 미등록 |
| C-L1 | 현장 | [Jetson 환경·설치본·driver·카메라/토픽 확인](../practice/tasks/C.md#c-l1) | Jetson 1대 + 개인 노트북 터미널 | A-R3 | C-R3 | [ ] | 미등록 |
| C-L2 | 현장 | [관절·시각 수집·수동 파지·속도/단절 처리 실측](../practice/tasks/C.md#c-l2) | Jetson 1대; C가 유일한 모터 조작자 | C-R3 | C-R5 | [ ] | 미등록 |
| C-L3 | 현장 | [카메라 XY 보정·Z/yaw 추정·좌표 오차 검증](../practice/tasks/C.md#c-l3) | Jetson 카메라 + 실습실 PC 또는 노트북 분석 | C-R2,C-R3 | C-R4 | [ ] | 미등록 |
| C-L4 | 현장 | [실제 관측→정책 추론 검사(모터 송신 없음)](../practice/tasks/C.md#c-l4) | Jetson 수집 + 실습실 PC 추론/시각화 | B-R3,C-R1,C-R4,C-R5 | C-R6 | [ ] | 미등록 |
| C-L5 | 현장 | [제한된 실제 명령부터 연결·전체 과제 반복 시험](../practice/tasks/C.md#c-l5) | Jetson 모터 제어 + 실습실 PC 추론/기록 | B-R3,C-R4,C-R5,C-R6 | C-R8 | [ ] | 미등록 |
<!-- TEAM_TASKS_END -->

## 1. 장비와 실행 환경

| 항목 | 실제 값/확인 증거 |
| --- | --- |
| Jetson OS / Python / ROS / JetPack | 미확정 |
| 카메라 종류·연결 장비·드라이버 | 미확정 |
| 모터 장치·수업 workspace/패키지 | 미확정 |
| 관절 Publisher 실행 명령 | 설치본 확인 후 기입. [C 실습](../practice/C.md)의 4주차 절차 참고 |
| 실제 제어 노드 실행·종료 방법 | 미확정 |
| PC↔Jetson 연결 | 실제 주소·ROS 환경 확인 필요. 토큰/비밀번호 제외 |

## 2. 관절

| 항목 | 실제 값/상태 | 필요한 근거 |
| --- | --- | --- |
| name / position 순서 | 미확정 | ros2 topic echo /joint_states --once 출력 |
| 각도 단위 | 미확정 | tick→rad 등 하드웨어 변환 코드 |
| 부호·원점 | 미확정 | 코드와 수업 절차의 제한된 동작 확인 |
| 관절 범위·속도 제한 | 미확정 | 하드웨어 설정·제어 코드 |
| A 순서로 재배열 | 구현/확인 필요 | 이름 기준 대응 결과 |

관절 출력 예시는 아래에 붙여넣는다. 실제 장비가 없다면 미확정 그대로 두고 구현 가능한 코드 분석을 진행한다.

## 3. 카메라와 관측

| 항목 | 실제 값/상태 | 필요한 근거 |
| --- | --- | --- |
| 검출 프로그램·실행 명령 | 미확정 | 수업 프로그램/실행 결과 |
| 출력 형식·단위·기준 좌표 | 미확정 | 물체 1개의 실제 출력 예시 |
| cube XYZ(m) | 미확정 | 알려진 위치/높이와 측정값 비교 |
| cube yaw(rad) | 미확정 | 회전시킨 큐브의 출력 |
| camera→base_link 변환 | 구현/보정 확인 필요 | 변환 코드·보정 파일·오차 |
| 미검출/오래된 관측 처리 | 구현/확인 필요 | 가림·중단 시 실제 동작 |

픽셀 UV를 로봇 XYZ(m)로 바로 사용하지 않는다. XY만 얻는 경우 Z/yaw를 어떻게 구성할지 A/B에게 요청하고 합의한다.

## 4. 행동을 실제 명령으로 바꾸기

| 항목 | 실제 값/상태 |
| --- | --- |
| 제어 토픽/서비스·메시지 타입 | 미확정 |
| 받는 값이 관절각/XYZ, 절대값/증분 중 무엇인지 | 미확정 |
| XYZ 요청→IK 변환 구현 위치 | 구현/확인 필요 |
| 손목 증분·그리퍼 절대 목표의 의미/방향 | 미확정 |
| 실행 주기와 지연 | 미확정 |
| 관측 누락·제한 초과 시 명령 처리 | 구현/확인 필요 |
| 모터 명령 없는 추론 점검 모드 | 구현 필요 |

A의 정책 행동 6개는 관절 목표 6개가 아니다. 실제 연결은 아직 미구현이며, 모델 파일 전달이나 main pull만으로 로봇이 실행되지 않는다.

## A/B에게 확인 요청

A는 [환경 규격](A_environment.md)과 실제 데이터의 차이·변환을, B는 [모델 정보](B_training.md)와 입력/출력 호환·재학습 영향을 검토한다. 확인한 항목부터 PR에 근거와 함께 답하고, 미확정 부분에 의존하지 않는 작업은 병행한다.

## C-P1 — 수업 driver 후보와 확보 자료 (2026-12-05)

- 점검 기기/범위: Windows x64 PowerShell, 개발용 `main`의 `b3d8c3c`에서 시작. 작업 전 수정 파일과 이 PC의 `python`/`ros2`/`colcon` 프로세스는 없었다. 이 저장소에는 `.venv`, `course_materials`, 추적 중인 `edl_hardware/`·`ros2/`·`scripts/hardware/`가 없다. WSL·Jetson·다른 PC에서 실행 중인 프로세스는 이 검사로 확인하지 못한다.
- 수업 소스 위치: 저장소 밖의 같은 `임베실` 폴더 아래 `9주차  제공파일/source_code/{arm_io.py,hardware_interface.py,joints.yaml}`, `7주차 제공파일/source_code/week07_vision_control/`, `6주차 수업자료/source_code/{arm_driver.py,kinematics.py,fk_solver.py,ik_solver.py}`. 원본은 수정하지 않았다. 9주차 두 Python 파일, 6주차 `arm_driver.py`, 7주차 검출 노드는 Python AST 구문 분석을 통과했다. 이는 ROS/SDK 실행 검사가 아니다.
- **우선 driver 후보:** 9주차 `arm_io.py` + 같은 주차 `hardware_interface.py`·`joints.yaml`. 수업 실습에서 실물·시뮬레이션 비교에 사용된 ROS 인터페이스이며 `/real/joint_states` (`JointState`) 발행, `/joint_targets` (`JointState`) 수신, `/robot/set_torque` (`SetBool`) 서비스를 제공한다. 제공 설정은 관절 순서 `shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper`, `/dev/ttyACM0`, 1,000,000 baud, 상태 20Hz, 제어 30Hz, heartbeat 10Hz다. 수업 실행법은 Jetson에서 ROS underlay와 `~/week9/install/setup.bash`를 source한 뒤 `ros2 run week09_mujoco_ros arm_io`; 실제 설치 경로·패키지·설정 일치는 C-L1에서 확인한다.
- 대안: 6주차 `arm_driver.py`는 `/joint_states`와 `/joint_targets`, 별도 토크 토픽을 사용하고 제공 설정에 명령 timeout/hold가 있다. 9주차 `arm_io.py`에는 동일한 명령 수신 timeout이 확인되지 않는다. 두 driver를 같은 서보 포트에 함께 실행하지 않는다. 4주차 publisher는 관절 읽기용이므로 정책의 모터 명령 driver로 선택하지 않는다. 선택 driver와 별개로 상위 정책 루프에서 미검출·오래된 관측 시 명령을 중단할 방법을 검증해야 한다.
- 비전 제공 코드: 7주차 `top_camera_publisher.py`·`yolo_object_detector.py`·`vision_common.py`와 `config/vision.yaml`을 확보했다. 설정은 CSI sensor 0, 640×480 출력, 클래스 `cube1/cube2/tip`이고 검출 노드는 픽셀/검출 여부/신뢰도/박스를 발행한다. `vision_pose_best.pt`와 대응 `.vision.json` 및 과거 영상은 현재 작업 폴더에서 찾지 못했다. Jetson `~/week7` 또는 실습 당시 저장 PC의 실제 보유 여부와 배정 큐브 클래스·tip 기준을 C-P4/C-L1에서 확인한다.
- 9주차 제공 코드 SHA-256: `arm_io.py` `C816E5BD915E7BFDA140CF0EB1CAB82B00882CA81837DAEF6BFF8E015E4AB97C`; `hardware_interface.py` `11108F59D2C991CDD25B3D8D5B67EE5A292809E0A9A7A16ABB693BB07EE8F318`; `joints.yaml` `1231C0D9CF3FB5463EDBEAB2017C4657AC4E8E6DC6D736CF43811CEC7F661958`. 설치본과 비교할 로컬 근거이며 Jetson 일치를 주장하지 않는다.

### 추가 자료 확인 — `jetsonVision` (2026-12-05)

- 저장소 밖 `임베실/jetsonVision`에 학습 JPG 41장, 검증 JPG 10장과 각각 같은 이름의 라벨 TXT 41/10개가 있다. 모든 JPG는 640×480이다. 라벨 51개는 각 파일에 `cube1`(0), `cube2`(1), `tip`(2) 한 줄씩 총 153개 객체이며 YOLO pose 8필드 형식과 파일명 대응의 정적 검사를 통과했다. 이는 라벨 위치 정확도나 실제 검출 성능 검사가 아니다.
- `vision.json`에는 `cube1=파란색`, `cube2=yello색`, `tip=원형 마커 중심`, keypoint `[1,3]`, 영상 `[640,480]`이 기록되어 있다. 제공 `vision.yaml`은 클래스 이름/순서는 같지만 설명 문구가 달라, 7주차 검출기의 계약 검사에서 원본 설정과 이 JSON을 그대로 짝지을 수 없다. 학습 당시 `vision.yaml`과 가중치의 실제 짝을 찾아야 한다.
- `dataset.yaml`의 `path`는 Jetson의 `/home/wen/week7/datasets/week7`, 하위 경로는 `images/train`, `images/val`이다. 현재 복사 폴더에는 `train/`, `val/`, `labels/train/`, `labels/val/`만 있고 `images/` 디렉터리가 없다. 이 복사본으로 재학습하려면 별도 작업 사본에서 YAML 경로/폴더 배치를 맞춰야 한다. 기존 데이터는 수정하지 않았다.
- 현재 작업 폴더에는 학습 완료 가중치 `vision_pose_best.pt`가 없다. 사진·라벨과 `vision.json`만으로 7주차 검출 노드를 실행했다고 기록할 수 없다. Jetson `~/week7`의 모델·계약 파일 또는 다른 백업 위치를 확인할 때까지 C-P4 검출 검사는 미완료다.

### 현장에서 확인할 항목 (C-L1/C-L2)

1. Jetson OS/Python/ROS/JetPack, 실제 `~/week9` 또는 다른 workspace, 설치 패키지·소스/설정 경로, 서보 장치·카메라 연결 위치를 확인한다. 기존 모터 driver가 실행 중이면 중복 실행하지 않는다.
2. 실제 driver가 `arm_io`인지 확인하고 `/real/joint_states` 또는 선택 driver의 상태 토픽에서 6개 `name`/`position`과 시간정보를 수신한다. 토크 API와 `/joint_targets` 타입을 확인하되, C-L1에서는 모터 명령을 보내지 않는다.
3. 비전 가중치·메타데이터·영상의 실제 경로와 해상도/클래스/tip 기준을 확인하고, 큐브 검출의 픽셀·detected·timestamp 출력을 기록한다. 픽셀만으로 base_link XYZ/yaw를 확보한 것으로 처리하지 않는다.
4. C-L2에서 학교 안전 절차에 따라 관절 부호·영점, 그리퍼 파지 각도, 속도·지연·명령 유실 시 동작을 별도로 실측한다. 제공 YAML의 한계·주기는 실측 결과와 구분한다.

## C-P2 일부 — 비전 입력 게이트 (2026-12-05)

- `edl_hardware/vision_gate.py`의 `PixelDetectionGate`는 7주차 검출 노드의 `/vision/<class>/detected` Bool과 `/pixel`의 `top_camera_pixel` 좌표를 받기 위한 ROS 비의존성 어댑터다. `detected=False`가 오면 이전 픽셀을 지우고, 미검출·영상 경계 밖·잘못된 frame·오래된/미래 시각 입력을 거부한다. 기본 영상 크기는 확인된 `jetsonVision`/수업 설정의 640×480이며, 기본 최대 수신 경과 시간 0.25초는 **오프라인 검사값**으로만 정했다. 실제 허용 지연은 현장 측정 후 결정한다.
- 검사: Windows Python 3.14.2에서 `python -m unittest discover -s tests -p "test_hardware_*.py" -v` → 4 tests, `OK`. 정상 입력 예시는 `jetsonVision/labels/train/frame_20261028_061641_503549863.txt`의 `cube1` 픽셀 중심을 사용했다. 이는 라벨 파일의 좌표를 가짜 메시지로 넣은 검사이며 검출 모델·ROS·Jetson 실행 결과가 아니다.
- 이 함수는 큐브 base_link XYZ/yaw, 26D 관측, SAC 추론, IK 또는 모터 명령을 만들지 않는다. 따라서 C-P2 체크는 비워두고 C-R1은 `일부`다. C-P4는 학습 가중치 부재로 아직 검출 검사를 수행할 수 없다.
