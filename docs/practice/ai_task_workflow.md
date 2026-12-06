# 저장소를 AI 프로젝트로 열고 작업하는 공통 실습

**2026-12-06 행동 출처 점검:** [다른 분반 안내를 반영한 학습 기준](rl_action_authority.md)에 따라 이동·손목·그리퍼 결정 주체를 확인한다. 기존 자동 닫기/정렬·head 전환이 포함된 100/100 후보는 개발용으로 보존하고, B-P5/B-R8의 새 근거 없이 순수 RL·최종 제출 성과로 승격하지 않는다. 이 기준은 우리 분반의 공식 승인 확인과 구분한다.


[README 진행판](../../README.md) / [A 작업 안내](tasks/A.md) / [B 작업 안내](tasks/B.md) / [C 작업 안내](tasks/C.md)

학교 practice의 **환경 준비 → 실행 → 기대 결과 → 오류 해결 → 결과 설명** 순서를 프로젝트 작업에 적용한다. 학교 12주차는 두 큐브 접촉 실습이고, 이 저장소는 Advanced 단일 큐브 과제다. 학교의 38D/3D, `outputs/`, CPU 번호 23, 특정 PC의 학습 시간·채점 조건을 현재 26D/6D 프로젝트에 그대로 적용하지 않는다. 과제 조건은 [요구사항](../requirements.md), 현재 값은 [공통 규격](contract.md)을 따른다.

**두 트랙 중 하나를 선택한다.** 위쪽은 AI에게 맡기는 방법, 아래쪽은 사용자가 직접 실행하는 방법이다. 완료 기준과 기록 규칙은 같으며 두 트랙을 모두 반복 수행하지 않는다.

## 트랙 1. Codex·에이전트로 작업하기

### 프로젝트 연결부터 시작

1. 각자 개인 main clone에서 `AGENTS.md`와 `README.md`가 있는 **저장소 루트**를 Codex/에이전트 프로젝트 폴더로 연다.
2. 본인 역할과 작업 ID를 정하고, README/담당 표의 작업 이름 링크를 누른다.
3. 해당 작업 맨 위 `트랙 1` 요청문을 복사한다. AI가 자료·구현·검사·인계 상태까지 처리하도록 요청한다.
4. AI가 실행한 근거와 완료/미완료를 확인한다. 권한·장기 실행·현장 접근이 필요한 부분은 아래 표대로 사용자가 이어서 수행한다.

### 요청문 복사와 작업 진행

README 또는 담당 문서의 **작업 이름 링크**를 열고, 해당 작업의 `트랙 1` 요청문을 복사한다. 한 번에 작업 ID 하나를 지정하는 편이 진행/완료 판정이 명확하다.

공통 요청 틀:

```text
내 역할은 A/B/C, 작업 ID는 해당 ID다. 이 저장소 루트를 AI 프로젝트로 열었다.
먼저 OS·CPU 아키텍처·셸을 확인하고 Windows는 PowerShell, Ubuntu/macOS는 Bash·zsh 명령으로 안내해줘.
ROS·드라이버는 확인된 Ubuntu/Jetson에서 실행하고 Jetson의 NVIDIA torch 환경을 PC용 설치로 덮어쓰지 마.
AGENTS.md, README.md, docs/coordination/README.md와 내 작업 안내를 읽고 진행해줘.
현재 브랜치·변경 파일·실행 중인 학습/제어·실행 위치를 확인하고 기존 작업을 보존해줘.
필요 자료가 있으면 단계적으로 구현·검사까지 수행하고, 없으면 공급 담당/자료 ID와 막힌 단계만 기록해줘.
이름뿐인 가짜 명령을 만들거나 실행하지 않은 검사를 통과 처리하지 마.
내 담당 코드와 인계 파일만 갱신하고 공통 규격 변경은 이유·영향과 관련 담당 확인을 남겨줘.
완료/자료 상태는 실제 근거가 있을 때만 갱신하고 README 자동 생성 영역은 직접 수정하지 마.
검증된 변경만 commit·최신 main 통합·push하고, Git 쓰기가 막히면 정확한 실행 명령을 제공해줘.
장기 학습은 일반 터미널용 명령을 준비하고, 실제 모터 송신은 현장 C 조작자가 명시한 범위에서만 다뤄줘.
```

이미 완료된 작업은 매번 전체 재실행할 필요가 없다. 관련 코드/모델/설치본이 바뀌었거나 새 결과가 필요한 경우에만 해당 검사를 다시 한다.

### AI가 처리할 범위와 사용자 실행 범위

| 작업 | AI가 진행할 범위 | 사용자가 이어서 할 부분 |
| --- | --- | --- |
| 코드·설정·문서·단위 검사 | 자료 확인, 담당 코드 수정, 실제 검사, 결과/상태 기록 | 결과 검토, 필요한 외부 자료 제공 |
| 짧은 학습·저장·재로딩 | 로컬 실행 가능한 환경이면 연결 검사 | 실행할 수 없는 환경이면 안내 명령을 일반 터미널에서 실행 |
| 장기 본 학습 | 설치/짧은 검사·새 run 이름·정확한 명령·상태 점검 준비 | 일반 터미널에서 실행·유지. 끝난 뒤 같은 작업을 AI에게 이어서 요청 |
| Jetson·카메라·모터 | 소스/환경 대조, 보정·검사 코드, 수신·기록·분석 | 현장 접근, 실제 기준점/각도 측정. 모터는 C가 학교 절차에 따라 조작 |
| commit·push | Git 권한·인증이 허용되면 담당 파일만 직접 게시 | 세션에서 Git 쓰기가 차단되면 제공된 명령을 일반 터미널에서 실행 |

에이전트가 로컬 저장소를 열었다고 Jetson·학교 PC·영상·모델 파일까지 자동으로 접근할 수 있는 것은 아니다. 필요한 자료가 없으면 작업의 준비 부분까지만 수행하고, 자료 ID·제공 담당·다음 확인을 기록한다. 완료로 체크하지 않는다.

## 트랙 2. 사용자가 직접 작업하기

아래 준비와 해당 작업의 직접 작업 절차를 따라 한 단계씩 실행한다. AI 트랙에서 같은 검사를 실제 완료했다면 중복 실행하지 않는다.

### 1. 사전 세팅 — 각자 개인 장비에서 한 번

1. **각자 자기 PC에 있는 main 저장소 루트**를 터미널에서 연다. 한 폴더를 여러 사람이 공유해서 편집하지 않는다.
2. 열린 폴더에 `README.md`, `AGENTS.md`, `practice.md`, `edl_advanced/`, `scripts/`가 보여야 한다. `docs/`, 학교 ZIP의 `source_code/`, `runs/`만 프로젝트 루트로 지정하지 않는다.
3. 본인 역할 A/B/C와 작업 ID를 확인한다. 다른 역할의 표나 코드를 임의로 완료 처리하지 않는다.
4. 아래 명령을 **개발용 폴더**의 터미널에서 확인한다.

**Windows PowerShell**

```powershell
Get-Location
git rev-parse --show-toplevel
git status --short --branch
git remote -v
```

**Ubuntu / macOS Bash**

```bash
pwd
git rev-parse --show-toplevel
git status --short --branch
git remote -v
```

기대 결과: 현재 저장소 루트, 작업 파일 목록, main 여부, 팀 원격 저장소가 확인된다. 수정 파일이 있거나 학습/제어가 실행 중이면 즉시 pull·브랜치 전환하지 않는다. 먼저 변경과 실행 위치를 확인한다.

변경을 보존하고 실행 중이지 않은 개발 폴더에서만:

**Windows PowerShell**

```powershell
git switch main
git pull --ff-only origin main
```

**Ubuntu / macOS Bash**

```bash
git switch main
git pull --ff-only origin main
```

`--ff-only`가 거부되면 변경을 검토·commit한 뒤 [팀 협업의 rebase 절차](../coordination/README.md)를 따른다. `reset --hard`, force push, 기존 모델/보고서 삭제로 해결하지 않는다.

### 2. Python·터미널 준비

#### Windows PowerShell — A/B 및 공통 오프라인 검사

저장소 루트에서 `.venv`가 이미 있으면 재생성하지 않는다.

```powershell
Test-Path .\.venv\Scripts\python.exe
```

False인 **새 PC**에서만:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
```

이후 같은 터미널에서:

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python --version
& $python -m pip check
```

`No broken requirements found.`를 확인한다. 활성화 스크립트 대신 Python 경로를 직접 쓰므로 PowerShell 실행 정책을 변경할 필요가 없다. 작업 안내의 `& $python`은 위 변수 설정 후 사용한다. 새 터미널에서는 다시 설정한다.

#### Ubuntu / macOS Bash·zsh — 개인 PC 준비

macOS 기본 터미널의 zsh에서도 아래 Bash 블록을 실행할 수 있다. Windows 전용 `.ps1`, `py`, `Get-Date`, `Read-Host`를 복사하지 않는다. Python 3.10이 설치되어 있어야 하며 `python3.10 --version`으로 확인한다. 각 OS에서 `.venv`를 따로 만들고 Windows·Mac·Jetson 사이에 복사하지 않는다. 기존 `.venv`가 있으면 재생성하지 않는다.

```bash
uname -s
uname -m
printf '%s\n' "$SHELL"
command -v python3.10
python3.10 --version
```

**Ubuntu x86_64 새 개인 PC만** (`.venv`가 없을 때):

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
./.venv/bin/python -m pip install -r requirements-training.txt
```

**macOS 새 개인 PC만** (`.venv`가 없을 때):

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install -r requirements-training.txt
```

Mac에서는 Linux/Windows용 CPU wheel index를 지정하지 않는다. 프로젝트 고정 버전의 wheel을 설치할 수 없는 OS/아키텍처라면 `uname`·Python 버전·pip 오류를 담당 문서에 기록한다. 임의로 torch 버전을 낮추거나 Rosetta/다른 아키텍처 환경을 섞지 말고 코드·문서 작업을 계속하면서 학습/최종 검증은 지원되는 개인 PC 또는 실습실 PC에서 수행한다. Mac의 설치·성능은 해당 조원 기기에서 아래 검사 후 확인한다. 현재 학습 코드의 CPU 설정을 임의로 MPS/CUDA로 바꾸지 않는다.

```bash
./.venv/bin/python --version
./.venv/bin/python -m pip check
./.venv/bin/python scripts/check_simulation.py
./.venv/bin/python -m unittest discover -s tests -v
```

A의 시뮬레이션 전용 설치는 `requirements-training.txt` 대신 `requirements-simulation.txt`를 사용할 수 있다. SAC 관련 전체 검사는 학습 의존성이 필요하다. Ubuntu에서 venv 생성 오류가 나면 학교/개인 Python 설치 상태를 확인하고 기존 시스템 Python을 교체하지 않는다.

#### Jetson Ubuntu — 기존 수업 환경을 먼저 확인

학교 PC 수업 기준은 **Windows WSL2 Ubuntu 22.04, ROS 2 Humble, ROS 연동 Python 3.10**이다. PC의 Humble underlay는 `/opt/ros/humble/setup.bash`이고, Jetson은 수업 보고서에 `~/ros2_base/install/setup.bash`가 기록돼 있다. Jetson의 정확한 Ubuntu·JetPack 버전까지 PC와 같다고 가정하지 않는다. [수업 환경 근거](course_contract_evidence.md)를 참고하고, 현재 설치 상태와 과거 수업 기준을 구분해 기록한다.

Jetson은 ARM이며 위 x86_64 PC용 torch 설치를 실행하지 않는다. C의 확인된 학교 underlay/overlay·드라이버·NVIDIA torch를 유지한다. `.venv`가 없는 장비에 아래 Python 경로가 있다고 가정하지 않는다.

```bash
uname -s
uname -m
command -v python3
python3 --version
python3 -c 'import sys; print(sys.executable)'
```

ROS 명령은 [C 작업 안내](tasks/C.md)의 **Ubuntu/Jetson Bash** 블록을 따른다. Advanced Python 검사와 정책 추론은 C가 준비한 별도 호환 환경의 인터프리터로 실행하고, 그 경로와 버전을 기록한다. `ros2`가 Mac에 기본 설치되어 있다고 가정하지 않는다. Mac 사용자는 ROS·드라이버 실측이 필요할 때 Jetson/Ubuntu의 터미널 또는 실제 장비로 SSH 접속한 터미널에서 C와 함께 진행한다.

#### 셸별 명령 선택과 Mac 화면 표시

작업별 PowerShell 블록 바로 아래에 Bash·zsh 대응 블록이 있다. **같은 작업을 두 번 실행하지 않는다.** Git 명령은 동일하다. Bash 변수는 `run="..."`, 입력은 `printf`와 `IFS= read -r`, 날짜는 `date`를 사용한다. macOS 기본 zsh에서도 아래 Bash 블록을 그대로 실행할 수 있다. Python을 직접 지정하므로 `source .venv/bin/activate`는 필수가 아니다. 화면 없는 학습·검사는 `./.venv/bin/python`을 사용한다. macOS에서 MuJoCo `launch_passive`를 사용하는 **실제 존재하는 뷰어 스크립트**를 실행할 때는 같은 가상환경의 `./.venv/bin/mjpython`을 Python 대신 사용한다. 현재 정책 평가 CLI에 없는 `--render` 옵션이나 뷰어 파일을 만들어 안내하지 않는다. 원격 Jetson의 화면/카메라는 별도 연결 확인이 필요하다.

근거: [PyTorch 공식 macOS 설치](https://pytorch.org/get-started/locally/#installing-on-macos), [MuJoCo 공식 Python 뷰어](https://mujoco.readthedocs.io/en/stable/python.html#passive-viewer). 이 문서는 명령을 구분한 것이며 모든 Mac·Jetson에서 실행 검증을 마쳤다는 뜻은 아니다.

### 3. main 프로젝트 폴더와 장기 실행을 함께 관리하기

AI는 개발용 main 폴더에서 작업한다. 그 폴더에서 장기 학습이 실행 중이라면 소스·환경·보상·설정 수정과 pull을 멈추고 읽기/분석만 한다. 병행 개발이 필요하면 **실행용 clone**을 별도로 두고 학습 소스를 특정 커밋에 고정한다.

아래는 변경을 검증·commit·push한 뒤, 일반 터미널에서 새 실행 폴더를 만드는 예시다. 이미 있는 실행 폴더를 덮어쓰지 않는다.

**Windows PowerShell**

```powershell
$codeCommit = git rev-parse HEAD
git clone --no-hardlinks . ..\EDL-run-B
git -C ..\EDL-run-B checkout --detach $codeCommit
```

**Ubuntu / macOS Bash**

```bash
codeCommit=$(git rev-parse HEAD)
git clone --no-hardlinks . ../EDL-run-B
git -C ../EDL-run-B checkout --detach "$codeCommit"
```

실행 clone에는 가상환경·모델·학교 자료가 자동 복사되지 않는다. 그 기기의 `.venv`를 새로 준비하고 실행 clone의 일반 터미널에서 `scripts/run_experiment.py`를 실행한다. AI 프로젝트는 기존 개발 main에 둔다. 작업별 `$run` 값과 실행 폴더·커밋을 B 문서에 기록한다. 실습실 PC/Jetson의 배포도 실행을 종료한 뒤 적용한다.

### 직접 실행을 끝낸 뒤 — 에이전트 최종 검사

각 작업 첫머리의 **이 작업을 마치면 나오는 결과 자료**에서 산출물 ID를 확인하고, **명령 → 정상 결과·다음 단계 기준**을 따라 진행한다. 오류/기준 미달이면 다음 실행을 멈추고 해당 출력과 run/입력 경로를 작업 맨 아래 요청문에 붙인다. 파일·설정·비교표·인계 문서 작성과 진행 상태 갱신은 에이전트에게 맡긴다. 코드가 아직 없는 작업은 같은 요청문으로 준비를 먼저 받고, 제공된 실제 명령을 실행한 뒤 다시 검사를 받는다.

1. 작업별 `에이전트 준비·최종 검사 요청문`을 복사하고 실제 run/입력/결과 경로를 전달한다.
2. 에이전트가 수행한 검사와 완료/일부/대기/실패 판정을 확인한다. 파일이 있다는 이유만으로 완료 처리하지 않는다.
3. 에이전트가 준 짧은 재확인 명령을 직접 실행하고 정상 출력과 비교한다. 에이전트가 만든 공유 문서/설정을 열어 내 실행 결과와 일치하는지 확인한다.
4. 게시를 요청하면 에이전트가 검증된 파일과 정확한 commit/pull/push 명령을 준비하거나 권한이 있는 범위에서 실행한다. Git 쓰기가 막힌 경우 사용자가 받은 명령을 한 줄씩 실행한다.

공통 요청문 (작업별 문서에는 해당 ID/완료 기준을 넣은 상세판이 있다):

```text
내 역할과 작업 ID는 [A/B/C와 ID], 실제 run/입력/출력 경로는 [실제 경로]야.
이 저장소 루트에서 AGENTS.md·작업 안내·내 담당 문서를 읽고 직접 수행한 결과를 최종 검사해줘.
OS/셸·실행 중인 학습/제어·기존 변경을 보존해줘. 내 터미널이 보이지 않으면 원본 로그/파일을 확인하고, 없으면 필요한 자료를 물어봐줘.
명령으로 끝나지 않는 코드·설정·비교표·공유 문서는 네가 만들어줘. 아직 실행 도구가 없다면 구현/검사 후 내 OS용 명령과 정상 결과를 제시해줘.
짧은 관련 검사는 실제 수행하고 장기 학습을 반복하거나 실제 모터를 임의 조작하지 마.
내 담당 자료/작업 상태는 실제 근거가 충족될 때만 갱신하고 README는 생성기로 확인해줘.
마지막에 완료 판정, 검사 항목/명령/관찰 결과/통과 여부 표, 사용자가 직접 확인할 짧은 명령과 정상 출력, 만든 공유 파일 링크, 미검사·필요 담당/자료를 보여줘.
```

학습 0/10은 실제 측정 결과이며 목표 성능 달성을 뜻하지 않는다. `Ran 0 tests`는 검사 완료가 아니다. 확인할 장비/자료가 없으면 해당 단계는 미완료로 남긴다. 결과 파일·모델·원본 보고서는 보존하며 보통 Git에는 모델/영상/runs를 넣지 않는다.

### 오류 해결

| 증상 | 확인·처리 | 하면 안 되는 처리 |
| --- | --- | --- |
| Python/패키지를 못 찾음 | 작업 폴더와 `$python` 경로 → `-m pip check` → 해당 환경 설치 확인 | 전역 Python/Jetson torch를 임의로 덮어쓰기 |
| 실행 폴더/출력이 이미 있음 | 새 run·파일 이름, 학습/평가의 run 경로 일치 | 기존 결과 삭제·덮어쓰기 |
| 서명·공간·소스 해시 불일치 | `run_config.json`의 controller/서명·원본 소스 확인, 올바른 소스/모델 조합 사용 | 메타데이터·검증기를 고쳐 강제로 통과 |
| Git index.lock/FETCH_HEAD 권한 오류 | 세션 제한과 사용자 터미널 권한 구분. 일반 터미널에서 지정 파일만 게시 | 확인 없이 lock 삭제·관리자 권한 변경 |
| push rejected / 충돌 | 내 변경 commit → 최신 main rebase → 영향 검사 → push | force push·상대 파일 일괄 덮어쓰기 |
| README 갱신 실패 | 자료 ID·표 열 수·체크 근거·의존 자료 상태 → Actions 로그 확인 | README 생성 영역만 수동으로 완료 표시 |
| ROS 명령/패키지를 못 찾음 | Bash인지 → underlay → 실제 학교 workspace overlay → 설치 패키지 확인 | 저장소 루트를 ROS workspace로 가정하거나 없는 launch 실행 |
| ROS 토픽은 보이는데 값이 없음 | 실제 Publisher·Domain 6·QoS·네트워크·시각을 순서대로 확인 | 환경 전체 재설치부터 시작 |
| XYZ/yaw·모델·실측 자료 없음 | 준비 코드/가짜 입력까지만 진행, 자료 ID·요청 담당 기록 | 픽셀을 m로 쓰거나 누락 값을 임의 상수로 채움 |
| 실제 제어 이상/관측 유실 | C가 확인한 학교 종료·토크/hold 절차로 중단, 로그 보존 후 원인 분석 | AI가 unverified 명령으로 모터를 반복 구동 |

AI에게 오류를 전달할 때는 다음을 함께 보낸다. 토큰·비밀번호는 제외한다.

```text
역할 / 작업 ID:
기기 / OS / 셸 / 저장소 또는 ROS workspace 경로:
사용 커밋 / controller / run 이름:
실행한 정확한 명령:
오류 전문과 마지막 정상 출력:
현재 실행 중인 학습/제어 여부:
이전 결과를 보존하면서 원인과 다음 실행 순서를 확인해줘.
```

### 자료 형식과 실측 구분

새 학습/평가·짧은 실행은 이 프로젝트의 `edl_advanced`와 `scripts`를 사용한다. 학교 `starter/`는 원본 보존 대상이다. 학교 practice의 절차 형식은 참고하되 현재 CLI에 없는 옵션·미구현 ROS 노드·영상 기록기를 실행 가능한 것처럼 안내하지 않는다. 역할별 작업 안내는 구현된 명령과 앞으로 구현할 기능을 구분한다.
