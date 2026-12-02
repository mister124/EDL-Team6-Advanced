# 6조 Advanced 프로젝트 실습 — 여기서 시작

이 파일을 연 뒤 **공통 준비 → 자기 담당 안내 → 공동 취합** 순서로 진행한다.
명령은 저장소 루트에서 실행한다. Windows 명령은 **PowerShell**, Linux 명령은 **Ubuntu/WSL Bash**에서 실행한다. `$`, `PS ...>` 같은 프롬프트는 입력하지 않는다.

## 0. 오늘의 목표와 담당

| 담당 | 주 작업 장비 | 할 일 | 완료 기준 |
| --- | --- | --- | --- |
| A 이효진 | 본인 노트북 | 시뮬레이션·관측·행동·성공 판정 | 환경 점검 결과와 C와 비교할 차이 기록 |
| B 박진성 | 현재 학습 노트북 | 보상·SAC 학습·평가 | 실행 설정·진행·실패 단계 기록 |
| C 장건호 | 본인 노트북 + Jetson | 카메라·좌표 변환·ROS 2·실기 | 관절값 수신, 카메라 상태와 미구현 항목 기록 |
| 공동 | 학교 PC | 결과 확인·코드 취합 | 담당별 PR 검토, 공통 규격 합의 |

학교 PC는 먼저 OS·성능·연결 장치를 확인하고 통합 확인용으로 사용한다. 추가 학습 장비로 쓸 경우 B가 새 실험 이름을 지정한다. Jetson의 모터 명령은 C 한 명이 담당한다.

**현재 구현 범위:** 시뮬레이션 환경, 보상, SAC 학습·평가는 실행 가능하다. 실제 카메라 → 정책 입력, 정책 출력 → 실제 제어 연결은 미구현이다. 26차원 관측·6차원 행동은 팀 검토가 필요한 초안이다. 수동 제어 8/10 결과를 RL 성공률로 쓰지 않는다.

## 1. 처음 한 번 — GitHub 준비

저장소 소유자가 A/C를 협업자로 초대하고, 각자 본인 계정으로 수락한다. Git 설치·인증은 각자 PC에서 준비한다.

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

수정 파일이 있으면 먼저 담당 브랜치에 커밋하거나 팀원과 정리한다. 실행 중인 학습 폴더에서는 pull·브랜치 전환·환경/보상 수정을 하지 않는다. B는 기존 학습을 유지하고 새 개발이 필요하면 별도 clone 폴더를 사용한다.

## 3. 담당 안내로 이동

각자 **자기 안내 한 개만** 순서대로 진행한다. 새 터미널은 작업 위치와 환경 설정을 다시 확인한다.

- [A — 시뮬레이션 실습](docs/practice/A.md)
- [B — 보상·학습·평가 실습](docs/practice/B.md)
- [C — Jetson·ROS 2·카메라 실습](docs/practice/C.md)

## 4. 시작 20분 / 중간 / 종료 전 공동 확인

1. 시작: [공통 규격표](docs/practice/contract.md)를 같이 보고 미확정 값을 정한다.
2. 개별 작업: 각자 결과 파일을 만들고 완료 항목과 막힌 항목을 기록한다.
3. 중간: A는 환경 변경, B는 실패 단계, C는 실제 관측 가능 값을 공유한다.
4. 종료 전: [취합 실습](docs/practice/integration.md)에 따라 커밋·PR·merge·장비 반영을 진행한다.

수업 시간이 짧으면 A 환경 점검 / B 현재 학습 확인 / C 관절값 수신까지를 우선한다. 실제 정책 제어는 공통 규격과 실행 연결을 구현·검증한 다음 단계다.

## 5. 결과를 기록할 파일

각자 자기 담당 안내의 명령으로 `docs/lab_reports/날짜_담당.md`를 만든다. 같은 날 두 번째 실습은 새 이름을 사용한다. 원본은 [기록 양식](docs/practice/report_template.md)이다.

| GitHub로 공유 | 별도 전달 |
| --- | --- |
| 코드, 설정, 규격 합의, 결과 요약 | `runs/` 모델·로그·영상, 수업 원본 |

GitHub push는 커밋을 공유한다. 실행 중인 ROS 메시지나 Git에서 제외된 모델 파일까지 전달하지 않는다.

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
| merge 충돌 | [취합 안내](docs/practice/integration.md)의 충돌 절차 사용. force push 금지. |
