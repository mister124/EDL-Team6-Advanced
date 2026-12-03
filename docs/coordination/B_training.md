# B — A 환경에서 새 학습 시작

담당: **장건호**. 2026-12-03 사용자 결정에 따라 **현재 A의 검증 결과를 출발점으로 새 baseline → 개선 비교 → 최종 정책 선정**을 진행한다. 기존 모델 인계·분석은 시작의 필수 조건이 아니다. [B 실습](../practice/B.md), [공유 방법](README.md).

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| B-R1 | 새 bounded 본 학습 run·중간 정책·설정 | 확보 | B 개인 PC의 [두 run](#b-full-comparison)에 각 120,000 step metrics, CUDA 정책·설정, 중간 ZIP 12개와 복구 파일 보관. |
| B-R2 | 동일 조건 평가·단계별 실패 로그 | 확보 | B PC `runs/B_full_20261204-002304_development/comparison.json` 및 후보 10개의 개별 평가 JSON. 각 후보 개발 seed 10회의 파지·상승·운반·배치·종료를 기록했다. [결과표](#b-full-comparison) |
| B-R3 | 전달용 선정 정책 묶음(최종 고정은 별도) | 일부 | B PC의 `runs/B_full_20261204-002304_delivery/B-R3_candidate.zip`에 정책·설정·코드·모델·평가·실행법 보관. [SHA와 검증 결과](#b-local-candidate). 사용자 요청에 따라 로컬 보관, C 수신 대기 |
| B-R4 | 최종 고정 정책의 seed 0~9 평가·전체 영상 | 미확보 | 정책/설정 고정 후 기록. 개발 평가와 smoke 모델은 최종 제출에 사용하지 않음 |
| B-R5 | B 개인 학습 장비의 설치·bounded smoke 출력 | 확보 | Windows 11 x64 / RTX 5060. pip check 정상, 테스트 72개 통과. [GPU 점검 기록](#b-gpu-check) 및 B PC의 `runs/B_setup_cuda_20261204-001659-676/metrics.json` |
| B-R6 | 실습실 PC 재현 평가·predict 추론 지연 | 미확보 | B-L1 결과. 실제 기기/OS·선정 정책 SHA·동일 조건 평가·p50/p95 및 측정 범위 필요 |
| B-R7 | 실제 관측의 정책 입력 호환·실패 단계 분석 | 미확보 | B-L2 결과. C의 실제 관측/dry-run과 모델·서명·입출력 호환·원인/재학습 검토 필요 |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-P1 | 이전 | [개인 장비 설치·기본 검사·bounded smoke 확인](../practice/tasks/B.md#b-p1) | 개인 PC 권장, 노트북 가능 | A-R1,A-R2 | B-R5 | [x] | seed 42에서 96 step, 64회 갱신. 학습·재로딩 모두 `cuda:0`, 추론 후 환경 step 통과. [실행 근거](#b-gpu-check) |
| B-P2 | 이전 | [bounded 새 baseline 학습·중간 체크포인트 평가](../practice/tasks/B.md#b-p2) | 개인 PC 권장; 일반 터미널 유지 | A-R1,A-R2,A-R3,B-R5 | B-R1,B-R2 | [x] | 120,000 step, 115,000회 갱신. 중간 3개와 best/final을 seed 20000~20009에서 각각 평가. best 파지 1/10, 상승·성공 0/10. [실험 기록](#b-full-comparison) |
| B-P3 | 이전 | [같은 조건의 improved 학습·실패 단계 비교](../practice/tasks/B.md#b-p3) | 개인 PC 권장; baseline과 자원 분리 | B-R1,B-R2 | B-R1,B-R2 | [x] | 두 보상을 같은 CUDA 조건에서 각 120,000 step 학습. 30k·60k·90k·best·final을 각각 같은 10개 seed에서 비교. improved 30k 파지 2/10, 상승·성공 0/10. [결과표](#b-full-comparison) |
| B-P4 | 이전 | [C 전달용 정책·설정·환경/서명 묶음 준비](../practice/tasks/B.md#b-p4) | 개인 PC/노트북 | B-R1,B-R2 | B-R3 | [ ] | 로컬 ZIP을 새 폴더에 풀어 seed 20003 파지·시간 초과를 재현했다. C 전달·수신은 대기. [검증 결과](#b-local-candidate) |
| B-L1 | 현장 | [공용 PC 환경 재현·선정 후보 평가·추론 지연 확인](../practice/tasks/B.md#b-l1) | 실습실 고사양 PC | A-R1,B-R1 | B-R6 | [ ] | 같은 정책으로 B 개인 PC에서 predict 지연 측정 완료. 공용 실습실 PC의 재현·지연 측정 대기 |
| B-L2 | 현장 | [실제 관측 입력 호환·정책 실패 단계 확인](../practice/tasks/B.md#b-l2) | 실습실 PC + 개인 노트북 분석 | B-R3,C-R4,C-R5 | B-R7 | [ ] | C-R4 보정된 큐브 좌표·yaw와 C-R5 관절·타임스탬프 실측 대기 |
| B-L3 | 현장 | [관측 변경의 재학습 영향 검토·최종 정책/영상 고정](../practice/tasks/B.md#b-l3) | 실습실 PC 또는 개인 PC; 현장 확인 이후 | B-R2,C-R4,C-R5 | B-R3,B-R4 | [ ] | 선정 후보의 개발 seed 10회 전체 영상 검증. C-R4·C-R5와 최종 정책 고정 후 seed 0~9 시험 예정 |
<!-- TEAM_TASKS_END -->

## 1. 시작 기준

| 항목 | 현재 기준 / 상태 |
| --- | --- |
| 출발 자료 | [A 환경·검증 결과](A_environment.md), [공통 규격](../practice/contract.md) |
| 현재 구현된 기본 환경 | `advanced_state26_action6_v2`, 관측 26D / 행동 6D |
| A가 권고하는 새 학습 후보 | `BoundedControlCandidate`, `bounded_ik_post_fk_candidate_v1`, 관측 26D / 행동 6D |
| 새 본 학습 조건 | B 개인 PC에서 bounded IK/FK, SAC, CUDA로 baseline·improved를 각각 처음부터 학습했다. |
| 새 실험의 interface 서명 | 두 run 모두 A 후보 서명 `5bac63f8fafe13c20b7e75c68c8916c2e1ff516f64e8940e805d6b243dfa962e`와 일치 |
| 새 학습 상태 | 두 보상 모두 학습·개발 평가 완료. 10개 후보 모두 개발 seed에서 전체 과제 성공 0/10 |
| 선택한 최종 정책 | 최종 정책 미고정. 시뮬레이션 전달 후보는 improved 30,000 step |

A의 scripted 성공은 환경 검증이며 RL 성공률이 아니다. bounded IK·world target·회전 맞춤 계획은 기본 학습 경로에 자동 채택된 상태가 아니다. 후보 채택 시 A는 환경·버전·관측 상태를 정리하고, B는 학습·평가 선택 경로를 연결해 검사한 뒤 새 실험을 시작한다. 현재 기본 규격 그대로 진행하기로 확정하면 기존 학습 CLI를 사용할 수 있다.

### A가 제공한 학습 연결 근거 — 2026-12-03

첫 후보는 `edl_advanced/control_candidate.py`의 **저장 목표 anchor가 없는 bounded IK/FK**다. 최종 관절 명령의 FK를 재검사하며, world-target 후보의 추가 anchor 상태를 기존 26D 관측에서 누락시키는 문제를 피한다. 이 선택은 A의 권고이며 B/C 합의나 기본 환경 채택 완료가 아니다. scripted 전체 과제 9/10 결과를 이 후보의 학습 성능으로 옮기지 않는다.

- 후보 interface 서명: `5bac63f8fafe13c20b7e75c68c8916c2e1ff516f64e8940e805d6b243dfa962e`.
- A의 짧은 SAC 연결 검사: **200 step / 168회 갱신**, 저장·재로딩·interface 검사·추론 후 0.05초 환경 step 통과. 본 학습이나 과제 성공률 평가는 아님.
- 검사 이름: `A_bounded_learning_smoke_20261202_160410_024012`. 해당 PC의 `runs/`에 설정·소스 해시·모델·`candidate_smoke_metrics.json` 보존. B의 표준 run 형식으로 만든 실험이나 재개 대상이 아님.
- **학습 연결 구현 완료:** `train`과 `run_experiment.py`에 `--controller bounded`를 추가했다. evaluate는 저장된 controller를 자동 재구성하며, 선택적으로 지정한 controller가 다르면 거부한다. 재개 시 controller를 생략하면 부모 실험을 따르고 명시적으로 다른 제어를 요구하면 거부한다.
- 기본 환경과 후보 서명으로 모델 호환을 검사하며 후보 실험은 `control_candidate.py`와 `environment_factory.py`의 소스 해시를 필수 검증한다. 이전 default 실험의 평가 경로는 보존한다. 새 후보 baseline/improved는 모두 동일한 bounded 경로를 사용한다.
- 준비 검사: pip check 정상, 모델 검사 통과. 학습 경로 추가 후 전체 unittest **53개 OK**. 향후 학습 연결을 수정하면 관련 검사를 다시 수행한다.
- 표준 CLI도 확인했다: bounded baseline 96 step·64회 갱신, 새 run으로 복구해 총 128 step·96회 갱신, improved 96 step·64회 갱신. 저장·재로딩·추론→환경 step 통과. baseline smoke 정책 평가 CLI 1 episode는 0/1이며 성능 비교로 해석하지 않는다. 다른 controller를 명시한 평가·재개는 거부됐다. run 이름 접두어 `bounded_cli_{baseline,resume,improved}_20261202_161045_505090`; 이들은 본 학습 baseline이 아닌 보존된 연결 검사다.

## 2. B가 할 일

1. 구현된 bounded 선택 경로와 환경/서명을 확인하고 본 학습 예산·seed·평가 조건을 기록한다. 다른 제어를 선택한다면 이유와 차이를 A에게 답한다.
2. 확정된 코드로 짧은 학습·저장·재로딩 점검 후 **새 이름으로 baseline을 처음부터 학습**한다.
3. 중간 체크포인트를 별도 검증 seed에서 평가하고 접근·파지·상승·운반·배치 실패를 구분한다.
4. 같은 환경·학습량·seed·평가 조건으로 개선 보상을 비교하고 최종 정책을 선정한다.
5. C에게 정책·설정·정규화 정보·코드/서명·의존성·평가 결과·실행법을 전달한다. 최종 고정 후 seed 0~9 평가·영상을 준비한다.

<a id="b-gpu-check"></a>

### 2026-12-04 B 개인 PC의 GPU 점검

Windows 11 x64, NVIDIA GeForce RTX 5060, 드라이버 610.88. 프로젝트 전용 Python 3.10.22로 `.venv`를 만들고 PyTorch `2.9.1+cu128`(CUDA 12.8), Stable-Baselines3 2.9.2, MuJoCo 3.11.0을 설치했다. B의 SAC 신경망 학습·추론은 `--device cuda`로 실행한다. MuJoCo 물리와 bounded IK는 CPU에서 수행한다. [설치·실행 안내](../practice/B.md#b-2-개발-폴더와-설치)

검증한 학습 소스는 `7c60b70`, 실행 이름은 `B_setup_cuda_20261204-001659-676`다. 아래 원본은 B 개인 PC의 `runs/`에 보관한다.

| 점검 | 실행 또는 원본 | 관찰 결과 |
| --- | --- | --- |
| 설치·회귀 검사 | `scripts/install_training.ps1 -Device cuda`, `python -m unittest discover -s tests -v` · `runs/checks/20261204-001659-676/{install,unittest}.log` | pip check 정상, CUDA 텐서 연산 2.0, 테스트 72개 OK. starter manifest 327/327 SHA256 일치 |
| 모델·보상 | `scripts/check_simulation.py`, `scripts/reward_example.py` · `runs/checks/20261204-001659-676/model.json`, `runs/checks/reward_step_example.json` | 모델 검사 통과, 물리 100 step. 고정 행동 보상 0.00776985, 모든 보상 항 유한 |
| 짧은 학습·저장·재로딩 | `scripts/run_experiment.py --controller bounded --device cuda --reward baseline --smoke --steps 96 --seed 42`에 위 `--run-name` 사용 · run의 `run_config.json`, `metrics.json` | 96 step, SAC 64회 갱신, 정책 파라미터와 재로딩 파라미터 모두 `cuda:0`. 추론 후 환경이 0.05초 진행했고 상태는 `completed`. interface 서명은 위 A 후보와 일치 |
| GPU 복구 | 위 run의 `resume/latest.json`에서 새 run `B_setup_cuda_resume_20261204-001659-676`으로 재개 · 자식 run의 `metrics.json` | 부모의 bounded/CUDA 상속, 중간 episode는 초기화. 32 step을 추가해 누적 128 step·96회 갱신, 재로딩 확인 |
| 평가·진단 CLI | smoke의 `policy_final.zip`으로 seed 20000 한 회 · `evaluation_smoke_cuda.json`, `trace_smoke_cuda.jsonl` | 두 CLI에서 `cuda:0`. 600 step에서 시간 초과, 파지·상승 없음, 0/1. B-P2 본 학습 성능은 미평가 |

smoke 정책 ZIP의 SHA256은 `220c889ba99518da89177b9c41b7f9bf80c156c07b94efdf5ba98fa65cc11c3c`다. 패키지 전체 버전과 코드 해시는 run 안의 `requirements.lock.txt`, `source_sha256.json`에서 확인한다. 이 정책은 설치·연결 검사용이다.

A에게 요청할 공통 문구는 README의 장치 안내에 “새 학습 기본값은 CPU이며, B의 NVIDIA PC는 `--device cuda`로 SAC를 실행한다”를 반영하는 것이다. Ubuntu 설치와 실습실 PC는 해당 기기에서 검증이 필요하다.

### 개발용 영상 녹화 점검

B 개인 PC의 Windows/PyAV 16.1.0에서 smoke 정책(seed 20000, CPU 추론)을 같은 평가 JSON으로 다시 실행해 영상과 기록을 생성했다. 원본은 `runs/checks/B_recording_verified_20261204-003006/`에 있다. 600 step·30.000초 시간 초과, 0/1을 포함한 661프레임을 디코딩했다. 이 기록은 개발 실행에 해당한다. 최종 고정 정책과 현장 자료를 확보한 뒤 [B-L3 절차](../practice/tasks/B.md#b-l3)로 최종 시험을 수행한다.

<a id="b-full-comparison"></a>

## 3. 새 bounded 본 학습과 개발 평가

| 기록 | baseline | improved |
| --- | --- | --- |
| 새 실험 이름 | `B_bounded_baseline_cuda_20261204-002304` | `B_bounded_improved_cuda_20261204-002304` |
| 코드 커밋 / 환경 버전 / interface 서명 | `88c5235` 고정 실행 폴더, `advanced_state26_action6_v2`, bounded 서명 `5bac63f8…3dfa962e` | 같은 커밋·환경·서명으로 비교 |
| 계획한 비교 조건 | bounded, CUDA, seed 42 / 120,000 step. 체크포인트 10,000 step마다, 주기 검증 30,000 step마다(seed 10000~10004), 별도 평가 seed 20000~20009 | 같은 조건에서 보상을 improved로 변경 |
| 진행 상태 | 120,000 step, 115,000회 갱신, 학습 3,453.8초 | 120,000 step, 115,000회 갱신, 학습 3,525.3초 |
| 개발 평가 / 주요 실패 단계 | seed 20000~20009, best 파지 1/10·상승 0/10·성공 0/10 | 같은 seed, 30k 파지 2/10·상승 0/10·성공 0/10 |
| 정책 선택 | best가 보상 내 비교에서 파지 1회로 앞섰다. | 개발 후보 `checkpoints/sac_30000_steps.zip`, 아래 로컬 묶음에 보관 |

#### 비교 조건과 결과

두 run에서 환경·보상 구현·시뮬레이션 모델·SAC 설정·학습 seed와 학습용 패키지 버전이 일치했다. 실행 설정의 차이는 `reward_variant` 한 항목이다. improved의 설치 목록에는 녹화용 `av==16.1.0` 한 줄이 추가됐다. 두 run 모두 파라미터 학습과 재로딩 장치는 `cuda:0`이었고 재로딩 후 추론·환경 step을 통과했다.

baseline은 그리퍼–큐브 거리와 큐브–목표 거리를 보상에 반영한다. improved는 접근 중 yaw 정렬, 양쪽 접촉 상태에서의 높이, 상승 뒤 목표 접근, 배치 조건을 단계 보상에 추가한다. 같은 bounded 초기 자세·행동으로 한 스텝을 실행했을 때 baseline 보상은 0.007770, improved는 0.021901이었다. 차이 0.014131은 단계 보상에서 나왔다. B PC 원본은 `runs/checks/B_full_20261204-002304_reward.json`이다.

매 30,000 step의 학습 중 검증(seed 10000~10004)에서는 두 보상 모두 네 차례 각각 성공·파지·상승 0/5였다. 아래 표는 각 정책을 같은 개발 seed 20000~20009, 같은 초기 큐브 자세에서 결정론적으로 평가한 결과다. 횟수의 분모는 각 칸 10회다.

| 정책 | baseline 파지 / 상승 / 성공 | improved 파지 / 상승 / 성공 | baseline 최종 목표 거리 평균 | improved 최종 목표 거리 평균 |
| --- | --- | --- | --- | --- |
| 30,000 step | 0 / 0 / 0 | 2 / 0 / 0 | 9.53 cm | 8.84 cm |
| 60,000 step | 0 / 0 / 0 | 1 / 0 / 0 | 9.63 cm | 9.21 cm |
| 90,000 step | 0 / 0 / 0 | 0 / 0 / 0 | 9.63 cm | 8.90 cm |
| 주기 평가 best¹ | 1 / 0 / 0 | 1 / 0 / 0 | 9.82 cm | 9.30 cm |
| 120,000 step final | 0 / 0 / 0 | 0 / 0 / 0 | 9.62 cm | 9.41 cm |

¹ baseline의 best는 120,000 step, improved의 best는 60,000 step이다. 주기 검증 때 저장한 best와 같은 step의 회복용 체크포인트는 마지막 optimizer 갱신 전후에 각각 저장돼 서로 다른 정책 파일이다.

모든 개발 시행이 30초 제한으로 끝났다. 개선 보상의 30,000 step 후보는 seed 20003·20009에서 파지 이력을 남겼고 두 회차 모두 상승에 이르지 못했다. 나머지 여덟 회차는 파지 이력도 없었다. 선정에는 성공 → 배치 → 파지한 채 목표 진입 → 상승 → 파지 횟수 → 평균 최종 목표 거리를 순서대로 사용했다. 상위 네 기준이 모두 동률이어서 파지 2회의 improved 30k를 시뮬레이션 개발 후보로 골랐다. 실제 관측·제어 규격과 최종 seed 시험은 미검증이다.

학습 중 탐색이 포함된 episode에서는 baseline 201회·improved 200회 중 각각 9회에 파지 이력이 있었고 그중 1회씩 상승했다. 두 run 모두 학습 episode 성공은 0회였다. 정책 선정에는 위의 결정론적 개발 평가만 사용했다.

<a id="b-local-candidate"></a>

### B 개인 PC의 선정 정책과 전달 준비

사용자 요청에 따라 로컬 폴더 `runs/B_full_20261204-002304_delivery/`에 묶음을 준비했다. C의 수신 확인과 실습실 PC 재현은 대기 중이다.

| 파일 | 용도와 검증 |
| --- | --- |
| `B-R3_candidate.zip` | improved 30,000 step 정책, 설정·서명, 고정 관측 정규화 소스, 모델 자산, 의존성, 10개 후보의 개발 평가와 실행 안내를 포함한다. 묶음 SHA256 `f886bf0319cfcb0686a61d4833cee8f0aff544bcc0986160153c02edc9fa3add`. 정책 SHA256 `d66c595a4ca0b993c68915ae45f6513cde64b142580851705454d028b74bd772` |
| `bundle_recheck_seed20003.json` | 새 임시 폴더에 압축을 풀고 그 안의 코드·설정·정책으로 GPU 평가를 실행했다. 원 평가와 정책 SHA·서명·파지·상승·종료 사유·최종 큐브 좌표가 일치했다. |
| `development_video/policy.mp4`, `recording.json` | 선정 정책·동일 장치와 seed 20000~20009를 다시 실행한 개발 영상. 20 fps, 실패 10회 모두 포함, 6,070프레임. MP4 SHA256 `467050fe704d827c511a8e3732d06dd2c86b3e1794e18c768647e64eed2a1875` |
| `personal_pc_predict.json` | B 개인 PC의 Ryzen 5 7500F / RTX 5060, 같은 seed 20010 관측, 50회 예열 후 100회 결정론적 predict. p50/p95는 CPU 0.174/0.186 ms, CUDA 0.565/0.707 ms. CUDA 동기화를 포함하며 카메라·통신·IK·모터 시간은 별도 측정 대상이다. |

## 이전 실험 — 참고 이력

`baseline_02`와 `improved_20261202-141907`은 이전 기본 v2에서 각각 120,000 step을 수행했고 마지막 주기 검증은 각각 0/5였다. 새 출발의 baseline·선정 정책으로 사용하지 않는다. [기존 baseline 분석](../lab_reports/20261202_B_baseline_analysis.md), 모델·로그·보고서는 삭제하지 않고 보존한다. 필요할 때만 참고하며 인계 대기 때문에 새 작업을 멈추지 않는다.
