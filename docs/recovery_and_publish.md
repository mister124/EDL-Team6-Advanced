# Git 게시와 지속되는 학습 실행

> 2026-12-03: 이 문서의 Git 게시 상태·학습 진행률·기존 run 이름은 당시 기록이다. 현재 Git 절차는 [팀 협업](coordination/README.md), B의 새 출발은 [B 실습](practice/B.md)을 따른다. 과거 모델에서 재개하는 것이 새 baseline의 시작 조건은 아니다. 아래 복구 방식은 새 실험 자체가 중단됐을 때 참고한다.

## 현재 상태

- 소스·설정·수동 진단·학습 코드와 문서는 준비했다.
- 이 관리 실행 환경에서 git add는 `.git/index.lock` 생성 권한 거부로 실패했다.
- Git HTTPS는 DNS 오류, GitHub 연결 도구의 저장소 조회는 404였다.
- GitHub 계정 mister124 연결은 확인됐으나 연결 도구에서 해당 저장소는 검색되지 않았다.
- 따라서 **현재까지 Git 커밋과 push는 완료하지 못했다.**
- baseline_01은 마지막 기록 9,000 Step에서 프로세스가 종료됐다. 완료 정책·metrics·체크포인트가 없다.
  stderr와 run_error에 원인이 남지 않아 종료 원인은 확정하지 않는다.
- 기존 결과는 보존한다. baseline_01을 이어 학습하는 대신 새 baseline_02로 시작해야 한다.

최신 확인: 사용자 터미널의 baseline_02에서 4,000 Step 진행과 복구 슬롯 갱신을 확인했다.
현재 실행 중인 baseline_02를 중복 시작하지 않는다. 아래 시작 명령은 새 실행을 설명하는 예시다.

게시 스크립트 첫 실행은 staging 후 수업 원본의 공백/줄바꿈 검사에서 중단됐다.
원본 바이트는 유지하고 프로젝트 파일만 공백 검사하도록 수정했다.
현재 Git commit은 아직 없으며, 학습 창을 유지하고 새 PowerShell 창에서 publish.py를 다시 실행해야 한다.
이 관리 환경에서 재시도한 git add/commit도 index.lock 권한 거부로 완료하지 못했다.

## 일반 PowerShell에서 commit·push

```powershell
Set-Location -LiteralPath 'C:\Users\parkj\Documents\ChatGPT\EDL'
.\.venv\Scripts\python.exe scripts\publish.py
```

현재 코드만 commit한 뒤 원격 상태를 확인해 main에 push한다. `.venv`·수업자료 ZIP·
중간 모델·로그는 Git에서 제외한다. Git 로그인 창이 나오면 해당 저장소에 권한 있는 계정으로 진행한다.
로컬 commit은 보존하며, 원격에 다른 이력이 있거나 main이 앞서 있으면 강제 push하지 않고 중단한다.
출력된 commit SHA와 push 성공 메시지로 실제 게시 여부를 확인한다.

수업 원본 starter는 원래 줄바꿈을 보존해 일반 공백 검사에서 제외하되,
게시 전에 전체 원본 파일의 SHA-256을 provenance manifest와 대조한다.

읽기 전용 미리보기는 다음과 같다.

```powershell
.\.venv\Scripts\python.exe scripts\publish.py --dry-run
```

네트워크 없이 로컬 commit만 만들려면 `--commit-only`를 사용한다.
스크립트가 원격 이력 차이를 보고하면 팀 변경을 확인한 뒤 통합해야 하며, 자동으로 덮어쓰지 않는다.

ChatGPT 연결 도구로 직접 접근하려면 GitHub 설정에서 이 연결에 사용하는 앱의
Repository access에 EDL-Team6-Advanced가 포함돼 있는지 확인한다.
404만으로 저장소가 없다고 단정하지 않는다.

## 본 학습 재시작

같은 일반 PowerShell에서 실행하고 그 터미널을 유지한다. `.ps1` 실행 정책 변경은 필요 없다.

```powershell
.\.venv\Scripts\python.exe scripts\run_experiment.py --reward baseline --steps 120000 --seed 42 --run-name baseline_02
```

이 실행기는 기본적으로 1,000 Step마다 복구 상태를 저장한다. validation 주기는 기존과 같이
30,000 Step이며, 기본과 개선 방법은 동일 설정을 사용한다.
프로세스 출력은 화면과 `runs/process_logs/baseline_02.combined.log`에 함께 남는다.
관리 채팅 세션 안에서 이 실행기를 시작해도 그 세션의 수명 제한을 없애지는 못한다.

진행 확인은 다른 PowerShell에서 실행한다.

```powershell
.\.venv\Scripts\python.exe scripts\training_status.py baseline_02
```

## 중단 후 복구

정책·optimizer 상태, replay buffer, Python/NumPy/Torch 및 환경/action-space 난수 상태를 저장한다.
완료된 a/b 두 슬롯을 번갈아 쓰고 마지막에 latest.json을 교체한다.
새 저장이 중단돼도 직전 완료 슬롯을 남긴다. 파일 SHA-256으로 손상을 검사한다.
GPU 상태는 저장하지 않는다. 현재 학습 장치는 CPU다.

```powershell
.\.venv\Scripts\python.exe scripts\run_experiment.py --reward baseline --steps 120000 --seed 42 --run-name baseline_03 --resume-from runs\baseline_02\resume\latest.json
```

`--steps 120000`은 추가 120,000이 아니라 **누적 목표 120,000 Step**이다.
새 실행 이름을 사용하므로 이전 결과를 덮어쓰지 않는다.
같은 보상·학습 설정·관측/행동 규격이어야 한다. 다른 보상의 replay로 이어 학습하지 않는다.

**중단 시 진행 중이던 episode의 물리 상태는 복원하지 않고 새 배치에서 시작한다.**
따라서 중단 없이 실행한 결과와 bit 단위로 동일하다고 주장하지 않는다.
부모 checkpoint와 실제 갱신 횟수를 기록하며, 비교 실험에는 재개 이력을 명시한다.
신뢰하는 본 프로젝트의 복구 파일만 읽는다.

## 검증 결과

- 실제 64 Step·32회 갱신 상태를 저장했다.
- 복구 후 32 Step을 추가해 누적 96 Step·64회 갱신을 확인했다.
- 저장·로드·추론 후 환경 Step을 다시 통과했다.
- 부분 저장 중인 다른 슬롯을 무시하고 완료 슬롯을 읽는 검사, state/replay 손상 거부 검사를 추가했다.
- 기존 환경·보상·성공 검사 20개와 복구 무결성 검사 3개를 통과했다(총 23개).
- 게시 dry-run에서 제외 대상 없이 프로젝트 파일만 약 20 MB로 선별됨을 확인했다. 실제 commit/push와 구분한다.

복구 기능의 짧은 검사는 수행했지만, 전체 120,000 Step 본 학습은 아직 끝나지 않았다.
