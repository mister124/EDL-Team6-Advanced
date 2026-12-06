# B 장건호 — 작업별 두 트랙 실습 안내

**2026-12-06 최신 점검:** [정책 행동 출처 안내](../rl_action_authority.md)를 먼저 대조한다. 자동 닫기·기하 임계값 head 전환·동작 덮어쓰기가 포함된 기존 100/100 후보는 개발용으로 보존하며 순수 RL/최종 제출 성과로 승격하지 않는다. B-P5/B-R8에서 새 근거를 준비한다.


[README 진행판](../../../README.md) / [내 상태 갱신](../../coordination/B_training.md) / [공통 시작·오류 해결](../ai_task_workflow.md)

**각 작업은 위쪽 `트랙 1. Codex·에이전트`, 아래쪽 `트랙 2. 사용자 직접` 순서다.** 원하는 트랙 하나를 선택한다. AI가 같은 검사를 실제 완료했다면 직접 트랙을 다시 수행할 필요는 없다. 최신 자료 상태·완료 체크는 담당 표를 기준으로 하며, 이미 끝난 작업은 관련 입력/코드가 바뀌지 않았다면 재실행하지 않아도 된다.

직접 트랙은 **명령 → 정상 결과 확인 → 다음 단계 → 마지막 에이전트 검사** 순서다. 공유 파일 작성·구현·상태 갱신은 각 작업 맨 아래 요청문으로 에이전트에게 맡긴다.

직접 트랙의 PowerShell 명령은 저장소 루트에서 [공통 준비](../ai_task_workflow.md)에 따라 `$python`을 프로젝트 Python으로 지정한 뒤 사용한다. 개인 NVIDIA PC는 [B 장비 설치·CUDA 연산 검사](../B.md#b-2-개발-폴더와-설치)를 따른다. 아래 Bash·zsh 블록은 Ubuntu/macOS용이다. 자기 OS에 맞는 블록 하나만 실행한다. ROS 명령은 Ubuntu/Jetson Bash용이다. 로컬 main을 AI 프로젝트로 열어도 학교 workspace·가중치·실제 장비가 자동 제공되는 것은 아니다.

## 작업 바로가기

- [B-P5 — 규칙 보정 없는 6D 정책 학습·행동 출처와 개발 평가](#b-p5)

- [B-P1 — 개인 장비 설치·기본 검사·bounded smoke 확인](#b-p1)
- [B-P2 — bounded 새 baseline 학습·중간 체크포인트 평가](#b-p2)
- [B-P3 — 같은 조건의 improved 학습·실패 단계 비교](#b-p3)
- [B-P4 — C 전달용 정책·설정·환경/서명 묶음 준비](#b-p4)
- [B-L1 — 공용 PC 환경 재현·선정 후보 평가·추론 지연 확인](#b-l1)
- [B-L2 — 실제 관측 입력 호환·정책 실패 단계 확인](#b-l2)
- [B-L3 — 관측 변경의 재학습 영향 검토·최종 정책/영상 고정](#b-l3)

## B-P1

**개인 장비 설치·기본 검사·bounded smoke 확인**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R5` — B 개인 학습 장비의 설치·bounded smoke 출력**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-P1다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R5. B-R5 = B 개인 학습 장비의 설치·bounded smoke 출력.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-P1 절을 읽고 진행해줘.
목표: 개인 장비 설치·기본 검사·bounded smoke 확인.
필요 자료: A-R1, A-R2. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
개인 장비의 준비와 짧은 연결 검사만 수행해줘. 본 학습 120,000 step은 이 작업에 몰래 포함하지 마.
GPU 사용을 요청한 PC는 프로젝트 Python에서 CUDA 연산을 검사하고 --device cuda로 smoke를 실행해줘. 실제 학습·재로딩 장치를 metrics에서 확인해줘.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 이전**. 기기: **개인 PC 권장, 노트북 가능**.
- 필요한 자료: A-R1: 프로젝트 코드·bounded 학습/평가/복구 경로 / A-R2: 26D 관측/6D 행동·좌표/단위 규격.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. 패키지·전체 검사·모델·보상 예시를 실행한다.

**Windows PowerShell**

```powershell
& $python -m pip check
& $python -m unittest discover -s tests -v
& $python scripts/check_simulation.py
& $python scripts/reward_example.py
```

**Ubuntu / macOS Bash·zsh**

```bash
./.venv/bin/python -m pip check
./.venv/bin/python -m unittest discover -s tests -v
./.venv/bin/python scripts/check_simulation.py
./.venv/bin/python scripts/reward_example.py
```

**정상 결과·다음 단계 기준:** pip는 `No broken requirements found.`, unittest는 0개 초과·`OK`, 모델 검사는 `model_check_passed`다. 보상 예시 JSON에는 유한한 reward와 reward_terms가 나온다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 2. 새 이름으로 bounded smoke 96 step을 일반 터미널에서 실행한다. 아래는 B의 NVIDIA PC 명령이다. CPU PC·macOS에서는 `--device cpu`를 사용한다.

**Windows PowerShell**

```powershell
$smoke = "B_setup_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $python scripts/run_experiment.py --controller bounded --device cuda --reward baseline --smoke --steps 96 --seed 42 --run-name $smoke
```

**Ubuntu / macOS Bash·zsh**

```bash
smoke="B_setup_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --device cuda --reward baseline --smoke --steps 96 --seed 42 --run-name "$smoke"
```

**정상 결과·다음 단계 기준:** 오류 없이 일반 터미널로 복귀한다. 학습 로그가 출력되는 동안은 진행 중이며 다음 결과 검사는 종료 후 실행한다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 3. 생성된 metrics와 run 상태를 확인한다.

**Windows PowerShell**

```powershell
Get-Content "runs/$smoke/metrics.json"
(Get-Content -Raw "runs/$smoke/run_config.json" | ConvertFrom-Json).effective | Select-Object controller,device,gpu_name
& $python scripts/training_status.py $smoke
```

**Ubuntu / macOS Bash·zsh**

```bash
cat "runs/$smoke/metrics.json"
./.venv/bin/python -c 'import json, sys; e=json.load(open(sys.argv[1], encoding="utf-8"))["effective"]; print(e["controller"], e["device"], e.get("gpu_name", ""))' "runs/$smoke/run_config.json"
./.venv/bin/python scripts/training_status.py "$smoke"
```

**정상 결과·다음 단계 기준:** `steps_completed: 96`, `gradient_updates: 64`, `policy_saved_and_reloaded: true`, `inference_environment_step_verified: true`, `smoke: true`다. training_status는 `status: completed`다. NVIDIA PC의 설정에는 `bounded`, `cuda`, GPU 모델명이 나오며 metrics의 `policy_device`와 `reloaded_policy_device`가 모두 `cuda:0`이다. CPU 실행에서는 두 값이 `cpu`다. 장치·횟수·상태가 일치하면 B-R5의 학습 연결 검사 근거로 사용한다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

#### 완료 기준·상태 갱신

- 이 개인 기기에서 pip check·검사와 96 step smoke가 완료되고 controller=bounded가 저장된다.
- 정책 저장/재로딩·환경 step 검증이 실제 metrics에 남는다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

`Run already exists`면 새 이름을 사용한다. 학습이 종료되기 전에 progress만 보고 완료 체크하지 않는다. 오류이면 combined log·run_error·복구 파일을 보존한다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-P1야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R5. B-R5 = B 개인 학습 장비의 설치·bounded smoke 출력.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-P1, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 프로젝트 Python·패키지·모델·보상과 전체 검사를 확인한다. A가 공통 코드를 검사한 것과 B 개인 PC에서 실행한 것은 구분한다.
- 새 이름으로 bounded smoke 96 step을 일반 터미널에서 실행한다. 학교 12주차의 5,200 step과 현재 `--smoke` 설정은 다르다.
- `metrics.json`과 정책 ZIP을 확인한다. 현재 smoke는 warmup 32이므로 96 step이면 64회 갱신·저장/재로딩·추론 step이 기대된다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- 개인 장비의 main 개발 폴더를 터미널에서 열고 [공통 준비](../ai_task_workflow.md) 1~2절을 완료한다.
- 결과와 실제 기기/OS·torch 버전·학습/재로딩 장치·커밋·run 이름을 B 문서에 적고 B-R5를 갱신한다. 이 정책은 성능 비교/최종 제출용이 아니다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 이 개인 기기에서 pip check·검사와 96 step smoke가 완료되고 controller=bounded가 저장된다.
- 정책 저장/재로딩·환경 step 검증이 실제 metrics에 남는다.

본인 작업 `B-P1`의 체크·근거를 갱신한다. `B-R5`에 개인 기기와 실행 근거를 등록한다. A의 scripted 10/10을 B의 결과로 쓰지 않는다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.

## B-P2

**bounded 새 baseline 학습·중간 체크포인트 평가**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R1` — 새 bounded 본 학습 run·중간 정책·설정**
- **`B-R2` — 동일 조건 평가·단계별 실패 로그**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-P2다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R1,B-R2. B-R1 = 새 bounded 본 학습 run·중간 정책·설정; B-R2 = 동일 조건 평가·단계별 실패 로그.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-P2 절을 읽고 진행해줘.
목표: bounded 새 baseline 학습·중간 체크포인트 평가.
필요 자료: A-R1, A-R2, A-R3, B-R5. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
설치·짧은 검사·실행 명령을 먼저 확정해줘. 관리 세션에서 장기 실행을 유지할 수 없으면 일반 터미널 명령과 상태 확인 방법을 제공하고 학습 완료로 기록하지 마.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 이전**. 기기: **개인 PC 권장; 일반 터미널 유지**.
- 필요한 자료: A-R1: 프로젝트 코드·bounded 학습/평가/복구 경로 / A-R2: 26D 관측/6D 행동·좌표/단위 규격 / A-R3: bounded 물리 검증·수업 규격 분석 / B-R5: B 개인 학습 장비의 설치·bounded smoke 출력.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. 새 baseline 학습을 일반 터미널에서 실행한다. B-R5에서 점검한 NVIDIA PC는 아래 `--device cuda`를 사용한다. CPU PC·macOS에서는 이 작업의 학습·평가 모두 `--device cpu`를 사용한다.

**Windows PowerShell**

```powershell
$run = "B_bounded_baseline_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $python scripts/run_experiment.py --controller bounded --device cuda --reward baseline --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name $run
```

**Ubuntu / macOS Bash·zsh**

```bash
run="B_bounded_baseline_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --device cuda --reward baseline --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name "$run"
```

**정상 결과·다음 단계 기준:** 학습 로그가 진행되고 새 run 이름이 출력된다. 실행 중에는 이 단계가 진행 중이다. 터미널을 유지하고 소스/보상/설정을 바꾸지 않는다. 다음 상태 확인은 다른 터미널에서 가능하다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 2. 다른 터미널에서 실제 run 이름을 입력하고 진행 상태를 확인한다.

**Windows PowerShell**

```powershell
$run = Read-Host "방금 실행한 정확한 run 이름"
& $python scripts/training_status.py $run
Test-Path "runs/$run/policy_final.zip"
```

**Ubuntu / macOS Bash·zsh**

```bash
printf '%s' "방금 실행한 정확한 run 이름: "
IFS= read -r run
./.venv/bin/python scripts/training_status.py "$run"
test -e "runs/$run/policy_final.zip" && printf 'exists\n' || printf 'missing\n'
```

**정상 결과·다음 단계 기준:** 진행 중에는 progress/step이 갱신된다. Ubuntu/macOS의 `process_running: null` 또는 `progress_recorded_process_unverified`는 이 도구가 PID 생존을 확인하지 못했다는 뜻이며 완료 판정이 아니다. 최종 ZIP은 종료 전 missing/False일 수 있다. `status: completed`와 metrics가 생긴 뒤 다음 단계로 간다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 3. 학습 완료 후 같은 run의 best 정책을 검증 seed로 평가한다.

**Windows PowerShell**

```powershell
$evaluation = "runs/$run/evaluation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
& $python -m edl_advanced.evaluate --run-dir "runs/$run" --device cuda --model best --episodes 10 --seed-start 20000 --output $evaluation
```

**Ubuntu / macOS Bash·zsh**

```bash
evaluation="runs/$run/evaluation_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "runs/$run" --device cuda --model best --episodes 10 --seed-start 20000 --output "$evaluation"
```

**정상 결과·다음 단계 기준:** `Learned-policy evaluation: n/10`과 새 JSON이 생기며 controller가 bounded, trials seed가 20000~20009다. JSON의 `policy_device`가 GPU 평가에서는 `cuda:0`, CPU 평가에서는 `cpu`인지 확인한다. 성공 0/10도 평가 실행 결과로 기록한다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

#### 완료 기준·상태 갱신

- 본 학습의 실제 완료 step·갱신·저장/재로딩 결과와 검증 평가가 기록된다. 성공률 0도 결과로 보존한다.
- 실행 seed 42, 검증 seed 20000~20009 예시와 최종 seed 0~9를 구분한다. best 파일이 없으면 존재하는 final 또는 명시적 checkpoint로 평가한다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

장기 실행이 중단되면 해당 실험의 `resume/latest.json`으로 **새 run**에 재개한다. 보상·smoke/full·seed를 맞추고 중단 episode 초기화를 기록한다. 재개에서 `--controller`와 `--device`를 생략하면 부모 run의 제어와 학습 장치를 상속한다. CUDA 실행 중 장치 오류가 나면 B 장비 설치 절차에서 같은 프로젝트 Python의 CUDA 연산을 다시 확인한다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-P2야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R1,B-R2. B-R1 = 새 bounded 본 학습 run·중간 정책·설정; B-R2 = 동일 조건 평가·단계별 실패 로그.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-P2, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 일반 터미널 또는 고정 커밋의 별도 실행 clone에서 새 baseline을 시작한다. 이전 모델에서 resume하지 않는다. 실행 중인 소스/보상/설정은 수정하지 않는다.
- 다른 터미널에서 같은 실행 폴더의 상태와 로그를 확인한다. 중간 checkpoint는 실제 파일이 생성된 뒤 별도 검증 seed로 평가한다. 학습 PC가 버거우면 평가를 나중에 수행한다.
- 완료 후 metrics·모델·run_config·검증 이력을 보존하고 파지/lift/종료 원인을 평가한다. 진행 중에는 체크를 비워두고 run/현재 상태만 기록한다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- B-P1과 자료 B-R5를 확인하고 `--controller bounded`, 관측 26D/행동 6D·서명·현재 커밋을 기록한다.
- baseline/improved의 학습량·seed·checkpoint/검증 주기·평가 seed를 같이 정한다. 아래 120,000 step은 현재 팀 설정 예시이며 학교 12주차 채점 규칙을 옮긴 강제 조건이 아니다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 본 학습의 실제 완료 step·갱신·저장/재로딩 결과와 검증 평가가 기록된다. 성공률 0도 결과로 보존한다.
- 실행 seed 42, 검증 seed 20000~20009 예시와 최종 seed 0~9를 구분한다. best 파일이 없으면 존재하는 final 또는 명시적 checkpoint로 평가한다.

본인 작업 `B-P2`의 체크·근거를 갱신한다. 새 정책/설정을 `B-R1`, 평가/실패 로그를 `B-R2`에 근거와 함께 등록한다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.

## B-P3

**같은 조건의 improved 학습·실패 단계 비교**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R1` — 새 bounded 본 학습 run·중간 정책·설정**
- **`B-R2` — 동일 조건 평가·단계별 실패 로그**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-P3다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R1,B-R2. B-R1 = 새 bounded 본 학습 run·중간 정책·설정; B-R2 = 동일 조건 평가·단계별 실패 로그.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-P3 절을 읽고 진행해줘.
목표: 같은 조건의 improved 학습·실패 단계 비교.
필요 자료: B-R1, B-R2. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
보상과 실험 조건을 대조해 공정한 비교를 수행하고, 장기 실행은 일반 터미널에서 이어갈 수 있게 준비해줘.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 이전**. 기기: **개인 PC 권장; baseline과 자원 분리**.
- 필요한 자료: B-R1: 새 bounded 본 학습 run·중간 정책·설정 / B-R2: 동일 조건 평가·단계별 실패 로그.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. 보상 예시를 실행한다.

**Windows PowerShell**

```powershell
& $python scripts/reward_example.py
```

**Ubuntu / macOS Bash·zsh**

```bash
./.venv/bin/python scripts/reward_example.py
```

**정상 결과·다음 단계 기준:** 보상 예시 JSON의 reward/reward_terms가 유한하다. 이 예시는 baseline 설명용이므로 improved 정의 검토와 비교표는 마지막 에이전트 요청으로 확인한다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 2. 새 improved 학습을 일반 터미널에서 실행한다. 아래는 NVIDIA PC에서 baseline을 학습한 경우다. CPU baseline과 비교할 때는 학습·평가 모두 `--device cpu`를 사용한다.

**Windows PowerShell**

```powershell
$run = "B_bounded_improved_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $python scripts/run_experiment.py --controller bounded --device cuda --reward improved --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name $run
```

**Ubuntu / macOS Bash·zsh**

```bash
run="B_bounded_improved_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --device cuda --reward improved --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name "$run"
```

**정상 결과·다음 단계 기준:** 새 improved run이 실행되고 종료 시 metrics와 정책 파일이 생긴다. 소스 검증 우회를 요구하는 오류가 나면 멈춘다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

##### 3. 학습 완료 후 같은 검증 seed로 평가한다.

**Windows PowerShell**

```powershell
$evaluation = "runs/$run/evaluation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
& $python -m edl_advanced.evaluate --run-dir "runs/$run" --device cuda --model best --episodes 10 --seed-start 20000 --output $evaluation
```

**Ubuntu / macOS Bash·zsh**

```bash
evaluation="runs/$run/evaluation_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "runs/$run" --device cuda --model best --episodes 10 --seed-start 20000 --output "$evaluation"
```

**정상 결과·다음 단계 기준:** `Learned-policy evaluation: n/10`과 JSON이 생긴다. baseline과 검증 seed, controller, 학습량, 실제 학습·평가 장치가 같은지 대조한다. 더 낮은 성공률도 기록한다.

**다르면:** 다음 실행을 멈추고 오류 전문·현재 run/입력 경로를 아래 에이전트 요청문과 함께 전달한다. 파일 삭제·해시 우회·미측정 값 채우기로 통과시키지 않는다.

#### 완료 기준·상태 갱신

- 같은 조건의 두 실험과 평가 원본, 차이/선택 이유가 남는다.
- 마지막 step 정책이 무조건 최선이라고 가정하지 않고 checkpoint 평가로 후보를 고른다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

source mismatch는 검증기 오류로 단정하지 않는다. 보상 파일 변경 여부를 먼저 확인한다. RL 성공이 없으면 접근·닫기·상승 실패를 나누어 A와 논의하고 무작정 학습량만 늘리지 않는다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-P3야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R1,B-R2. B-R1 = 새 bounded 본 학습 run·중간 정책·설정; B-R2 = 동일 조건 평가·단계별 실패 로그.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-P3, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 현재 reward.py의 baseline/improved 정의를 설명하고 유도할 행동과 실패 원인을 연결한다. 보상 변경 전/후와 한 step의 항목별 점수를 확인한다.
- 새 이름으로 improved를 학습하고 baseline과 같은 검증 seed/episode 수에서 checkpoint들을 평가한다.
- 성공률·파지/lift·거리·종료 원인을 비교하고, 성능이 나빠졌어도 그대로 기록한다. 보상 변경과 제어/관측 변경을 한 비교에 섞지 않는다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- B baseline의 run_config·평가 JSON을 읽고 비교할 환경/controller·예산·seed·알고리즘·검증 배치를 고정한다.
- 가능하면 두 보상 정의를 같은 코드 커밋에 고정한 뒤 각각 새 실험을 돌린다. reward.py를 바꿔 이전 baseline 소스 검증이 실패하면 해시를 우회하지 말고 원래 소스로 평가를 보존하거나 같은 새 코드에서 baseline도 다시 만든다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 같은 조건의 두 실험과 평가 원본, 차이/선택 이유가 남는다.
- 마지막 step 정책이 무조건 최선이라고 가정하지 않고 checkpoint 평가로 후보를 고른다.

본인 작업 `B-P3`의 체크·근거를 갱신한다. `B-R1/B-R2`를 새 실험/비교 근거로 갱신한다. B-P2/3의 run과 평가 원본을 모두 보존한다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.

## B-P4

**추가 입력: B-R8 — 규칙 보정 없는 정책의 행동 출처·학습/개발 평가 근거가 먼저 필요하다.**

**C 전달용 정책·설정·환경/서명 묶음 준비**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R3` — 전달용 선정 정책 묶음(최종 고정은 별도)**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-P4다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R3. B-R3 = 전달용 선정 정책 묶음(최종 고정은 별도).
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-P4 절을 읽고 진행해줘.
목표: C 전달용 정책·설정·환경/서명 묶음 준비.
필요 자료: B-R1, B-R2, B-R8. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
B 인계표의 12월 7일 학생 전달 ZIP과 안쪽 student_ppo_4096.zip의 SHA256을 각각 확인하고, B-R8의 행동 출처와 개발 평가 49/50을 대조해줘. C 수신은 실제 확인 근거가 있을 때 기록해줘.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 이전**. 기기: **개인 PC/노트북**.
- 필요한 자료는 B-R1의 학습 run·설정, B-R2의 개발 평가·실패 로그, B-R8의 학생 정책·행동 출처·단독 평가 근거다.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. B 인계표에서 현재 전달할 ZIP의 경로와 SHA256을 확인하고, 파일 해시를 대조한다.

**Windows PowerShell**

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$archive = (Get-Item -LiteralPath (Read-Host "B-R3 전달 ZIP 경로") -ErrorAction Stop).FullName
(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
```

**Ubuntu / macOS Bash·zsh**

```bash
python="$(pwd)/.venv/bin/python"
printf '%s' 'B-R3 전달 ZIP 경로: '
IFS= read -r archive
"$python" -c 'import hashlib,sys; from pathlib import Path; print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())' "$archive"
```

**정상 결과·다음 단계 기준:** 12월 7일 학생 전달 ZIP은 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`이다. 대소문자를 제외한 64자리가 일치하면 2단계로 간다. [학생 묶음 위치·해시](../../coordination/B_training.md#b-student-delivery)

**다르면:** 파일명을 확인한다. `B-R3_first_lift.zip`은 12월 5일 교사 42·43 묶음이다. 학생판 파일명은 `B-R3_first_lift_student_ppo4096.zip`이다. [교사 묶음 해시](../../coordination/B_training.md#b-first-lift)

##### 2. 새 폴더에 풀어 실행 소스·설정·의존성·모델·평가의 해시와 학생 정책의 식별 정보를 확인한다.

**Windows PowerShell**

```powershell
$bundle = & $python -c "import tempfile; print(tempfile.mkdtemp(prefix='edl-B-R3-'))"
& $python -m zipfile -e "$archive" "$bundle"
& $python "$bundle/verify_bundle.py"
Get-Content -Raw -Encoding utf8 -LiteralPath "$bundle/B-R3.json"
```

**Ubuntu / macOS Bash·zsh**

```bash
bundle=$("$python" -c "import tempfile; print(tempfile.mkdtemp(prefix='edl-B-R3-'))")
"$python" -m zipfile -e "$archive" "$bundle"
"$python" "$bundle/verify_bundle.py"
cat "$bundle/B-R3.json"
```

**정상 결과·다음 단계 기준:** 학생 묶음은 `Verified 361 files`를 출력한다. JSON에서 `candidates.student_ppo_4096`이 가리키는 `student_ppo_4096.zip`과 정책 SHA256 `255dfe9d53c199e08fe25bb63753f2f72297ca083b9ce40fb2aca990d5830393`을 확인한다. C가 받은 묶음의 해시를 확인하면 수신 근거를 최종 에이전트 요청문에 제공한다.

**다르면:** 누락·변경 파일의 이름과 출력 전문을 보존하고, 1단계의 원본 ZIP에서 새 폴더로 다시 확인한다.

#### 완료 기준·상태 갱신

- C가 실제 파일을 받고 해당 정책·설정·소스·의존성·평가를 구별할 수 있다.
- 모델 이름만 있고 SHA/설정/코드가 없는 상태를 전달 완료로 표시하지 않는다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

정책이 없거나 아직 미선정이면 전달 양식 준비까지만 한다. A의 smoke 모델이나 과거 default 모델을 새로운 본 학습의 최종 정책처럼 사용하지 않는다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-P4야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R3. B-R3 = 전달용 선정 정책 묶음(최종 고정은 별도).
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-P4, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 모델 SHA256, controller/환경·서명·관측/행동·정규화 정보·코드 커밋을 기록한다.
- 정책과 run_config, 의존성 lock, 소스 스냅샷·해시/모델 manifest, 실제 평가 JSON, 재현/추론 방법을 묶는다. 재학습/복구가 목적이 아니면 replay buffer까지 불필요하게 복사하지 않는다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- C에게 전달할 실제 정책 파일(best/final/checkpoint)을 하나 정하고 경로·step·평가 근거를 확인한다.
- 외부 공유나 파일 복사로 C가 실제로 읽을 수 있는 위치에 전달한다. Git main에는 ZIP·runs를 올리지 않는다.
- B-R3 학생 정책 SHA와 개발 seed 924200~924249의 회차별 원본을 확인한다. C 수신 근거가 들어오면 받은 묶음을 B 인계 파일에 기록한다. 제출 정책 고정과 실물 검증은 각각 별도로 기록한다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- C가 실제 파일을 받고 해당 정책·설정·소스·의존성·평가를 구별할 수 있다.
- 모델 이름만 있고 SHA/설정/코드가 없는 상태를 전달 완료로 표시하지 않는다.

본인 작업 `B-P4`의 체크·근거를 갱신한다. `B-R3`에 선정 정책·SHA256·공유 위치·실행 방법을 등록한다. 단순한 B 로컬 경로만 적고 C에게 파일이 전달됐다고 가정하지 않는다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.


## B-L1

**공용 PC 환경 재현·선정 후보 평가·추론 지연 확인**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R6` — 실습실 PC 재현 평가·predict 추론 지연**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-L1다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R6. B-R6 = 실습실 PC 재현 평가·predict 추론 지연.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-L1 절을 읽고 진행해줘.
목표: 공용 PC 환경 재현·선정 후보 평가·추론 지연 확인.
필요 자료: A-R1, B-R1. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
현장 PC에서 B-R3의 실제 후보 ZIP과 SHA를 확인하고 같은 정책의 CPU 평가·추론 지연을 측정해줘. CUDA 전환이나 Jetson 패키지 덮어설치를 임의로 하지 마.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 현장 또는 현장 확인 이후**. 기기: **실습실 고사양 PC**.
- 필요한 자료: A-R1: 프로젝트 코드·bounded 학습/평가/복구 경로 / B-R1: 새 bounded 본 학습 run·중간 정책·설정.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. 실습실 PC의 프로젝트 루트에서 시작한다. B-P4에서 검사한 전달 폴더와 후보 번호를 입력하고, 그 폴더의 코드로 개발 seed 61000~61049를 같은 순서로 재생한다.

**Windows PowerShell**

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$bundle = (Resolve-Path -LiteralPath (Read-Host "압축을 푼 B-R3 폴더")).Path
$actor = Read-Host "후보 번호 (42 또는 43)"
$run = "runs/face_grasp_development/seed$actor"
$policy = "$run/policy_first_lift.zip"
$evaluation = "lab-$actor-$(Get-Date -Format yyyyMMdd-HHmmss-fffffff).json"
Push-Location -LiteralPath $bundle
try {
    & $python -m edl_advanced.evaluate --run-dir "$run" --policy "$policy" --controller bounded --device cpu --seed-start 61000 --episodes 50 --output "$evaluation"
} finally { Pop-Location }
```

**Ubuntu / macOS Bash·zsh**

```bash
python="$(pwd)/.venv/bin/python"
printf '%s' '압축을 푼 B-R3 폴더: '
IFS= read -r bundle
printf '%s' '후보 번호 (42 또는 43): '
IFS= read -r actor
run="runs/face_grasp_development/seed$actor"
policy="$run/policy_first_lift.zip"
evaluation="lab-$actor-$(date +%Y%m%d-%H%M%S)-$$.json"
(cd "$bundle" && "$python" -m edl_advanced.evaluate --run-dir "$run" --policy "$policy" --controller bounded --device cpu --seed-start 61000 --episodes 50 --output "$evaluation")
```

**정상 결과·다음 단계 기준:** `Learned-policy evaluation: n/50`과 새 JSON이 생긴다. `trials`의 seed 61000~61049, `policy_device=cpu`, 후보 SHA·환경 서명을 확인하고, [B 개인 PC의 같은 장치·배치 결과](../../coordination/B_training.md#b-first-lift)와 대조한 뒤 2단계로 간다.

**다르면:** 파일 누락·서명 불일치는 B-P4의 묶음 검사를 다시 수행한다. 같은 SHA에서 성공 여부만 다르면 실습실 PC의 실제 결과·기기·종료 원인을 보존한다.

##### 2. 같은 터미널에서 방금 평가한 정책의 CPU predict 지연을 측정한다. 다른 후보를 측정할 때는 1단계부터 반복한다.

**Windows PowerShell**

```powershell
Push-Location -LiteralPath $bundle
try {
@'
import hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import torch
from stable_baselines3 import SAC
from edl_advanced.environment_factory import controller_from_snapshot, make_environment
from edl_advanced.evaluate import check_policy_interface, verify_run_sources

run, policy, evaluation = map(Path, sys.argv[1:])
reference = json.loads(evaluation.read_text(encoding="utf-8"))
policy_sha = hashlib.sha256(policy.read_bytes()).hexdigest()
if policy_sha != reference["policy_sha256"] or reference["policy_device"] != "cpu":
    raise ValueError("Use the policy and CPU evaluation from step 1")
verify_run_sources(run)
config = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
torch.set_num_threads(1)
env = make_environment(controller_from_snapshot(config), config=config["config"], reward_variant=config["effective"]["reward_variant"])
try:
    model = SAC.load(str(policy), device="cpu")
    check_policy_interface(model, env)
    observation, _ = env.reset(seed=20010)
    for _ in range(50):
        model.predict(observation, deterministic=True)
    times = []
    for _ in range(100):
        start = time.perf_counter_ns()
        model.predict(observation, deterministic=True)
        times.append((time.perf_counter_ns() - start) / 1e6)
    print(json.dumps({"scope": "predict_only_ms", "policy_sha256": policy_sha,
                      "platform": platform.platform(), "device": "cpu", "warmup": 50,
                      "samples": len(times), "p50": float(np.percentile(times, 50)),
                      "p95": float(np.percentile(times, 95))}))
finally:
    env.close()
'@ | & $python - "$run" "$policy" "$evaluation"
} finally { Pop-Location }
```

**Ubuntu / macOS Bash·zsh**

```bash
(
cd "$bundle" || exit 1
"$python" - "$run" "$policy" "$evaluation" <<'PY'
import hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import torch
from stable_baselines3 import SAC
from edl_advanced.environment_factory import controller_from_snapshot, make_environment
from edl_advanced.evaluate import check_policy_interface, verify_run_sources

run, policy, evaluation = map(Path, sys.argv[1:])
reference = json.loads(evaluation.read_text(encoding="utf-8"))
policy_sha = hashlib.sha256(policy.read_bytes()).hexdigest()
if policy_sha != reference["policy_sha256"] or reference["policy_device"] != "cpu":
    raise ValueError("Use the policy and CPU evaluation from step 1")
verify_run_sources(run)
config = json.loads((run / "run_config.json").read_text(encoding="utf-8"))
torch.set_num_threads(1)
env = make_environment(controller_from_snapshot(config), config=config["config"], reward_variant=config["effective"]["reward_variant"])
try:
    model = SAC.load(str(policy), device="cpu")
    check_policy_interface(model, env)
    observation, _ = env.reset(seed=20010)
    for _ in range(50):
        model.predict(observation, deterministic=True)
    times = []
    for _ in range(100):
        start = time.perf_counter_ns()
        model.predict(observation, deterministic=True)
        times.append((time.perf_counter_ns() - start) / 1e6)
    print(json.dumps({"scope": "predict_only_ms", "policy_sha256": policy_sha,
                      "platform": platform.platform(), "device": "cpu", "warmup": 50,
                      "samples": len(times), "p50": float(np.percentile(times, 50)),
                      "p95": float(np.percentile(times, 95))}))
finally:
    env.close()
PY
)
```

**정상 결과·다음 단계 기준:** `scope: predict_only_ms`, 평가와 같은 정책 SHA, `warmup: 50`, `samples: 100`, 밀리초 단위 p50/p95가 나온다. 실습실 기기·OS·의존성 버전과 함께 출력 및 1단계 JSON을 최종 에이전트 요청문에 제공한다.

**다르면:** 정책·평가 SHA나 장치가 다르면 1단계에서 같은 파일을 평가한다. 측정 오류는 그대로 기록한다. 카메라·통신·IK·모터를 포함한 전체 지연은 C 실측으로 확인한다.

#### 완료 기준·상태 갱신

- 실습실 PC에서도 올바른 환경/서명으로 모델을 로딩·평가한다.
- 지연 측정의 범위·모델·warmup·표본 수·기기/설치 버전과 수치를 기록한다. 평가 JSON과 동일한 정책 SHA·장치로 측정한다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

없는 policy 파일이면 파일명·선정 checkpoint부터 확인한다. 예시의 지연을 20Hz 전체 시스템 가능성으로 단정하지 않는다. 전체 루프 지연은 C와 실제로 측정한다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-L1야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R6. B-R6 = 실습실 PC 재현 평가·predict 추론 지연.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-L1, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 아래 예시로 model.predict만의 지연을 측정한다. 이는 카메라·통신·IK·서보가 포함된 전체 지연이 아니다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- 실습실 PC의 OS/Python·CPU/GPU·작업 폴더를 확인한다. 이 실습의 재현·지연 측정은 CPU를 사용한다. 독립 평가 CLI는 `--device cpu`로 이를 명시할 수 있다.
- 개발 main 또는 고정된 실행 clone과 기기별 가상환경을 준비하고 전달받은 run/정책을 새 경로에 보존한다. 개인 PC의 .venv를 복사하지 않는다.
- B-R3에서 사용한 후보 번호·정책 SHA·설정·seed를 맞춰 실습실 결과와 B 개인 PC 결과를 대조한다.
- C의 센서/통신/실제 제어 지연과 함께 사용 가능한 루프 주기를 검토한다. 공용 PC에서 장기 학습과 실시간 통합을 동시에 몰아넣지 않는다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 실습실 PC에서도 올바른 환경/서명으로 모델을 로딩·평가한다.
- 지연 측정의 범위·모델·warmup·표본 수·기기/설치 버전과 수치를 기록한다. 평가 JSON과 동일한 정책 SHA·장치로 측정한다.

본인 작업 `B-L1`의 체크·근거를 갱신한다. B-L1 근거에 실습실 기기 정보·평가/지연 결과를 적는다. 개인 장비용 B-R5와 공용 PC 설치 기록을 혼동하지 않는다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.

## B-L2

**실제 관측 입력 호환·정책 실패 단계 확인**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R7` — 실제 관측의 정책 입력 호환·실패 단계 분석**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-L2다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R7. B-R7 = 실제 관측의 정책 입력 호환·실패 단계 분석.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-L2 절을 읽고 진행해줘.
목표: 실제 관측 입력 호환·정책 실패 단계 확인.
필요 자료: B-R3, C-R4, C-R5. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
실제 관측/모델 대조와 재학습 영향을 검토해줘. 미구현 ROS 노드의 명령을 추측해서 실행하지 마.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 현장 또는 현장 확인 이후**. 기기: **실습실 PC + 개인 노트북 분석**.
- 필요한 자료: B-R3: 전달용 선정 정책 묶음(최종 고정은 별도) / C-R4: 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 / C-R5: 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

현재 이 작업에 바로 복사해 실행할 공통 CLI가 없다. 아래 **에이전트 준비·최종 검사 요청문**을 먼저 사용한다. 에이전트가 현재 코드/장비에 맞는 실제 명령과 정상 결과를 제시하면 사용자가 실행하고, 같은 요청문으로 결과 검사를 다시 받는다. 준비만 된 상태를 작업 완료로 표시하지 않는다.

#### 완료 기준·상태 갱신

- 실제 입력과 선정 모델의 호환·오류 처리 결과가 기록되고 C의 dry-run 자료와 연결된다.
- 모델이 실행됐다는 사실과 실제 과제 성공을 구분한다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

실제 입력·연결 노드가 없으면 mock 검사까지만 가능하다. 범용 실물 추론 CLI는 현재 없으므로 C-P2/C-L4에서 구현·기록된 명령을 사용한다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-L2야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R7. B-R7 = 실제 관측의 정책 입력 호환·실패 단계 분석.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-L2, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- C의 실제 관측 기록과 현재 연결 코드, B가 전달한 모델/서명을 함께 확인한다.
- 관절 정렬·26D 구성·정규화·이전 행동·시간 의미가 학습과 같은지 대조한다. 12주차 학교 모델의 38D/3D와 혼동하지 않는다.
- C의 모터 송신 없는 추론에서 유효 입력·누락 입력·오래된 입력의 처리를 확인한다. 누락된 Z/yaw를 0으로 채운 뒤 같은 모델을 쓰는 방식으로 통과시키지 않는다.
- 출력 action과 XYZ/손목/그리퍼·IK 목표를 확인하고 입력/정책/제어 중 어디가 문제인지 A/C와 나눈다.
- 변경이 필요하면 관측·모델 재사용/재학습 영향을 기록한다. 실제 움직임 검사는 C가 이어서 한다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 실제 입력과 선정 모델의 호환·오류 처리 결과가 기록되고 C의 dry-run 자료와 연결된다.
- 모델이 실행됐다는 사실과 실제 과제 성공을 구분한다.

본인 작업 `B-L2`의 체크·근거를 갱신한다. 정책/평가 변경은 B-R2/B-R3에 기록한다. C-R4/C-R5/C-R6은 C의 실제 근거를 참조하고 대신 완료 처리하지 않는다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.

## B-L3

**추가 입력: B-R8 — 규칙 보정 없는 정책의 행동 출처·학습/개발 평가 근거가 먼저 필요하다.**

**관측 변경의 재학습 영향 검토·최종 정책/영상 고정**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R3` — 전달용 선정 정책 묶음(최종 고정은 별도)**
- **`B-R4` — 최종 고정 정책의 seed 0~9 평가·전체 영상**

**위 자료를 생성하거나 기존 자료에 이번 실행 결과를 갱신한다.** 준비만 한 부분은 `일부`로 기록하며, 자료 전체 확보·실물 검증·최종 정책 확정을 자동으로 뜻하지 않는다. 공유 파일 작성과 자료 상태 반영은 아래 에이전트 요청문에 맡긴다.

### 트랙 1. Codex·에이전트로 작업하기

1. 개인 main 저장소 **루트**를 프로젝트로 연다. [AI 공통 시작법](../ai_task_workflow.md)의 트랙 1을 확인한다.
2. 아래 요청문을 복사한다. AI는 이 작업의 자료·직접 작업 절차·완료 기준을 읽고 구현/검사/기록을 수행한다.
3. 자료·장비·권한이 없으면 AI가 준비 가능한 부분과 막힌 지점을 구분한다. 장기 학습/현장 모터 조작은 공통 안내의 사용자 실행 범위를 따른다.

```text
내 담당은 B, 작업 ID는 B-L3다. 개인 main 저장소 루트를 AI 프로젝트로 열었다.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R3,B-R4. B-R3 = 전달용 선정 정책 묶음(최종 고정은 별도); B-R4 = 최종 고정 정책의 seed 0~9 평가·전체 영상.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
먼저 OS·CPU 아키텍처·셸을 확인해줘. Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고, Jetson의 NVIDIA torch 환경을 PC용 pip 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/ai_task_workflow.md와 docs/practice/tasks/B.md의 B-L3 절을 읽고 진행해줘.
목표: 관측 변경의 재학습 영향 검토·최종 정책/영상 고정.
필요 자료: B-R2, C-R4, C-R5, B-R8. 내 인계 파일에서 현재 상태·출처를 먼저 확인해줘.
B-R2·C-R4·C-R5와 최종 규격 근거로 관측 변경·재학습 영향을 확인해줘. 정책과 설정을 고정한 뒤 edl_advanced.evaluate와 scripts/record_policy.py의 --final로 0~9 전체 평가·영상을 만들고 두 결과를 검사해줘. 현장 근거가 남아 있으면 개발 seed로만 녹화를 확인하고 B-L3는 미완료로 남겨줘.
브랜치·기존 수정·실행 중인 학습/제어·실행 폴더를 확인하고 기존 결과를 보존해줘.
가능한 구현·검사를 실제 수행하되 없는 자료는 공급 담당/자료 ID·막힌 단계로 기록해줘.
내 범위(보상·SAC 학습·평가·복구·정책 전달)를 지키고, 공통 규격 변경은 이유·영향·관련 담당 확인을 남겨줘.
완료 기준을 충족한 경우에만 내 작업 체크와 내 자료 상태·근거를 갱신해줘.
README 자동 생성 영역은 직접 편집하지 말고 생성기로 확인해줘.
검증된 담당 변경만 commit·최신 main 통합·push해줘. Git 쓰기가 막히면 정확한 명령을 제공해줘.
장기 학습은 일반 터미널로 이어갈 명령을 준비하고, 실제 모터 송신은 현장 C가 명시한 범위에서만 다뤄줘.
마지막에 변경 파일·검사 결과·완료/미완료·다른 담당에게 받을 자료를 정리해줘.
```

AI가 반환한 실행 근거와 아래 완료 기준을 확인한다. 추가 작업이 남으면 같은 작업 ID와 오류 전문으로 이어서 요청한다. **트랙 2를 처음부터 중복 수행할 필요는 없다.**

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 시점: **실습실 현장 또는 현장 확인 이후**. 기기: **실습실 PC 또는 개인 PC; 현장 확인 이후**.
- 필요한 자료: B-R2: 동일 조건 평가·단계별 실패 로그 / C-R4: 보정된 base_link cube XYZ/yaw·검출 상태·좌표 오차 / C-R5: 실제 관절값/timestamp·그리퍼/속도/지연/timeout 실측.
- 현재 상태는 [본인 담당 문서](../../coordination/B_training.md)와 README 진행판을 확인한다. 아래 절차가 존재한다는 이유만으로 완료 상태가 되는 것은 아니다.

#### 진행 순서

##### 1. 녹화할 PC의 프로젝트 가상환경에 선택 패키지 PyAV를 설치하고 MP4 인코더를 확인한다.

**Windows PowerShell**

```powershell
& $python -m pip install av==16.1.0
& $python -c "import av; print(av.__version__, av.codec.Codec('libx264', 'w').name)"
```

**Ubuntu / macOS Bash·zsh**

```bash
./.venv/bin/python -m pip install av==16.1.0
./.venv/bin/python -c "import av; print(av.__version__, av.codec.Codec('libx264', 'w').name)"
```

**정상 결과·다음 단계 기준:** `16.1.0 libx264`가 나오면 녹화 준비가 됐다. 현장 자료 B-R2·C-R4·C-R5, 관측 변경의 재학습 영향, 고정한 정책 SHA와 환경 규격이 확인된 경우만 2단계로 간다. 이 근거가 준비되는 동안 개발 녹화는 [B-8](../B.md#b-8-최종-정책과-c-전달)의 `--development` 절차로 점검할 수 있다.

**다르면:** 설치 오류나 인코더 오류를 기록하고 프로젝트 Python과 해당 OS의 PyAV wheel을 확인한다. 학습 환경 및 Jetson의 torch 설치는 보존한다.

##### 2. 최종 고정한 run 안의 실제 정책 ZIP을 평가한다. 이미 같은 SHA·서명·장치의 최종 평가가 있으면 그 JSON과 정책 경로를 사용해 3단계로 간다.

**Windows PowerShell**

```powershell
$run = Read-Host "최종 고정 run 이름"
$policy = Read-Host "해당 run 안의 정책 ZIP 경로 (저장소 루트 기준 또는 절대 경로)"
$device = Read-Host "고정한 평가 장치 (cuda 또는 cpu)"
$finalResult = "runs/$run/final_$(Get-Date -Format yyyyMMdd-HHmmss).json"
& $python -m edl_advanced.evaluate --run-dir "runs/$run" --policy "$policy" --device $device --final --output "$finalResult"
```

**Ubuntu / macOS Bash·zsh**

```bash
printf '%s' "최종 고정 run 이름: "
IFS= read -r run
printf '%s' "해당 run 안의 정책 ZIP 경로 (저장소 루트 기준 또는 절대 경로): "
IFS= read -r policy
printf '%s' "고정한 평가 장치 (cuda 또는 cpu, macOS는 cpu): "
IFS= read -r device
finalResult="runs/$run/final_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "runs/$run" --policy "$policy" --device "$device" --final --output "$finalResult"
```

**정상 결과·다음 단계 기준:** `Learned-policy evaluation: n/10`이 출력된다. JSON에서 `final_seed_evaluation=true`, `smoke_model=false`, seed 0~9 순서, `policy_sha256` 및 `policy_device`를 확인하고 같은 ZIP과 JSON으로 녹화한다. 성공·실패 회차를 모두 보존한다.

**다르면:** CUDA 오류는 해당 프로젝트 Python의 CUDA 연산부터 확인한다. CPU 평가가 필요하면 장치를 고정한 뒤 CPU에서 평가한 JSON을 사용한다. 선택이 끝난 최종 정책을 이 점수로 다시 고르지 않는다.

##### 3. 같은 정책과 평가 JSON으로 최종 10회 전체를 새 폴더에 녹화한다.

**Windows PowerShell**

```powershell
$recording = "runs/$run/video_final_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $python scripts/record_policy.py --run-dir "runs/$run" --policy "$policy" --evaluation "$finalResult" --final --output-dir "$recording"
```

**Ubuntu / macOS Bash·zsh**

```bash
recording="runs/$run/video_final_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/record_policy.py --run-dir "runs/$run" --policy "$policy" --evaluation "$finalResult" --final --output-dir "$recording"
```

**정상 결과·다음 단계 기준:** `FINAL: 10 trials`와 양수의 프레임 수가 표시되고 `policy.mp4`와 `recording.json`이 생긴다. 영상에서 회차·seed·시뮬레이션 시간이 보이고, 마지막 표에 실패를 포함한 열 회차가 표시되는지 확인한다.

**다르면:** 정책 SHA·controller·서명이나 재생 결과가 다르면 오류의 seed, 원 평가 JSON, run과 ZIP 경로를 확인한다. 녹화는 평가 장치를 따르므로 CUDA 평가의 재생에는 작동하는 CUDA 환경이 필요하다. 렌더 오류면 해당 PC의 MuJoCo 그래픽 컨텍스트와 드라이버를 확인한다. 출력 폴더가 이미 있으면 새 이름을 사용한다.

#### 완료 기준·상태 갱신

- 같은 최종 정책/설정의 seed 0~9 결과·전체 영상과 성공/실패 요약이 일치한다.
- 코드·정책·설정·의존성·재현 방법이 함께 전달된다. 영상 파일이 없으면 이 작업은 미완료다.

위 출력 기준을 충족했더라도 아래 요청문으로 에이전트의 최종 검사를 받는다. 공유 파일 작성·자료/진행 상태 반영은 에이전트가 수행한다.

#### 막혔을 때

smoke 정책은 `--development`와 개발 평가 JSON으로 녹화할 수 있다. `--final`은 본 학습 정책의 최종 평가 JSON과 seed 0~9 전체를 요구한다. 개발 영상·0개 프레임·녹화 실패는 B-R4 확보 근거에서 제외한다.

[공통 오류 해결·게시 절차](../ai_task_workflow.md#오류-해결)도 확인한다.

#### 에이전트 준비·최종 검사 요청문

직접 실행한 결과의 run/파일 경로와 오류가 있으면 함께 붙여 넣는다. 아직 코드/자료가 준비되지 않은 작업에도 같은 요청문을 사용할 수 있다. 에이전트가 준비한 명령을 실행한 뒤 다시 결과 검사를 요청한다.

```text
내 담당은 B, 직접 수행한 작업 ID는 B-L3야. main 저장소 루트를 프로젝트로 열었어.
docs/practice/rl_action_authority.md의 다른 분반 안내와 현재 코드 점검을 반영해줘. 이동·손목·그리퍼를 정책이 결정해야 하고 규칙 보조 후보의 성공을 순수 RL로 보고하지 마. 최종 후보는 B-R8 행동 출처·실제 학습 근거를 확인해줘.

결과 자료 ID: B-R3,B-R4. B-R3 = 전달용 선정 정책 묶음(최종 고정은 별도); B-R4 = 최종 고정 정책의 seed 0~9 평가·전체 영상.
이 작업 결과를 해당 자료에 생성/갱신하되 실제 근거가 없는 전체 확보는 표시하지 마.
AGENTS.md, README.md, docs/coordination/README.md,
docs/practice/tasks/B.md의 B-L3, docs/coordination/B_training.md를 읽어줘.
OS·아키텍처·셸과 기존 변경/실행 중인 학습·제어를 확인하고 보존해줘.
내가 사용한 run/입력/출력 경로와 터미널 결과를 확인해줘. 없거나 접근할 수 없으면 추측하지 말고 필요한 경로/자료를 물어봐줘.

다음 실행의 맥락과 분석·비교도 네가 확인해줘:
- 정책/설정/소스·SHA와 확정한 장치를 대조하고 최종 seed 0~9 회차와 종료 원인을 평가 JSON·영상과 비교한다.

이 작업에서 명령 실행 외의 구현·분석·공유 파일 작성은 네가 맡아줘:
- C의 관측·제어 결과와 A의 규격 취합을 확인하고 최종 정책/설정을 고정한다. 관측이 바뀌었다면 같은 기존 모델을 최종 정책으로 쓰지 않는다.
- 기존 `scripts/record_policy.py`로 녹화하고 `recording.json`의 mode, 정책·평가·영상·run_config SHA256, 장치, controller, interface 서명과 프레임 수를 실제 파일과 대조한다.
- 기록기는 saved controller·동일 모델/설정·환경 서명을 확인하고 env.render_mode=rgb_array를 사용한다. frame_skip×timestep에 맞는 원속도·실제 경과 시간·회차/seed와 전체 성공/실패를 보존한다. 물리/판정을 영상용으로 바꾸지 않는다.
- 실패 회차를 빼지 않고 회차 내부 편집/배속 없이 영상 1개를 만든다. 필요한 녹화 의존성/기기 설정은 실제 확인 후 설치 방법을 기록하고 공통 의존성 변경은 A가 취합한다.
- 모델 묶음·평가 JSON·비교·영상·실행법을 최종 공유하고 A에게 검수를 요청한다.

기존 완료 기준과 기록 요구를 실제 결과로 확인해줘:
- 같은 최종 정책/설정의 seed 0~9 결과·전체 영상과 성공/실패 요약이 일치한다.
- 코드·정책·설정·의존성·재현 방법이 함께 전달된다. 영상 파일이 없으면 이 작업은 미완료다.

본인 작업 `B-L3`의 체크·근거를 갱신한다. 최종 B-R3/B-R4를 실제 파일·SHA·공유 위치로 갱신한다. 모델 변경 시 C-R6 등 이전 실물 검증의 유효성을 C/A와 재확인한다.
실제 결과·기기·사용 커밋·명령·파일/공유 위치를 본인 인계 파일에 남긴다. 의존 자료가 없으면 체크는 비워두고 가능한 준비와 요청할 자료만 기록한다.

아직 실행 도구/검사가 없다면 담당 범위에서 코드·설정·테스트·공유 문서를 만들어줘.
그 뒤 내 OS에 맞는 실제 실행 명령과 바로 아래 정상 출력/실패 기준을 제시해줘. 없는 CLI를 만들어 안내하지 마.
장기 학습은 시작/반복하지 말고 일반 터미널 실행법만 준비해줘. 실제 모터 명령은 현장 C의 명시된 학교 절차/범위에서만 다뤄줘.
이미 끝난 장기 실험을 재실행하지 말고 원본 metrics·평가·소스/모델 해시·서명과 로그를 먼저 검사해줘.
짧은 관련 검사는 실제 실행하고 실행 명령·종료 코드·확인 필드·결과 파일을 남겨줘.
학습 0/10, 미검출, 미확보 자료와 Ran 0 tests를 성공/완료로 바꾸지 마.
공통 파일은 A 취합 범위를 지키고 규격 변경은 이유·영향·관련 담당 근거를 남겨줘.
내 담당 문서의 자료/작업 행만 실제 증거가 충족될 때 갱신하고 README는 생성기로 확인해줘.
공유 문서/설정/결과 요약은 네가 작성하고 변경 파일과 검토할 위치를 보여줘. 원본 보고서와 runs는 보존하고 모델/영상은 일반 Git에 넣지 마.
마지막 답변에는 반드시 다음을 포함해줘:
1. 완료 / 일부 완료 / 자료 대기 / 실패 중 실제 판정과 근거.
2. 검사 항목 | 명령·로그·파일 위치 | 관찰한 결과 | 통과 여부 표.
3. 사용자가 직접 재확인할 짧은 명령과 그 정상 출력. 문서 작성은 사용자에게 다시 맡기지 마.
4. 새로 만든 공유 파일 링크·변경 요약, 아직 필요한 담당/자료 ID.
실제 기기·자료가 없으면 그 검증을 완료로 표시하지 말고 남은 단계와 확인 담당을 알려줘.
```

#### 사용자가 마지막으로 확인할 것

녹화에 사용한 터미널에서 영상 해시와 10회 순서를 재확인한다.

**Windows PowerShell**

```powershell
$m = Get-Content -Raw "$recording/recording.json" | ConvertFrom-Json
$m.mode
$m.result.trials.seed -join ','
(Get-FileHash "$recording/policy.mp4" -Algorithm SHA256).Hash -eq $m.video_sha256
```

**Ubuntu / macOS Bash·zsh**

```bash
./.venv/bin/python - "$recording" <<'PY'
import hashlib, json, sys
from pathlib import Path
folder = Path(sys.argv[1])
m = json.loads((folder / 'recording.json').read_text(encoding='utf-8'))
print(m['mode'])
print(','.join(str(t['seed']) for t in m['result']['trials']))
print(hashlib.sha256((folder / 'policy.mp4').read_bytes()).hexdigest() == m['video_sha256'])
PY
```

정상 출력은 `FINAL`, `0,1,2,3,4,5,6,7,8,9`, `True`다. 하나라도 다르면 해당 영상과 manifest의 경로를 에이전트에게 전달하고 B-R4 상태를 다시 확인한다.

- [ ] 에이전트의 판정이 실제 출력/파일과 일치하고, 미검사 항목이 구분되어 있다.
- [ ] 에이전트가 준 짧은 재확인 명령을 실행해 제시한 정상 결과와 비교했다.
- [ ] 생성된 공유 파일을 열어 내 run·기기·결과가 맞는지 확인했다. 만들지 않은 항목은 미작성으로 표시되어 있다.
- [ ] 내 담당 체크/자료 상태가 근거와 일치한다. 실제 장비가 없는 검증은 완료 처리되지 않았다.



## B-P5

**규칙 보정 없는 6D 정책 학습·행동 출처와 개발 평가**

### 이 작업을 마치면 나오는 결과 자료

- **`B-R8` — 규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가 근거**

**B-R8은 후보 42로 학습한 학생의 독립 시뮬레이션 평가 49/50으로 확보했다.** 재현에는 고정된 학생 정책 ZIP과 해당 run의 환경·학습 기록을 사용한다. [실제 정책·평가 원본과 재생 명령](../../coordination/B_training.md#b-student-42) · [안내 사진과 점검 범위](../rl_action_authority.md)

### 트랙 1. Codex·에이전트로 작업하기

저장소 루트를 프로젝트로 열고 다음 요청문을 복사한다.

```text
내 담당은 B, 작업 ID는 B-P5야. 결과 자료 ID: B-R8.
AGENTS.md, docs/practice/rl_action_authority.md, docs/coordination/B_training.md와 이 작업 안내를 읽어줘.
OS·아키텍처·셸·기존 실행/변경을 확인하고 실제 run/모델/평가 경로를 찾아줘.
기존 순수 SAC 0/10과 시연 학습+규칙 보조 100/100을 구분하고 원본·정책 SHA·실험 출처를 보존해줘.
행동 출처 검사로 자동 닫기·정렬·기하 임계값 head 전환을 식별하고, B-R8은 표준 actor가 6D 전체를 결정하는 실제 학습/개발 평가 근거로 준비해줘.
필요하면 보상/학습 커리큘럼/BC 사전학습 후 SAC 개선을 설계하되 방법·전후·학습량·seed·학습 분포를 기록하고 필요한 코드를 검증해줘. 아직 없는 옵션을 실행 명령으로 안내하지 마.
평가의 전체 초기 분포·빈 그리퍼·그리퍼 정책 결정·30초·완전 해제/2초 유지 조건은 바꾸지 마.
학습 조건 변경 시 새 run과 정책 버전을 쓰고 기존 run/소스 해시를 고쳐 통과시키지 마.
장기 학습을 이 세션에서 시작하지 말고 일반 터미널 실행 명령과 정상 결과·중단/재개 방법을 준비해줘.
실제 학습 결과가 있으면 원본 로그·source/model hash·정책·run_config와 개발 평가를 검사해줘. 학습/장비/파일이 없으면 그 부분을 미완료로 남겨줘.
공유 문서·코드·설정과 비교표는 네가 만들고 결과 자료 B-R8/관련 상태를 증거가 충족될 때만 갱신해줘.
README는 생성기로 확인하고 검증된 변경은 저장소 규칙에 따라 게시해줘. 게시가 불가하면 정확한 명령을 제공해줘.
마지막에 완료/일부/대기/실패 판정, 검사 항목/명령/관찰 결과/통과 여부 표, 사용자가 재확인할 명령과 정상 출력, 변경 파일 링크·필요 자료를 보여줘.
```

### 트랙 2. 사용자가 직접 작업하기

#### 목표·기기·필요 자료

- 개인 PC/노트북. 학습은 일반 터미널, 지원되는 기기의 CPU 또는 명시적 CUDA를 사용한다. Jetson에 PC용 torch를 설치하지 않는다.
- 입력: **A-R1, A-R2, B-R1, B-R2**. 실제 정책 ZIP/run/원본 학습 자료가 이 기기에 없으면 마지막 요청문으로 필요한 자료부터 확인한다.
- 출력: **B-R8**. 프로그램 실행 성공과 학습 목표 성능·공식 승인을 구분한다.

#### 진행 순서

##### 1. 실제 정책의 행동 출처를 검사한다

**Windows PowerShell**

```powershell
$run = Read-Host "실제 run 폴더 경로"
$policy = Read-Host "이 run의 신뢰할 수 있는 정책 ZIP 경로"
.\.venv\Scripts\python.exe scripts/check_policy_action_source.py --run-dir $run --policy $policy --device cpu
```

**Ubuntu / macOS Bash·zsh**

```bash
printf '%s' '실제 run 폴더 경로: '
IFS= read -r run
printf '%s' '이 run의 신뢰할 수 있는 정책 ZIP 경로: '
IFS= read -r policy
./.venv/bin/python scripts/check_policy_action_source.py --run-dir "$run" --policy "$policy" --device cpu
```

**정상 결과·다음 단계 기준:** JSON과 `offline_only: true`, `physics_steps: 0`, `motor_commands_sent: false`가 나온다. `rule_assisted_learned_actor`라면 기존 개발 자료로 보존하고 마지막 프롬프트로 새 학습 후보 준비를 요청한다. `unreviewed_custom`은 자동 통과시키지 않는다. `learned_actor`도 원본 학습/BC 경위를 별도로 확인해야 한다.

**다르면:** 파일/소스/서명 오류는 다음 단계로 가지 말고 정확한 오류와 실제 경로를 아래 요청문에 전달한다. 없는 모델을 만든 것처럼 표시하지 않는다.

##### 2. 실제 학습 후보에 대해 구조 검사를 엄격하게 확인한다

같은 터미널의 run/policy 변수로 실행한다. 1단계에서 규칙 보조가 발견됐다면 이 단계를 반복해 통과시키지 않고 에이전트에게 개선을 요청한다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/check_policy_action_source.py --run-dir $run --policy $policy --device cpu --require-learned-actions
```

**Ubuntu / macOS Bash·zsh**

```bash
./.venv/bin/python scripts/check_policy_action_source.py --run-dir "$run" --policy "$policy" --device cpu --require-learned-actions
```

**정상 결과·다음 단계 기준:** `policy_review.final_action_gate_passed: true`이며 오류 없이 종료한다. 이것은 구조/counter 검사다. smoke인지, 실제 RL/BC 경위와 source/model hash가 맞는지는 마지막 에이전트가 원본을 확인한다. 공식 승인·과제 성공을 뜻하지 않는다.

**다르면:** 보조 코드나 미검토 custom을 제거한 실제 학습 후보가 필요하다. 클래스를 바꾸거나 metadata/counter를 삭제·변조해 통과시키지 않는다.

##### 3. 구조와 학습 근거를 확인한 후보만 별도 개발 seed에서 평가한다

같은 터미널에서 실제 정책을 평가한다. 학습 중인 폴더의 파일을 바꾸지 않는다. 장기 학습은 위 에이전트가 준비한 기기별 명령으로 먼저 완료한다.

**Windows PowerShell**

```powershell
$evaluation = "runs/checks/B_P5_$(Get-Date -Format yyyyMMdd-HHmmss-fffffff).json"
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir $run --policy $policy --device cpu --episodes 10 --seed-start 63000 --output $evaluation
```

**Ubuntu / macOS Bash·zsh**

```bash
evaluation="runs/checks/B_P5_$(date +%Y%m%d-%H%M%S)-$$.json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "$run" --policy "$policy" --device cpu --episodes 10 --seed-start 63000 --output "$evaluation"
```

**정상 결과·다음 단계 기준:** `Learned-policy evaluation: n/10`과 새 JSON이 생기고 trials seed가 63000~63009다. 다른 실험에서 이 배치를 이미 학습/튜닝에 썼다면 에이전트가 미사용 개발 배치를 정한 뒤 실행한다. 0/10도 실제 평가 결과로 보존하며 구조 통과와 성공률을 구분한다. JSON의 actor 출처와 grasped/lifted/종료 원인을 마지막 에이전트가 비교한다.

**다르면:** 평가 파일을 덮어쓰거나 성공 회차만 고르지 않는다. 오류/실패를 마지막 요청문으로 전달한다.

#### 완료 기준·상태 갱신

- 실제 학습 정책이 매 step XYZ·손목·그리퍼를 결정하며 위치 임계값 닫기/정렬·단계 전환을 추론에 남기지 않는다.
- 정책 SHA·시연 학습 경위·강화학습 알고리즘과 실제 업데이트 수·설정/소스·개발 평가가 B-R8에 연결된다. 에이전트가 검사한 실제 파일과 사용자 출력이 일치한다.
- 과제 성공률이 부족하면 그 결과와 다음 개선을 명시한다. smoke/도구 준비만으로 B-R8이나 최종 제출 준비를 완료 처리하지 않는다.

#### 막혔을 때

기존 100/100을 삭제하지 말고 규칙 보조 개발 근거로 보존한다. 새 도구가 없는 main이면 최신 코드를 먼저 검토하고, 실행 중인 학습 폴더에서는 임의 pull/수정하지 않는다. 기존 평가 JSON은 새 evaluator와 녹화 소스가 다를 수 있으므로 새 이름으로 재평가한다. 원본은 유지한다.

#### 에이전트 준비·최종 검사 요청문

```text
내 담당은 B, 작업 ID는 B-P5야. 결과 자료 ID: B-R8.
AGENTS.md와 docs/practice/rl_action_authority.md를 읽고 위에서 내가 실행한 run/정책/검사 JSON/개발 평가를 검사해줘.
필요 자료 A-R1,A-R2,B-R1,B-R2와 실제 경로가 없으면 공급 담당/필요 파일을 알려줘.
공유 문서/설정/비교표는 네가 만들고, 준비만 됐거나 장기 학습을 아직 하지 않았다면 B-R8을 완료로 바꾸지 마.
정책 클래스만 보지 말고 자동 닫기·정렬·head 전환·실제 BC/SAC 학습 경위와 source/model hash·smoke 여부·새 개발 평가를 확인해줘.
아직 새 학습 후보가 없으면 방법·필요 코드와 검사를 준비하고 기기별 실제 학습 명령·정상 출력·실패 기준을 제공해줘. 장기 학습과 실제 모터를 임의로 실행하지 마.
이미 있는 실험을 무조건 재학습하지 말고 실제 증거를 먼저 검사해줘. 0/10·규칙 보조 성공·미측정 실물 결과를 구분해줘.
마지막에 완료/일부/대기/실패 판정과 검사 항목/명령/관찰 결과/통과 여부 표, 사용자가 직접 재확인할 짧은 명령·정상 출력, 생성/갱신 파일 링크·필요 담당/자료를 보여줘.
README는 생성기로 확인하고 검증된 변경을 게시하되 불가하면 정확한 명령을 제공해줘.
```

#### 사용자가 마지막으로 확인할 것

- [ ] 에이전트가 검사한 정책 SHA/run/평가 JSON이 내가 실행한 것과 같다.
- [ ] 이동·손목·그리퍼의 결정 주체와 BC/SAC 경위를 확인했고, 100/100 보조 정책을 순수 RL로 표시하지 않았다.
- [ ] 에이전트가 준 재확인 명령과 정상 결과를 직접 비교했다.
- [ ] 실제 학습·성능·우리 분반 승인·실물 확인의 미완료 항목을 구분했다.
