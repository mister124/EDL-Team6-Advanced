# B 실습 — 보상·SAC 학습·평가

> **전체 순서:** [팀 진행표](team_workflow.md)를 기준으로 진행한다. 먼저 B-1~B-4만 수행하고, 담당 정보를 main에 직접 공유하고 관련 규격 확인 후 연결 구현을 진행한다. [Codex 요청문](codex_requests.md)은 현재 단계에 맞춰 사용한다.

담당: 장건호. [공통 준비](../../practice.md) 다음에 진행한다.

기존 baseline_02의 학습 완료·10회 추가 평가·다음 비교 계획은 [B 분석 기록](../lab_reports/20261202_B_baseline_analysis.md)에 있다. 해당 실험 파일은 학습한 PC에만 있으며, 다른 PC에서는 코드와 기록부터 확인한다.


**공유할 파일:** [B 담당 정보](../coordination/B_training.md). 점검 결과와 필요한 질문은 이 파일에 갱신한다. 별도 메모장 실습일지와 날짜별 보고서 생성은 선택이다. [main commit·push·pull 방법](../coordination/README.md)을 따른다.

## B-1. 기존 학습 유지 여부부터 확인

현재 학습 노트북의 기존 저장소 루트에서 **별도 PowerShell**을 연다.

```powershell
.\.venv\Scripts\python.exe scripts/training_status.py baseline_02
```

기대 결과: 기록된 단계·실험 상태를 확인할 수 있다. 이 이름은 이 PC에 있는 기존 실험이다. 새 팀원 PC에는 해당 run이 없다. 진행 기록만으로 프로세스 생존을 단정하지 말고 원래 학습 터미널과 로그 갱신도 확인한다.

학습 중이면 그 폴더에서 브랜치 변경·pull·환경/보상 수정·새 학습 시작을 하지 않는다. 아래 결과 기록·보상 확인만 하고, 새 개발은 별도 clone에서 한다. 새 clone에는 `runs/`와 `.venv`가 없으므로 설치가 따로 필요하다.

## B-2. main 작업과 공유 파일

학습이 없는 개발용 폴더에서 [최신 main 받기](../coordination/README.md)를 수행한다. `git switch main` 후 `git pull --ff-only origin main`으로 시작한다. 기존 역할 브랜치 작업은 협업 안내의 전환 절차를 따른다. B는 보상·학습·평가·복구 파일만 수정하며 `configs/advanced.json` 등 공통 파일은 A에게 변경할 키와 값을 요청한다.

[B 담당 파일](../coordination/B_training.md)에 실험·정책 식별 정보·설정·평가 요약·A/C 질문을 갱신한다. 날짜별 기록 파일은 필수가 아니다. 기존 실험의 원본은 보존한다.

## B-3. 새 PC의 설치 — 기존 설치 PC는 생략

Windows PowerShell:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Ubuntu x86_64 Bash(Python 3.10이 있는 장비):

```bash
python3.10 -m venv .venv
./.venv/bin/python -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
./.venv/bin/python -m pip install -r requirements-training.txt
./.venv/bin/python -m pip check
./.venv/bin/python -m unittest discover -s tests -v
```

현재 테스트 기준은 26개이며 마지막 `OK`를 확인한다. Linux 설치 자체는 장비에서 확인해야 한다. ARM Jetson에 이 명령을 그대로 적용하지 않는다. 아래 명령은 Windows 기준이고 Bash에서는 Python 경로를 `./.venv/bin/python`으로 바꾼다.

## B-4. 보상 수식과 실제 한 step 확인

```powershell
.\.venv\Scripts\python.exe scripts/reward_example.py
```

기대 결과: 거리 변화·shaping·비용·최종 보상이 출력된다. [보상 설명](../B_reward_notes.md)을 보고 `edl_advanced/reward.py`와 연결한다. 이 명령은 학습 실행이 아니다.

기본/개선 비교 전에 환경, 학습량, seed, 알고리즘 설정을 동일하게 맞춘다. 환경을 바꾸면 이전 baseline과의 직접 비교가 공정한지 다시 검토한다.

## B-5. 새 환경 설치 검증용 짧은 학습 — 선택

기존 장기 학습 PC에서는 생략한다. 일반 터미널에서 실행하고 끝날 때까지 유지한다.

```powershell
$smoke = "lab_smoke_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --run-name $smoke --smoke --steps 200 --seed 42
```

결과는 `runs/실험이름/`에 저장된다. smoke는 저장·로딩 등 실행 검증용이고 성능 비교·최종 제출에 사용하지 않는다. 실패 시 로그와 `run_error.json`을 확인한다.

## B-6. 현재 체크포인트 평가

실험이 있는 PC에서 파일 존재 여부를 확인한다.

```powershell
Test-Path runs/baseline_02/checkpoints/sac_30000_steps.zip
```

`True`일 때만 아래 실행. `False`이면 아직 저장되지 않았거나 다른 PC/폴더이므로 생략한다. 학습과 별도 프로세스여서 자원을 추가 사용한다. 학습 PC가 버거우면 종료 후 평가한다.

```powershell
$evaluation = "runs/baseline_02/checkpoint_evaluations/lab_30000_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir runs/baseline_02 --policy runs/baseline_02/checkpoints/sac_30000_steps.zip --episodes 5 --seed-start 20000 --output $evaluation
Get-Content $evaluation
```

기대 결과: `Learned-policy evaluation: 성공수/5`와 JSON. 실패도 정상 평가 결과이며 삭제하지 않는다. grasped/lifted/termination_reason을 보고 A와 실패 단계를 논의한다. seed 0~9는 정책 선정 후 최종 평가에 사용한다.

## B-7. 개선 실험 — baseline 이후, 설정 검토 후 실행

현재 장기 학습과 중복 실행하지 않는다. 보상 변경을 커밋하고 A와 환경 버전을 확인한 뒤, 새 이름으로 실행한다.

```powershell
$improved = "improved_$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python.exe scripts/run_experiment.py --reward improved --steps 120000 --seed 42 --run-name $improved
```

baseline 설정이 달라졌다면 위 조건도 동일하게 맞춘다. 기본 개선 가중치는 검증된 최적값이 아니다. 완료된 모델의 평가는 `--run-dir`을 실제 실험 폴더로 지정하고 [학습 안내](../training.md)를 따른다.

## B-8. C에게 전달 / Git 취합

선정 정책 ZIP + `run_config.json` + `requirements.lock.txt` + 코드 커밋 + 평가 JSON을 묶어 별도 공유한다. 경로와 SHA256, 관측·행동 규격을 B 담당 파일에 갱신한다. 평가기는 학습 당시 소스/원본 모델 해시도 검사하므로, ZIP만 전달하지 말고 해당 커밋과 실험의 소스 스냅샷/관련 메타데이터도 보존한다.

현재 정책은 실제 제어 검증이 완료된 상태가 아니다. C와 관측/제어 연결을 먼저 구현한다. Git에는 보상 코드·설정·결과 요약을 제출하고 `runs/`는 올리지 않는다. [취합 안내](integration.md)로 이동한다.
