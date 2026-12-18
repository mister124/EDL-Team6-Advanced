# EDL Team 6 — 로봇 큐브 집기·옮기기 프로젝트

**2026-12-12 개발 실행 변경:** [옆파지 SAC 학생·YOLO Release](https://github.com/mister124/EDL-Team6-Advanced/releases/tag/side-grasp-yolo-20261212)를 지원한다. 팀이 정한 관측 나이·명령 공백·관절/준비 신호·전환 대기 시간 상한은 기본 비활성화다. **유실 시 시간에 따른 자동 정지는 없다.** 관절/속도/IK 및 30초 조건은 별도 유지. [적용 범위·실행·남은 실측](docs/practice/runtime_limits.md).

## 객체 탐지 필수 조건 — 2026-12-09 전달 공지

**초기 객체 탐지는 YOLO를 사용해야 합니다. OpenCV만으로 객체를 탐지하는 방식은 허용되지 않습니다.** OpenCV는 영상 전처리와 YOLO 검출 결과의 후처리에 함께 사용할 수 있습니다. 색상/HSV/윤곽선만으로 큐브를 찾는 방식으로 대체하지 않습니다.

C는 실제 YOLO 가중치·클래스 설정·실행 명령·검출 결과를 `C-R2`에 기록합니다. 현재 코드의 YOLO 연결과 ROI 내부 OpenCV 후처리는 유지하며, 가중치·실행 근거가 없으면 검출 완료로 표시하지 않습니다. [상세 기준과 현재 상태](docs/coordination/C_hardware.md#yolo-detection-requirement).

## 실습실에서 정책·평가 자료 받기

코드는 이 저장소를 clone/pull하고, 모델과 상세 평가 기록은 [학생 PPO4096 공개 Release](https://github.com/mister124/EDL-Team6-Advanced/releases/tag/student-ppo4096-20261208)에서 내려받습니다. **git clone만으로 아래 ZIP이 내려오지는 않습니다.**

- [학생 정책 전달 ZIP](https://github.com/mister124/EDL-Team6-Advanced/releases/download/student-ppo4096-20261208/B-R3_first_lift_student_ppo4096.zip): 정책·실행 코드·설정·의존성·B 평가 원본. 새 폴더에 풀고 동봉 README의 파일 해시 검사와 실행 순서를 따릅니다.
- [데스크톱 평가 결과 ZIP](https://github.com/mister124/EDL-Team6-Advanced/releases/download/student-ppo4096-20261208/A_student_desktop_results_20261208.zip): 50회 재평가와 상세 접촉·명령 기록, `DESKTOP_RESULTS.md` 설명. 비교용 자료이므로 실행 필수 모델은 아닙니다.

동일 개발 배치에서 B PC는 전체 성공 **49/50**, A 데스크톱은 **46/50**이었습니다(두 PC 모두 파지·상승 50/50). 개발 시뮬레이션 후보이며 최종 제출·실물 검증은 별도입니다. Release 설명의 SHA256을 확인하고 기존 run 폴더를 덮어쓰지 않습니다.

**2026-12-07 학생 정책이 처음 본 시뮬레이션 배치 50개 중 49개에서 집기·놓기를 완료했습니다.** 후보 42의 시연으로 학습한 뒤 학생 혼자 과제 보상으로 강화학습했습니다. 평가에서는 신경망이 팔과 그리퍼의 6개 행동을 모두 결정했습니다. 50개 모두 큐브를 들었고, 한 번은 운반 중 목표 밖에 떨어뜨렸습니다. [학습과 단독 평가 근거](docs/coordination/B_training.md#b-student-42)


부산대학교 「임베디드시스템 설계 및 실험」 6조 Advanced 텀프로젝트 저장소입니다.
로봇이 큐브를 집어서 목표 영역으로 옮기고 내려놓도록 **시뮬레이션에서 학습한 뒤 실제 로봇과 연결**하는 것이 목표입니다.

**협업은 [팀 정보 공유](docs/coordination/README.md)에서 시작합니다.** 모든 팀원은 담당과 관계없이 필요한 코드·문서를 직접 수정하고 검증 후 main에 commit·push합니다. A 취합이나 담당자 승인을 기다리지 않습니다. A/B/C는 작업 전문 분야이며 파일 수정 권한의 경계가 아닙니다. 날짜별 실습일지는 선택입니다.

**처음 참여했다면 이 페이지에서 담당과 파일 구성을 확인한 뒤, [practice.md](practice.md)의 1단계부터 진행하세요.** 전체 협업 순서는 **[팀 진행표](docs/practice/team_workflow.md)**, 실행할 명령어는 담당별 실습 안내에 있습니다. Codex 사용자는 **[단계별 요청문](docs/practice/codex_requests.md)**을 복사해 사용하세요.

## 바로 보는 역할별 진행판

**실습실 이전에는 개인 장비에서 병행 작업하고, 실습실에서는 실제 관측·보정·제어를 연결합니다.** 체크리스트와 자료 상태는 각자 담당 문서에서 관리하며 아래 내용은 자동 생성합니다. `[x]`는 근거가 확인된 완료 항목이고, 빈 체크의 `진행 가능`은 지금 필요한 자료가 준비됐다는 뜻입니다.

**작업 이름을 누르면 해당 작업의 두 트랙 안내가 열립니다.** 맨 위에는 **Codex·에이전트로 작업하는 법과 복사할 프롬프트**, 그 아래에는 **사용자가 직접 실행하는 순서·명령·기대 결과·오류 해결**이 있습니다. 둘 중 하나만 선택하면 됩니다. [프로젝트 폴더 연결·사전 세팅·공통 오류 해결](docs/practice/ai_task_workflow.md).

**직접 작업은 명령 실행 → 바로 아래 정상 결과 확인 → 다음 단계 → 마지막 에이전트 검사 순서입니다.** 공유 파일·설정·분석/비교표 작성과 상태 갱신은 각 작업 끝의 요청문으로 에이전트에게 맡기고, 에이전트가 준 재확인 명령과 파일로 사용자가 완료 여부를 확인합니다.

**실행 셸:** Windows는 PowerShell, Ubuntu·macOS는 Bash·zsh 명령을 함께 제공합니다. [OS별 설치·셸 선택](docs/practice/ai_task_workflow.md)을 먼저 확인하세요. ROS·드라이버는 확인된 Ubuntu/Jetson 환경에서 실행합니다.

**학교 수업 PC 기준은 Windows WSL2의 Ubuntu 22.04 + ROS 2 Humble + ROS 연동 Python 3.10입니다.** Jetson도 Ubuntu/Linux에서 수업 ROS를 사용했으며 `~/ros2_base/install/setup.bash` 경로가 기록돼 있습니다. Jetson의 정확한 Ubuntu·JetPack 버전과 현재 설치 상태는 현장에서 확인합니다. 이는 [수업 자료·보고서 근거](docs/practice/course_contract_evidence.md)의 기준이며 현재 PC/Jetson의 재검사 완료를 뜻하지 않습니다.

### 어느 기기에서 작업하나요?

| 기기 | 권장 작업·사용자 | 사용 시 구분 |
| --- | --- | --- |
| 개인 노트북/PC — 각자 | A: 환경·IK·검사·로그 분석. B: 설치·SAC 학습·체크포인트 평가. C: ROS/관측/추론 코드·가짜 입력·보정 절차 준비 | B 장기 학습은 개인 PC 권장, 일반 터미널 유지. 실행용 폴더와 개발용 폴더 분리 |
| 실습실 고사양 PC — 공용 1대 | B: 선정 정책 평가·추론 지연 측정. A/B/C: 시각화·실제 관측과 정책 연결·통합 기록 | 현장 통합 우선. 긴 학습과 실시간 추론을 동시에 몰아넣지 않고 사용 시간을 나눔. OS·GPU·설치 상태는 현장에서 확인 |
| 실습실 Jetson — 공용 1대 | C: 카메라/YOLO·관절 수신·실제 driver·모터 제어. A/B: 수집된 자료 대조 | C가 유일한 모터 조작자. A/B는 관측 구독·로그 분석 위주. 기존 NVIDIA torch/CUDA 환경을 PC용 CPU 환경으로 덮어쓰지 않음 |

현재 학습 CLI는 CPU를 기본으로 사용하며 `--device cuda`를 명시하면 지원되는 NVIDIA GPU에서 SAC를 실행할 수 있습니다. MuJoCo 물리·IK는 CPU에서 수행합니다. 기기별 설치·실행 근거를 확인합니다. `.venv`는 기기마다 설치하고, 모델/영상/로그는 별도로 전달합니다.

실습실 PC에서 정책을 추론하고 Jetson에서 카메라/모터를 처리하는 배치는 권장안이며, 실제 설치·통신·지연을 확인한 뒤 실행 위치를 정합니다. 현재 실제 제어 루프가 완성됐다는 뜻은 아닙니다.

<!-- TEAM_DASHBOARD_START -->

현재 담당 문서의 체크와 근거를 반영한 상태입니다. **빈 체크는 미완료**, 진행 가능 표시는 필요한 자료의 상태로 계산합니다.
실습실 작업은 현장 접근이 필요합니다. 확보된 자료라도 모델·로그가 원래 PC에만 있으면 별도 전달해야 합니다.
**필요**는 시작에 쓰는 입력, **결과**는 작업을 마치며 생성·갱신할 자료 ID입니다. 결과 표시는 계획이며 자동 확보를 뜻하지 않습니다.

### 실습실 가기 전

**A 박진성** · [상태 갱신](docs/coordination/A_environment.md)

- [x] **[학습 환경·bounded 선택·규격 정리](docs/practice/tasks/A.md#a-p1)** — **완료**. 기기: 개인 PC/노트북. 필요: `A-R1` 확보, `A-R2` 확보. **결과: `A-R1`, `A-R2`**. 학습·평가·복구 CLI와 서명 불일치 거부 검사 완료
- [x] **[bounded 환경에서 전체 물리 과제 검증](docs/practice/tasks/A.md#a-p2)** — **완료**. 기기: 개인 PC/노트북. 필요: `A-R1` 확보, `A-R3` 확보. **결과: `A-R3`**. 이전 기기 중앙+신규 무작위 9개 scripted 10/10, 13.508~15.108초; 이 데스크톱 중앙 1/1 별도 재현. 실물·RL 결과 아님
- [x] **[외부 관측 26D 구성·행동 변환 오프라인 점검](docs/practice/tasks/A.md#a-p3)** — **완료**. 기기: 개인 PC/노트북. 필요: `A-R2` 확보, `A-R4` 확보. **결과: `A-R4`**. 관절 이름 정렬·FK·정규화 일치와 누락/오래된 입력 거부 확인
- [x] **[B 정책 실패를 환경·IK·접촉 문제와 대조](docs/practice/tasks/A.md#a-p4)** — **완료**. 기기: 개인 PC/노트북. 필요: `B-R1` 확보, `B-R2` 확보. **결과: `A-R5`**. [12/9 학생 정책 49/50 재현·원본 대조](docs/coordination/A_environment.md#student-currentpc-20261209). 실패 924245에서 닫힌 채 운반 중 접촉 손실, IK 거부 0회. 2회 계측은 참조/50회 결과와 일치. 과거 보조 정책의 물리 분석은 별도 보존 · [동결 옆파지 교사·학생의 접촉·운반·배치 검증](docs/coordination/A_environment.md#side-grasp-geometry-20261211) · [증류 학생의 상단 카메라·정답 상태 100쌍 재생](docs/coordination/A_environment.md#setdown-camera-20261215) · [같은 100개 시작 자세로 세 모델의 접촉 실패 대조](docs/coordination/A_environment.md#vision-physics-20261215) · [두 카메라 학생 200회 재생, 성공 176회 모두 꼭짓점부터 착지](docs/coordination/A_environment.md#corner-first-20261215) · [교사 개발 격자 36회 대조, 기존 36/36·면 착지 0/36](docs/coordination/A_environment.md#teacher-face-20261215) · [1,400회 비교, 안전 1위 후보의 기존 성공 후 탈락 42회 분석](docs/coordination/A_environment.md#paired-landing-20261216) · [동결 SAC의 기본 제어와 관절 목표 여유 별도 100회 비교](docs/coordination/A_environment.md#face-vision-20261216) · [12/19 동결 옆파지 SAC 연결·별도 seed의 옆파지 퇴보](docs/coordination/A_environment.md#side-parent-tune-20261219); 본 학습 배치 20→18·옆파지 20→16, 후보 미선정

**B 장건호** · [상태 갱신](docs/coordination/B_training.md)

- [x] **[개인 장비 설치·기본 검사·bounded smoke 확인](docs/practice/tasks/B.md#b-p1)** — **완료**. 기기: 개인 PC 권장, 노트북 가능. 필요: `A-R1` 확보, `A-R2` 확보. **결과: `B-R5`**. seed 42에서 96 step, 64회 갱신. 학습·재로딩 모두 `cuda:0`, 추론 후 환경 step 통과. [실행 근거](docs/coordination/B_training.md#b-gpu-check)
- [x] **[bounded 새 baseline 학습·중간 체크포인트 평가](docs/practice/tasks/B.md#b-p2)** — **완료**. 기기: 개인 PC 권장; 일반 터미널 유지. 필요: `A-R1` 확보, `A-R2` 확보, `A-R3` 확보, `B-R5` 확보. **결과: `B-R1`, `B-R2`**. 120,000 step, 115,000회 갱신. 중간 3개와 best/final을 seed 20000~20009에서 각각 평가. best 파지 1/10, 상승·성공 0/10. [실험 기록](docs/coordination/B_training.md#b-full-comparison)
- [x] **[같은 조건의 improved 학습·실패 단계 비교](docs/practice/tasks/B.md#b-p3)** — **완료**. 기기: 개인 PC 권장; baseline과 자원 분리. 필요: `B-R1` 확보, `B-R2` 확보. **결과: `B-R1`, `B-R2`**. 12/4 보상별 각 120,000 step, 후보 5개씩 같은 10개 seed로 비교. improved 30k 파지 2/10, 상승·성공 0/10. [SAC 비교표](docs/coordination/B_training.md#b-full-comparison) · [별도 후속 정책 평가 100/100](docs/coordination/B_training.md#b-first-lift) · [카메라 증류 후 SAC의 추가 보상·낙하 비교](docs/coordination/B_training.md#vision-scratch-20261215) · [착지 전 수평·세 점 지지·해제 뒤 회전과 충격 보상](docs/coordination/B_training.md#face-setdown-20261215) · [카메라 SAC의 누적 미끄러짐·면 착지 보상과 단계별 검증](docs/coordination/B_training.md#face-student-20261216)
- [x] **[C 전달용 정책·설정·환경/서명 묶음 준비](docs/practice/tasks/B.md#b-p4)** — **완료**. 기기: 개인 PC/노트북. 필요: `B-R1` 확보, `B-R2` 확보, `B-R8` 확보. **결과: `B-R3`**. [학생 전달 묶음](docs/coordination/B_training.md#b-student-delivery) 검사와 [C 수신·SHA/서명 확인·추론/접근 기록](docs/coordination/C_hardware.md#lab-handoff-20261209)으로 전달 완료. 제출 정책 최종 고정은 별도
- [x] **[규칙 보정 없는 6D 정책 학습·행동 출처와 개발 평가](docs/practice/tasks/B.md#b-p5)** — **완료**. 기기: 개인 PC 권장; 장기 학습은 일반 터미널. 필요: `A-R1` 확보, `A-R2` 확보, `B-R1` 확보, `B-R2` 확보. **결과: `B-R8`**. [학생 단독 49/50](docs/coordination/B_training.md#b-student-42). 시연·DAgger 후 PPO 4,096스텝. [순수 SAC 교사 48/50, 개발 목표 달성·회차별 재현](docs/coordination/B_training.md#b-reward-only-teacher) · [GPU 증류 학생 48/50과 학습 출처](docs/coordination/B_training.md#b-fulltask-student-kd) · [동결 옆파지 교사의 개발 46/50 재현과 학생 단독 46/50](docs/coordination/B_training.md#side-grasp-frozen) · [학생 재학습 없이 카메라 yaw를 바꾼 짝비교](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [학생 궤적으로 재증류한 단일 actor의 개발 비교](docs/coordination/B_training.md#camera-student-redistill-20261212) · [양의 손목 회전·지지 후 해제 교사 49,152스텝 개발 0/36](docs/coordination/B_training.md#setdown-sac-20261213) · [교사 별도 평가 193/200, 시작 자세 변경 시 2개 구역 미달](docs/coordination/B_training.md#setdown-3489792-ordinary-200) · [교사 학습 종료·학생 증류 완료, 신규 193/200·2개 구역 미달](docs/coordination/B_training.md#setdown-student-20261214) · [상단 카메라로 평가한 학생과 정답 상태 대조](docs/coordination/B_training.md#setdown-camera-eval-20261215) · [카메라 학생 100회 개발 평가와 학습 출처 검증](docs/coordination/B_training.md#vision-scratch-20261215) · [SAC 전후의 동작 구간과 행동 축별 진단](docs/coordination/B_training.md#vision-sac-diagnosis-20261215) · [면 착지 SAC 교사 새 학습, 첫 개발 평가 0/36](docs/coordination/B_training.md#face-setdown-20261215) · [새 200회에서 기존 성공 최고 195회·안전 착지 최고 148회, 서로 다른 교사](docs/coordination/B_training.md#teacher-paired-20261216) · [같은 100회에서 이전 증류·새 증류·새 SAC의 안전 착지 0·76·78회](docs/coordination/B_training.md#face-student-20261216) · [12월 18일 SAC 추가 학습과 1,000쌍 평가](docs/experiments/2026-12-18/README.md)

**C 이효진** · [상태 갱신](docs/coordination/C_hardware.md)

- [x] **[수업 driver 후보·설정과 확보할 파일/실측 항목 정리](docs/practice/tasks/C.md#c-p1)** — **완료**. 기기: 개인 PC/노트북. 필요: `A-R2` 확보, `A-R3` 확보. **결과: `C-R1`**. 2026-12-05 Windows x64 정적 점검: 로컬 7·9주차 소스/설정 확인, 9주차 `arm_io` 우선 후보와 현장 확인 목록을 아래 기록. Jetson 실측·연결 코드는 미완료
- [ ] **[가짜 입력으로 ROS/관측·추론·명령 변환 코드 준비](docs/practice/tasks/C.md#c-p2)** — **진행 가능**. 기기: 개인 PC/노트북; ROS 부분은 WSL/Linux. 필요: `A-R1` 확보, `A-R2` 확보, `A-R4` 확보. **결과: `C-R1`**. 합성 입력·추론·목표 미리보기 통과. ROS 실기 연결은 현장 확인 대기 · [두 모델의 CPU 재생·관절 범위 거부 확인](docs/coordination/C_hardware.md#vision-sensor-20261215) · [기본 및 목표 여유 조건의 IK·관절 거부 검사](docs/coordination/C_hardware.md#face-sensor-20261216)
- [ ] **[XY 보정·Z/yaw 구성과 가림/stale 검사 절차 준비](docs/practice/tasks/C.md#c-p3)** — **진행 가능**. 기기: 개인 PC/노트북. 필요: `A-R2` 확보, `A-R3` 확보, `A-R4` 확보. **결과: `C-R7`**. 저장 사진과 합성 입력으로 바닥 XY·yaw 후보 및 유실 처리 확인. [미사용 50회 YOLO·관절 제어의 유실과 명령 차단 검사](docs/coordination/C_hardware.md#side-cube-yolo-frozen). 실제 중심 XYZ 및 yaw 오차는 현장 대기 · [증류 학생의 유실 구간과 명령 유지 검사](docs/coordination/C_hardware.md#setdown-top-20261215) · [상단 카메라의 회전각 유실과 제한 시간 확인](docs/coordination/C_hardware.md#vision-sensor-20261215) · [새 학생의 검출값·관절에서 검증 관측 재구성](docs/coordination/C_hardware.md#face-sensor-20261216)
- [x] **[보유 영상·검출 자료로 오프라인 검출 점검](docs/practice/tasks/C.md#c-p4)** — **완료**. 기기: 개인 PC/노트북; 원격 Jetson 접근은 가능할 때만. 필요: `C-R2` 확보. **결과: `C-R2`**. Orin GPU에서 학습 완료 YOLO pose 모델로 저장 검증 사진 10장과 이번 실측 사진 2장 추론. 클래스별 검출·누락과 파일 SHA256 기록. [C-R2 실측](docs/coordination/C_hardware.md#jetson-only-20261209) · [새 파란 큐브 YOLO 학습·상단 영상 유실 실측](docs/coordination/C_hardware.md#side-cube-yolo-20261211) · [학생의 카메라 제어 개발 45/50 → 47/50, 새 배치 90/100](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [YOLO 검출과 증류 학생의 시뮬레이션 100쌍](docs/coordination/C_hardware.md#setdown-top-20261215) · [동일 YOLO와 새 카메라 학생의 100회 비교](docs/coordination/C_hardware.md#vision-sensor-20261215) · [면 착지 학생의 YOLO 검출과 오프라인 추론 검사](docs/coordination/C_hardware.md#face-sensor-20261216)

### 실습실에서 이어서

**A 박진성** · [상태 갱신](docs/coordination/A_environment.md)

- [ ] **[실제 좌표·관절·그리퍼와 시뮬레이션 대응 확인](docs/practice/tasks/A.md#a-l1)** — **추가 자료 필요**. 기기: 개인 노트북 분석 + 실습실 PC 시각화; Jetson 수집은 C. 필요: `A-R2` 확보, `C-R4` 일부, `C-R5` 일부. **결과: `A-R6`**. [두 영상의 인쇄 격자 XY 대조](docs/coordination/A_environment.md#camera-board-alignment-20261211) · [첫 IK 거부·실제 접근·유실 중단 대조](docs/coordination/A_environment.md#c-lab-update-d21d6e5). 원본 로그·독립 큐브 XYZ/yaw·driver 보정·수정 후 지연/정지 검증 대기
- [ ] **[최종 관측·제어 차이 취합 및 변경 영향 정리](docs/practice/tasks/A.md#a-l2)** — **추가 자료 필요**. 기기: 개인 노트북 + 실습실 PC. 필요: `B-R2` 확보, `C-R4` 일부, `C-R5` 일부. **결과: `A-R2`, `A-R7`**. 미등록
- [ ] **[최종 정책 기준 환경·평가/영상·제출물 검수](docs/practice/tasks/A.md#a-l3)** — **자료 대기**. 기기: 실습실 PC 또는 개인 PC; 현장 확인 이후. 필요: `B-R3` 확보, `B-R4` 미확보, `C-R6` 일부. **결과: `A-R8`**. 미등록

**B 장건호** · [상태 갱신](docs/coordination/B_training.md)

- [ ] **[공용 PC 환경 재현·선정 후보 평가·추론 지연 확인](docs/practice/tasks/B.md#b-l1)** — **실습실에서 진행**. 기기: 실습실 고사양 PC. 필요: `A-R1` 확보, `B-R1` 확보. **결과: `B-R6`**. 전달 학생 PPO를 공용 PC에서 재평가·계측하고 SHA·환경·회차 결과·지연을 기록. 개인 PC와 이전 교사 42·43의 측정은 별도 보존
- [ ] **[실제 관측 입력 호환·정책 실패 단계 확인](docs/practice/tasks/B.md#b-l2)** — **추가 자료 필요**. 기기: 실습실 PC + 개인 노트북 분석. 필요: `B-R3` 확보, `C-R4` 일부, `C-R5` 일부. **결과: `B-R7`**. C-R4 보정된 큐브 좌표·yaw와 C-R5 관절·타임스탬프 실측 대기
- [ ] **[관측 변경의 재학습 영향 검토·최종 정책/영상 고정](docs/practice/tasks/B.md#b-l3)** — **추가 자료 필요**. 기기: 실습실 PC 또는 개인 PC; 현장 확인 이후. 필요: `B-R2` 확보, `C-R4` 일부, `C-R5` 일부, `B-R8` 확보. **결과: `B-R3`, `B-R4`**. [학생 개발 평가](docs/coordination/B_training.md#b-student-42) 완료. C-R4·C-R5 실측 검토, 제출 정책 선정과 seed 0~9 전체 평가·녹화가 남아 있다.

**C 이효진** · [상태 갱신](docs/coordination/C_hardware.md)

- [x] **[Jetson 환경·설치본·driver·카메라/토픽 확인](docs/practice/tasks/C.md#c-l1)** — **완료**. 기기: Jetson 1대 + 개인 노트북 터미널. 필요: `A-R3` 확보. **결과: `C-R3`**. 실제 OS·L4T·ROS, CSI 카메라·YOLO, 설치 드라이버·설정과 관절·목표·준비 토픽 및 토크 API 확인. [C-R3 설치본](docs/coordination/C_hardware.md#jetson-only-20261209)
- [ ] **[관절·시각 수집·수동 파지·속도/단절 처리 실측](docs/practice/tasks/C.md#c-l2)** — **실습실에서 진행**. 기기: Jetson 1대; C가 유일한 모터 조작자. 필요: `C-R3` 확보. **결과: `C-R5`**. 빈 집게·큐브 파지 3쌍, 팔꿈치 단축 이동 및 상단 화면 기준 손목 정렬을 실측했다. [팔꿈치](docs/coordination/C_hardware.md#jetson-elbow-stroke-20261209) · [손목 정렬](docs/coordination/C_hardware.md#arm-lite-horizontal-wrist) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md)
- [ ] **[카메라 XY 보정·Z/yaw 추정·좌표 오차 검증](docs/practice/tasks/C.md#c-l3)** — **실습실에서 진행**. 기기: Jetson 카메라 + 실습실 PC 또는 노트북 분석. 필요: `C-R2` 확보, `C-R3` 확보. **결과: `C-R4`**. 180° 보정과 실측 판 윗면 0 mm 적용. YOLO 출력 Z는 null. 독립 다점 위치·공중 높이·yaw 검증 대기. [실측 범위](docs/coordination/C_hardware.md#arm-lite-retry-20261209) · [상단 영상 yaw 판정의 시뮬레이션 검증](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md)
- [ ] **[실제 관측→정책 추론 검사(모터 송신 없음)](docs/practice/tasks/C.md#c-l4)** — **추가 자료 필요**. 기기: Jetson 수집·추론 또는 실습실 PC 추론. 필요: `B-R3` 확보, `C-R1` 일부, `C-R4` 일부, `C-R5` 일부. **결과: `C-R6`**. 실측한 판 위 큐브 중심 +12.5 mm와 실제 관절값으로 student 추론 66건 승인. 공중 위치 오차 검증 대기. [새 입력](docs/coordination/C_hardware.md#arm-lite-retry-20261209)
- [ ] **[제한된 실제 명령부터 연결·전체 과제 반복 시험](docs/practice/tasks/C.md#c-l5)** — **추가 자료 필요**. 기기: Jetson 모터 제어·추론 또는 실습실 PC 추론. 필요: `B-R3` 확보, `C-R4` 일부, `C-R5` 일부, `C-R6` 일부. **결과: `C-R8`**. 세 번의 실물 접근과 정지를 확인했다. 마지막에는 student 목표 20건을 수신했고, 다음 목표 계산을 마쳤을 때 입력 영상이 265.3 ms가 되어 파지 전에 멈췄다. [실제 영상과 측정](docs/coordination/C_hardware.md#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md)

### 필요한 자료와 현재 확보 상태

`확보`는 근거/공유 위치가 확인된 상태, `일부`는 준비 자료만 있는 상태, `미확인`은 담당의 보유 여부 확인이 필요한 상태, `미확보`는 아직 준비되지 않은 상태입니다.

| 자료 ID | 자료·결과 | 현재 상태 | 근거·공유 위치 / 추가로 받을 내용 |
| --- | --- | --- | --- |
| `A-R1` (A) | 프로젝트 코드·bounded 학습/평가/복구 경로 | **확보** | [B 실행 안내](docs/practice/B.md), [환경 선택 코드](edl_advanced/environment_factory.py). 개인 장비별 설치는 별도 점검 |
| `A-R2` (A) | 26D 관측/6D 행동·좌표/단위 규격 | **확보** | [공통 규격](docs/practice/contract.md). 기본 제어와 bounded 후보 서명을 구분 |
| `A-R3` (A) | bounded 물리 검증·수업 규격 분석 | **확보** | [A 검증 기록](docs/coordination/A_environment.md), [수업 근거](docs/practice/course_contract_evidence.md). 기존 scripted 10/10은 이전 기기 기록; 2026-12-03 이 데스크톱 중앙 배치 1/1 별도 재현. RL 성능 아님 |
| `A-R4` (A) | 실제 관측 JSON 형식·오프라인 검사기 | **확보** | [입력 형식과 검사 방법](docs/practice/contract_replay.md). XYZ/yaw 누락·픽셀·stale 입력 거부 |
| `A-R5` (A) | B 정책의 환경·IK·접촉 실패 원인 분석 | **확보** | [12/9 이번 PC 49/50·실패 접촉 분석](docs/coordination/A_environment.md#student-currentpc-20261209)과 [219개 관측의 CPU 추론 계측](docs/coordination/A_environment.md#student-runtime-and-real-joints-20261209). B와 실패 seed 같지만 시각/좌표는 다름. [12/8 보관 결과](docs/coordination/A_environment.md#student-desktop-20261208) 보존 · [옆파지 교사·학생의 자세·해제 검증](docs/coordination/A_environment.md#side-grasp-geometry-20261211) · [상단 카메라 제어의 접근 중단과 지지 후 해제 분석](docs/coordination/A_environment.md#setdown-camera-20261215) · [카메라 증류·SAC의 낙하와 지지 후 해제 비교](docs/coordination/A_environment.md#vision-physics-20261215) · [성공 회차의 첫 바닥 접촉과 후속 꼭짓점 속도](docs/coordination/A_environment.md#corner-first-20261215) · [증류 원본 교사의 착지 기울기·해제 지지·후속 속도 재측정](docs/coordination/A_environment.md#teacher-face-20261215) · [교사 7개의 첫 접촉과 해제 지지·실패 원인 분석](docs/coordination/A_environment.md#paired-landing-20261216) · [새 학생 착지 실패와 관절 한계 초과 원인](docs/coordination/A_environment.md#face-vision-20261216) · [12/19 동결 옆파지 SAC 연결·별도 seed의 옆파지 퇴보](docs/coordination/A_environment.md#side-parent-tune-20261219); 본 학습 배치 20→18·옆파지 20→16, 후보 미선정 |
| `A-R6` (A) | 실제 관측·관절/그리퍼와 시뮬레이션 대응 검증 | **일부** | [작업판 격자 7점](docs/coordination/A_environment.md#camera-board-alignment-20261211)의 평균 XY 오차는 시뮬레이션 0.09 mm, Jetson 저장 영상 0.46 mm. [C의 실제 접근·유실 중단, 첫 IK 거부와 180° 보정](docs/coordination/A_environment.md#c-lab-update-d21d6e5) · [실측 관절 6개 분석](docs/coordination/A_environment.md#student-runtime-and-real-joints-20261209). 독립 큐브 XYZ/yaw·driver 보정·수정 후 추종/정지 실측과 원본 로그 수신 대기 · [단일 상단 YOLO와 관절값으로 시뮬레이션 50회 비교](docs/coordination/C_hardware.md#side-cube-yolo-frozen) |
| `A-R7` (A) | 최종 관측·제어 변경 합의 근거와 재학습 영향 | **미확보** | A-L2 결과. B/C 확인 근거·변경 전후·최종 버전/서명·재검사/재학습 영향 필요 |
| `A-R8` (A) | 최종 정책·평가/영상·제출물 검수 결과 | **미확보** | A-L3 결과. 선정 정책 SHA·최종 평가/영상·소스/설정/의존성·제출물 검수 필요 |
| `B-R1` (B) | 새 bounded 본 학습 run·중간 정책·설정 | **확보** | B 개인 PC의 [두 run](docs/coordination/B_training.md#b-full-comparison)에 각 120,000 step metrics, CUDA 정책·설정, 중간 ZIP 12개와 복구 파일 보관. [12/10 순수 SAC 교사 740,000스텝 모델·학습 이력·복구 체크포인트](docs/coordination/B_training.md#b-reward-only-teacher) · [GPU 증류 run과 학생 ZIP](docs/coordination/B_training.md#b-fulltask-student-kd) · [합격 옆파지 교사·동결 replay·256×224 학생 가중치](docs/coordination/B_training.md#side-grasp-frozen) · [카메라 학생이 직접 수집한 300회와 재증류 모델 ZIP](docs/coordination/B_training.md#camera-student-redistill-20261212) · [무작위 초기화 SAC 교사 학습 시작](docs/coordination/B_training.md#setdown-sac-20261213) · [교사 5,839,872스텝 종료·3,489,792스텝에서 증류한 학생 ZIP](docs/coordination/B_training.md#setdown-student-20261214) · [무작위 초기화부터 학습한 카메라 학생과 4,096스텝 SAC](docs/coordination/B_training.md#vision-scratch-20261215) · [면 착지 교사 무작위 초기화·CUDA 갱신·첫 복구 파일](docs/coordination/B_training.md#face-setdown-20261215) · [면 착지 교사 5,213,184스텝 중단 및 복구 파일 보존](docs/coordination/B_training.md#teacher-paired-20261216) · [면 착지 교사 3개로 시연 1,584회와 카메라 SAC 6,144스텝](docs/coordination/B_training.md#face-student-20261216) |
| `B-R2` (B) | 동일 조건 평가·단계별 실패 로그 | **확보** | [12/4 SAC 비교](docs/coordination/B_training.md#b-full-comparison)와 [12/5 보정 교사 평가](docs/coordination/B_training.md#b-first-lift) 보관. [12/10 보상 전용 교사](docs/coordination/B_training.md#b-reward-only-teacher)의 개발 배치 성공은 120,000·480,000스텝 각 0/50, 560,000스텝 10/50, 600,000스텝 12/50, 660,000스텝 23/50, 680,000스텝 29/50, 720,000스텝 39/50, 740,000스텝 48/50. [교사와 축소 학생 모두 기존 48/50, 고정 후 새 배치 45/50](docs/coordination/B_training.md#b-fulltask-student-kd) · [옆파지 최종 개발 46/50·46/50, 미사용 49/50·46/50](docs/coordination/B_training.md#side-grasp-frozen) · [카메라 개발 기존 47/50·재증류 최고 46/50, 운반 중 끝 하중 이탈 기존 1회·후보 1–3회](docs/coordination/B_training.md#camera-student-redistill-20261212) · [기존 학생 출발 자세별 옆파지 36/36·32/36, 공중 해제 72/72와 새 교사 첫 개발 0/36](docs/coordination/B_training.md#setdown-sac-20261213) · [3,489,792스텝 별도 200회 193/200과 실패 7회 분석](docs/coordination/B_training.md#setdown-3489792-ordinary-200) · [증류 학생 기존 197/200·신규 193/200·시작 자세 변경 174/180](docs/coordination/B_training.md#setdown-student-20261214) · [상단 카메라 기본 14/100·모서리 42/100·정답 97/100](docs/coordination/B_training.md#setdown-camera-eval-20261215) · [같은 카메라로 기존 72회·증류 91회·SAC 85회 성공](docs/coordination/B_training.md#vision-scratch-20261215) · [기존 교사 재검증과 새 교사의 착지 조건별 평가](docs/coordination/B_training.md#face-setdown-20261215) · [교사 7개에 동일한 무작위 자세 200개씩 적용, 안전 착지 최고 148/200](docs/coordination/B_training.md#teacher-paired-20261216) · [카메라 SAC 기본 제어 두 표본에서 기존 178/200·안전 142/200](docs/coordination/B_training.md#face-student-20261216) |
| `B-R3` (B) | 전달용 선정 정책 묶음(최종 고정은 별도) | **확보** | [학생 전달 ZIP과 SHA256](docs/coordination/B_training.md#b-student-delivery), [C 수신·추론 및 실물 접근 인계](docs/coordination/C_hardware.md#lab-handoff-20261209) 확인. B-P4 전달 완료. 최종 제출 정책 고정·실물 전체 성공은 별도 |
| `B-R4` (B) | 최종 고정 정책의 seed 0~9 평가·전체 영상 | **미확보** | 정책 42·43의 100/100은 개발 seed 61000~61049 결과다. C 실측 검토와 제출 정책 고정 후 seed 0~9 전체 평가·녹화 예정. |
| `B-R5` (B) | B 개인 학습 장비의 설치·bounded smoke 출력 | **확보** | Windows 11 x64 / RTX 5060. pip check 정상, 테스트 72개 통과. [GPU 점검 기록](docs/coordination/B_training.md#b-gpu-check) 및 B PC의 `runs/B_setup_cuda_20261204-001659-676/metrics.json` |
| `B-R6` (B) | 실습실 PC 재현 평가·predict 추론 지연 | **미확보** | 전달 학생 PPO의 SHA·OS·의존성·평가 결과·predict p50/p95를 공용 PC에서 기록해야 함. [A 개인 PC 계측](docs/coordination/A_environment.md#student-runtime-and-real-joints-20261209)은 공용 PC 측정을 대체하지 않음. 이전 교사 42·43 기록 보존 |
| `B-R7` (B) | 실제 관측의 정책 입력 호환·실패 단계 분석 | **미확보** | B-L2 결과. C의 실제 관측/dry-run과 모델·서명·입출력 호환·원인/재학습 검토 필요 |
| `B-R8` (B) | 규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가 | **확보** | [후보 42로 학습한 학생 단독 평가 49/50](docs/coordination/B_training.md#b-student-42). [별도 순수 강화학습 교사](docs/coordination/B_training.md#b-reward-only-teacher)는 단독 행동 검사를 통과했다. 740,000스텝 독립 개발 배치는 파지 50/50·상승 49/50·배치 48/50이었고 CPU 재실행의 회차별 결과도 일치했다. [이 교사로 지도 증류한 6D 학생의 행동 출처와 평가](docs/coordination/B_training.md#b-fulltask-student-kd) · [규칙 보정 없는 옆파지 교사와 증류 학생의 단독 평가](docs/coordination/B_training.md#side-grasp-frozen) · [동결 학생의 yaw 변경 후 카메라 개발 47/50, 새 배치 90/100](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [카메라 26D로 직접 행동한 학생의 지도 재증류와 채점](docs/coordination/B_training.md#camera-student-redistill-20261212) · [새 SAC 교사 복원·행동 검사 통과, 95% 달성 미확인](docs/coordination/B_training.md#setdown-sac-20261213) · [3,489,792스텝 단독 행동 확인, 기본 96.50%·변경 자세 구역 기준 미달](docs/coordination/B_training.md#setdown-3489792-ordinary-200) · [256×224 학생의 무보정 6D 행동 확인·지도 증류 이력](docs/coordination/B_training.md#setdown-student-20261214) · [상단 YOLO·관절 입력을 쓴 학생의 행동 출처 재확인](docs/coordination/B_training.md#setdown-camera-eval-20261215) · [새 학생의 무보정 6D 행동과 증류 이력·SAC 480회 갱신](docs/coordination/B_training.md#vision-scratch-20261215) · [증류 91회와 SAC 85회의 파지·낙하·가치망 분석](docs/coordination/B_training.md#vision-sac-diagnosis-20261215) · [면 착지 교사 49,152스텝 행동 출처 통과, 95% 미확인](docs/coordination/B_training.md#face-setdown-20261215) · [동결 교사 7개 단일 actor 확인과 재실행 대조](docs/coordination/B_training.md#teacher-paired-20261216) · [YOLO 학생의 6축 행동·증류 이력·SAC 576회 갱신 검증](docs/coordination/B_training.md#face-student-20261216) · [12월 18일 SAC 추가 학습과 1,000쌍 평가](docs/experiments/2026-12-18/README.md) |
| `C-R1` (C) | 수업 코드 사본·C의 관측/추론/명령 연결 코드 | **일부** | 수업 코드 분석 근거와 9주차 `arm_io` 후보·설정은 확보. Jetson–WSL 실시간 입력과 B-R3 26D/6D, 실제 접근 목표 전송 확인. 전체 실물 연속 제어는 미검증. [12/9 인계](docs/coordination/C_hardware.md#lab-handoff-20261209)  [새 SAC·YOLO 연결 및 임의 시간 상한 해제 준비](docs/coordination/C_hardware.md#runtime-limits-20261212). 새 설정의 현장 검증 대기 · [카메라 학생의 로봇 입력 형식·IK 오프라인 재생](docs/coordination/C_hardware.md#vision-sensor-20261215) · [면 착지 학생 오프라인 인계본·실기 미검증](docs/coordination/C_hardware.md#face-sensor-20261216) |
| `C-R2` (C) | YOLO 검출 가중치·메타데이터·기존 영상·검출 근거 | **확보** | 기존 JPG·라벨 51쌍, 검증 사진 10장, Jetson 모델·메타데이터·설정 해시 확보. ARM-lite 재배치 직후 서로 다른 촬영 시각 40개 중 23개에서 파란 큐브 검출. [모델 정보](docs/coordination/C_hardware.md#jetson-only-20261209) · [재시도 입력](docs/coordination/C_hardware.md#arm-lite-retry-20261209) · [새 파란 큐브 YOLO 학습·실제 영상·동결 정책의 50회 센서 검증](docs/coordination/C_hardware.md#side-cube-yolo-frozen) · [동결 검출기와 학생의 yaw 전후 평가](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [증류 학생의 YOLO11n 검출·기본/모서리 yaw·실물 영상 59프레임](docs/coordination/C_hardware.md#setdown-top-20261215) · [YOLO11n 가중치와 792회 시연·세 학생의 검출 근거](docs/coordination/C_hardware.md#vision-sensor-20261215) · [1,584회 YOLO11n 상자·메타데이터와 검출 근거](docs/coordination/C_hardware.md#face-sensor-20261216) |
| `C-R3` (C) | 현장 Jetson 실행본·driver·ROS/카메라 설정 기록 | **확보** | Orin NX, Ubuntu 22.04.5, L4T 36.3.0, ROS 2 Humble·Domain 6. CSI 카메라, 시리얼, 7·9주차 패키지, 보호 드라이버 및 ARM-lite 수업 CAD 대조. [Jetson 설치본](docs/coordination/C_hardware.md#jetson-only-20261209) · [제품 자료](docs/coordination/C_hardware.md#arm-lite-retry-20261209) |
| `C-R4` (C) | 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 | **일부** | 사용자 실측 판 윗면 0 mm, 보드 위 큐브 중심 +12.5 mm. 탑뷰 180° 보정 적용. 다점 XY·yaw와 공중 XYZ 오차 검증 대기. [실측과 관측](docs/coordination/C_hardware.md#arm-lite-retry-20261209) · [미사용 50회의 위치·yaw별 유실과 프레임별 추정 오차](docs/coordination/C_hardware.md#side-cube-yolo-frozen) · [시뮬레이션의 같은 프레임에서 yaw 추가 채택 53건과 각도 오차](docs/coordination/C_hardware.md#side-cube-yaw-20261212) · [시뮬레이션에서 학생이 사용한 XYZ·yaw 오차](docs/coordination/C_hardware.md#setdown-top-20261215) · [학습 분리 6,292쌍의 모의 XYZ·yaw 오차](docs/coordination/C_hardware.md#vision-sensor-20261215) · [분리한 12,346개 모의 입력의 XYZ·yaw 오차](docs/coordination/C_hardware.md#face-sensor-20261216) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md) |
| `C-R5` (C) | 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측 | **일부** | 첫 회차는 마지막 목표 수신 249.7 ms 후 위치 유지, 어깨 굽힘 +22.06°. 마지막 회차는 275.6 ms 후 위치 유지, 팔꿈치 +16.52°. 종료 후 6축 모두 16회 연속 토크·움직임 0. [첫 회차](docs/coordination/C_hardware.md#arm-lite-retry-20261209) · [마지막 회차와 종료 실측](docs/coordination/C_hardware.md#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md) |
| `C-R6` (C) | 실제 관측→정책 추론의 모터 송신 없는 검사 결과 | **일부** | 실측 판 높이로 계산한 마지막 구동 전 미리보기 66건 승인, 오래된 입력 7건 차단. [기존 회차](docs/coordination/C_hardware.md#jetson-retry-20261209) · [실물 관측](docs/coordination/C_hardware.md#arm-lite-retry-20261209) |
| `C-R7` (C) | XY 보정·Z/yaw·가림/stale 검사 준비 도구/절차 | **일부** | 수정한 검출기에서 영상 발행부터 관측 수신까지 p95 124.61 ms. 실물에서 큐브 가림에 따른 검출 유실과 명령 계산 중 입력 영상 만료를 각각 관측했다. 다음 작업은 같은 프레임 기준으로 영상 수신·YOLO·목표 계산 지연을 나눠 재는 것이다. [가림](docs/coordination/C_hardware.md#arm-lite-live-camera) · [계산과 수신 시각](docs/coordination/C_hardware.md#arm-lite-term-final) · [동결 정책의 XYZ·yaw 250 ms 이상 공백 44/46회, 각 최장 30초](docs/coordination/C_hardware.md#side-cube-yolo-frozen) · [기본 64회·모서리 36회 시간 초과 시 회전각 유실 재현](docs/coordination/C_hardware.md#setdown-top-20261215) · [150 ms 회전각 추적과 관측 유실 검사](docs/coordination/C_hardware.md#vision-sensor-20261215) · [새 학생 관측 유실과 관절 범위 진단](docs/coordination/C_hardware.md#face-sensor-20261216) |
| `C-R8` (C) | 제한된 실제 제어·전체 과제 시험 결과 | **일부** | B-R3 student가 세 회차에서 각각 14건, 12건, 20건의 목표를 보내 실제 팔을 움직였다. 세 회차 모두 파지 전에 정지했다. [첫 회차](docs/coordination/C_hardware.md#arm-lite-retry-20261209) · [접근 영상과 마지막 회차](docs/coordination/C_hardware.md#arm-lite-term-final) · [12월 18일 옆파지 실측과 24e4187 복원](docs/experiments/2026-12-18/README.md) |

<!-- TEAM_DASHBOARD_END -->

### 작업·자료가 준비되면 어떻게 반영하나요?

1. 각자 담당 문서 하나의 **README 진행판 입력** 표에서 작업 체크, 자료 상태, 실제 근거·공유 위치를 갱신합니다. [A](docs/coordination/A_environment.md) / [B](docs/coordination/B_training.md) / [C](docs/coordination/C_hardware.md).
2. 코드·검사와 본인 담당 문서를 main에 commit·push합니다. **README의 자동 생성 부분은 직접 고치지 않습니다.**
3. GitHub Actions의 **Sync team dashboard**가 최신 main의 세 문서를 읽고 README만 갱신합니다. 다음 작업 전에는 봇 커밋까지 pull합니다.

자료를 확보하거나 작업을 완료했다는 사실을 담당자가 기록해야 반영됩니다. 코드가 존재하거나 main에 올라왔다는 이유로 실측·학습 성공을 자동 확정하지 않습니다. 모델·규격이 바뀌면 관련 검증 체크를 해제하고 영향을 받는 자료 상태도 다시 갱신합니다. `runs/` 자료는 README의 경로만으로 다른 PC에 생기지 않습니다.

로컬 미리보기 또는 Actions 쓰기가 차단된 경우:

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/update_team_dashboard.py
.\.venv\Scripts\python.exe scripts/update_team_dashboard.py --check
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python scripts/update_team_dashboard.py
./.venv/bin/python scripts/update_team_dashboard.py --check
```

이 도구는 시뮬레이션·학습·ROS 패키지 설치 없이 Python 표준 라이브러리만 사용합니다. 자동 게시의 실제 실행 여부는 GitHub Actions에서 확인합니다. 자세한 갱신 규칙과 자동 push가 거부될 때의 대체 절차는 [팀 협업](docs/coordination/README.md)을 따릅니다.

## 1. 무엇을 만드는 프로젝트인가요?

로봇은 물체 위치와 관절 상태를 입력받고, 학습된 모델로 다음 움직임을 결정합니다.

| 구성 | 하는 일 | 담당 |
| --- | --- | --- |
| 시뮬레이션 환경 | 가상 로봇·큐브를 움직이고 관측값과 성공 여부를 계산 | A |
| 보상·학습·평가 | 좋은 행동에 점수를 주고, 반복 학습한 모델의 성능을 비교 | B |
| 카메라·실제 로봇 연결 | 실제 물체와 관절 상태를 읽고, 모델의 결정을 실제 움직임으로 변환 | C |

과제의 주요 성공 조건은 다음과 같습니다.

- 25mm 큐브를 집어 작업면에서 들어 올린 뒤 목표 영역으로 운반합니다.
- 중심 (0.390, 0.000)m, 한 변 50mm인 목표 영역에 내려놓고 그리퍼를 완전히 엽니다.
- 큐브 밑면 전체가 목표 안에 놓인 상태를 2초 유지해야 하며, 유지 완료까지 총 30초 이내여야 합니다.
- 큐브를 밀기만 하거나 잡은 채 목표에 도착한 경우는 전체 성공이 아닙니다.

시작 위치·회전 범위와 전체 평가 조건은 [요구사항](docs/requirements.md)을 확인하세요.

## 2. 지금 어디까지 구현되어 있나요?

| 구분 | 현재 범위 | 다음에 할 일 |
| --- | --- | --- |
| 시뮬레이션 | 단일 큐브 환경, 관측·행동, 성공·실패 판정, 수동 동작 진단 코드 | 각자 환경에서 실행하고 실제 장비와 차이 확인 |
| 학습·정책 평가 | B 장건호가 12/4 bounded SAC 보상을 비교하고, 12/5에는 시연 학습과 첫 파지 보정을 적용한 두 후보로 같은 50개 초기 자세에서 각각 50/50을 달성했다. [개발 평가·전달 파일](docs/coordination/B_training.md#b-first-lift) | C의 후보 수신, 공용 PC 재현, 실제 관측 확인 후 제출 정책 고정과 seed 0~9 평가·녹화 |
| 실제 로봇 | 기존 수업 ROS 2 환경을 활용하는 점검 안내 | 카메라 좌표 추정과 실제 정책 제어 연결 구현 |
| 공동 작업 | 담당별 실습 안내, 규격 확인표, 결과 기록 양식 | 담당 파일 분리, main 직접 공유와 공통 규격 확인 |

**현재 코드는 실제 로봇 연동이 끝난 완성본이 아닙니다.** 시뮬레이션의 26차원 관측·6차원 행동은 팀 검토가 필요한 초안입니다. 실제 카메라에서 이 입력을 만드는 코드와 정책 출력을 실제 제어로 바꾸는 코드는 아직 구현해야 합니다.
학습 진행량과 모델 성공률은 별개이며, 수동 제어 진단 결과도 학습 모델의 성능과 구분합니다.

13주차 원본에서 재사용한 부분과 Advanced 변경점, 별도 제어 후보의 검증은 [13주차 → Advanced 변경 기준](docs/week13_adaptation.md)에 정리했습니다. 제어 후보는 기존 학습 실행에 자동 적용되지 않습니다.

## 3. 나는 무엇을 하면 되나요?

작업 분야는 A 박진성 / B 장건호 / C 이효진입니다. **공통 준비 → 최신 main pull → 필요한 파일 수정·검증 → commit → 최신 main rebase → main push** 순서로 진행합니다. 누구나 공통 파일과 다른 분야의 파일도 직접 수정할 수 있습니다. 규격을 바꾸면 변경 전후·검사·모델 호환/재학습 영향을 기록하고, 기존 결과와 실제 장비의 미확정 상태를 보존합니다.

| 담당 | 맡을 일과 주로 볼 파일 | 실습 순서 | 팀에 전달할 결과 |
| --- | --- | --- | --- |
| A 박진성 | 환경·물리·관측·행동·판정: `env.py`, `observation.py`, `task.py` | 설치 → 모델 점검 → 수동 파지·운반 → 실제 장비와 규격 비교 | 점검 결과, 환경 변경 내용, 관측·행동 규격 |
| B 장건호 | 보상·학습·평가: `reward.py`, `train.py`, `evaluate.py` | 설치/규격 확인 → bounded 새 학습 → 중간 평가 → 동일 조건 개선 비교 | 실험 설정, 평가 결과, 선정 모델과 실행 정보 |
| C 이효진 | 카메라·좌표 변환·ROS 2·실제 제어 | 장비 확인 → 관절값 수신 → 카메라 확인 → 규격 합의 → 연결 코드 구현 | 실제 관측/제어 규격, 보정 결과, 연결 코드 |

각 담당의 시작 문서:

- **A:** [시뮬레이션 실습](docs/practice/A.md)
- **B:** [보상·학습·평가 실습](docs/practice/B.md)
- **C:** [Jetson·ROS 2·카메라 실습](docs/practice/C.md)

C의 실제 연결 코드는 추가 개발 대상입니다. 이 저장소에는 기존 수업 ROS 2 패키지 완성본이 포함되어 있지 않으므로, C 안내에서 학교 workspace를 확인하는 단계가 필요합니다.

## 4. 실습실 전과 현장에서는 어떻게 이어지나요?

전체가 한 단계씩 함께 멈춰 기다리는 방식이 아닙니다. **담당 정보 공유 → 구현 → main 취합을 필요한 부분마다 반복**합니다. 위 체크리스트가 현재 작업·자료 상태의 기준입니다.

| 구간 | 진행할 일 | 다음으로 넘어갈 근거 |
| --- | --- | --- |
| 실습실 이전, 병행 | A 환경 검증/실패 분석, B bounded 학습·평가, C 코드·보정/검사 절차 준비 | 코드·run/평가·필요 자료를 각 담당 문서에 기록 |
| 현장 1, C 중심 | Jetson·공용 PC 환경/설치본 확인, 기존 가중치·설정 확보, 관절/카메라 수신 | 현재 driver·실행법·토픽·자료 위치 확인 |
| 현장 2, C 실행·A 대조 | 실제 XYZ/yaw·관절/시각·그리퍼/속도/timeout 검증 | 보정·실측 오차와 유실 시 동작 기록 |
| 현장 3, A/B/C | 실제 관측 → 정책 추론 → IK/목표 출력, 모터 송신 없이 검사 | 선정 정책/서명과 실제 입력·출력 호환 확인 |
| 현장 4, C 조작·공동 분석 | 제한된 실제 명령부터 연결 후 전체 과제 반복 | 실제 단계별 동작·실패 원인 기록 |

B의 시뮬레이션 학습은 C 실측을 기다리지 않고 진행할 수 있습니다. 다만 최종 실물 관측을 바꾸면 재학습 영향도 검토합니다. A의 scripted 10/10은 물리 진단이며 B의 RL 성공률이 아닙니다. 단계별 명령·통과 조건은 [팀 진행표](docs/practice/team_workflow.md)와 담당별 실습 안내를 참조하세요.

## 5. 폴더와 파일은 무엇인가요?

아래 경로는 모두 이 저장소의 최상위 폴더를 기준으로 합니다.

| 경로 | 들어 있는 내용 | 언제 확인하나요? |
| --- | --- | --- |
| [`practice.md`](practice.md) | 복사할 명령어와 담당별 안내로 이어지는 공통 시작 문서 | 첫 실습과 매 실습 시작 |
| [`docs/practice/`](docs/practice/) | A/B/C 실습, 공통 규격, 결과 양식, 취합 절차 | 실제 작업 순서를 따라갈 때 |
| [`docs/coordination/`](docs/coordination/README.md) | A/B/C 담당별 정보 파일, 비동기 규격 확인·업데이트 방법 | 팀원이 올린 정보 확인·내 정보 갱신 |
| `docs/lab_reports/` | 기존 실습·분석 이력. 신규 작성은 선택 | 과거 결과 확인 |
| [`edl_advanced/`](edl_advanced/) | 팀 프로젝트용 Python 구현 | 환경·보상·학습 코드를 수정할 때 |
| [`configs/advanced.json`](configs/advanced.json) | 환경·제어·학습 설정 | 실험 조건 확인·변경 |
| [`scripts/`](scripts/) | 모델 점검, 파지 진단, 학습 실행·상태 확인 등 실행 도구 | 담당 안내의 명령 실행 |
| [`tests/`](tests/) | 환경·보상·성공 판정·복구 기능 검사 | 코드 수정 후 기존 동작 확인 |
| [`starter/`](starter/) | 수업 제공 원본 코드·로봇 모델과 원본 확인 정보 | 모델 참조·제공 코드 비교. 원본 수정 금지 |
| [`docs/`](docs/)의 나머지 문서 | 요구사항, 설계, 실험 계획, 진단·개발 기록 | 특정 기능을 더 자세히 알아볼 때 |
| `requirements-simulation.txt` | 시뮬레이션 실행에 필요한 Python 패키지 목록 | A 설치 단계 |
| `requirements-training.txt` | 학습·평가에 필요한 Python 패키지 목록 | B 설치 단계 |
| `requirements-*.lock.txt` | 검증 환경의 패키지 버전 기록 | 환경 재현·설치 차이 확인 |
| [`AGENTS.md`](AGENTS.md) | AI 도구가 작업할 때 지킬 저장소 규칙 | AI 도구와 함께 코드를 수정할 때 |

다음은 **각 PC에만 생성되는 폴더**로, GitHub에서 보이지 않는 것이 정상입니다.

| 로컬 경로 | 용도 | 공유 방법 |
| --- | --- | --- |
| `.venv/` | 해당 PC의 Python 실행 환경 | 복사하지 않고 PC별 설치 |
| `runs/` | 학습 모델·체크포인트·로그·평가 JSON | 선정 결과를 별도 파일로 전달 |
| `course_materials/` | 학교 제공 원본 자료를 보관하는 선택적 폴더 | 수업 제공 경로에서 각자 확보 |

## 6. 실제 코드는 어느 파일을 보면 되나요?

아래 파일은 `edl_advanced/` 안에 있습니다. 실행 명령은 직접 추측하지 말고 담당별 실습 안내를 사용하세요.

| 파일 | 역할 | 주 담당 |
| --- | --- | --- |
| `env.py` | 로봇·큐브 환경, 행동 적용, IK와 제어 한계, step/reset | A |
| `observation.py` | 모델에 입력할 관측 배열과 정규화 | A, C와 협의 |
| `task.py` | 파지·상승·해제·목표 영역·유지 시간 판정 | A |
| `reward.py` | 기본/개선 보상 계산 | B |
| `train.py` | SAC 학습, 모델·설정·로그 저장 | B |
| `evaluate.py` | 저장된 모델로 여러 시작 조건을 평가 | B |
| `checkpoint.py` | 학습 상태 저장·검증·복구 | B |

`starter/week12/`는 두 큐브 접촉 수업 실습 원본이며 미완성 TODO를 포함합니다. **현재 Advanced 프로젝트 실행은 `edl_advanced/`와 `scripts/`를 사용합니다.** 실제 ROS 제어와 카메라 연결의 추가 구현 위치는 공통 규격을 합의한 뒤 C가 담당 문서에서 명시합니다. 새 연결 영역은 `edl_hardware/`, `ros2/`, `scripts/hardware/`로 예약합니다.

## 7. 코드는 어떻게 합치고 모델은 어떻게 전달하나요?

누구나 **main에서 필요한 파일을 수정·검증하고 commit → pull --rebase → push**합니다. 다른 팀원은 main을 pull하면 됩니다. 공통 설정·의존성·규격표도 직접 수정할 수 있으며 A 취합과 사전 승인은 필요하지 않습니다. 미완성 실험이나 저장소 규칙상 필요한 경우에는 작업 브랜치와 PR을 사용합니다. 구체적인 명령은 [협업 안내](docs/coordination/README.md)에 있습니다.

- GitHub: 코드·설정·문서·실습 결과 요약 공유.
- ROS 2: 실행 중인 센서값·관절값·명령 전달.
- 모델 파일: B가 정책·설정·코드 버전·평가 결과를 묶어 C에게 별도 전달.

GitHub에 push해도 Jetson에서 자동 실행되지 않으며, `runs/`의 모델도 자동 업로드되지 않습니다. 관측·행동 규격을 바꿀 때는 기존 모델의 재사용/재학습 여부를 함께 확인합니다.

## 8. 더 자세한 설명과 최종 제출

| 궁금한 것 | 문서 |
| --- | --- |
| 정확한 과제 조건·평가·제출 | [요구사항](docs/requirements.md) |
| 환경 설치와 모델 점검 원리 | [시뮬레이션 구성](docs/simulation_setup.md) |
| 수동 파지·운반 실험과 한계 | [파지 진단](docs/grasp_diagnostic.md), [전체 동작 진단](docs/pick_place_diagnostic.md) |
| 보상·SAC 설정·모델 평가 | [학습 안내](docs/training.md), [보상 설명](docs/B_reward_notes.md) |
| 기본/개선 보상의 비교 계획 | [실험 계획](docs/experiment_plan.md) |
| 제공 코드와 팀 구현의 차이 | [제공 코드 분석](docs/starter_audit.md) |
| 과거 구현·점검 이력 | [개발 기록](docs/status.md) — 현재 진행률은 실행 결과로 확인 |

최종 제출물은 **소스·최종 정책·설정·의존성·실행법을 포함한 ZIP**, **보고서 PDF**, **선정한 정책·설정으로 seed 0~9 전체 시험을 담은 시뮬레이션 영상**입니다. 최종 평가 전에 요구사항 문서의 세부 조건을 함께 확인하세요.
