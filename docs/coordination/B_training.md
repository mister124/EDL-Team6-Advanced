# B — 보상 비교, 후속 정책 평가와 C 인계

**2026-12-10 새 교사의 개발 목표는 무작위 50회 중 전체 배치 45회다.** 새 SAC 교사는 무작위 가중치에서 시작해 자신이 시뮬레이터에서 경험한 전이와 보상으로 학습한다. [학습 조건과 측정 기록](#b-reward-only-teacher)

**2026-12-09 C 최신 인계 반영:** C 문서의 기능 4/공유 전 검사에서 학생 ZIP 수신·해시/서명 확인·추론 결과를 확인했고, [최신 실습실 인계](C_hardware.md#lab-handoff-20261209)에는 실제 접근 목표 전송까지 기록됐다. 따라서 B-P4의 수신 대기는 해소하고 전달용 B-R3는 확보로 갱신한다. 제출 정책 최종 고정과 B-R4는 별도다. C는 실제 파지·운반·해제 전체 성공을 보고하지 않았으며 첫 IK 거부·관측 유실 원본을 검토해야 한다. 근거 main은 `d21d6e590228769329082ed1a1931203890c5eb9`. 공용 PC 재현/추론 계측은 기존 교사 42·43이 아닌 실제 전달 학생 PPO의 SHA를 기준으로 진행한다.

**2026-12-08 공개 다운로드:** 사용자 승인으로 [학생 PPO4096 Release](https://github.com/mister124/EDL-Team6-Advanced/releases/tag/student-ppo4096-20261208)에 `B-R3_first_lift_student_ppo4096.zip` 원본을 게시했다. ZIP SHA256 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`이며 GitHub 자산 digest와 일치한다. A 데스크톱의 46/50 상세 결과 ZIP도 함께 받을 수 있다. C 수신 확인이나 최종 정책 확정을 뜻하지 않는다.

**2026-12-08 A 데스크톱 재현:** 수신 학생 ZIP의 내부 361개 해시·learned actor 구조 검사를 통과했으나, 같은 CPU 개발 seed 50개에서 전체 성공은 **46/50**, 파지·상승은 50/50이었다. B 학습 PC의 49/50 기록과 구분한다. 기존 실패 924245 외에 924201·924210·924220이 추가 실패했고, 첫 신경망 출력부터 작은 수치 차이가 관찰됐다. 계측 없이/계측하며 실행한 동일 PC의 물리 상태는 일치했다. [환경·접촉 분석과 재현 파일](A_environment.md#student-desktop-20261208). C 수신·실물 검증·제출 성능을 확정하는 결과는 아니다.

**2026-12-07 학생 정책 단독 평가에서 49/50을 기록했다.** 후보 42로 시연을 수집하고 학생의 실수 자세를 보완한 뒤, 학생 혼자 과제 보상으로 PPO를 학습했다. 기존 100/100·24/24는 자동 닫기·정렬·단계 전환이 포함된 두 교사 후보의 개발 결과로 보존한다. [학생의 학습·행동 출처·회차별 근거](#b-student-42) · [수업 안내와 팀의 해석](../practice/rl_action_authority.md)


**담당은 B 장건호다.** 12월 4일에는 bounded SAC의 기본·개선 보상을 비교했다. 12월 5일에는 첫 파지를 보정한 두 후속 정책을 같은 50개 초기 자세에서 검증해 각각 50/50, 합계 **100/100**을 달성했다. 두 후보를 C 인계용으로 준비했고, 제출 정책 한 개의 선정은 현장 확인 후 진행한다. [12월 4일 SAC 비교](#b-full-comparison) · [12월 5일 정책과 전달 파일](#b-first-lift)

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| B-R1 | 새 bounded 본 학습 run·중간 정책·설정 | 확보 | B 개인 PC의 [두 run](#b-full-comparison)에 각 120,000 step metrics, CUDA 정책·설정, 중간 ZIP 12개와 복구 파일 보관. [12/10 보상 전용 교사 실행·체크포인트](#b-reward-only-teacher) |
| B-R2 | 동일 조건 평가·단계별 실패 로그 | 확보 | [12/4 SAC 비교](#b-full-comparison)와 [12/5 보정 교사 평가](#b-first-lift) 보관. [12/10 보상 전용 교사](#b-reward-only-teacher)의 120,000스텝 개발 배치는 파지 3/50, 상승 1/50, 배치 0/50. 기본 커리큘럼 280,000스텝 검증은 파지 7/10, 상승 4/10, 배치 0/10. 공중 파지에서 시작한 별도 연습은 놓기 27/30, 운반 후 안정 유지 0/30. |
| B-R3 | 전달용 선정 정책 묶음(최종 고정은 별도) | 확보 | [학생 전달 ZIP과 SHA256](#b-student-delivery), [C 수신·추론 및 실물 접근 인계](C_hardware.md#lab-handoff-20261209) 확인. B-P4 전달 완료. 최종 제출 정책 고정·실물 전체 성공은 별도 |
| B-R4 | 최종 고정 정책의 seed 0~9 평가·전체 영상 | 미확보 | 정책 42·43의 100/100은 개발 seed 61000~61049 결과다. C 실측 검토와 제출 정책 고정 후 seed 0~9 전체 평가·녹화 예정. |
| B-R5 | B 개인 학습 장비의 설치·bounded smoke 출력 | 확보 | Windows 11 x64 / RTX 5060. pip check 정상, 테스트 72개 통과. [GPU 점검 기록](#b-gpu-check) 및 B PC의 `runs/B_setup_cuda_20261204-001659-676/metrics.json` |
| B-R6 | 실습실 PC 재현 평가·predict 추론 지연 | 미확보 | 전달 학생 PPO의 SHA·OS·의존성·평가 결과·predict p50/p95를 공용 PC에서 기록해야 함. [A 개인 PC 계측](A_environment.md#student-runtime-and-real-joints-20261209)은 공용 PC 측정을 대체하지 않음. 이전 교사 42·43 기록 보존 |
| B-R7 | 실제 관측의 정책 입력 호환·실패 단계 분석 | 미확보 | B-L2 결과. C의 실제 관측/dry-run과 모델·서명·입출력 호환·원인/재학습 검토 필요 |
| B-R8 | 규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가 | 확보 | [후보 42로 학습한 학생 단독 평가 49/50](#b-student-42). 학습 PC에 정책·해시·행동 출처·회차별 원본 보관. [보상 전용 교사의 별도 학습·검증](#b-reward-only-teacher) |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-P1 | 이전 | [개인 장비 설치·기본 검사·bounded smoke 확인](../practice/tasks/B.md#b-p1) | 개인 PC 권장, 노트북 가능 | A-R1,A-R2 | B-R5 | [x] | seed 42에서 96 step, 64회 갱신. 학습·재로딩 모두 `cuda:0`, 추론 후 환경 step 통과. [실행 근거](#b-gpu-check) |
| B-P2 | 이전 | [bounded 새 baseline 학습·중간 체크포인트 평가](../practice/tasks/B.md#b-p2) | 개인 PC 권장; 일반 터미널 유지 | A-R1,A-R2,A-R3,B-R5 | B-R1,B-R2 | [x] | 120,000 step, 115,000회 갱신. 중간 3개와 best/final을 seed 20000~20009에서 각각 평가. best 파지 1/10, 상승·성공 0/10. [실험 기록](#b-full-comparison) |
| B-P3 | 이전 | [같은 조건의 improved 학습·실패 단계 비교](../practice/tasks/B.md#b-p3) | 개인 PC 권장; baseline과 자원 분리 | B-R1,B-R2 | B-R1,B-R2 | [x] | 12/4 보상별 각 120,000 step, 후보 5개씩 같은 10개 seed로 비교. improved 30k 파지 2/10, 상승·성공 0/10. [SAC 비교표](#b-full-comparison) · [별도 후속 정책 평가 100/100](#b-first-lift) |
| B-P4 | 이전 | [C 전달용 정책·설정·환경/서명 묶음 준비](../practice/tasks/B.md#b-p4) | 개인 PC/노트북 | B-R1,B-R2,B-R8 | B-R3 | [x] | [학생 전달 묶음](#b-student-delivery) 검사와 [C 수신·SHA/서명 확인·추론/접근 기록](C_hardware.md#lab-handoff-20261209)으로 전달 완료. 제출 정책 최종 고정은 별도 |
| B-L1 | 현장 | [공용 PC 환경 재현·선정 후보 평가·추론 지연 확인](../practice/tasks/B.md#b-l1) | 실습실 고사양 PC | A-R1,B-R1 | B-R6 | [ ] | 전달 학생 PPO를 공용 PC에서 재평가·계측하고 SHA·환경·회차 결과·지연을 기록. 개인 PC와 이전 교사 42·43의 측정은 별도 보존 |
| B-L2 | 현장 | [실제 관측 입력 호환·정책 실패 단계 확인](../practice/tasks/B.md#b-l2) | 실습실 PC + 개인 노트북 분석 | B-R3,C-R4,C-R5 | B-R7 | [ ] | C-R4 보정된 큐브 좌표·yaw와 C-R5 관절·타임스탬프 실측 대기 |
| B-L3 | 현장 | [관측 변경의 재학습 영향 검토·최종 정책/영상 고정](../practice/tasks/B.md#b-l3) | 실습실 PC 또는 개인 PC; 현장 확인 이후 | B-R2,C-R4,C-R5,B-R8 | B-R3,B-R4 | [ ] | [학생 개발 평가](#b-student-42) 완료. C-R4·C-R5 실측 검토, 제출 정책 선정과 seed 0~9 전체 평가·녹화가 남아 있다. |
| B-P5 | 이전 | [규칙 보정 없는 6D 정책 학습·행동 출처와 개발 평가](../practice/tasks/B.md#b-p5) | 개인 PC 권장; 장기 학습은 일반 터미널 | A-R1,A-R2,B-R1,B-R2 | B-R8 | [x] | [학생 단독 49/50](#b-student-42). 시연·DAgger 후 PPO 4,096스텝. [별도 SAC 교사의 학습 경위와 45/50 목표 검증](#b-reward-only-teacher) |
<!-- TEAM_TASKS_END -->

## 1. 시작 기준

| 항목 | 현재 기준 / 상태 |
| --- | --- |
| 출발 자료 | [A 환경·검증 결과](A_environment.md), [공통 규격](../practice/contract.md) |
| 현재 구현된 기본 환경 | `advanced_state26_action6_v2`, 관측 26D / 행동 6D |
| A가 권고하는 새 학습 후보 | `BoundedControlCandidate`, `bounded_ik_post_fk_candidate_v1`, 관측 26D / 행동 6D |
| 새 본 학습 조건 | B 개인 PC에서 bounded IK/FK, SAC, CUDA로 baseline·improved를 각각 처음부터 학습했다. |
| 새 실험의 interface 서명 | 두 run 모두 A 후보 서명 `5bac63f8fafe13c20b7e75c68c8916c2e1ff516f64e8940e805d6b243dfa962e`와 일치 |
| 12/4 SAC 보상 비교 | 두 보상 모두 본 학습·개발 평가 완료. 이날의 SAC 후보 10개는 각각 개발 seed 20000~20009에서 전체 성공 0/10. |
| 12/5 후속 시뮬레이션 정책 | 첫 파지를 보정한 두 후보 42·43은 개발 seed 61000~61049에서 각각 50/50. 현재 C 전달용 묶음에 두 정책을 보관하며 최종 제출 정책은 미고정. |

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

## 2. 실험 절차와 인계 기준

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

### 12월 4일 SAC 비교 당시의 선정 정책과 전달 묶음

당일 선정한 improved 30k의 ZIP과 개발 영상·지연 측정 원본은 `runs/B_full_20261204-002304_delivery/`에 보존했다. 12월 5일 이후 C에게 전달할 두 후보는 [후속 정책 인계](#b-first-lift)를 따른다.

| 파일 | 용도와 검증 |
| --- | --- |
| `B-R3_candidate.zip` | improved 30,000 step 정책, 설정·서명, 고정 관측 정규화 소스, 모델 자산, 의존성, 10개 후보의 개발 평가와 실행 안내를 포함한다. 묶음 SHA256 `f886bf0319cfcb0686a61d4833cee8f0aff544bcc0986160153c02edc9fa3add`. 정책 SHA256 `d66c595a4ca0b993c68915ae45f6513cde64b142580851705454d028b74bd772` |
| `bundle_recheck_seed20003.json` | 새 임시 폴더에 압축을 풀고 그 안의 코드·설정·정책으로 GPU 평가를 실행했다. 원 평가와 정책 SHA·서명·파지·상승·종료 사유·최종 큐브 좌표가 일치했다. |
| `development_video/policy.mp4`, `recording.json` | 선정 정책·동일 장치와 seed 20000~20009를 다시 실행한 개발 영상. 20 fps, 실패 10회 모두 포함, 6,070프레임. MP4 SHA256 `467050fe704d827c511a8e3732d06dd2c86b3e1794e18c768647e64eed2a1875` |
| `personal_pc_predict.json` | B 개인 PC의 Ryzen 5 7500F / RTX 5060, 같은 seed 20010 관측, 50회 예열 후 100회 결정론적 predict. p50/p95는 CPU 0.174/0.186 ms, CUDA 0.565/0.707 ms. CUDA 동기화를 포함하며 카메라·통신·IK·모터 시간은 별도 측정 대상이다. |

<a id="b-first-lift"></a>

## 4. 12월 5일 B 장건호의 후속 정책과 C 전달 파일

장건호(B)가 후속 정책의 첫 파지를 보정하고 두 후보의 개발 평가를 수행했다. A-P4에는 같은 실험의 접촉·IK 분석과 단계별 시각이 기록돼 있다. 개인 기여 근거는 SAC 보상 비교 커밋 `e42690b`, 운반·놓기 정책 커밋 `b504fcf`, 첫 파지 보정과 검증 커밋 `b198995`다. [A-P4 물리 분석](A_environment.md#a-p4-first-lift)

파지·운반·놓기 신경망은 시연으로 학습했다. 12월 5일 첫 파지 수정에서는 기존 가중치를 유지하고, 관측된 손 위치와 큐브 면 방향으로 닫는 시점을 정했다. 정책 42는 열린 손의 위치·손목을 면에 맞췄고, 정책 43은 파지 신경망에 주는 면 방향의 범위를 제한했다. 아래 비교에서 두 정책 모두 같은 26D/6D bounded 환경과 공식 평가기를 사용했다. 성공은 빈 손에서 시작해 큐브를 들어 운반한 뒤 목표 안에서 완전히 놓고 2초간 유지한 회차다.

| 독립 개발 배치 (seed 61000~61049) | 첫 파지 수정 전 성공 | 수정 후 성공 | 별도 모서리·회전각 시험 |
| --- | ---: | ---: | ---: |
| 정책 42 | 49/50 | **50/50** | 12/12 |
| 정책 43 | 47/50 | **50/50** | 12/12 |
| 두 정책 합계 | 96/100 | **100/100** | 24/24 |

두 정책을 고정한 뒤 처음 연 초기 XY·yaw 50개를 각 정책에서 한 번씩 평가했다. 100회 모두 첫 상승·잡은 채 목표 진입·해제 후 2초 유지를 통과했다. 모서리 24회는 별도 집계다. 12월 4일의 보상 비교는 학습 방법과 개발 seed가 다른 실험이다. 원본은 B PC의 `runs/checks/first_lift_20261205_021057_r03v58cb/round2/`에 있으며 `official_first_lift_{42,43}_61000.json`, `fresh_trials.csv`, `corners.csv`에서 회차별로 대조할 수 있다.

**12월 5일 교사 후보 42·43의 B-R3 전달 파일**은 B PC의 `runs/B_first_lift_20261205_delivery/B-R3_first_lift.zip`이다. 당시 두 후보의 성적이 같아 함께 묶었다. 묶음에는 정책·실행 소스·시뮬레이션 모델·설정·의존성·평가 원본·실행법과 정책 42의 개발 영상 한 회가 들어 있다. 기존 개발 원본 `face_grasp_development.zip`의 파일 47개를 해시로 대조해 담았다. [12월 7일 학생 전달 파일](#b-student-delivery)

| 식별 항목 | SHA256 |
| --- | --- |
| B-R3 전달 ZIP | `38fd25834607f5ad491e3665abe1b1ac457109aeac9c1580594c5ef82dbea328` |
| 정책 42 · `seed42/policy_first_lift.zip` | `20d8eb3cc2420260f4d3f3408231f422246f20138c97e4ed8814d6506480f032` |
| 정책 43 · `seed43/policy_first_lift.zip` | `cdec2132f0c0c7d10560f3950aab11633774e99b3dae2c2b48ba1283e963e3dc` |

묶음 안의 `B-R3.json`에서 후보별 경로·정책/설정 해시와 공통 환경 서명을 확인할 수 있다. Windows x64 / RTX 5060에서 새 폴더에 압축을 풀고 파일 420개의 SHA256을 확인했다. 동봉한 실행 코드로 CUDA 개발 seed 61000~61049를 다시 평가한 결과 두 후보 각각 50/50이었고, 회차별 기록 100개가 원본과 일치했다. **같은 PC의 CPU 재현도 같은 50개 자세에서 후보별 50/50**이었다. B-L1에서는 이 CPU 기록을 실습실 PC 결과와 대조한다. 재현 JSON과 요약은 `runs/B_first_lift_20261205_delivery/verification/`의 `verification.json`(CUDA 및 CPU 한 회 점검)과 `personal_pc_cpu_50.json`(CPU 전체 배치)에 있다.

| B 개인 PC에서 측정한 predict 지연 (ms) | CPU p50 / p95 | CUDA p50 / p95 |
| --- | ---: | ---: |
| 정책 42 | 0.601 / 0.632 | 2.136 / 3.525 |
| 정책 43 | 0.538 / 0.773 | 1.833 / 2.602 |

`verification/personal_pc_predict.json`에 측정 범위와 표본이 있다. 같은 seed 20010 관측에서 장치별로 50회 예열한 뒤 결정론적 predict 100회를 측정했고 CUDA는 매회 동기화했다. 실습실 PC 측정은 B-L1에 남아 있다.

C가 받은 묶음 SHA와 수신 사실을 확인하면 B-P4에 기록한다. 이후 C-R4·C-R5 실측으로 입력과 실패 처리·재학습 영향을 검토하고, B-L3에서 제출 정책 한 개와 설정을 고정해 seed 0~9 전체를 평가·녹화한다.

실험 수행자와 물리 분석의 위치가 함께 보이도록 A 취합을 요청했다. 제안한 변경은 A-P4·파일 관리 안내에서 B 장건호의 개발·평가를 명시하고, 공통 README의 학습 현황에 이 절을 연결한다. [공통 문서 수정 PR #2](https://github.com/mister124/EDL-Team6-Advanced/pull/2)

<a id="b-student-42"></a>

## 2026-12-07 후보 42의 시연으로 학습한 학생 정책 (B-P5, B-R8)

**학생 혼자 처음 본 50개 배치에서 파지·상승 50/50, 목표 영역 안에 완전히 놓고 2초 유지 49/50(98%)이었다.** 학습 시작 전에 독립 평가 seed 924200~924249를 예약했다. 빈 그리퍼로 시작하는 원래 큐브 위치·yaw 분포와 30초 제한을 적용했다. 교사 시연·학생 실수 수집·강화학습·모델 선택에 쓰인 초기 자세 407개와 평가 자세 50개를 대조해 일치 0개를 확인했다. 큐브 XYZ·yaw는 시뮬레이터 관측이다. 제출용 seed 0~9 및 실물 시험은 남아 있다.

| 과정 | 사용한 자료와 갱신 | 결과 |
| --- | --- | --- |
| 교사 시연 | 후보 42의 보정까지 거친 최종 6D 명령을 seed 811000~811191에서 저장. 교사 SHA256 `20d8eb3cc2420260f4d3f3408231f422246f20138c97e4ed8814d6506480f032` | 교사 성공 191/192. 실패 회차도 포함한 실제 관측·행동 29,416쌍 |
| 학생의 실수 보완 | DAgger 2회. seed 813000~813063, 814000~814063에서 학생과 교사의 행동을 섞어 방문하고 각 상태에 교사의 답을 기록 | 실제 관측 9,198쌍과 8,708쌍 추가. 세 단계 모두 학습 관측 주변의 작은 자세 변화에도 교사를 질의. 지도학습 총 15,500회 갱신 |
| 학생 단독 강화학습 | 과제의 improved 보상으로 PPO 12,288 환경 스텝. 같은 개발 자세 12개(820000~820011)에서 4,096 / 8,192 / 12,288스텝 후보 비교 | 전체 성공 11 / 8 / 10회. 사전 선택 기준에 따라 4,096스텝, PPO 최적화 80회의 정책을 고정 |
| 독립 평가와 재현 | 일반 PPO 신경망이 26D 관측으로 팔·손목·그리퍼 6D를 매 스텝 직접 출력. 별도 CPU 프로세스에서 교사·보정 클래스 미로딩 검사. 기존 bounded IK로 추종 | 공통 평가기와 독립 평가기의 50개 회차별 초기 자세·종료·보상·시각·좌표 모두 일치. 성공 소요시간 중앙값 7.158초 |

실패한 seed 924245에서도 학생이 큐브를 들었다. 상승 후 그리퍼 목표각은 최대 0.0077 rad로 닫힌 쪽에 머물렀고, 4.162초에 큐브가 목표 중심에서 52.4 mm 떨어진 곳에 낙하했다. 성공한 seed 924200에서는 첫 닫기 명령이 1.35초, 상승 후 첫 열기 명령이 4.45초였다. 이 두 시각은 기록을 읽을 때 그리퍼 목표각 0.30 rad를 경계로 집계했다. 학생 추론은 여섯 값을 연속 출력한다.

Windows x64 학습 PC의 시연 폴더는 `runs/B_teacher42_demonstrations_20261207-003055-5290/`, 학생 폴더는 `runs/B_teacher42_student_20261207-003055-5290/`다. 학습은 RTX 5060, 독립 평가와 재현은 CPU에서 수행했다. 학생 정책 `student_ppo_4096.zip`의 SHA256은 `255dfe9d53c199e08fe25bb63753f2f72297ca083b9ce40fb2aca990d5830393`이다. `protocol.json`, `training.json`, `frozen.json`에 배치·소스 해시·학습·선택 근거가 있다. `action_authority.json`, `heldout_student_only.json`, `official_development_924200.json`, `placement_traces.json`은 행동 출처 검사와 회차별 원본이다. 모델과 로그는 로컬 보관 자료다.

<a id="b-student-delivery"></a>

### C에게 전달할 49/50 학생 정책 묶음

B PC에서 보낼 파일은 `runs/B_student_20261207_delivery/B-R3_first_lift_student_ppo4096.zip`이다. **바깥 ZIP의 SHA256**은 `323485744db1066c9f82f65ec6a82439f99d77c7c99fddfd9959be7257aa7459`이다. 압축을 풀면 `B-R3.json`이 학생 정책 `student_ppo_4096.zip`의 경로와 해시를 가리킨다. 함께 담은 `README.md`에 입력·출력 확인과 시뮬레이션 재현 절차가 있다.

B의 Windows x64 PC에서 새 폴더에 압축을 풀고 파일 361개의 SHA256과 학생 단독 행동 검사를 통과했다. 동봉한 코드로 CPU에서 seed 924200~924249를 다시 실행해 파지·상승 50/50, 목표 안 해제·2초 유지 49/50을 재현했다. 50개 회차가 기존 두 평가기의 기록과 일치했다. 재현 JSON은 전달 ZIP 옆 `verification/`에 있다. C가 수신한 ZIP의 해시를 확인하면 B-P4에 기록한다.

### 학생 단독 평가 재생

1. 프로젝트 루트에서 학생 폴더와 새 출력 파일을 지정한다. 학생 폴더에는 환경 설정·소스/모델 해시, 고정한 정책, `frozen.json`, `seen_poses.json`이 필요하다.

   **Windows PowerShell**

   ```powershell
   $run = 'runs/B_teacher42_student_20261207-003055-5290'
   $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fffffff'
   .\.venv\Scripts\python.exe -m edl_advanced.evaluate_student --run-dir $run --output "$run/recheck-$stamp.json"
   ```

   **Ubuntu / macOS Bash·zsh**

   ```bash
   run='runs/B_teacher42_student_20261207-003055-5290'
   stamp="$(date +%Y%m%d-%H%M%S)-$$"
   ./.venv/bin/python -m edl_advanced.evaluate_student --run-dir "$run" --output "$run/recheck-$stamp.json"
   ```

   이 Windows CPU에서 기대 출력은 `Student alone: 49/50 full placements`다. JSON에 50개 회차와 같은 정책 SHA가 있으면 재현 결과를 대조한다. 해시 오류가 나면 학습 PC의 정책·환경 파일을 확인하고, 출력 파일이 이미 있으면 새 이름으로 실행한다. Ubuntu/macOS에서의 수치는 별도 실측 대상이다.

새 학습에는 [일반 터미널 실행기](../../scripts/run_experiment.py)의 `student-data`로 후보 42의 시연을 수집하고 `student`로 학생을 학습한다. 두 실행은 각각 새 run 이름을 받는다. [시연 수집](../../edl_advanced/student_data.py) · [학생 학습](../../edl_advanced/train_student.py) · [독립 평가](../../edl_advanced/evaluate_student.py)

<a id="b-reward-only-teacher"></a>

## 12월 10일 보상만으로 학습하는 SAC 교사

12월 5일 교사 42·43의 학습에는 시연과 행동 보정이 쓰였다. 12월 7일 학생은 시연·DAgger 후 PPO를 적용했다. 12월 10일 교사는 26D 시뮬레이션 관측을 받아 표준 SAC actor가 이동 3축, 손목 2축, 그리퍼 명령을 직접 선택한다. 개발 목표는 원래 빈 손·무작위 큐브에서 파지, 상승, 목표 안에서 완전 해제와 2초 유지를 30초 이내에 45/50회 달성하는 것이다.

| 실험 | 실제 학습·검증 조건과 기록 위치 |
| --- | --- |
| 원래 환경에서의 새 출발 | B PC의 `runs/B_teacher_sac_reward_only_20261210_0050_seed61210`. 소스 `5aba7d8`, bounded IK, improved 보상, 무작위 SAC MLP, 빈 replay, seed 61210, RTX 5060. 120,000스텝의 마지막 ZIP과 CPU 개발 seed 961210~961259를 실행 전에 지정했다. `warmup_replay_check.json`에서 첫 64개 탐색 행동·관측·다음 관측·보상·종료값이 같은 seed의 독립 물리 실행과 모두 일치했다. 30,000·60,000·90,000·120,000스텝 검증 seed 10000~10004에서 파지·상승·배치 각각 0/5였다. |
| 파지·운반 연습용 초기 상태 | 별도 SAC 실행은 새 가중치와 빈 replay로 시작한다. 빈 손, 큐브 주변의 비접촉 자세, 중력과 액추에이터로 안정된 공중 파지 자세를 연습한다. 공중 시작은 양쪽 jaw의 실제 하중과 바닥 비접촉을 검사한다. 학습 때만 실제 접근·정렬·접촉·높이·운반·착지·유지 변화량을 보상에 더하고 탐색을 256 제어스텝 단위로 끊는다. 각 worker의 monitor에 시작 종류를 남긴다. 시연 학습과 지도 갱신은 모두 0회다. |
| 후보 검증과 목표 판정 | 각 체크포인트를 CPU에서 재로딩해 행동 출처를 검사하고, 원래 bounded 환경의 30초 전체 과제를 검증 seed 970000~970009에서 실행한다. 8/10 이상이면 고정한 ZIP을 새 개발 배치 50회에서 평가한다. 첫 배치는 seed 1980000~1980049이며 후속 도전마다 50개씩 이동한다. 소스·설정·ZIP과 replay 해시, 검증 회차와 실제 갱신 수를 run에 보관한다. |

커리큘럼 첫 실행 `B_teacher_curriculum_sac_20261210_seed71210`의 40,000스텝 검증은 파지·상승·배치 각각 0/10이었다. CUDA 실행 `B_teacher_curriculum_sac_cuda_20261210_seed71211`은 이 체크포인트의 가중치·최적화기·replay를 복원했다. CPU 종료 때 표시된 41,000스텝 중 마지막 1,000스텝은 이어지지 않았고, 진행 중인 회차는 새 seed에서 초기화됐다. 누적 80,000스텝 검증은 파지 1/10, 상승·배치 0/10이었다. 별도 원래 보상 실행의 30,000·60,000·90,000스텝은 각각 0/5였다.

80,000스텝에서 seed 970000의 가장 가까운 파지 위치 오차는 19.26 mm, 970001은 41.47 mm였다. 미리 파지한 연습 자세 50000에서는 3스텝에 큐브를 떨어뜨렸다. CPU run의 `checkpoints/40000/phase_diagnostic.json`과 CUDA run의 `checkpoints/80000/phase_diagnostic.json`에 관측과 6D 출력이 있다.

`teacher-rl --profile contact`는 이 실패를 조사하는 보상 조건이다. 상승 전에는 양 jaw가 큐브 양쪽 면에 접근하는 정도와 바닥에서 큐브를 미는 변위를 반영한다. 상승 후에는 목표 거리, 착지, 측정된 그리퍼 개방과 큐브에서 손이 떨어지는 정도를 반영한다. 실제로 하중이 걸린 공중 시작 후보의 절반은 목표 중심 부근에서 연습한다. `--init-actor-from`은 순수 SAC 교사의 봉인된 `checkpoint.json`에서 행동 평균 신경망만 읽는다. 바뀐 보상은 새 critic·최적화기·탐색 분산·빈 replay로 학습하고 부모의 RL 스텝을 별도로 기록한다.

누적 120,000스텝의 첫 커리큘럼 검증은 파지 4/10, 상승 1/10, 배치 0/10이었다. seed 970004에서 상승한 큐브가 4.074초에 작업공간 밖으로 나갔다. 접촉 보상 조건은 실제 종료 시 다음 상태의 potential을 0으로 두어 실패 순간의 상승 높이나 목표 근접으로 추가 보상을 남기지 않는다. 256스텝의 연습용 절단에서는 SAC가 다음 가치를 추정하도록 potential을 보존한다.

원래 보상으로만 120,000스텝, 115,000회 갱신한 교사의 마지막 정책은 개발 배치에서 파지 3/50, 상승 1/50, 배치 0/50이었다. 49회 시간 초과, 1회 목표 밖 낙하였다. 행동 출처 검사를 통과한 정책의 SHA256은 `6a838dbaa2f747c2b11ff4f7074bf5edd4d21ddca174920ded4ab1820ba7b99a`다. 같은 run의 `action_authority.json`과 `development_961210.json`에 정책 해시와 회차별 결과가 있다. 기본 커리큘럼은 160,000·200,000스텝에 각각 파지 2/10·5/10, 상승과 배치 0/10이었다. 200,000스텝의 공중 파지 연습 seed 50000에서는 3스텝 만에 큐브를 목표 밖에 떨어뜨렸다. 이 기록을 보존하고 `B_teacher_contact_sac_20261210_seed71310`에서 120,000스텝 순수 RL 부모의 행동 평균으로 접촉 보상 학습을 시작했다.

이 부모 모델에서 초기 상태 seed 710000~710089를 검사했다. 실제 양쪽 하중이 있는 24개 자세 중 23개에서 그리퍼 평균 출력이 SAC의 내부 제한에 걸렸다. 접촉 보상으로 옮길 때는 여섯 출력의 마지막 선형층 가중치와 bias를 처음 한 번 0.35배로 줄여 탐색한다. 이 값은 `run_config.json`의 `actor_parent.mean_output_layer_init_scale`에 기록한다. 실행 중 행동은 학습된 actor가 직접 낸다.

접촉 보상 조건의 학습용 IK는 계산용 복사본에서 순기구학과 Jacobian만 구한다. 어느 꼭짓점도 목표에 닿을 수 없는 위치에서는 바닥면 계산을 건너뛴다. Windows에서 같은 800개 무작위 행동의 관측·제어·물리 상태·보상 최대 절대차는 0이었고 해당 실행은 9.35초에서 4.69초로 줄었다. 이 조건의 50회 개발 평가는 별도 seed 2980000부터 원래 환경과 제어기로 측정한다.

기본 커리큘럼 240,000스텝에서는 파지 4/10, 상승 1/10, 전체 배치 0/10이었다. 접촉 보상의 첫 40,000스텝은 파지·상승·배치가 모두 0/10이었다. 바닥 큐브를 두 손가락 사이에 둔 별도 진단에서 200,000스텝 정책이 64제어스텝 이내에 들어 올린 횟수는 열린 손 시작 7/16, 이미 양쪽 하중이 걸린 시작 8/16이었다. 이 중 각각 6회·7회가 목표 밖 낙하로 끝났다. 이 초기 자세들은 빈 손 개발 평가에서 제외했다. 원본은 기본 커리큘럼 CUDA run의 `checkpoints/200000/floor_practice_probe.json`에 있다.

`teacher-rl --profile stages`에서는 바닥 큐브 양옆에 손을 연 비접촉 자세와 바닥에서 양쪽 jaw의 힘을 실제로 확인한 자세도 시작 상태로 연습한다. 목표 근처 운반 연습은 기존 접촉 보상 조건의 공중 시작을 사용한다. actor가 고른 행동으로 파지·상승·목표 안 운반·접촉 없는 해제를 일정 시간 지속하면 그 회차에서 단계별 보상을 한 번씩 받는다. 초기 상태에서 확보한 단계에는 보너스가 없다. 표준 Gaussian SAC와 5스텝 보상으로 학습하고, 재개 시 진행 중이던 worker의 마지막 실제 다음 관측에서 여러 스텝의 보상 누적을 끊는다. 10회 검증을 통과한 고정 정책은 5980000부터, 예산 종료 후보는 6980000부터 다른 50개 seed로 평가한다.

단계 보상 실행은 `B_teacher_stages_sac_20261210_seed71430`이다. 시작 전에 부모 정책·새 seed·평가 배치를 `protocol.json`에 고정했다. 부모는 위 바닥 진단에 사용한 기본 커리큘럼 200,000스텝 정책이다. 첫 40,000스텝의 빈 손 검증은 파지·상승·배치 0/10이었다. 접촉 보상 실행도 80,000스텝 빈 손 검증에서 세 항목 모두 0/10이었다.

기본 커리큘럼 280,000스텝에서는 10회 중 7회 파지, 4회 상승, 0회 배치였다. 상승한 세 회차는 목표 밖에 떨어뜨렸고, seed 970004에서는 30초 시점에도 큐브가 목표 중심에서 51.34 mm 떨어진 채 양쪽 jaw에 잡혀 있었다. 같은 run의 `checkpoints/280000/phase_diagnostic.json`에 큐브 위치, 두 jaw의 하중 여부와 actor 출력이 있다.

접촉 보상 200,000스텝은 이미 목표 위에서 쥔 연습 seed 50000에서는 74스텝에 배치했다. 새로운 공중 파지 자세를 두 모델에 똑같이 주었을 때, 목표 위 12회에서 기본 커리큘럼 280,000스텝은 1회, 접촉 보상 200,000스텝은 0회 성공했다. 목표에서 4 cm 넘게 떨어진 12회에서는 둘 다 성공이 없었다. 각 체크포인트의 `loaded_release_comparison.json`에 물리 회차가 있다. 해제 동작을 따로 학습하는 `teacher-release-search`는 무작위로 뽑은 여섯 정책 파라미터를 실제 이탈·접촉 없는 놓기·2초 유지 보상으로 갱신한다. 연습용 48개, 선택용 12개, 최종 확인용 30개 공중 자세를 시작 전에 기록한다. 이 연습 점수는 빈 손에서 시작하는 전체 교사 점수에 포함하지 않는다.

`B_teacher_release_search_20261210_seed71610`은 물리 탐색 19,859스텝 후 선택용 목표 위 파지 자세에서 11/12, 고정한 뒤 새로운 목표 위 파지 자세에서 27/30회 놓기와 2초 유지에 성공했다. 고정 파라미터 파일 SHA256은 `c141f22edde512d4114afc530f840569d1bd82aa710bfb80fc0a365844baa0c6`이다. 같은 정책 탐색 실행기의 `carry`는 목표에서 25 mm 넘게 떨어진 실제 공중 파지에서 목적지로 운반하는 보상을, `grasp`는 원래 빈 손에서 4 mm 이상 든 상태를 다섯 제어스텝 연속 유지하는 보상을 사용한다. 운반 신경망의 관측 계수와 파지 SAC 부모의 출력 조정 계수는 각 후보가 물리 시뮬레이션에서 받은 보상으로 학습한다.

이 교사가 480,000스텝 구간의 50회 평가에서도 목표에 못 미치면, 이어지는 기본 보상 학습에는 `--revisit-states`를 적용한다. 마지막 체크포인트의 actor·critic·최적화기·replay와 부모의 실제 보상 소스 파일을 복원한다. 이후 actor가 직접 파지를 유지했던 물리 상태를 worker별로 저장해 일부 연습의 시작 상태로 다시 쓴다. 성공한 회차에서는 해제 전 두 jaw에 하중이 있던 상태도 보관한다. 복원한 뒤에는 실제 양쪽 jaw 힘과 해제·유지 시간 0을 검사하며, 새 행동 여섯 개를 매번 actor가 선택한다. `practice_pool.pkl`의 해시와 종류별 개수를 체크포인트에 기록한다. 원래 빈 손 평가에는 이 연습 상태가 들어가지 않는다.

`B_teacher_carry_policy_search_20261210_seed71611`은 운반 연습 58,726스텝 후 처음 보는 공중 파지 자세 30회 중 7회에서 양쪽 jaw로 잡고 목표 중심 9 mm 이내까지 왔다. 운반 성공 기준인 낮은 속도와 높이, 목표 안에서 네 제어스텝 연속 유지를 충족한 회차는 0/30이었다. 아래쪽 물체 면 전체가 목표 안에 들어와야 한다. 고정 운반 파라미터 SHA256은 `21b3681cddc4d0f6ae77f44a31d745c4c0053c374585f0e73ca7ed730039bfb8`이다.

`teacher-options` 실험은 같은 물리 상태를 세 번 복구해 각 연습 정책이 얻은 실제 보상으로 선택 확률을 학습한다. 원래 빈 손, 먼 공중 파지, 목표 위 공중 파지에서 얻은 전이와 보상을 기록한다. `teacher-rl --profile stages --init-options`는 학습된 동작과 선택 점수를 표준 SAC의 단일 ReLU 네트워크 가중치로 옮기고, 실제 관측과 무작위 관측에서 여섯 출력의 최대 차이를 기록한다. 이후 새 replay를 채워 actor와 critic을 실제 환경 보상으로 갱신한다. 전체 평가는 원래 빈 손 자세와 26차원 입력, 6차원 출력 및 같은 30초 기한을 사용한다.

장기 학습은 프로젝트 루트의 일반 터미널에서 시작한다. 아래는 새 이름을 쓰는 480,000스텝 CPU 실행 예시다. Windows PowerShell과 Ubuntu/macOS Bash·zsh에서 각각 프로젝트의 `.venv`를 사용한다.

```powershell
$run = "B_teacher_rl_$(Get-Date -Format yyyyMMdd-HHmmss)-$PID"
.\.venv\Scripts\python.exe scripts/run_experiment.py teacher-rl --run-name $run --workers 4 --steps 480000 --interval 40000 --seed 71210 --device cpu
```

```bash
run="B_teacher_rl_$(date +%Y%m%d-%H%M%S)-$$"
./.venv/bin/python scripts/run_experiment.py teacher-rl --run-name "$run" --workers 4 --steps 480000 --interval 40000 --seed 71210 --device cpu
```

`SAC teacher 1000/480000`부터 진행률이 표시된다. 각 구간의 `checkpoints/<스텝>/checkpoint.json`은 저장·재로딩한 정책과 replay의 복구 기준이다. 뒤이은 새 이름의 실행에서 `--resume-from`에 이 파일을 지정하고 총 예산을 늘린다. 이때 가중치·최적화기·replay를 복원하고 진행 중이던 회차는 새 탐색 seed에서 초기화한다. 기존 이름 또는 해시가 맞지 않으면 실행기 오류와 원래 파일을 확인한다. 목표 달성은 `development.json`의 같은 ZIP 해시와 50개 회차에서 확인한다.

세 커리큘럼 실행에는 480,000스텝 이후에도 [연속 학습 실행기](../../scripts/continue_teacher.py)를 연결했다. 구간 종료 때 성공·상승·파지·목표 거리 순으로 10회 검증에서 선택한 모델을 고정하고, 새 개발 배치 50회를 실행한다. 기본 커리큘럼은 seed 3980000, 접촉 보상은 4980000, 단계 보상은 6980000에서 시작하며 다음 구간마다 50개씩 이동한다. 45/50에 못 미치면 마지막 체크포인트의 정책·최적화기·replay를 복원해 누적 720,000, 960,000 순으로 240,000스텝씩 연장한다. 각 재개는 새 폴더와 새 에피소드에서 시작한다. 앞서 40,000스텝 단위 평가에서 연 별도 50회 배치도 같은 성공 기준을 쓴다. 세 실행은 목표 판정 파일 `runs/process_logs/B_reward_only_teacher_45of50_20261210.json`을 공유한다. 여기에 기록하려면 고정 정책의 SHA256, 연속된 개발 seed 50개, 단독 행동 검사와 성공 회차별 파지·상승·2초 유지·30초 기한이 일치해야 한다.

## 이전 실험 — 참고 이력

`baseline_02`와 `improved_20261202-141907`은 이전 기본 v2에서 각각 120,000 step을 수행했고 마지막 주기 검증은 각각 0/5였다. 새 출발의 baseline·선정 정책으로 사용하지 않는다. [기존 baseline 분석](../lab_reports/20261202_B_baseline_analysis.md), 모델·로그·보고서는 삭제하지 않고 보존한다. 필요할 때만 참고하며 인계 대기 때문에 새 작업을 멈추지 않는다.
