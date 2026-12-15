# B-P5 면 착지 교사로 카메라 학생 학습하기

**결과 자료 B-R8 · 규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가**

[B-P5 공통 안내](tasks/B.md#b-p5)의 선택 실험이다. [이번 학습과 평가](../coordination/B_training.md#face-student-20261216), [오프라인 입력 제한](../coordination/C_hardware.md#face-sensor-20261216), [이전 792회 실험](../coordination/B_training.md#vision-scratch-20261215)을 함께 확인한다. 기존 정책과 수업 원본은 보존한다.

## 트랙 1. Codex·에이전트

`AGENTS.md`와 `README.md`가 있는 저장소 루트를 열고 아래 요청문을 사용한다.

```text
B-P5의 결과 B-R8(규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가)을 확인해 줘.
AGENTS.md와 docs/practice/vision_student.md를 읽고 OS·아키텍처·프로젝트 CUDA 환경,
면 착지 SAC 교사 3개와 YOLO11n 파일 및 해시를 확인해 줘. 2,184,192스텝 교사의
행동만 지도값으로 쓰고 기존 학생은 비교에만 사용해.
일반 터미널의 scripts/run_experiment.py로 새 이름을 사용해 setdown-pairs, vision-student,
vision-eval을 실행하고, 증류와 SAC를 같은 초기 자세에서 비교해 줘. 모터를 구동하지 말고
vision_preview로 입력 거부까지 집계해 줘. 같은 SAC의 --margin-preview 실험은 별도 집계하고
기존 장비 규격을 유지해. 실제 출력으로 인계표와 진행판을 검증해 줘.
```

## 트랙 2. 직접 실행

Windows x64 RTX 5060에서 검증했다. Bash·zsh는 CUDA Linux PC용으로 같은 인자를 적었다. macOS에서는 1번의 환경 확인까지만 가능하다. Jetson에 PC용 패키지를 설치하지 않는다. 아래 명령은 저장소 루트의 같은 일반 터미널에서 순서대로 실행한다. 모델·데이터는 Git에 포함되지 않으므로 검증된 로컬 원본이 필요하다.

1. OS·아키텍처와 GPU, Python 패키지를 확인하고 새 이름을 정한다.

   **PowerShell**
   ```powershell
   $py = '.\.venv\Scripts\python.exe'
   & $py -c "import platform,torch,ultralytics; print(platform.system(),platform.machine(),torch.__version__,ultralytics.__version__,torch.cuda.is_available())"
   $stamp = Get-Date -Format yyyyMMdd_HHmmss
   ```

   **Bash·zsh**
   ```bash
   py=.venv/bin/python
   "$py" -c "import platform,torch,ultralytics; print(platform.system(),platform.machine(),torch.__version__,ultralytics.__version__,torch.cuda.is_available())"
   stamp=$(date +%Y%m%d_%H%M%S)
   ```

   검증 PC의 버전은 torch 2.9.1+cu128, Ultralytics 8.3.253이다. 마지막 값이 `True`여야 다음으로 진행한다. 모듈 누락이나 `False`이면 해당 OS의 프로젝트 환경과 CUDA 구성을 확인한다.

2. 빈손 시작 36구역 × 44회에서 교사별로 다른 궤적을 수집한다. `--teacher`가 모든 정답 행동을 결정한다. `--behavior-teachers`는 일부 회차의 상태 분포를 넓힌다.

   **PowerShell**
   ```powershell
   $ck = 'runs/face_setdown_resume_20261215_222535_215/checkpoints'
   & $py scripts/run_experiment.py setdown-pairs --run-name "pairs_$stamp" --teacher "$ck/2184192/checkpoint.json" --behavior-teachers "$ck/2577408/checkpoint.json" "$ck/2724864/checkpoint.json" --detector-run runs/cube_yolo11n_20261211_025152 --workers 5 --seed 16260000 --rounds 44
   ```

   **Bash·zsh**
   ```bash
   ck=runs/face_setdown_resume_20261215_222535_215/checkpoints
   "$py" scripts/run_experiment.py setdown-pairs --run-name "pairs_$stamp" --teacher "$ck/2184192/checkpoint.json" --behavior-teachers "$ck/2577408/checkpoint.json" "$ck/2724864/checkpoint.json" --detector-run runs/cube_yolo11n_20261211_025152 --workers 5 --seed 16260000 --rounds 44
   ```

   `YOLO 1584/1584 episodes`와 `manifest.json`이 생성되면 진행한다. 교사·검출기·클래스·검출 근거가 누락되면 원본 실행 폴더를 확인한다. 유효 쌍 수는 실제 검출에 따라 달라진다. 144회는 검증용이다.

3. 새 학생을 무작위로 초기화하고 증류, 학생 궤적 재지도 3회, 가치망 사전 학습과 온라인 SAC를 실행한다.

   **PowerShell**
   ```powershell
   & $py scripts/run_experiment.py vision-student --run-name "student_$stamp" --pairs "runs/pairs_$stamp" --workers 4 --seed 16560000 --rounds 3 --steps 6144
   ```

   **Bash·zsh**
   ```bash
   "$py" scripts/run_experiment.py vision-student --run-name "student_$stamp" --pairs "runs/pairs_$stamp" --workers 4 --seed 16560000 --rounds 3 --steps 6144
   ```

   `Camera SAC 6144/6144, 576 updates`와 `Frozen camera student`가 출력되고 `frozen.json`이 생성되면 진행한다. 가치망 전용 512회는 이 갱신 수에서 제외한다. 라벨·분할·해시 오류라면 수집본과 소스 스냅샷을 대조한다. 중단 시 `runs/process_logs`에서 실패 지점을 확인하고 새 실행 이름을 쓴다. 이 경로는 중단된 에피소드를 복구하지 않는다.

4. 세 학생을 같은 카메라와 모델 고정 후 뽑은 시작 자세로 비교한다.

   **PowerShell**
   ```powershell
   & $py scripts/run_experiment.py vision-eval --run-name "eval_$stamp" --student-run "runs/student_$stamp" --reference-run runs/vision_head_20261215_194122 --episodes 100 --workers 6
   ```

   **Bash·zsh**
   ```bash
   "$py" scripts/run_experiment.py vision-eval --run-name "eval_$stamp" --student-run "runs/student_$stamp" --reference-run runs/vision_head_20261215_194122 --episodes 100 --workers 6
   ```

   `paired 100`과 세 학생별 안전 착지 횟수, `results.json`을 확인한다. 기존 학생이 없으면 `--reference-run`과 그 경로를 생략해 새 후보 둘을 비교한다. 비교 조건이나 해시가 다르면 해당 배치의 결과를 쓰지 않는다. 별도 전체 평가에는 새 실행 이름과 함께 `--episodes 100`을 `--full`로 바꾼다. 이때 개발 36회, 스트레스 180회, 기본 200회가 각각 기록된다.

5. 저장한 관측을 로봇 입력 형식으로 재생해 TorchScript와 ZIP을 대조한다.

   **PowerShell**
   ```powershell
   foreach ($stage in 'distilled','student_sac') {
       & $py -m edl_advanced.vision_preview --evaluation "runs/eval_$stamp" --stage $stage --output "runs/preview_$stamp/$stage"
       if ($LASTEXITCODE -ne 0) { break }
   }
   ```

   **Bash·zsh**
   ```bash
   for stage in distilled student_sac; do
       "$py" -m edl_advanced.vision_preview --evaluation "runs/eval_$stamp" --stage "$stage" --output "runs/preview_$stamp/$stage" || break
   done
   ```

   각 단계에 `preview.json`, `actor.pt`, `blue_cube.pt`, `examples.npz`가 생성되고 `max export error`가 0.00002 이하여야 한다. 예제에는 각 회차에서 입력과 IK를 처음 통과한 관측과 행동을 담는다. 거부된 입력이나 IK가 있으면 해당 시점의 측정 관절·시각·범위를 확인한다. 이 검사는 모터 실행 권한이나 실물 보정 검증을 제공하지 않는다.

6. 같은 SAC 가중치에서 IK 목표를 관절 한계보다 안쪽에 두는 모의 진단을 별도로 실행한다. 일반 평가와 다른 새 표본이다.

   **PowerShell**
   ```powershell
   & $py scripts/run_experiment.py vision-eval --run-name "margin_$stamp" --student-run "runs/student_$stamp" --margin-preview --episodes 100 --workers 6
   if ($LASTEXITCODE -eq 0) {
       & $py -m edl_advanced.vision_preview --evaluation "runs/margin_$stamp" --stage margin_preview --output "runs/preview_$stamp/margin_preview"
   }
   ```

   **Bash·zsh**
   ```bash
   "$py" scripts/run_experiment.py vision-eval --run-name "margin_$stamp" --student-run "runs/student_$stamp" --margin-preview --episodes 100 --workers 6 &&
     "$py" -m edl_advanced.vision_preview --evaluation "runs/margin_$stamp" --stage margin_preview --output "runs/preview_$stamp/margin_preview"
   ```

   `paired 100`과 `max export error`가 나오면 `results.json`에서 두 방식의 `rejected_inputs`, `peak_excess_rad`, `successes`를 비교한다. `protocol.json`에서 두 ZIP의 해시가 다르거나 `preview.json`과 거부 수가 다르면 비교를 중단하고 시각·관절 및 평가 설정을 대조한다. 실제 관절 한계나 드라이버에는 반영하지 않는다.

### 결과 검증 요청

```text
B-P5 결과 B-R8(규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가)을 검증해 줘.
각 실행의 실제 로그·소스·해시와 random_init, distilled, student_sac를 대조하고
scripts/check_policy_action_source.py로 증류 표시와 SAC 횟수를 확인해 줘.
세 모델의 동일 시작 자세, 기존 성공과 안전 착지, 실물 형식의 입력 거부, 실패와 미확인 항목을 구분해
기존 인계표와 README 진행판을 갱신해 줘. 관절 목표 여유 실험은 별도 표본으로 확인해.
기존 배포본과 장비 설정은 보존해 줘.
```

7. 새 실행의 성공 횟수를 재확인한다.

   **PowerShell**
   ```powershell
   & $py -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print({k:(v['counts']['legacy_success'],v['successes']) for k,v in d['paired'].items()})" "runs/eval_$stamp/results.json"
   ```

   **Bash·zsh**
   ```bash
   "$py" -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print({k:(v['counts']['legacy_success'],v['successes']) for k,v in d['paired'].items()})" "runs/eval_$stamp/results.json"
   ```

   `distilled`과 `student_sac`가 모두 나오고 각 쌍이 (기존 성공, 안전 착지) 순서로 4번의 결과와 일치해야 한다. 누락되면 같은 실행 이름과 `paired` 분포 사용 여부를 확인한다.
