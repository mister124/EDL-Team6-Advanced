# 6조 Advanced 프로젝트 실습 — 여기서 시작

**2026-12-06 행동 출처 점검:** [다른 분반 안내를 반영한 학습 기준](docs/practice/rl_action_authority.md)에 따라 이동·손목·그리퍼 결정 주체를 확인한다. 기존 자동 닫기/정렬·head 전환이 포함된 100/100 후보는 개발용으로 보존하고, B-P5/B-R8의 새 근거 없이 순수 RL·최종 제출 성과로 승격하지 않는다. 이 기준은 우리 분반의 공식 승인 확인과 구분한다.


이 파일에서 저장소를 준비한 뒤 **[팀 진행표](docs/practice/team_workflow.md)의 단계 0~8**을 따른다. 담당 안내는 단계별 명령을 찾는 실습서다.

**전체 흐름: 최신 main pull → 담당 파일 구현·검증 → commit → main rebase·push → 다른 담당 pull·대조 → 통합 실행.**

**실제 공유 방법과 담당 파일은 [docs/coordination/README.md](docs/coordination/README.md)를 따른다. 날짜별 메모장 기록은 선택이며, 담당 파일 하나에 필요한 결과만 남긴다. 담당 파일은 main 직접 push, 공통 파일은 A 취합을 기본으로 한다.** [Codex에 복사할 요청문](docs/practice/codex_requests.md)도 현재 단계에 맞게 사용한다.
명령은 저장소 루트에서 실행한다. Windows 명령은 **PowerShell**, Linux 명령은 **Ubuntu/WSL Bash**에서 실행한다. `$`, `PS ...>` 같은 프롬프트는 입력하지 않는다.

## 0. 오늘의 목표와 담당

| 담당 | 주 작업 장비 | 할 일 | 완료 기준 |
| --- | --- | --- | --- |
| A 박진성 | 본인 노트북 | 시뮬레이션·관측·행동·성공 판정 | 환경 점검 결과와 C와 비교할 차이 기록 |
| B 장건호 | 현재 학습 노트북 | 보상·SAC 학습·평가 | 실행 설정·진행·실패 단계 기록 |
| C 이효진 | 본인 노트북 + Jetson | 카메라·좌표 변환·ROS 2·실기 | 관절값 수신, 카메라 상태와 미구현 항목 기록 |
| 공동 | 학교 PC | 결과 확인·코드 취합 | 담당별 변경 확인, 공통 규격 합의 |

학교 PC는 먼저 OS·성능·연결 장치를 확인하고 통합 확인용으로 사용한다. 추가 학습 장비로 쓸 경우 B가 새 실험 이름을 지정한다. Jetson의 모터 명령은 C 한 명이 담당한다.

**현재 구현 범위:** 시뮬레이션 환경, 보상, SAC 학습·평가는 실행 가능하다. 실제 카메라 → 정책 입력, 정책 출력 → 실제 제어 연결은 미구현이다. 26차원 관측·6차원 행동은 팀 검토가 필요한 초안이다. 수동 제어 8/10 결과를 RL 성공률로 쓰지 않는다.

## 1. 처음 한 번 — GitHub 준비

저장소 소유자가 아직 권한이 없는 팀원을 협업자로 초대하고, 각자 본인 계정으로 수락한다. Git 설치·인증은 각자 PC에서 준비한다.

**새 PC만**, PowerShell 또는 Bash에서:

```bash
git --version
git clone https://github.com/mister124/EDL-Team6-Advanced.git
cd EDL-Team6-Advanced
git remote -v
git status --short --branch
```

기대 결과: origin이 팀 저장소이고 현재 브랜치가 main이다. 이미 저장소가 있으면 clone하지 않고 그 폴더를 연다. 이후 명령은 `README.md`와 `practice.md`가 있는 저장소 최상위에서 실행한다.

Git 작성자 설정은 각자 실제 이름·이메일로 한 번 설정한다. 아래 값 두 개는 본인 것으로 바꾼다.

```bash
git config user.name "본인 이름"
git config user.email "본인 GitHub 이메일"
```

## 2. 매 실습 시작 — 최신 코드 확인

```bash
git status --short --branch
```

수정 파일이 없고 학습이 실행 중이지 않은 작업 폴더에서만:

```bash
git switch main
git pull --ff-only origin main
```

수정 파일이 있으면 먼저 현재 브랜치에서 본인 변경을 커밋하거나 미완성 작업을 보존한다. 실행 중인 학습 폴더에서는 pull·브랜치 전환·환경/보상 수정을 하지 않는다. B는 기존 학습을 유지하고 새 개발이 필요하면 별도 clone 폴더를 사용한다.

## 3. 담당 안내로 이동

먼저 자기 안내의 초기 점검만 수행한다: A-1~A-4, B-1~B-4, C-1~C-8의 장비·기존 기능 확인. **확인한 값을 자기 담당 파일에 갱신하고 검증 후 main에 공유한다.** 새 터미널은 작업 위치와 환경 설정을 다시 확인한다.

- [A — 시뮬레이션 실습](docs/practice/A.md)
- [B — 보상·학습·평가 실습](docs/practice/B.md)
- [C — Jetson·ROS 2·카메라 실습](docs/practice/C.md)

## 4. 공통 규격을 정하고 정보를 받는 방법

1. A/B/C는 [담당 파일](docs/coordination/README.md)에 확인된 규격·실행 결과·다른 담당자 질문을 갱신한다.
2. 자기 담당 파일만 commit하고 `git pull --rebase origin main` 후 `git push origin main`으로 공유한다.
3. 관련 담당자는 main을 pull하고 자기 담당 파일에 일치/차이/미확정과 근거를 답한다.
4. 정보 공유 문서는 미확정을 구분해 바로 main에 반영한다. 실제 규격 변경은 영향받는 담당자의 변환/재학습 검토 후 A가 취합한다.
5. A가 검토한 공통 항목을 [규격표](docs/practice/contract.md)에 근거 commit 또는 PR과 함께 반영한다.
6. 다른 담당자는 정리된 개발 폴더의 main을 pull한 뒤 해당 파일을 읽는다.
7. 코드 취합 후 시뮬레이션 → 실제 관측·모터 없는 추론 → 실제 제어 순서로 확인한다. 상세 조건은 [팀 진행표](docs/practice/team_workflow.md)에 있다.

개발을 모두 멈추고 회의를 기다릴 필요는 없다. 미확정 항목에 의존하지 않는 작업을 진행하고, 실제 연결에 필요한 확인은 각자 담당 문서에서 받는다. 큰 변경은 PR을 사용할 수 있다. 회의로 해결한 내용도 해당 파일에 반영한다.

## 5. 최소 기록만 남기기

- A: `docs/coordination/A_environment.md`
- B: `docs/coordination/B_training.md`
- C: `docs/coordination/C_hardware.md`

기존 파일에서 바뀐 항목만 수정한다. 매번 양식을 복사하거나 메모장을 열어 새 보고서를 만드는 단계는 없다. Codex에게 파일 갱신을 맡겨도 된다. 기존 `docs/lab_reports/` 기록은 보존하고 필요할 때만 작성한다.

실행 도구가 저장하는 `runs/`의 JSON·모델·로그는 별도 보존한다. GitHub에는 짧은 요약·파일 식별 정보·필요한 질문만 남긴다. commit·push는 실행 중인 ROS 메시지나 Git에서 제외된 모델까지 전달하지 않는다.

## 6. 자주 막히는 곳

| 증상 | 처리 |
| --- | --- |
| `git`/`py` 명령 없음 | 해당 프로그램 설치 또는 실제 설치된 Python 확인. 다른 팀원의 `.venv`는 복사하지 않는다. |
| PowerShell 스크립트 실행 정책 오류 | 안내의 Python 직접 실행 명령 사용. `.ps1` 실행 불필요. |
| `ModuleNotFoundError` | 해당 담당 설치 단계 재확인. `.venv` Python 사용 여부 확인. |
| `Run or logs already exist` | 기존 실험 보존. 새 run-name 지정. |
| 평가 출력이 이미 존재함 | 새 `--output` 경로 지정. |
| `Training source differs` 등 평가 거부 | 학습 당시 코드/모델과 현재 코드가 다름. 검사를 끄지 말고 해당 커밋·설정으로 별도 환경 구성. |
| `ros2`/패키지 없음 | C 안내의 underlay·overlay 확인. 이 저장소만 clone해도 수업 ROS 패키지가 생기는 것은 아님. |
| push 권한/인증 오류 | 소유자의 협업 초대 수락과 본인 GitHub 로그인 확인. |
| rebase 충돌 | [취합 안내](docs/practice/integration.md)의 충돌 절차 사용. force push 금지. |
