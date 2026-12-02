# 공동 취합 실습 — 작업 완료 후 세 사람이 함께

[시작 안내](../../practice.md) / [A](A.md) / [B](B.md) / [C](C.md)

**이 문서는 [팀 진행표](team_workflow.md)의 단계 5에서 사용한다.** 각자 기능 하나가 검증되면 그 부분부터 취합한다. 모든 파트가 완성될 때까지 기다리지 않는다. 규격 합의 문서도 같은 PR 절차로 먼저 공유할 수 있다.

**merge 후 바로 실습 실행 확인:** 아래 5단계까지 장비에 반영한 뒤, 팀 진행표의 단계 6(시뮬레이션)을 수행한다. 실제 관측·모터 없는 추론은 단계 7, 실제 제어·전체 과제는 단계 8의 준비 조건을 각각 확인한다. GitHub merge만으로 실행 검증이 끝나지 않는다.

## 1. 담당별 결과 확인

각자 3분씩 결과 기록을 보여준다. A: 환경과 실제 차이, B: 학습·평가 결과, C: 센서·좌표·제어 상태. 실행하지 않은 항목은 미실행, 구현하지 않은 항목은 미구현으로 표시한다. 학습 단계 수와 성공률을 구분한다.

## 2. 담당 브랜치에 커밋

학습이 없는 개발용 저장소 루트에서:

```bash
git branch --show-current
git status --short
git diff
```

자기 담당 브랜치인지 확인하고 **수정한 파일만** stage한다. 아래는 결과 기록만 제출하는 공통 명령이다. 기록 폴더에 본인 파일만 있는지 확인한다. 코드 변경은 검토한 실제 파일 경로를 별도로 `git add`한다.

```bash
git add docs/lab_reports/
git diff --cached --stat
git diff --cached --check
git diff --cached
git commit -m "docs: record team lab results"
```

각자 해당하는 push 한 줄만 실행한다.

```bash
git push -u origin a/environment
```

```bash
git push -u origin b/reward-baseline
```

```bash
git push -u origin c/robot-bridge
```

아직 커밋하지 않은 파일은 push에 포함되지 않는다. `runs/`, 수업 원본, `.venv`는 stage하지 않는다.

## 3. GitHub에서 PR 생성·검토

1. 저장소의 Pull requests에서 New pull request 선택.
2. base를 `main`, compare를 본인 브랜치로 지정.
3. 변경 내용·실행 명령·실제 결과·다른 담당자 영향 작성.
4. 다른 팀원 한 명이 Files changed와 결과 확인.
5. 규격이 바뀌면 A/B/C 영향 확인 후 통합 담당자가 merge.

단순 기록 제출은 문서 검토, 환경/학습 코드 변경은 해당 Python 환경에서 다음 검사도 수행한다.

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Ubuntu Bash:

```bash
./.venv/bin/python -m unittest discover -s tests -v
```

전체 테스트는 학습 의존성까지 필요하다. C의 ROS 코드는 별도로 실제 빌드/수신 결과도 기록한다. 현재 저장소에는 GitHub Actions 자동 검증이 준비되어 있지 않으므로 검사를 실행했다고 추정하지 않는다.

## 4. 최신 main을 작업 브랜치로 가져오기

수정 파일이 없고 학습하지 않는 폴더에서:

```bash
git switch main
git pull --ff-only origin main
```

기존 담당 브랜치에서 계속 작업할 경우 아래는 A 예시다. B/C는 자기 브랜치명으로 바꾼다.

```bash
git switch a/environment
git merge main
```

merge 충돌이면 `git status`로 파일 확인 → 담당자와 최종 내용 결정 → 충돌 표시를 제거한 뒤 `git add 해당파일`, `git commit`. 아직 해결할 수 없으면 `git merge --abort`로 그 merge만 취소한다. `reset --hard`나 force push로 덮어쓰지 않는다.

## 5. 학교 PC·Jetson에 반영

실행 중인 제어를 C가 종료하고 배포 폴더 상태를 확인한다. 최초에는 [공통 안내](../../practice.md)처럼 clone한다. 이후, 수정 없는 main 체크아웃에서:

```bash
git status --short --branch
git switch main
git pull --ff-only origin main
git rev-parse HEAD
```

학교 PC는 필요한 담당의 Python 설치/점검을 진행한다. Jetson은 C 안내의 기존 ROS 환경을 이용한다. 이 저장소를 pull하는 것으로 별도 수업 ROS workspace가 업데이트되거나 정책 제어가 시작되지는 않는다.

물리 제어 연결 전에는 실제 관측을 모터 명령 없이 확인하고, 정책 입력 배열·단위·출력 의미를 A/B/C가 대조한다. 실제 제어 노드는 아직 구현 과제다.

## 6. 모델 별도 전달

현재 `runs/`는 Git에서 제외되어 있다. B가 선정한 실험의 정책·설정·버전·평가 결과를 공유 폴더/USB 등으로 전달한다. 개인정보 없는 경로와 SHA256을 결과 기록에 남긴다. 모델을 고르는 기준과 실제 연결 상태도 함께 설명한다.

Windows PowerShell에서 파일 해시 확인(경로는 선정한 정책으로 변경):

```powershell
Get-FileHash runs/baseline_02/policy_final.zip -Algorithm SHA256
```

`policy_final.zip`은 학습 완료 후 생성된다. 존재하지 않으면 이 단계는 대기한다. 받는 쪽도 해시와 코드 커밋을 확인한다. 현재 미검증 체크포인트를 실제 로봇에 바로 적용하지 않는다.

## 7. 종료 전 체크

- [ ] A/B/C 각자 결과 기록과 다음 할 일이 있음
- [ ] 공통 규격의 확정/미확정 항목이 구분됨
- [ ] 필요한 PR이 검토·merge되었거나 미완료 이유가 기록됨
- [ ] 장비에 반영한 코드 커밋이 기록됨
- [ ] 장기 학습은 담당자가 터미널·전원 상태를 확인함
- [ ] 실제 장비는 C가 수업 절차에 따라 종료함

## 저장소 소유자의 일괄 게시 — 별도 용도

`scripts/publish.py`는 소유자가 검토한 현재 main 변경을 일괄 게시하는 도구다. 담당자별 PR 대신 사용하지 않는다. 네트워크/저장소 쓰기 권한이 있는 일반 PowerShell에서만 실행한다.

```powershell
.\.venv\Scripts\python.exe scripts/publish.py --dry-run
```

실제 게시가 필요한 소유자는 변경 파일·커밋 대상을 확인한 후:

```powershell
.\.venv\Scripts\python.exe scripts/publish.py --message "docs: add step-by-step team practice guides"
```
