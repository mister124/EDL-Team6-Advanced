# B 실습 — SAC 보상 비교와 정책 인계

**2026-12-06 보완:** [다른 분반 안내와 정책 행동 출처 점검](rl_action_authority.md)을 적용한다. 기존 규칙 보조 개발 정책 100/100과 SAC 단독 성능을 구분하고, B-P5/B-R8에서 정책이 6D 전체를 결정하는 후보와 실제 학습/평가 근거를 확인한다. 우리 분반의 공식 승인으로 표시하지 않는다.


OS별 설치·셸 선택은 [공통 준비 안내](ai_task_workflow.md)를 따른다. Windows는 PowerShell, Ubuntu/macOS는 Bash 블록 중 하나만 실행한다. 입력 명령도 Bash·zsh 공통 문법을 사용한다. ROS·드라이버 명령은 Ubuntu/Jetson에서 실행하며 PC용 torch 설치를 Jetson에 적용하지 않는다.

담당은 **장건호(B)**다. 12월 4일 SAC 보상 비교와 12월 5일 후속 정책 검증을 마쳤다. 후속 정책 42·43은 같은 초기 자세 50개에서 각각 50/50을 달성했다. 현재 C에게 인계할 파일·해시·남은 현장 작업은 B 인계표에 있다. [B 인계표](../coordination/B_training.md#b-first-lift) · [전체 진행표](team_workflow.md)

## B-1. A와 학습 출발 환경 확정

현재 main의 기본 환경은 `advanced_state26_action6_v2`, 관측 26D / 행동 6D다. 별도 bounded IK/world target 후보와 scripted 계획은 기본 학습에 자동 반영되지 않는다.

**A의 첫 학습 후보 권고는 `BoundedControlCandidate`(저장 anchor 없음)다.** A가 후보로 200 step SAC 학습·저장·재로딩·추론/환경 step까지 확인했다. 근거와 후보 서명은 [B 시작 기준](../coordination/B_training.md)에 있다. 현재 train/run_experiment는 `--controller bounded`로 후보를 선택할 수 있고 evaluate는 실험에 저장된 controller를 자동 재구성한다. 후보 소스 해시도 검증한다. 기본 제어는 유지하며 아래 명령은 bounded를 명시한다. 후보의 실물 채택·성능 검증은 별도다.

본 학습 전에 B는 **사용할 제어·환경 버전·코드 커밋·관측/행동·학습량·seed·검증 조건**을 진행 기록에 남긴다. A는 환경·버전·관측 상태를, B는 학습·평가·정책을 담당한다. controller 옵션을 생략한 새 학습은 기존 default 제어를 쓰므로 구분한다. C의 실제 좌표 확인과 시뮬레이션 학습은 병행할 수 있지만 최종 실물 관측 규격 변경이 필요해지면 재학습 영향을 검토한다.

환경 확정 전에도 B-2~B-4의 준비·실행 검사는 가능하다. 기존 모델·이전 성공률은 새 학습의 선행 조건이 아니며 기존 모델을 resume하지 않는다.

## B-2. 개발 폴더와 설치

학습/제어 중인 폴더와 별도인 개발 폴더에서 [최신 main 받기](../coordination/README.md)를 수행한다. 수정 파일과 기존 프로세스는 보존한다. 실행 중인 폴더의 소스·설정을 바꾸거나 임의 종료하지 않는다.

**1. OS·아키텍처와 기존 가상환경을 확인한다.** B의 NVIDIA GPU 설치는 Windows 또는 Ubuntu의 x86_64 PC용이다. CPU 또는 macOS를 사용할 때는 [기기별 공통 설치](ai_task_workflow.md)의 해당 경로로 설치한 뒤 4단계의 공통 검사로 이동한다. Jetson은 C가 확인한 기존 환경을 사용한다.

**Windows PowerShell**

```powershell
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Test-Path .\.venv\Scripts\python.exe
```

**Ubuntu / macOS Bash·zsh**

```bash
uname -sm
test -x ./.venv/bin/python && echo '기존 .venv' || echo '새 .venv 필요'
```

Windows `X64` 또는 Ubuntu `Linux x86_64`에서 NVIDIA GPU를 쓰려면 2단계를 진행한다. 기존 가상환경은 그대로 사용한다. 다른 OS·아키텍처가 표시되면 해당 기기의 공통 설치 경로를 확인한다.

**2. NVIDIA PC의 프로젝트 가상환경에 CUDA용 PyTorch와 시뮬레이션 의존성을 설치한다.** 먼저 `nvidia-smi` 출력에서 사용할 GPU와 드라이버 버전을 확인한다. 명령이 실패하면 드라이버부터 확인한다. 이 프로젝트는 PyTorch 2.9.1의 CUDA 12.8 빌드를 사용한다. [PyTorch 버전별 공식 설치 안내](https://pytorch.org/get-started/previous-versions/#v291)

**Windows PowerShell**

```powershell
nvidia-smi
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.10 -m venv .venv }
& ./scripts/install_training.ps1 -Device cuda
```

**Ubuntu x86_64 NVIDIA PC · Bash·zsh**

```bash
nvidia-smi
test -x ./.venv/bin/python || python3.10 -m venv .venv
./.venv/bin/python -m pip install 'torch==2.9.1+cu128' --index-url https://download.pytorch.org/whl/cu128
./.venv/bin/python -m pip install -r requirements-training.txt
```

Windows의 정상 출력은 `Training dependencies installed (cu128).`이다. Ubuntu에서는 두 pip 명령의 종료 코드 0을 확인한다. PowerShell 실행 정책이 스크립트를 차단하면 Ubuntu 설치 블록의 두 pip 명령에서 Python 경로를 `.\.venv\Scripts\python.exe`로 바꿔 직접 실행한다. 패키지 설치 오류가 있으면 Python 버전, wheel 이름과 pip 오류를 확인한 뒤 같은 단계에서 재시도한다.

**3. GPU를 선택한 PC에서는 프로젝트 Python으로 CUDA 연산을 확인한다.**

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.get_device_name(0), (torch.ones(1, device='cuda') + 1).item())"
```

**Ubuntu x86_64 NVIDIA PC · Bash·zsh**

```bash
./.venv/bin/python -c "import torch; print(torch.__version__, torch.cuda.get_device_name(0), (torch.ones(1, device='cuda') + 1).item())"
```

`2.9.1+cu128`, GPU 모델명과 `2.0`이 출력되면 GPU 학습을 진행할 수 있다. 오류가 나면 GPU 학습을 시작하기 전에 해당 프로젝트 Python, torch 빌드와 드라이버를 확인한다. 이 설정에서 SAC 정책 학습·추론은 GPU에서, MuJoCo 물리와 IK는 CPU에서 실행한다.

**4. 모든 개인 PC에서 패키지·테스트·모델을 검사한다.**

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

`No broken requirements found.`, 테스트 1개 이상과 `OK`, `model_check_passed`를 확인한 뒤 B-3으로 이동한다. 실패한 명령의 출력과 설치 환경을 먼저 확인한다.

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

일반 터미널(PowerShell 또는 Bash)에서 실행하고 터미널을 유지한다. B-4~B-7은 NVIDIA 학습 PC 기준으로 `--device cuda`를 명시한다. CPU PC와 macOS에서는 각 명령의 `--device cuda`를 `--device cpu`로 바꾼다. 장치를 생략한 새 학습과 독립 평가는 CPU를 사용한다.

**Windows PowerShell**

```powershell
$smoke = "B_setup_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --run-name $smoke --controller bounded --device cuda --reward baseline --smoke --steps 96 --seed 42
```

**Ubuntu / macOS Bash·zsh** — 아래 GPU 예시에서 macOS·CPU PC는 `--device cpu` 사용

```bash
smoke="B_setup_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --run-name "$smoke" --controller bounded --device cuda --reward baseline --smoke --steps 96 --seed 42
```

`run_config.json`에서 `effective.controller=bounded`와 선택한 `effective.device`를 확인한다. `metrics.json`에 96 step, 64회 갱신, 저장·재로딩과 추론 후 환경 step 통과가 기록돼야 한다. GPU의 경우 `policy_device`와 `reloaded_policy_device`는 `cuda:0`이다. 실패하면 해당 run의 combined log와 생성된 `run_error.json`을 확인한다. 본 학습·성능 비교에는 새 run을 사용한다.

## B-5. 새 baseline 학습

**B-1의 환경·비교 조건 확인 후 실행한다.** 아래는 bounded 후보에서 120,000 step / seed 42를 사용하는 예시다. 다른 예산으로 정했다면 baseline/improved 양쪽을 함께 바꾼다. 새 실험 이름·커밋·명령을 B 진행 기록에 남긴다. 장기 학습은 관리 세션이 아닌 일반 터미널에서 수행한다.

**Windows PowerShell**

```powershell
$baseline = "B_baseline_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --controller bounded --device cuda --reward baseline --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name $baseline
```

**Ubuntu / macOS Bash·zsh** — 아래 GPU 예시에서 macOS·CPU PC는 `--device cpu` 사용

```bash
baseline="B_baseline_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --device cuda --reward baseline --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name "$baseline"
```

새 baseline은 처음부터 학습하며 `--resume-from`을 사용하지 않는다. 중단된 **이 새 실험 자체**를 복구할 때만 [복구 절차](../recovery_and_publish.md)를 적용하고 새 run 이름·중단 episode 초기화를 기록한다. 이전 실험 디렉터리는 덮어쓰지 않는다.

## B-6. 새 실험의 정책·체크포인트 평가

학습 완료 후 같은 터미널의 `$baseline`을 사용한다. 새 터미널에서는 `$baseline`에 실제 새 실험 이름을 먼저 지정한다.

**Windows PowerShell**

```powershell
$evaluation = "runs/$baseline/evaluation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir "runs/$baseline" --device cuda --model best --episodes 10 --seed-start 20000 --output $evaluation
```

**Ubuntu / macOS Bash·zsh** — 아래 GPU 예시에서 macOS·CPU PC는 `--device cpu` 사용

```bash
evaluation="runs/$baseline/evaluation_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python -m edl_advanced.evaluate --run-dir "runs/$baseline" --device cuda --model best --episodes 10 --seed-start 20000 --output "$evaluation"
```

best 정책의 저장 여부를 확인하고, 특정 체크포인트는 `--model best` 대신 `--policy 실제ZIP경로`로 평가한다. 학습 코드·규격 검사 실패를 우회하지 않는다. seed 20000~20009는 검증 예시이며 최종 seed 0~9와 구분한다. 성공률뿐 아니라 grasped/lifted·종료 원인도 확인한다.

평가는 run의 controller를 자동 사용한다. `--controller bounded`를 추가하면 기대 controller를 대조할 수 있다. 평가 JSON의 `policy_device`에서 실제 추론 장치를 확인한다. 중단된 학습을 재개할 때는 `--controller`와 `--device`를 생략하면 부모 run에서 두 설정을 상속한다. `--smoke` 등 학습 모드·보상·seed는 부모와 맞춘다.

## B-7. 같은 조건으로 개선 비교

baseline과 환경·제어·학습량·seed·알고리즘·평가 배치를 맞추고 보상 차이를 기록한다. 환경을 바꿨다면 baseline도 같은 새 환경에서 다시 만든다. 같은 코드의 기본/개선 비교가 원칙이며 보상 수정 후에는 양쪽 보상 정의와 평가 소스 호환을 확인한다.

**Windows PowerShell**

```powershell
$improved = "B_improved_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --controller bounded --device cuda --reward improved --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name $improved
```

**Ubuntu / macOS Bash·zsh** — 아래 GPU 예시에서 macOS·CPU PC는 `--device cpu` 사용

```bash
improved="B_improved_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/run_experiment.py --controller bounded --device cuda --reward improved --steps 120000 --seed 42 --checkpoint-frequency 10000 --validation-frequency 30000 --run-name "$improved"
```

위 조건도 B-1에서 확정한 값에 맞춘다. 완료 후 B-6과 같은 조건으로 평가한다. 기본 improved 가중치를 검증된 최적값으로 취급하지 않는다.

## B-8. 최종 정책과 C 전달

**현재 개발 후보는 정책 42와 43이다.** B PC의 `runs/B_first_lift_20261205_delivery/B-R3_first_lift.zip`을 새 폴더에 풀면, 루트의 `B-R3.json`에 각 정책의 경로와 SHA256이 있다. 파일명은 둘 다 `policy_first_lift.zip`이고 상위 폴더가 `seed42` 또는 `seed43`이다. C의 수신 확인은 B-P4, 실습실 PC 재현과 지연 측정은 B-L1에 기록한다. [묶음·정책 SHA와 개발 결과](../coordination/B_training.md#b-first-lift) · [전달 절차](tasks/B.md#b-p4) · [현장 재현 절차](tasks/B.md#b-l1)

선정 정책 ZIP, `run_config.json`, 정규화 정보(사용 시), 코드 커밋·interface 서명, `requirements.lock.txt`, 소스 스냅샷·해시 메타데이터, 평가 JSON, 실행법을 함께 전달한다. B 진행 기록에 정책 SHA256과 공유 위치를 남긴다. Git에는 코드·설정·요약을 올리고 모델·상세 로그는 별도 공유한다.

**개발용 영상.** 프로젝트 `.venv`에 녹화용 선택 패키지 `av==16.1.0`을 설치한다. 아래는 B-6에서 baseline의 best 정책으로 생성한 개발 평가 JSON을 같은 터미널에서 재생하는 예시다. 실제 평가가 명시적 checkpoint를 사용했다면 녹화에도 동일한 `--policy` 경로를 지정한다. [설치·검사 명령](tasks/B.md#b-l3)

**Windows PowerShell**

```powershell
$video = "runs/$baseline/video_dev_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/record_policy.py --run-dir "runs/$baseline" --model best --evaluation "$evaluation" --development --output-dir "$video"
```

**Ubuntu / macOS Bash·zsh**

```bash
video="runs/$baseline/video_dev_$(date +%Y%m%d-%H%M%S)"
./.venv/bin/python scripts/record_policy.py --run-dir "runs/$baseline" --model best --evaluation "$evaluation" --development --output-dir "$video"
```

`DEVELOPMENT: 10 trials`와 새 폴더의 `policy.mp4`, `recording.json`을 확인한다. 개발 모드는 서로 다른 seed ≥10을 1~10개 사용한다. 녹화기는 평가 JSON의 정책 SHA256·controller·환경 서명을 확인하고 평가 장치(`policy_device`, 이전 파일은 CPU)로 재실행한다. GPU 평가에는 CUDA가 동작하는 PC가 필요하다. CPU로 개발 영상을 만들려면 동일 ZIP을 `--device cpu`로 평가해 생성한 새 JSON을 사용한다. 재생이 원 평가와 다르면 해당 seed와 장치·소스·정책을 확인한다.

**최종 제출 영상.** B-R2와 C-R4·C-R5로 실제 관측 및 제어 변경의 영향을 검토하고, A와 확인한 환경 규격에 맞춰 정책 SHA와 설정을 고정한 뒤 seed 0~9를 사용한다. 최종 평가와 녹화에 각각 `--final`을 지정하는 순서, 출력 해시와 10회 재확인 방법은 [B-L3](tasks/B.md#b-l3)를 따른다. 개발 녹화는 B-R4 완료 근거에서 제외한다. C의 실제 관측·추론·명령 연결은 [취합 안내](integration.md)를 따른다.

이전 실험·보고서는 보존된 참고 자료이며, `baseline_02` 상태 확인이나 기존 모델 인계부터 시작할 필요는 없다.
