# 동결 옆파지 학생에서 보수적으로 SAC 이어 학습하기

결과 자료: **A-R5 실패 진단**, **B-R2 개발 평가 근거**, **B-R8 학습·행동 출처 근거(일부)**.
실물 검증·최종 선정·제출 평가는 완료 처리하지 않는다.

**12/19 첫 본 학습 결과:** 기본 `combined` 8,192 step은 약 6분17초에 정상 종료했으나 같은 개발 20회에서
배치 20→18, 옆파지 성공 20→16으로 퇴보해 미선정이다.
아래는 실험 재현 절차이며 개선된 현장 모델을 제공하는 명령이 아니다.
[측정 근거와 한계](../coordination/A_environment.md#side-parent-tune-20261219)를 확인하고 동일 학습을 무작정 연장하지 않는다.

후속 `margins` 가설은 첫 양측 접촉의 옆면 힘 비율이 0.5보다 낮은 정도에 `2 × 부족분`, 첫 운반 후 목표 부근 착지의 지지면 여유가 5 mm보다 낮은 정도에 `1000 × 부족 거리(m)`를 **회차당 한 번** 패널티로 준다. 이전 combined 패널티는 이 변형에 합산하지 않는다. 5 mm와 계수는 개발 가설이며 실물 보정값이 아니다. 이 변형의 새 학습 결과는 아직 없다.

다음 본 학습을 수행한다면 **먼저 저장소 루트로 이동한 뒤** 3단계의 새 이름과 함께 `--variant margins`로 바꾸고, 4단계의 독립 비교를 그대로 수행한다. 짧은 연결 검사만 완료됐으며 현장 후보 선정 기준을 충족하지 않았다. PowerShell이 `C:\Users\parkj>`에 있으면 상대 경로 `.\.venv`는 존재하지 않는다.

**후속 측정 갱신:** `margins` 8,192 step도 완료됐다. 같은 개발 20회에서 원본/후보 물리 배치는 20/20·20/20, 옆파지 조건 성공은 20/20·17/20이다. 따라서 이 후보도 미선정이다. 아래 명령은 절차 기록이며 동일 실험 반복을 권하는 명령이 아니다. [회차별 실패 근거](../coordination/A_environment.md#side-parent-tune-20261219).

## Codex/에이전트 트랙

PC에서 받은 저장소 루트를 프로젝트 폴더로 연다. Jetson에서 PC용 torch를 설치하지 않는다.

```text
AGENTS.md와 docs/practice/side_parent_tune.md를 읽어라. 수정/실행 작업을 보존하고
OS, .venv, torch/CUDA, main 동기화 상태를 확인해라. 부모는 Release의
student_256x224.zip, SHA256 4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705다.
이 부모에서 side-parent-tune의 timing/transport/combined 중 필요한 개발 후보를 준비해라.
긴 학습은 scripts/run_experiment.py로 일반 터미널에서 실행한다.
원본·기존 실험을 덮어쓰지 말고, 학습용 보상과 추론 행동 개입을 구분해라.
독립 paired full-task 평가와 실제 센서 스트레스 근거 없이 실물 후보로 선정하지 마라.
A-R5/B-R2/B-R8에 실제 원본·후보 SHA, seed, 설정, 검사와 미검증 항목만 기록해라.
```

## 사용자 직접 트랙

1. **PC 저장소 루트에서 기기·인터프리터를 확인한다.**

   PowerShell:
   ```powershell
   .\.venv\Scripts\python.exe -c "import platform,torch; print(platform.platform()); print(torch.__version__,torch.cuda.is_available())"
   ```
   Bash/zsh:
   ```bash
   .venv/bin/python -c 'import platform,torch; print(platform.platform()); print(torch.__version__,torch.cuda.is_available())'
   ```
   기대: OS와 torch 버전, CUDA 사용 가능 여부. `False`이면 아래 CPU 명령을 사용한다.
   `.venv`가 없으면 먼저 프로젝트 설치 안내를 따른다. CUDA 가능 여부를 추측하거나 Jetson에 PC wheel을 설치하지 않는다.

2. **부모 파일을 준비한다.** 기존 파일이 있으면 다운로드를 생략한다.

   PowerShell:
   ```powershell
   New-Item -ItemType Directory -Force runs/releases/side-grasp-yolo-20261212 | Out-Null
   if (!(Test-Path runs/releases/side-grasp-yolo-20261212/student_256x224.zip)) { Invoke-WebRequest https://github.com/mister124/EDL-Team6-Advanced/releases/download/side-grasp-yolo-20261212/student_256x224.zip -OutFile runs/releases/side-grasp-yolo-20261212/student_256x224.zip }
   Get-FileHash runs/releases/side-grasp-yolo-20261212/student_256x224.zip -Algorithm SHA256
   ```
   Bash/zsh:
   ```bash
   mkdir -p runs/releases/side-grasp-yolo-20261212
   test -f runs/releases/side-grasp-yolo-20261212/student_256x224.zip || curl -fL https://github.com/mister124/EDL-Team6-Advanced/releases/download/side-grasp-yolo-20261212/student_256x224.zip -o runs/releases/side-grasp-yolo-20261212/student_256x224.zip
   .venv/bin/python -c 'import hashlib,pathlib; print(hashlib.sha256(pathlib.Path("runs/releases/side-grasp-yolo-20261212/student_256x224.zip").read_bytes()).hexdigest())'
   ```
   기대: `4806d607ef093998c727368a7e473856ca855bf21a5a797a7787c502fb053705`.
   다르면 중지하고 Release 출처와 파일을 확인한다. 실행기도 다른 부모를 거부한다.

3. **일반 터미널을 유지하며 후보 하나를 학습한다.** 먼저 `combined` 하나로 시작한다. 필요할 때만 새 이름으로 `--variant timing` 또는 `transport`를 비교한다.

   PowerShell:
   ```powershell
   cd C:\Users\parkj\Documents\ChatGPT\EDL
   $tuneRun = 'side_combined_' + (Get-Date -Format yyyyMMdd_HHmmss)
   .\.venv\Scripts\python.exe scripts/run_experiment.py side-parent-tune --run-name $tuneRun --variant combined --device cpu --steps 8192 --episodes 20
   ```
   Bash/zsh:
   ```bash
   cd /path/to/EDL-Team6-Advanced
   tune_run="side_combined_$(date +%Y%m%d_%H%M%S)"
   .venv/bin/python scripts/run_experiment.py side-parent-tune --run-name "$tune_run" --variant combined --device cpu --steps 8192 --episodes 20
   ```
   기대: 256 step마다 `Checkpoint`, 마지막 `summary.json`에 `steps=8192`, 양수 `updates`, 부모/후보 성적과 SHA.
   소요 시간은 이 PC의 본 학습으로 아직 측정하지 않았다. CUDA가 실제 가능하면 `--device cuda`로 명시한다.
   중단 시 완성된 체크포인트와 로그를 보존한다. 이 실행기는 replay 재개를 구현하지 않았으므로 새 이름으로 처음부터 실행하며 중단된 episode는 이어지지 않는다.
   `candidate_selected=false`는 정상이다. 이 20개 seed는 개발 선택용이며 최종 평가가 아니다.

4. **동결 후보를 다른 시작 자세에서 원본과 비교한다.** 3단계의 셸 변수를 유지한다.

   PowerShell:
   ```powershell
   $candidatePath = "runs/$tuneRun/policy_0008192.zip"
   $candidateDigest = (Get-FileHash $candidatePath -Algorithm SHA256).Hash.ToLower()
   .\.venv\Scripts\python.exe scripts/run_experiment.py side-parent-tune --run-name ($tuneRun + '_holdout') --compare $candidatePath --candidate-sha256 $candidateDigest --eval-seed 61932000 --episodes 50
   ```
   Bash/zsh:
   ```bash
   candidate_path="runs/$tune_run/policy_0008192.zip"
   candidate_digest=$(.venv/bin/python -c 'import hashlib,sys,pathlib; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$candidate_path")
   .venv/bin/python scripts/run_experiment.py side-parent-tune --run-name "${tune_run}_holdout" --compare "$candidate_path" --candidate-sha256 "$candidate_digest" --eval-seed 61932000 --episodes 50
   ```
   기대: `Paired placements <원본> <후보> episodes 50 hardware unverified`와 두 평가 JSON.
   각 JSON의 `trials[].tune_diagnostics`는 조기 닫힘 요청 횟수·양측 접촉 중 목표 이탈 거리·공중 접촉 손실 횟수다. 수치 감소만으로 성공을 대신하지 않는다.
   전체 배치/옆파지 성공이 퇴보하면 후보를 채택하지 않는다. 비교 seed를 보고 재선택했다면 그것도 개발 자료가 되므로 새 독립 평가가 필요하다.
   이 명령은 정답 상태 관측 평가다. 실제 카메라 유실/held 좌표 전환/driver 지연을 검증하지 않는다.

5. **근거를 에이전트에게 검수시킨다.** 모델을 Jetson 실행기에 임의 등록하지 않는다. 현재 하드웨어 로더는 새 후보 SHA를 허용하지 않는다.

   ```text
   방금 생성한 학습 run과 holdout run을 확인해라. A-R5/B-R2/B-R8 결과 자료로
   원본·후보 SHA, imitation+SAC 출처, 전체 성공, 조기 닫힘/목표 이탈/접촉 손실,
   실제 실행 OS와 미검증 카메라·실물 항목을 기존 인계 문서에 기록해라.
   원본 대비 퇴보와 센서 스트레스 근거를 검사하고, 선정되지 않은 후보는 실물에 등록하지 마라.
   전체 unittest와 README 생성 일치를 검사하고 검증된 코드/문서만 게시해라.
   runs와 모델은 일반 Git에 넣지 마라. smoke 성적은 본 학습 성과로 표시하지 마라.
   ```
   짧은 재확인 — PowerShell:
   ```powershell
   Get-Content "runs/$tuneRun/summary.json"
   ```
   Bash/zsh:
   ```bash
   cat "runs/$tune_run/summary.json"
   ```
   기대: 본 학습은 `smoke=false`, `hardware_verified=false`, `candidate_selected=false`.
   파일이 없으면 완료로 간주하지 말고 `runs/process_logs/<run>.combined.log`를 확인한다.

## 실험 변경과 한계

- 부모는 시연 증류 학생이며 이전 reward update가 0이다. 새 SAC를 했어도 이 출처는 유지한다.
- 환경 기본 보상에 학습용 패널티만 추가한다. `timing`: 큐브에서 집게 중앙이 25 mm 넘게 떨어진 상태의 닫힘 요청에 0.2/frame. `transport`: 양측 접촉 중 목표 XY 거리 증가에 100/m, 공중 접촉 손실에 2/event. `combined`: 둘 다. 계수는 새 가설이며 개선 검증값이 아니다.
- 몸체 특징층은 동결하고 actor 출력층과 탐색 분산, 새 critic을 학습한다. critic 사전 학습 후 SAC를 수행하며 고정 warmup 관측에서 출력 logit 변화 RMS를 축별 0.002 이내로 매 갱신 투영한다. 이 제한은 전체 관측/실물에서의 행동 보증이 아니다.
- 26D/6D·IK·물리·30초 성공 판정과 초기 배치는 바꾸지 않는다. 보상은 실제 상태의 특권 정보를 쓰지만 actor의 관측에 추가하지 않는다. 추론에서 닫기·방향·해제를 강제하지 않는다.
- YOLO를 실행하거나 대체하지 않는다. 카메라 좌표 불연속과 실물 제어 문제가 보상만으로 해결됐다고 주장할 수 없다.
- 이전 [12/18 전달 학습](../experiments/2026-12-18/report.md)은 별도 보존한다. paired 1,000회 배치 성공은 원본 435 → 후보 348로 퇴보했으므로 그 후보를 부모로 쓰지 않는다.
