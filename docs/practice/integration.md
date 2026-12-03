# 취합·업데이트 — main 직접 공유

OS별 설치·셸 선택은 [공통 준비 안내](ai_task_workflow.md)를 따른다. Windows는 PowerShell, Ubuntu/macOS는 Bash 블록 중 하나만 실행한다. 입력 명령도 Bash·zsh 공통 문법을 사용한다. ROS·드라이버 명령은 Ubuntu/Jetson에서 실행하며 PC용 torch 설치를 Jetson에 적용하지 않는다.

담당 파일·공통 파일 구분과 Git 전체 명령은 [팀 협업](../coordination/README.md)을 따른다. 검증된 담당 변경은 main에 직접 push하며, 기본 절차에서 역할 브랜치·PR은 필수가 아니다. 공통 파일은 A가 취합하고 규격 변경은 관련 담당 확인 후 반영한다.

## 1. 개발 변경 공유

각자 main에서 자기 영역을 수정·검증하고 담당 인계 파일에 이유·실제 결과·영향을 적는다. 수정한 파일 경로만 stage하여 commit한다. 정리된 작업 트리에서:

```bash
git pull --rebase origin main
git push origin main
```

팀원 코드가 rebase로 들어오면 해당 변경의 영향을 확인하고 필요한 검사를 다시 한다. push가 거부되면 최신 main을 다시 rebase하고 push한다. force push는 하지 않는다. 충돌은 담당자와 내용을 정해 해결하고 `git rebase --continue`, 중단은 `git rebase --abort`를 사용한다. 상세 과정은 협업 안내 6절에 있다.

미완성 실험·큰 변경·직접 push가 저장소 규칙에 막힌 경우 작업 브랜치와 PR을 사용한다. main에 없는 작업은 main pull로 받지 못한다. 기존 역할 브랜치의 남은 commit은 협업 안내 7절에 따라 검토해 옮긴다.

## 2. 팀원 변경 받기

학습·제어가 없는 정리된 개발 폴더에서:

```bash
git status --short --branch
git switch main
git pull --ff-only origin main
git rev-parse HEAD
```

main이 갈라졌으면 본인 변경을 commit한 뒤 `git pull --rebase origin main`으로 통합한다. 모르는 파일을 삭제하거나 강제로 원격 내용으로 덮어쓰지 않는다. 변경된 A/B/C 인계 파일과 공통 규격을 읽는다.

## 3. 학교 PC·Jetson 반영

개발용 clone과 실행용 폴더를 구분한다. 긴 학습 중인 폴더는 완료까지 고정한다. 실제 제어는 C가 종료한 뒤 배포 폴더 상태를 확인하고, 정리된 main에서 pull하여 사용 commit을 기록한다. 기존 모델과 코드는 호환 검사를 거친다.

이 저장소를 pull해도 별도 수업 ROS workspace나 이미 실행 중인 프로세스가 자동 갱신되지는 않는다. C는 실제 코드 설치 위치·빌드·실행·종료 방법을 담당 파일에 기록한다. 검증되지 않은 명령은 새로 추측하지 않는다.

## 4. 반영 후 검사

| 변경 | 필요한 확인 |
| --- | --- |
| 설명·현황 문서 | 값·링크·미확정 상태 확인 |
| 환경·제어·보상·학습 코드 | 관련 검사, 전체 unittest, 필요한 모델/수동 동작/정책 진단 |
| 실제 관측 연결 | 센서값·좌표·관측 배열, 모터 명령 없는 추론 |
| 실제 제어 연결 | C가 제한된 동작 확인 후 전체 과제 시험 |

Python 전체 검사(학습 의존성을 설치한 개발용 `.venv`):

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python -m unittest discover -s tests -v
```

Ubuntu/WSL: `./.venv/bin/python -m unittest discover -s tests -v`. 단계별 실행 명령·통과 조건은 [팀 진행표 단계 6~8](team_workflow.md)을 따른다. commit/push 성공과 실제 동작 성공을 구분한다.

## 5. 모델 전달

모델·체크포인트·상세 로그는 일반 Git 커밋에서 제외한다. B가 선정 정책·run_config·의존성·학습 소스 버전/스냅샷·해시·평가 원본을 별도 전달하고 [B 담당 파일](../coordination/B_training.md)에 위치·식별 정보를 남긴다. 기존 run은 덮어쓰지 않는다. 모델 파일 하나만으로 실제 제어가 준비되지는 않는다.

## 게시 도구

`scripts/publish.py`는 허용된 여러 경로를 한꺼번에 stage하므로 담당 파일만 공유할 때는 위 명시적 `git add`·commit·pull·push 절차를 사용한다. 공통 게시가 필요한 경우 A가 대상 파일을 확인한다.
