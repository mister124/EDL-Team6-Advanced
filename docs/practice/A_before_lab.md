# A 박진성 — 실습 전 준비와 현장 할 일

OS별 설치·셸 선택은 [공통 준비 안내](ai_task_workflow.md)를 따른다. Windows는 PowerShell, Ubuntu/macOS는 Bash 블록 중 하나만 실행한다. 입력 명령도 Bash·zsh 공통 문법을 사용한다. ROS·드라이버 명령은 Ubuntu/Jetson에서 실행하며 PC용 torch 설치를 Jetson에 적용하지 않는다.

> 2026-12-03: 아래 기존 학습 유지·인계 절차는 과거 상황의 기록이다. 현재는 A 결과를 출발점으로 [B가 새 baseline 학습](B.md)을 시작하며 이전 모델 인계는 필수가 아니다. 기존 프로세스·실험·보고서는 보존한다. A의 최신 우선순위는 [A 인계](../coordination/A_environment.md)를 따른다.

현재 역할은 A 박진성 / B 장건호 / C 이효진이다. 원본 제안서의 배정보다 이 변경사항을 우선한다. [전체 진행표](team_workflow.md)의 공통 규격은 [담당 정보 공유](../coordination/README.md)에 따라 관련 담당자의 인계 문서 대조로 결정하며 공통 규격표는 A가 취합한다.

## 1. 지금 진행 중인 학습은 마칠 때까지 유지

역할 변경 때문에 학습을 중지하거나 재시작하지 않는다. 이미 시작한 improved 실험은 비교 자료로 보존하고 결과를 B 장건호에게 인계한다. 학습 폴더에서는 환경·보상·설정을 수정하지 않는다.

별도 PowerShell, 저장소 루트에서 다음 명령으로 실제 실험 이름을 찾는다.

**Windows PowerShell**

```powershell
Get-ChildItem runs -Directory -Filter "improved_*" | Select-Object Name
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
find runs -maxdepth 1 -type d -name "improved_*" -print
```

이후 다음 명령의 실험 이름을 실제 폴더명으로 지정한다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/training_status.py improved_20261202-141907
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python scripts/training_status.py improved_20261202-141907
```

완료 기준은 `status: completed`, `metrics.json`의 저장·재로딩·추론 검사 통과다. progress의 100%만으로 완료를 단정하지 않는다. 오류이면 로그를 보존하고 B와 원인을 확인한다. 터미널이 열려 있다는 것만으로 학습 완료를 의미하지도 않는다.

## 2. A가 맡을 범위 이해

| A 박진성이 맡을 일 | B 장건호에게 인계할 일 | C 이효진과 같이 확인 |
| --- | --- | --- |
| 환경 reset/step·IK·관측·행동·접촉·성공 판정 | 보상 설계·학습·평가·성능 비교 | 좌표·관절 순서/방향·실제 센서·제어 규격 |

수동 파지 성공과 학습 정책 성공은 다른 검사다. 수동 진단은 6관절 경로를 제어할 수 있지만, 학습 환경은 손끝 XYZ 이동과 손목·그리퍼 행동을 IK로 변환한다. 수동 성공만으로 정책 행동 경로가 항상 잘 작동한다고 결론 내리지 않는다.

## 3. 실습 전에 혼자 할 수 있는 검사

[A 기본 안내](A.md)의 설치·모델·중앙 수동 진단을 수행한다. 기존 결과를 덮어쓰지 않는다.

초기 자세의 XYZ 행동 방향과 관절 제한 후 명령 위치는 다음으로 확인한다. 물리 이동·실제 제어 없이 명령 관절값의 FK만 계산한다.

**Windows PowerShell**

```powershell
$mapping = "runs/checks/A_mapping_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_action_mapping.py --output $mapping
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
mapping="runs/checks/A_mapping_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python scripts/check_action_mapping.py --output "$mapping"
```

현재 점검에서는 X 후퇴 요청의 관절 증분 제한 후 오차가 커지는 사례가 재현됐다. 출력의 `full_request_error_after_joint_limit_m`는 전체 요청과의 차이이며 요청 축소의 영향도 포함할 수 있다. `solver_error_m`와 실제 명령 FK를 함께 비교한다. [A 점검 기록](../lab_reports/20261202_A_preflight.md)에 수치와 한계를 기록했다.

해당 문제를 검사하는 별도 후보는 구현되어 있다. 기본 환경을 바꾸지 않고 비교하려면 새 출력 이름으로 다음을 실행한다.

**Windows PowerShell**

```powershell
$candidate = "runs/checks/A_candidate_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_action_mapping.py --candidate --output $candidate
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
candidate="runs/checks/A_candidate_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python scripts/check_action_mapping.py --candidate --output "$candidate"
```

후보의 원본 재사용 범위·수정 이유·검사 한계는 [13주차 변경 기준](../week13_adaptation.md)에 있다. 기존 모델로 후보 환경을 평가하거나 후보를 사용한 새 장기 학습을 바로 시작하는 명령은 아직 제공하지 않는다. 팀 규격과 채택 여부를 검토한 뒤 환경 버전과 실행 경로를 함께 갱신한다.

학습된 정책의 동작은 새 진단 명령으로 추적할 수 있다. 현재 baseline은 학습 완료되어 사용할 수 있다.

**Windows PowerShell**

```powershell
$trace = "runs/baseline_02/checkpoint_evaluations/A_trace_$(Get-Date -Format yyyyMMdd-HHmmss).jsonl"
.\.venv\Scripts\python.exe scripts/diagnose_policy.py --run-dir runs/baseline_02 --model final --episodes 3 --seed-start 20010 --output $trace
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
trace="runs/baseline_02/checkpoint_evaluations/A_trace_$(date +%Y%m%d-%H%M%S).jsonl"
./.venv/bin/python scripts/diagnose_policy.py --run-dir runs/baseline_02 --model final --episodes 3 --seed-start 20010 --output "$trace"
```

결과는 무창으로 실행되고 에피소드마다 요약을 출력한다. 전체 동작을 계산하므로 시간이 걸릴 수 있다. JSONL은 한 줄에 에피소드 한 개의 요약과 step 기록을 저장한다. 학습 중인 run의 미완성 final 파일을 사용하지 않는다.

| 진단값 | 확인할 의미 |
| --- | --- |
| minimum_reach_m | 손끝 기준점과 큐브 중심이 최소 얼마나 가까웠는지 |
| ik_rejection_fraction | IK가 명령을 거부한 step 비율. 축소해서 수락한 행동 비율은 포함하지 않음 |
| mean_action | 정책이 주로 어느 방향/손목/그리퍼 행동을 내는지 |
| eef_min_m / eef_max_m | 실제 손끝 기준점이 움직인 범위 |
| gripper_angle/target | 실제 그리퍼 관절과 목표값의 차이 |
| both_jaws_loaded_steps | 양쪽 jaw에 동시에 접촉력이 있었는지 |

거리는 파지 성공 판정 자체가 아니다. 기준점의 정의와 접촉을 같이 확인한다. 실제 수행한 새 명령, 검사 결과, 의심 원인과 확정 원인을 구분해서 결과 기록에 남긴다.

## 4. 아직 혼자 확정하지 않을 것

- 카메라가 실제로 제공하는 물체 XYZ/yaw와 좌표 변환값
- 실제 관절 부호·제한·장치 연결 상태
- 관측/행동 규격 변경과 기존 정책 재학습 결정

이 항목은 C의 장비 확인 결과와 B의 학습 영향을 같이 검토한다. 변경안을 준비할 수는 있지만 팀 합의 완료로 표시하지 않는다.

## 5. 담당 파일을 main에 공유

| 상대 | 전달할 것 | 요청할 확인 |
| --- | --- | --- |
| B 장건호 | baseline/improved 실험 이름·설정·원본 로그·모델·평가 결과 | 기본/개선 비교와 다음 보상 실험 |
| C 이효진 | 현재 관절/좌표/26관측·6행동 규격표 | 실제 센서에서 얻는 값·제어 인터페이스 |
| 공동 | 수동 진단과 정책 동작 추적 결과 | 바꿀 규격, 확인 담당, 재학습 영향 |

학습 결과는 `runs/`에 있으므로 GitHub만 받아서는 접근할 수 없다. 모델·설정·소스 스냅샷·해시·평가 원본을 별도 공유한다. GitHub의 [A 담당 파일](../coordination/A_environment.md)에 분석 요약·실행법·질문을 갱신한다. 별도 메모장 기록은 필수가 아니다.

## 6. 실습 현장에서 A가 진행할 순서

1. 노트북에서 모델 점검 결과를 보여준다.
2. C가 확인한 실제 관절·좌표·그리퍼와 시뮬레이션을 대조한다.
3. B와 정책이 접근/파지에 실패하는 구간을 같이 본다.
4. 각자 담당 파일을 main에 올리고 문서에서 대조한 뒤 공통 규격표의 관련 항목을 확정/미확정으로 갱신한다.
5. 필요한 환경 수정안을 A 담당 영역에서 구현·검증한다. 미완성 후보는 작업 브랜치에 보존한다.
6. 검증된 담당 변경은 최신 main을 rebase한 뒤 push한다. 규격 변경은 B/C 확인 후 반영하고 B에게 재학습 영향을 명시한다.
7. 취합 후 시뮬레이션 검증 → 실제 관측·추론 점검 순서로 진행한다.

현장에서 A가 코드를 전부 대신 구현할 필요는 없다. A는 환경과 정책/실물 규격의 연결 근거를 확인하고, B/C는 각 담당 구현과 검증을 맡는다.
