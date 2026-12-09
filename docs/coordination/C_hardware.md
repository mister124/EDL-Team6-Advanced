# C — 실제 관절·카메라·제어 정보

<a id="yolo-detection-requirement"></a>

## 초기 객체 탐지 기준 — 2026-12-09 사용자 전달 공지

**YOLO 객체 탐지 필수. OpenCV 단독 객체 탐지 불가. YOLO + OpenCV 전처리·후처리 가능.** 이 공지는 특정 YOLO 버전이나 pose 모델만을 필수로 지정하지 않는다. 실제 과제에 필요한 큐브 검출 성능과 클래스 대응은 별도로 확인한다.

- 현재 `edl_hardware/week7_detector.py`는 수업 `YoloObjectDetector`를 상속해 검출 결과를 받는다. `board_observation.py`는 그 결과의 bbox/point가 있는 큐브만 처리하며, OpenCV 색상·윤곽선 처리는 검출 ROI 내부 yaw 추정 등의 후처리에 사용한다. 이 코드 연결은 현장 가중치 로드·정확도 검증 완료를 뜻하지 않는다.
- C-R2에는 실제 사용 YOLO 가중치 경로/SHA256, 모델 종류·클래스 대응, 메타데이터, 실행 명령/설정, 입력 영상과 검출 결과·미검출 근거를 기록한다. 기존 `yolo11n-pose.pt` 시작 가중치나 라벨 파일만으로 팀 큐브 검출 완료를 표시하지 않는다.
- 기존 OpenCV 격자 보정·YOLO ROI 내부 yaw 분석은 보조 처리 근거로 보존한다. OpenCV만 사용한 객체 검출 기록이 있다면 최종 YOLO 검출 검증과 구분하며, 가중치가 없을 때 OpenCV 단독 탐지로 우회하지 않는다.
- C-P4와 C-L3~C-L5의 검출 경로는 실제 YOLO 실행 근거를 확인한다. 좌표·정책 추론 기록만으로 YOLO 탐지 조건 충족을 추정하지 않는다. C-R2는 `일부`, 관련 미완료 작업은 그대로 유지한다.

**영향:** 26D 관측·6D 행동·bounded 서명과 정책 가중치는 변경하지 않았다. 탐지기/보정 변경으로 실제 관측이 달라지면 C-R4/C-R6 및 A-L1에서 다시 검증하고 B와 정책 영향을 확인한다. 이 공지만으로 재학습 필요 또는 불필요를 확정하지 않는다.

**2026-12-06 연결 기준:** B의 기존 첫 파지 보정 두 후보는 규칙 보조 개발용이다. 모터 송신 없는 연결/실패 분석에는 출처를 표시해 사용할 수 있지만 최종 정책은 B-R8 행동 출처·학습 근거를 확인한다. C 연결 코드가 위치/높이로 자동 닫기·운반/놓기 단계를 대신 선택하지 않게 하고, 기존 제한·timeout·관측 유실 처리는 유지한다. [행동 출처 기준](../practice/rl_action_authority.md).


담당: **이효진**. 이 파일 하나를 갱신하고 담당 영역 변경을 검증한 뒤 main에 직접 공유한다. 공통 파일은 A가 취합한다. [공유 방법](README.md).

**아래 표는 현재 설치본·현장 실측을 기록하는 양식이다.** 과거 실습·수업 코드에서 복원한 값은 [수업 규격 근거](../practice/course_contract_evidence.md)를 우선 대조한다. 아래 미확정 표시는 그 과거 근거가 없다는 뜻이 아니라 현재 설치본/실측 결과의 미등록을 뜻한다. 예시나 시뮬레이션 값을 실제 측정 결과로 채우지 않는다. 장비에서 확인한 출력·코드·실행 명령을 해당 행에 추가한다.

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| C-R1 | 수업 코드 사본·C의 관측/추론/명령 연결 코드 | 일부 | 수업 코드 분석 근거와 9주차 `arm_io` 후보·설정은 확보. PC에서 합성 관측 26D·B-R3 추론 6D·관절 목표 미리보기 확인. 실제 Jetson 연결과 연속 제어는 미확정 |
| C-R2 | YOLO 검출 가중치·메타데이터·기존 영상·검출 근거 | 일부 | `임베실/jetsonVision`에 640×480 JPG 51장, 짝이 맞는 YOLO pose 라벨 51개, `dataset.yaml`, `vision.json` 확보. 사용자가 확인한 Jetson 반출 자료는 이 폴더뿐이다. 제공파일에는 시작 가중치 `yolo11n-pose.pt`와 7주차 학습 코드가 있지만, 학습 완료 모델 `vision_pose_best.pt`와 대응 `.vision.json`은 확보되지 않았다. [YOLO 필수 기준](#yolo-detection-requirement): 현장 가중치·실행/검출 근거 확인 대기, OpenCV 단독 대체 불가 |
| C-R3 | 현장 Jetson 실행본·driver·ROS/카메라 설정 기록 | 미확보 | 수업 PC 기준은 WSL2 Ubuntu 22.04·ROS 2 Humble·Python 3.10. Jetson에서 ROS를 사용한 수업 근거는 있으나 정확한 OS·JetPack·현재 driver·토픽·실행/종료 명령은 현장 확인 필요. [수업 근거](../practice/course_contract_evidence.md) |
| C-R4 | 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 | 일부 | 실습실 영상 방향과 수업 그림 대조 후 180° 보정 추가. 다점 기준 좌표와 공중 XYZ·yaw 정확도 검증 대기 |
| C-R5 | 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측 | 일부 | 12/9 수동 그리퍼 각도 비교 3쌍과 실시간 관절·카메라 기록 확보. 영점·부호, 속도·지연과 실제 정지 검증 대기 |
| C-R6 | 실제 관측→정책 추론의 모터 송신 없는 검사 결과 | 일부 | 12/9 WSL에서 Jetson 실시간 관절·카메라와 추정 큐브 자세로 B-R3·IK 미리보기 64회 승인, 모터 송신 0회. WSL의 개별 구독을 끊는 시험에서 카메라·관절 만료로 각각 미리보기 차단을 확인. 파란 큐브 보드·파지·해제 전환 리플레이 통과. 검증된 중심 자세와 Jetson 쪽 실제 정지 대기. [실시간 미리보기 절차](C_jetson_checks.md#5a-wsl에서-jetson-입력을-받으며-정책-미리보기) |
| C-R7 | XY 보정·Z/yaw·가림/stale 검사 준비 도구/절차 | 일부 | 저장 사진 바닥 XY·별도 격자점 9개, yaw 후보 확인. 미검출·영상 중단·재검출 합성 입력 테스트 2개 통과. 현장 검증 대기 |
| C-R8 | 제한된 실제 제어·전체 과제 시험 결과 | 일부 | 12/9 개발 실물 1회에서 학습 정책 목표 송신·접근 및 유실 시 중단 확인. 파지·상승·전체 과제 및 수정본 현장 재검증 대기 |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C-P1 | 이전 | [수업 driver 후보·설정과 확보할 파일/실측 항목 정리](../practice/tasks/C.md#c-p1) | 개인 PC/노트북 | A-R2,A-R3 | C-R1 | [x] | 2026-12-05 Windows x64 정적 점검: 로컬 7·9주차 소스/설정 확인, 9주차 `arm_io` 우선 후보와 현장 확인 목록을 아래 기록. Jetson 실측·연결 코드는 미완료 |
| C-P2 | 이전 | [가짜 입력으로 ROS/관측·추론·명령 변환 코드 준비](../practice/tasks/C.md#c-p2) | 개인 PC/노트북; ROS 부분은 WSL/Linux | A-R1,A-R2,A-R4 | C-R1 | [ ] | 합성 입력·추론·목표 미리보기 통과. ROS 실기 연결은 현장 확인 대기 |
| C-P3 | 이전 | [XY 보정·Z/yaw 구성과 가림/stale 검사 절차 준비](../practice/tasks/C.md#c-p3) | 개인 PC/노트북 | A-R2,A-R3,A-R4 | C-R7 | [ ] | 저장 사진과 합성 입력으로 바닥 XY·yaw 후보 및 유실 처리 확인. 실제 중심 XYZ 및 yaw 오차는 현장 대기 |
| C-P4 | 이전 | [보유 영상·검출 자료로 오프라인 검출 점검](../practice/tasks/C.md#c-p4) | 개인 PC/노트북; 원격 Jetson 접근은 가능할 때만 | C-R2 | C-R2 | [ ] | YOLO 필수. 실제 가중치·클래스 대응·실행/검출 결과 확인 대기. OpenCV 단독 대체 불가 |
| C-L1 | 현장 | [Jetson 환경·설치본·driver·카메라/토픽 확인](../practice/tasks/C.md#c-l1) | Jetson 1대 + 개인 노트북 터미널 | A-R3 | C-R3 | [ ] | 미등록 |
| C-L2 | 현장 | [관절·시각 수집·수동 파지·속도/단절 처리 실측](../practice/tasks/C.md#c-l2) | Jetson 1대; C가 유일한 모터 조작자 | C-R3 | C-R5 | [ ] | 12/9 빈 집게와 큐브를 문 상태 3쌍에서 각도 분리 확인. 같은 자세의 shoulder_lift 한계 초과, 속도·실제 정지 확인 대기 |
| C-L3 | 현장 | [카메라 XY 보정·Z/yaw 추정·좌표 오차 검증](../practice/tasks/C.md#c-l3) | Jetson 카메라 + 실습실 PC 또는 노트북 분석 | C-R2,C-R3 | C-R4 | [ ] | 실습실 카메라 축 반전을 보정하고 파란 큐브의 보드 파지 기록을 재검사. 독립 기준 위치·높이·yaw 검증 대기 |
| C-L4 | 현장 | [실제 관측→정책 추론 검사(모터 송신 없음)](../practice/tasks/C.md#c-l4) | Jetson 수집 + 실습실 PC 추론/시각화 | B-R3,C-R1,C-R4,C-R5 | C-R6 | [ ] | 12/9 Jetson→WSL 실시간 수신 및 노란 큐브 추정 자세로 미리보기 64회 승인. 검증된 중심 자세와 현장 유실 대조 대기 |
| C-L5 | 현장 | [제한된 실제 명령부터 연결·전체 과제 반복 시험](../practice/tasks/C.md#c-l5) | Jetson 모터 제어 + 실습실 PC 추론/기록 | B-R3,C-R4,C-R5,C-R6 | C-R8 | [ ] | 12/9 6B 개발 실물 1회. 실제 정책 접근 후 관측 유실로 중단, 파지 이전. 보완 뒤 실물 재검증 대기 |
<!-- TEAM_TASKS_END -->

## 1. 장비와 실행 환경

| 항목 | 실제 값/확인 증거 |
| --- | --- |
| 학교 PC 수업 기준 | Windows WSL2 Ubuntu 22.04 / ROS 2 Humble / ROS 연동 Python 3.10. 2주차 슬라이드·배포 practice.md와 10주차 보고서 근거. 현재 설치 상태의 재검사는 별도 |
| Jetson OS / Python / ROS / JetPack | Ubuntu/Linux에서 수업 ROS 사용, underlay `~/ros2_base/install/setup.bash`는 4주차 보고서 근거. 정확한 Ubuntu·Python·ROS·JetPack 버전과 현재 설치본은 미확인 |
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
