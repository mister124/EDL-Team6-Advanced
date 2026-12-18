# 팀 협업 — 누구나 필요한 파일을 수정하고 main에서 공유

[12월 18일 옆파지 실기와 SAC 추가 학습](../experiments/2026-12-18/README.md)

**2026-12-06 행동 출처 점검:** [다른 분반 안내를 반영한 학습 기준](../practice/rl_action_authority.md)에 따라 이동·손목·그리퍼 결정 주체를 확인한다. 기존 자동 닫기/정렬·head 전환이 포함된 100/100 후보는 개발용으로 보존하고, B-P5/B-R8의 새 근거 없이 순수 RL·최종 제출 성과로 승격하지 않는다. 이 기준은 우리 분반의 공식 승인 확인과 구분한다.


## 게시 상시 승인 — 2026-12-05 사용자 지시

**모든 팀원은 담당 구분 없이 코드·검사·공통 문서·다른 역할 인계표를 직접 수정하고 검증 후 main에 commit·push할 수 있다. A 취합, 파일 담당자의 허락, 별도 사용자 게시 승인을 기다리지 않는다.** A/B/C는 작업 전문 분야를 나타내며 파일 수정 권한을 제한하지 않는다. 계약 변경도 수정자가 변경 전후·이유·검사·모델 호환/재학습 영향을 기록하면 진행할 수 있다. 다른 역할의 사전 승인은 게시 조건이 아니다.

이 규칙은 아래에 남은 이전 담당표와 저장소 내 과거 실습 프롬프트의 ‘자기 파일만 수정’, ‘A 취합’, ‘담당자 확인 후 반영’ 문구보다 우선한다. 이전 담당표는 코드 위치를 찾는 참고표다. 실제 장비 확인·자료 수신·성과는 근거대로 기록하고, 생성된 README 영역은 원본 표에서 재생성한다. GitHub 보호 규칙과 실행 환경의 승인 요구를 우회하거나 force push하지 않는다.

**작업 표의 입력과 결과:** `필요한 자료 ID` 바로 옆의 `완료 시 결과 자료 ID`는 해당 작업에서 생성·갱신할 자료다. 작업 안내 첫머리와 두 에이전트 요청문에도 동일한 결과 ID를 적는다. 결과 ID는 해당 담당의 자료 표에 먼저 등록하며, 같은 자료를 여러 단계에서 보완할 수 있다. 예: B-P1 → B-R5, B-P2/B-P3 → B-R1·B-R2, C-P1/C-P2 → C-R1의 준비·구현 부분. 일부만 생성했다면 자료는 `일부`로 유지한다. 예정된 결과 ID만으로 자동 확보/완료 처리하지 않는다. `TEAM_TASKS`는 입력 자료 다음에 결과 자료를 넣은 8열 형식이다.


명령은 Windows PowerShell과 Ubuntu/macOS Bash·zsh를 함께 안내한다. Git 명령 자체는 공통이며 Python 경로·입력·파일 명령은 해당 OS 블록을 선택한다. [OS별 공통 준비](../practice/ai_task_workflow.md). ROS·드라이버는 확인된 Ubuntu/Jetson Bash 환경에서 실행한다.

2026-12-05 사용자 요청 기준. **A 박진성 / B 장건호 / C 이효진. 누구나 필요한 파일을 main에서 수정 → 검증 → commit → 최신 main 통합 → push한다.** 공통 파일도 직접 게시하며 A 취합을 기다리지 않는다. 미완성 실험은 브랜치에 보존할 수 있고 저장소 규칙이 요구하는 경우에만 PR 검토를 따른다.

파일이 달라도 실행 중 서로 호출하므로 기능 영향까지 없어지는 것은 아니다. 관측·행동·단위·성공 판정·환경 버전을 바꿀 때는 영향받는 담당 확인이 필요하다. GitHub push 성공을 장비 확인이나 정책 성능 확인으로 기록하지 않는다.

## README 진행판 갱신 — 실습실 전·현장 작업과 필요한 자료

사용자 요청으로 README 첫 화면에 **실습실 이전/현장**, **A/B/C 체크리스트**, **작업별 기기**, **필요 자료·확보 상태**를 표시한다. 원본은 각자의 기존 인계 파일 안 `README 진행판 입력` 두 표다. 별도 일지·새 인계 파일은 만들지 않는다.

각 작업 이름은 [A](../practice/tasks/A.md) / [B](../practice/tasks/B.md) / [C](../practice/tasks/C.md)의 해당 작업 ID 절로 연결한다. **위쪽은 Codex/에이전트 트랙, 아래쪽은 사용자 직접 트랙**이다. 새 작업을 만들거나 이름/ID를 바꾸면 역할 표의 링크와 작업 안내의 ID 절도 함께 갱신한다. 생성기는 작업 이름 링크를 README 기준 경로로 변환하며 CI가 23개 현재 작업의 안내·앵커·트랙 순서를 검사한다. [공통 사전 세팅·오류 해결](../practice/ai_task_workflow.md)을 함께 사용한다.

1. 담당자는 본인 파일의 작업을 마치면 `[ ]`를 `[x]`로 바꾸고 실제 검사/결과/커밋·공유 위치를 `근거·결과`에 적는다.
2. 자료가 준비되면 같은 파일의 자료 표를 `확보`로 바꾸고 실제 출처/공유 위치를 적는다. 일부만 있으면 `일부`, 보유 여부를 모르면 `미확인`, 아직 준비되지 않았으면 `미확보`로 기록한다. 원래 PC에만 있는 모델·로그는 별도 파일 전달이 필요하다.
3. 코드·자료와 관련 검사까지 확인한 뒤 **본인 코드와 본인 인계 파일**을 main에 commit·push한다. 아래 자동 생성 영역을 각자 직접 편집하지 않는다.
4. `.github/workflows/team-dashboard.yml`의 **Sync team dashboard**가 최신 main의 세 파일을 읽고 README만 봇 커밋한다. 다음 작업 전에는 봇 커밋까지 최신 main을 받는다. 완료 체크와 자료 확보 상태가 없으면 push만으로 완료 처리하지 않는다.

읽는 방법: `완료`는 체크+근거+필요 자료가 모두 확인된 항목, `진행 가능`은 실습실 이전 작업에 필요한 자료가 모두 확보된 항목이다. `실습실에서 진행`은 자료가 준비돼도 장비 접근이 필요한 현장 항목이다. 자료 미확인/미확보는 담당과 자료 ID가 README에 표시된다. 개인 기기 설치 확인은 공통 코드 검사와 구분한다.

자료 표는 근거를 확인한 팀원 누구나 갱신할 수 있다. 자료 확보로 의존 작업이 진행 가능으로 바뀌어도 그 작업의 완료 체크가 자동으로 켜지는 것은 아니다. 모델·관측/제어·설치본이 바뀌면 영향을 받는 검증 체크와 자료 상태를 다시 확인한다. 미확보 자료에 의존하는 작업을 완료로 표시하거나 근거를 비워두면 생성 검사가 거부한다.

기기 원칙: 개인 노트북/PC는 개발·시뮬레이션·B 장기 학습, **공용 고사양 PC 1대는 현장 평가/추론·시각화·통합 우선**, **Jetson 1대는 C의 카메라·관절·모터 접근**에 사용한다. C가 유일한 실제 제어 조작자이며 A/B는 분석·수신을 병행한다. 실습실 PC에서 긴 학습을 할 때는 통합/추론 시간과 나눈다. PC용 CPU torch 환경을 Jetson의 기존 NVIDIA 환경에 덮어쓰지 않는다.

### 자동 게시 권한과 로컬 대체

워크플로는 main push/수동 실행에서만 동작하고 저장소 `contents: write` 권한으로 README만 커밋한다. 동시 push로 거부되면 최신 main에서 최대 세 번 다시 생성하며 force push하지 않는다. GitHub Actions 미활성화 또는 저장소/조직/브랜치 규칙으로 봇 push가 거부되면 Actions 로그에서 원인을 확인한다. 규칙을 자동 해제하거나 별도 토큰을 만들지 않는다.

로컬 생성은 Python 표준 라이브러리만 사용한다.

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

로컬 미리보기만 했으면 README 변경은 자동 게시에 맡겨도 된다. 자동 게시가 차단됐거나 수동 반영하려는 경우에만 생성된 README도 담당 문서와 함께 commit한다. **자동 생성 부분의 소유권 예외:** 원본은 각 역할 소유, README 결과는 생성기/봇이 취합하며 A/B/C 모두 동일 생성 명령으로 재생성할 수 있다. 기기 배치·생성기·workflow·자료/작업 구조 자체 변경은 A가 취합한다.

GitHub 근거: [GITHUB_TOKEN과 이벤트](https://docs.github.com/en/actions/concepts/security/github_token), [workflow 권한/실행 문법](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax). 원격 자동 게시의 실제 성공 여부는 배포 후 Actions에서 확인한다.

## 1. 누가 어떤 파일을 수정하나

| 담당 | 직접 수정할 코드·검사 | 직접 갱신할 문서 |
| --- | --- | --- |
| A 박진성 | `edl_advanced/env.py`, `observation.py`, `task.py`, `control_candidate.py`, `target_candidate.py`; `scripts/check_simulation.py`, `check_action_mapping.py`, `check_control_sweep.py`, `check_wrist_tracking.py`, `check_wrist_rollout.py`, `check_hold_drift.py`, `check_gripper_hold.py`, `check_gripper_transport.py`, `check_target_accumulation.py`, `check_candidate_robustness.py`, `check_candidate_mission.py`, `check_failed_grasp_contacts.py`, `check_yaw_aligned_grasp.py`, `check_hybrid_grasp.py`, `test_grasp.py`, `test_pick_place.py`; `tests/test_env.py`, `test_task.py`, `test_control_candidate.py` | [A_environment.md](A_environment.md), [A 실습](../practice/A.md), 시뮬레이션·제어 설명 |
| B 장건호 | `edl_advanced/reward.py`, `train.py`, `evaluate.py`, `checkpoint.py`; `scripts/run_experiment.py`, `training_status.py`, `diagnose_policy.py`, `reward_example.py`, `install_training.ps1`; `tests/test_reward.py`, `test_checkpoint.py` | [B_training.md](B_training.md), [B 실습](../practice/B.md), 보상·학습·평가 설명 |
| C 이효진 | 새 실제 연결 코드는 `edl_hardware/`, ROS 패키지는 `ros2/`, 검사 도구는 `scripts/hardware/`, 검사는 `tests/test_hardware_*.py`에 작성 | [C_hardware.md](C_hardware.md), [C 실습](../practice/C.md), 새 연결 코드의 설치·실행 설명 |

C 경로는 앞으로 사용할 예약 영역이며 현재 완성된 패키지나 실행 명령이 있다는 뜻이 아니다. 기존 학교 ROS workspace는 별도이며 검증한 코드만 필요한 범위로 가져온다. C는 A/B 파일을 직접 고치기보다 차이·변환 요구를 C 문서에 기록한다. 기존 파일의 담당을 바꿀 때는 담당표부터 A가 갱신한다.

2026-12-03 추가: `edl_advanced/contract_replay.py`, `scripts/check_contract_replay.py`, `tests/test_contract_replay.py`와 [오프라인 규격 점검 안내](../practice/contract_replay.md)는 **A 관리 영역**이다. 수업 규격을 현재 관측/행동과 대조하는 모터 송신 없는 도구이며, C의 `edl_hardware/`·ROS 실행 코드와 구분한다.

`scripts/check_bounded_mission.py`와 `scripts/check_grasp_stages.py`도 A 관리 영역이다. B가 학습하는 bounded 환경에서 전체 물리 과제를 scripted 행동으로 검사하며, 후자는 물리 스텝 접촉 시간과 닫기 요청 중 변위를 측정한다. 기존 world-target 진단이나 RL 평가와 구분한다. 관련 검사는 `tests/test_control_candidate.py`에 둔다.

A의 [저장 정책 파지 계측](../../scripts/check_policy_grasp_stages.py)은 B의 bounded 체크포인트와 스크립트를 같은 개발 자세에서 비교한다. 1초 닫기 보조는 명시적으로 선택하는 시뮬레이션 진단이다. [실측 자세 오차 집계](../../scripts/check_cube_pose_errors.py)는 C가 수집한 기준 자세·카메라 추정값을 A가 오프라인에서 대조할 때 쓴다.

A는 시뮬레이션 운반·놓기 후보의 [정책 클래스](../../edl_advanced/placement_policy.py), [ZIP 조립기](../../scripts/assemble_placement_policy.py), [개방·착지 계측기](../../scripts/check_policy_placement.py)와 `tests/test_policy_placement.py`를 관리한다. 후보 ZIP은 B의 기존 평가기가 읽으며 개발 배치와 선정 근거는 [A 인계 기록](A_environment.md#a-p4-learned-placement)에 있다.

A는 같은 제어 규격을 쓰는 [첫 파지 보정 정책](../../edl_advanced/first_lift_policy.py)과 네 모서리 계측 코드를 관리한다. 12월 5일 정책 보정과 개발 평가 수행자는 B 장건호다. A-P4에는 접촉·IK와 첫 상승·운반·해제의 분석을, B 인계표에는 같은 독립 배치에서 정책별 50/50을 달성한 실행 근거와 전달 파일을 기록했다. [A-P4 물리 분석](A_environment.md#a-p4-first-lift) · [B 정책 평가·인계](B_training.md#b-first-lift)

작업 안내 추가에 따라 `docs/practice/tasks/A.md`는 A, `B.md`는 B, `C.md`는 C가 자기 절차·실행 명령을 유지한다. 두 트랙 공통 문서·링크 생성/검사는 A가 취합한다. B-L3에서 새로 구현할 수 있는 정책 영상 도구 `scripts/record_policy.py`, `tests/test_policy_recording.py`는 **B 예약 영역**으로 지정한다. 현재 완성된 녹화기나 실행 CLI가 있다는 뜻은 아니다.

다른 담당 파일도 누구나 직접 수정할 수 있다. 수정자는 관련 검사와 변경 이유를 해당 인계 문서에 기록하고 게시한다. 날짜별 메모장·실습일지는 선택이며 기존 기록은 보존한다.

## 2. 공통 파일 위치 — 모든 팀원이 직접 수정 가능

| 공통 영역 | 수정 가능 | 기록·검사 |
| --- | --- | --- |
| `configs/advanced.json` | 누구나 | 변경 값과 관련 검사 기록 |
| `docs/practice/contract.md` | 누구나 | 변경 전후·호환/변환·재학습 영향 기록 |
| `README.md`, `practice.md`, `AGENTS.md`, 협업·전체 진행표·요청문 | 누구나 | 근거와 링크 확인, 진행판은 생성기 사용 |
| `requirements-*.txt`, lock 파일, `.gitignore`, `.gitattributes`, 공통 패키지 초기화·CI·게시 도구 | 누구나 | 의존성·버전·설치/실행 결과 확인 |
| 표에 없는 기존 공통 파일 | 누구나 | 관련 변경을 읽고 충돌 해결·검증 |
| `edl_advanced/environment_factory.py` | 누구나 | 선택 추가 시 서명·소스 검증·재개 호환 검사 |

누구나 별도 실험 설정을 `configs/training_이름.json`으로 만들 수 있다. 기본 설정과의 차이 및 관측·행동 규격을 기록하고, 공유 파일의 동시 변경은 최신 main을 통합해 충돌을 해결한다.

`starter/` 원본은 수정하지 않는다. `course_materials/`, `.venv/`, `.tooling/`, `runs/`, 모델·체크포인트·상세 로그는 일반 커밋에서 제외한다.

## 3. 시작 전 준비

저장소 소유자가 팀원을 Collaborator로 초대하고 팀원이 수락한다. 각자 자기 PC의 개발용 clone에서 작업한다. 같은 폴더를 여러 사람이 동시에 조작하지 않는다. 장기 학습·실제 제어 실행 중인 폴더에서는 pull·브랜치 전환·환경/보상 수정을 하지 않는다. 개발은 별도 clone, 실행은 고정 커밋의 별도 폴더를 사용한다.

새 PC에서 한 번:

```bash
git clone https://github.com/mister124/EDL-Team6-Advanced.git
cd EDL-Team6-Advanced
```

Git 작성자 정보는 본인 이름·이메일로 설정한다. `git config user.name`과 `git config user.email`로 확인하며 다른 사람 정보를 복사하지 않는다. Python·ROS 설치는 각 담당 실습 안내를 따른다.

## 4. 매 작업 시작

```bash
git status --short --branch
git switch main
git pull --ff-only origin main
```

위 명령은 개발용 폴더의 작업 내용이 정리된 경우 실행한다. 수정 파일이 있으면 먼저 diff를 확인한다. 완성된 본인 변경은 현재 브랜치에서 명시한 파일만 commit하고, 미완성 변경은 작업 브랜치나 별도 폴더에 보존한 뒤 전환한다. 모르는 파일·기존 보고서를 삭제하지 않는다.

main이 원격과 갈라져 `--ff-only`가 거부되면 아래 6절의 rebase 절차를 사용한다. 아직 main에 없는 역할 브랜치의 코드가 필요하면 7절에 따라 검토해 옮긴다. 역할 브랜치 전체를 확인 없이 merge하지 않는다.

최신 main을 받은 뒤 A/B/C 인계 파일을 읽고 입력·출력·규격 변경 여부를 확인한다.

## 5. 담당 작업 → 검증 → commit

1. 담당표의 자기 파일만 수정한다. 새 파일도 자기 영역에 만든다.
2. 자기 인계 파일에 변경 이유, 실제 실행 명령·결과, 다른 담당 영향과 미확정 질문을 적는다.
3. 문서만 수정했으면 값·링크·기존 내용과 일치 여부를 확인한다. 코드 변경은 `.venv`로 관련 검사를 수행한다.
4. 원래 있던 다른 사람 변경·날짜별 보고서·모델이 섞이지 않도록 경로를 명시해 stage한다.

A 인계 문서만 변경한 예:

```bash
git add docs/coordination/A_environment.md
git diff --cached --check
git diff --cached
git commit -m "docs: update A environment handoff"
```

B는 `docs/coordination/B_training.md`, C는 `docs/coordination/C_hardware.md`를 사용하고 메시지도 담당에 맞게 바꾼다. 코드도 수정했다면 실제 수정한 코드·검사 경로를 `git add`에 함께 적는다. 위 예는 코드 파일을 자동으로 등록하지 않는다. 변경이 없으면 새 commit을 만들 필요가 없다.

Python 코드 변경 후 전체 검사(Windows):

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python -m unittest discover -s tests -v
```

Ubuntu/WSL은 `./.venv/bin/python -m unittest discover -s tests -v`. 환경·제어는 필요한 모델/수동 진단, 보상·학습은 관련 실행/평가, C는 모터 명령 없는 연결 점검도 수행한다. 전체 검사에는 학습 의존성이 필요하다. 실행하지 않은 검사는 통과로 적지 않는다.

## 6. 최신 main을 합친 뒤 push

본인 변경을 commit하고 작업 트리가 정리된 상태에서:

```bash
git pull --rebase origin main
git push origin main
```

다른 사람이 먼저 push하면 파일이 달라도 내 push가 `rejected (fetch first)` 또는 `non-fast-forward`로 거부될 수 있다. 정상적인 동시 작업 상황이며 다시 `git pull --rebase origin main` → 필요한 확인 → `git push origin main` 순서로 진행한다. force push는 하지 않는다.

rebase로 팀원 코드가 추가됐으면 변경 파일을 읽고 영향받는 검사를 다시 한다. 문서만 추가된 경우 전체 학습/테스트를 반복할 필요는 없다.

충돌이 생겼다면:

```bash
git status
```

충돌 표시가 있는 파일을 열고 해당 담당과 최종 내용을 정한다. 해결한 **실제 파일 경로**를 `git add`한 뒤 `git rebase --continue`를 실행한다. 중단하려면 `git rebase --abort`로 이번 rebase만 되돌린다. `--ours`, `--theirs`, `reset --hard`로 상대 변경을 일괄 덮어쓰지 않는다.

push 후 확인:

```bash
git rev-parse HEAD
git status --short --branch
```

GitHub main의 최신 commit과 본인 commit을 대조한다. 다른 팀원은 정리된 개발 폴더에서 `git pull --ff-only origin main` 후 변경된 인계 파일을 읽는다.

## 7. 기존 역할 브랜치에서 main 방식으로 옮기기

기존 `a/environment`, `b/reward-baseline`, `c/robot-bridge`는 삭제하지 않는다. 작업 중인 내용을 먼저 commit하거나 보존한다.

```bash
git fetch origin
git switch main
git pull --ff-only origin main
```

역할 브랜치에 남은 commit이 있는지 확인(A 예):

```bash
git log --oneline main..a/environment
git diff --stat main...a/environment
```

남은 commit이 없으면 main에서 계속한다. 남은 변경이 있으면 본인 담당 범위와 검증 결과를 확인하고, 필요한 commit만 오래된 순서로 `git cherry-pick 실제커밋SHA`하여 main에 옮긴다. 이 문구의 SHA는 예시 자리이므로 실제 값으로 바꾼다. 공통 규격 변경이 섞였으면 8절 확인 후 반영한다. merge commit·복잡한 충돌은 무작정 cherry-pick하지 않고 A와 취합 방법을 정한다. 열린 PR이 있다면 같은 변경을 main과 PR 양쪽에서 중복 반영하지 않는다.

## 8. 공통 규격·실험은 예외 처리

| 변경 | 반영 방법 |
| --- | --- |
| 자기 문서·내부 구현·기존 규격 안의 버그 수정 | 관련 검사 후 main 직접 push |
| 공통 문서·설정·의존성 | 수정자가 관련 검사 후 main 직접 push |
| 관측/행동 차원·순서·단위·좌표·제어 주기·IK 한계·성공 판정·환경 버전 | 수정자가 변경 전후와 모델/재학습 영향을 기록하고 코드·규격표·문서를 함께 반영 |
| 아직 검사가 안 끝난 제어 후보·큰 구조 변경 | 작업 브랜치에 보존. 검증 후 직접 게시 또는 선택적으로 PR 사용 |

수정자는 **변경 전/후 값·이유·근거 commit/출력·기존 모델/재학습 영향**을 기록하고 [규격표](../practice/contract.md)를 직접 갱신한다. 다른 역할의 답변을 기다리는 절차는 필수가 아니다. 확인하지 않은 장비·팀 동의를 확정으로 바꾸지 않는다.

파일 수정 범위가 달라도 A의 성공 판정 변경은 B 평가에, 관측/행동 변경은 B 모델과 C 연결에 영향을 준다. 후보 제어는 기존 정책과 섞지 않고 별도 버전·검증·학습 계획을 유지한다.

## 9. 실행용 PC·Jetson과 모델 전달

통합 코드 배포는 [취합 안내](../practice/integration.md)와 [전체 진행표](../practice/team_workflow.md)를 따른다. C가 실제 제어를 종료한 뒤 실행용 폴더에서 main을 pull하고 사용 commit을 기록한다. 저장소 업데이트가 실행 중인 프로세스나 별도 ROS workspace를 자동으로 바꾸지는 않는다.

B는 모델 ZIP·설정·학습 당시 소스/버전·해시·평가 결과를 별도 전달하고 B 문서에 위치를 적는다. 학습 중인 실험 디렉터리를 덮어쓰지 않는다. 수동 성공과 RL 성공률을 구분하고 실제 제어 전에는 모터 명령 없는 추론을 확인한다.

## 10. 오류가 나면

| 증상 | 처리 |
| --- | --- |
| push rejected / fetch first | 내 변경 commit → pull --rebase → 영향 확인 → push |
| rebase 충돌 | 담당과 내용 확인 → 해당 파일 add → rebase --continue. 필요 시 --abort |
| `.git/index.lock`, `FETCH_HEAD` Permission denied | 일반 사용자 터미널에서 Git 실행. Codex 세션의 쓰기 제한과 Windows 사용자 권한을 구분하며 권한을 확인하지 않고 lock을 삭제하지 않음 |
| GitHub 403 / 직접 push가 규칙에 막힘 | collaborator 초대 수락·로그인·저장소 규칙 확인. 규칙을 임의 해제하지 않고 작업 브랜치·PR로 반영 |
| Training source/interface differs | 기존 학습 소스·설정·모델을 보존하고 호환 검사를 확인. 검사 우회 금지 |

PR은 항상 필수가 아니며 공통 규격 검토·미완성 실험·저장소 규칙상 필요할 때 사용한다.

## 11. Codex 요청문

```text
내 담당은 A/B/C다. AGENTS.md, README.md,
docs/coordination/README.md와 내 담당 실습 안내를 읽어줘.
실행 중인 학습/제어와 수정 파일을 보존하고 최신 main 상태를 확인해줘.
필요한 코드와 문서는 담당표와 무관하게 직접 수정·검증하고 main에 게시해줘. A 취합이나 담당자 승인을 기다리지 마.
실제 검사 결과와 다른 담당에게 필요한 질문을 내 인계 파일에 갱신해줘.
내부 구현·문서 변경은 검증 후 main에 commit하고,
최신 origin/main을 rebase로 반영한 뒤 push해줘. force push는 하지 마.
규격 변경은 영향받는 담당 확인과 모델/재학습 영향을 먼저 정리해줘.
날짜별 일지는 선택이며 기존 실험·모델·원본은 보존해줘.
```
