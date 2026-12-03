# A 실습 — 시뮬레이션·관측·행동

OS별 설치·셸 선택은 [공통 준비 안내](ai_task_workflow.md)를 따른다. Windows는 PowerShell, Ubuntu/macOS는 Bash 블록 중 하나만 실행한다. 입력 명령도 Bash·zsh 공통 문법을 사용한다. ROS·드라이버 명령은 Ubuntu/Jetson에서 실행하며 PC용 torch 설치를 Jetson에 적용하지 않는다.

> **전체 순서:** [팀 진행표](team_workflow.md)를 기준으로 진행한다. 먼저 A-1~A-4만 수행하고, 담당 정보를 main에 직접 공유하고 관련 규격 확인 후 연결 구현을 진행한다. [Codex 요청문](codex_requests.md)은 현재 단계에 맞춰 사용한다.

담당: 박진성. 시작 위치: 저장소 루트. [공통 준비](../../practice.md)를 먼저 끝낸다.

역할 변경 후 준비와 현장 할 일은 [A 실습 전 안내](A_before_lab.md)를 참고한다. 학습 중인 실험은 유지하고, 환경을 수정하기 전에 B 장건호/C 이효진과 규격 영향을 확인한다.


**공유할 파일:** [A 담당 정보](../coordination/A_environment.md). 점검 결과와 필요한 질문은 이 파일에 갱신한다. 별도 메모장 실습일지와 날짜별 보고서 생성은 선택이다. [main commit·push·pull 방법](../coordination/README.md)을 따른다.

## A-1. main 작업과 담당 범위

학습/제어가 없는 개발 폴더에서 [최신 main 받기](../coordination/README.md)를 수행한다.

```bash
git status --short --branch
git switch main
git pull --ff-only origin main
```

미완성 변경·기존 역할 브랜치가 있으면 협업 안내의 전환 절차를 먼저 따른다. A는 환경·관측·행동·판정·관련 진단을 수정하고 공통 파일 취합을 맡는다. B/C 코드는 해당 담당자에게 수정 요청한다.

## A-2. Python 준비 — 본인 OS 한 가지만 실행

Windows PowerShell, 최초 한 번(기존 `.venv`가 있으면 생성은 생략):

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-simulation.txt
.\.venv\Scripts\python.exe -m pip check
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements-simulation.txt
./.venv/bin/python -m pip check
```

Ubuntu Bash, Python 3.10 사용 가능 여부를 먼저 확인:

```bash
python3.10 --version
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements-simulation.txt
./.venv/bin/python -m pip check
```

이 프로젝트의 검증 환경은 Windows Python 3.10이다. Linux에 Python 3.10/venv가 없으면 먼저 학교 환경과 설치 가능 여부를 확인한다. Jetson에서는 이 설치 절차를 사용하지 않는다.

## A-3. 모델 점검

Windows:

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/check_simulation.py --output runs/checks/A_model.json
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python scripts/check_simulation.py --output runs/checks/A_model.json
```

Bash:

```bash
./.venv/bin/python scripts/check_simulation.py --output runs/checks/A_model.json
```

기대 결과: `status`가 `model_check_passed`. 모델 로딩, 관절·액추에이터·물리 100 step 점검이다. 창이 안 뜨는 것이 정상이며 파지 성공을 뜻하지 않는다. 실패 시 JSON의 error를 기록하고 A-4로 넘어가기 전에 원인을 해결한다.

## A-4. 중앙 위치 수동 pick-and-place 진단

이 명령은 학습 정책이 아닌 스크립트 동작을 실행한다. 출력 경로는 매번 새로 만든다.

Windows:

**Windows PowerShell**

```powershell
$check = "runs/checks/A_pick_place_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/test_pick_place.py --central --output $check
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
check="runs/checks/A_pick_place_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python scripts/test_pick_place.py --central --output "$check"
```

Bash:

```bash
CHECK="runs/checks/A_pick_place_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python scripts/test_pick_place.py --central --output "$CHECK"
```

성공/실패와 파지·상승·놓기 결과를 A 담당 파일에 짧게 갱신한다. 전체 로그를 다시 옮겨 적을 필요는 없다. 상세 판정은 [진단 설명](../pick_place_diagnostic.md)을 참조한다. 기존 8/10 수동 검증 결과와 이번 실행 결과를 구분한다.

## A-5. 파일 검토와 C와의 대조

| 파일 | 확인할 것 |
| --- | --- |
| `edl_advanced/env.py` | IK·관절/행동 제한·환경 step |
| `edl_advanced/observation.py` | 관측 순서·정규화 |
| `edl_advanced/task.py` | 접촉·lift·완전 해제·2초 유지 판정 |
| `configs/advanced.json` | 제어·환경·학습 설정 |

원본 `starter/`는 수정하지 않는다. C와 관절 순서·부호·기준 좌표·그리퍼 방향을 확인하고 [규격표](contract.md)의 미확정 항목을 합의한다. 규격을 바꾸면 이유, B 재학습 필요 여부, C 구현 변경점을 기록한다.

## A-6. 필요한 정보 공유

[A 담당 파일](../coordination/A_environment.md)에 현재 규격·검사 결과·B/C 질문을 갱신한다. 코드가 바뀌었으면 이유와 영향도 남긴다. [공유 방법](../coordination/README.md)에 따라 수정 파일만 commit하고 최신 main을 rebase한 뒤 main에 push한다. 공통 규격 변경은 B/C 영향 확인 후 취합하며 미완성 실험은 작업 브랜치에 보존한다. 다른 담당의 답이 오면 차이와 필요한 변경을 확인한다.
