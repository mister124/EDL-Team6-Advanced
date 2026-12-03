# B 실습 — A 환경에서 새 baseline부터

OS별 설치·셸 선택은 [공통 준비 안내](ai_task_workflow.md)를 따른다. Windows는 PowerShell, Ubuntu/macOS는 Bash 블록 중 하나만 실행한다. 입력 명령도 Bash·zsh 공통 문법을 사용한다. ROS·드라이버 명령은 Ubuntu/Jetson에서 실행하며 PC용 torch 설치를 Jetson에 적용하지 않는다.

담당: **장건호**. 2026-12-03 사용자 결정 기준. 기존 모델 인계를 기다리지 않고 [현재 A 결과](../coordination/A_environment.md)를 출발점으로 삼는다. [B 진행 기록](../coordination/B_training.md) 하나에 실행·결과를 갱신한다. [전체 진행표](team_workflow.md), [main 공유 방법](../coordination/README.md).

## B-1. A와 학습 출발 환경 확정

현재 main의 기본 환경은 `advanced_state26_action6_v2`, 관측 26D / 행동 6D다. 별도 bounded IK/world target 후보와 scripted 계획은 기본 학습에 자동 반영되지 않는다.

**A의 첫 학습 후보 권고는 `BoundedControlCandidate`(저장 anchor 없음)다.** A가 후보로 200 step SAC 학습·저장·재로딩·추론/환경 step까지 확인했다. 근거와 후보 서명은 [B 시작 기준](../coordination/B_training.md)에 있다. 현재 train/run_experiment는 `--controller bounded`로 후보를 선택할 수 있고 evaluate는 실험에 저장된 controller를 자동 재구성한다. 후보 소스 해시도 검증한다. 기본 제어는 유지하며 아래 명령은 bounded를 명시한다. 후보의 실물 채택·성능 검증은 별도다.

본 학습 전에 B는 **사용할 제어·환경 버전·코드 커밋·관측/행동·학습량·seed·검증 조건**을 진행 기록에 남긴다. A는 환경·버전·관측 상태를, B는 학습·평가·정책을 담당한다. controller 옵션을 생략한 새 학습은 기존 default 제어를 쓰므로 구분한다. C의 실제 좌표 확인과 시뮬레이션 학습은 병행할 수 있지만 최종 실물 관측 규격 변경이 필요해지면 재학습 영향을 검토한다.

환경 확정 전에도 B-2~B-4의 준비·실행 검사는 가능하다. 기존 모델·이전 성공률은 새 학습의 선행 조건이 아니며 기존 모델을 resume하지 않는다.

## B-2. 개발 폴더와 설치

학습/제어 중인 폴더와 별도인 개발 폴더에서 [최신 main 받기](../coordination/README.md)를 수행한다. 수정 파일과 기존 프로세스는 보존한다. 실행 중인 폴더의 소스·설정을 바꾸거나 임의 종료하지 않는다.

새 개인 PC에만 OS에 맞는 다음 설치를 수행한다. Mac/Ubuntu의 Python 설치·호환성 확인은 위 공통 안내를 먼저 따른다. 기존 `.venv`는 덮어쓰지 않는다.

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements-training.txt
```

설치된 PC에서도 다음 검사는 수행한다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/check_simulation.py
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python -m pip check
./.venv/bin/python -m unittest discover -s tests -v
./.venv/bin/python scripts/check_simulation.py
```

2026-12-03 학습 선택 경로 추가 후 전체 테스트 53개 OK 확인. 새 변경이 있으면 그 시점 결과를 기록한다. Ubuntu x86_64는 `.venv/bin/python`을 사용한다. 이 PC용 CPU torch 설치를 ARM Jetson에 그대로 적용하지 않는다.

## B-3. 보상과 관측/행동 확인

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/reward_example.py
.\.venv\Scripts\python.exe scripts/check_contract_replay.py --demo --candidate-ik
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
./.venv/bin/python scripts/reward_example.py
./.venv/bin/python scripts/check_contract_replay.py --demo --candidate-ik
```

보상 코드는 `edl_advanced/reward.py`, 규격은 [공통 규격표](contract.md)와 대조한다. 두 번째 명령은 합성 입력·별도 IK 후보의 오프라인 점검이며 정책 학습·성능 평가·후보 채택을 뜻하지 않는다. [보상 설명](../B_reward_notes.md)의 수식은 참고하되 과거 실행 이름/진행률은 새 작업 기준으로 사용하지 않는다.

## B-4. 짧은 설치·저장·재로딩 점검

일반 터미널(PowerShell 또는 Bash)에서 실행하고 터미널을 유지한다. 아래는 bounded 후보를 점검한다.

**Windows PowerShell**

```powershell
$smoke = "B_setup_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --run-name $smoke --controller bounded --smoke --steps 200 --seed 42
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
smoke="B_setup_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --run-name "$smoke" --controller bounded --smoke --steps 200 --seed 42
```

smoke는 실행 연결 확인용이며 성능 비교·최종 정책에 사용하지 않는다. 실패하면 로그와 `run_error.json`을 확인한다. `run_config.json`의 `effective.controller`가 bounded인지 확인한다.

## B-5. 새 baseline 학습

**B-1의 환경·비교 조건 확인 후 실행한다.** 아래는 bounded 후보에서 120,000 step / seed 42를 사용하는 예시다. 다른 예산으로 정했다면 baseline/improved 양쪽을 함께 바꾼다. 새 실험 이름·커밋·명령을 B 진행 기록에 남긴다. 장기 학습은 관리 세션이 아닌 일반 터미널에서 수행한다.

**Windows PowerShell**

```powershell
$baseline = "B_baseline_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --controller bounded --reward baseline --steps 120000 --seed 42 --run-name $baseline
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
baseline="B_baseline_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --reward baseline --steps 120000 --seed 42 --run-name "$baseline"
```

새 baseline은 처음부터 학습하며 `--resume-from`을 사용하지 않는다. 중단된 **이 새 실험 자체**를 복구할 때만 [복구 절차](../recovery_and_publish.md)를 적용하고 새 run 이름·중단 episode 초기화를 기록한다. 이전 실험 디렉터리는 덮어쓰지 않는다.

## B-6. 새 실험의 정책·체크포인트 평가

학습 완료 후 같은 터미널의 `$baseline`을 사용한다. 새 터미널에서는 `$baseline`에 실제 새 실험 이름을 먼저 지정한다.

**Windows PowerShell**

```powershell
$evaluation = "runs/$baseline/evaluation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir "runs/$baseline" --model best --episodes 10 --seed-start 20000 --output $evaluation
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
evaluation="runs/$baseline/evaluation_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "runs/$baseline" --model best --episodes 10 --seed-start 20000 --output "$evaluation"
```

best 정책의 저장 여부를 확인하고, 특정 체크포인트는 `--model best` 대신 `--policy 실제ZIP경로`로 평가한다. 학습 코드·규격 검사 실패를 우회하지 않는다. seed 20000~20009는 검증 예시이며 최종 seed 0~9와 구분한다. 성공률뿐 아니라 grasped/lifted·종료 원인도 확인한다.

평가는 run의 controller를 자동 사용한다. `--controller bounded`를 추가하면 기대 controller를 대조할 수 있다. 기본 v2 정책을 bounded로 바꾸어 평가하거나 기존 정책을 강제로 재사용하지 않는다. 새 실험 복구에서 controller를 생략하면 부모의 bounded를 자동 상속하며 `--smoke` 등 학습 모드·보상·seed는 부모와 맞춘다.

## B-7. 같은 조건으로 개선 비교

baseline과 환경·제어·학습량·seed·알고리즘·평가 배치를 맞추고 보상 차이를 기록한다. 환경을 바꿨다면 baseline도 같은 새 환경에서 다시 만든다. 같은 코드의 기본/개선 비교가 원칙이며 보상 수정 후에는 양쪽 보상 정의와 평가 소스 호환을 확인한다.

**Windows PowerShell**

```powershell
$improved = "B_improved_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --controller bounded --reward improved --steps 120000 --seed 42 --run-name $improved
```

**Ubuntu / macOS Bash·zsh** — Jetson은 확인된 프로젝트 Python 사용, PC용 설치 제외

```bash
improved="B_improved_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --reward improved --steps 120000 --seed 42 --run-name "$improved"
```

위 조건도 B-1에서 확정한 값에 맞춘다. 완료 후 B-6과 같은 조건으로 평가한다. 기본 improved 가중치를 검증된 최적값으로 취급하지 않는다.

## B-8. 최종 정책과 C 전달

선정 정책 ZIP, `run_config.json`, 정규화 정보(사용 시), 코드 커밋·interface 서명, `requirements.lock.txt`, 소스 스냅샷·해시 메타데이터, 평가 JSON, 실행법을 함께 전달한다. B 진행 기록에 정책 SHA256과 공유 위치를 남긴다. Git에는 코드·설정·요약을 올리고 모델·상세 로그는 별도 공유한다.

최종 정책·설정을 고정한 뒤 seed 0~9의 전체 시험과 영상을 준비한다. C의 실제 관측·추론·명령 연결은 [취합 안내](integration.md)에 따라 별도 검증한다. A의 scripted 성공을 B의 RL 성능으로 쓰지 않는다.

이전 실험·보고서는 보존된 참고 자료이며, `baseline_02` 상태 확인이나 기존 모델 인계부터 시작할 필요는 없다.
