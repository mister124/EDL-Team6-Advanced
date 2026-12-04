# Advanced Gymnasium 환경과 SAC

> 2026-12-05 기준 B 장건호의 bounded SAC 보상 비교와 후속 정책의 독립 개발 평가가 끝났다. 설치·훈련 명령은 B 실습, 정책 파일·SHA와 전달 상태는 B 인계표에서 확인한다. [B 실습](practice/B.md) · [후속 정책 평가와 전달 파일](coordination/B_training.md#b-first-lift)

## 최종 목표와 현재 단계

최종 목표는 SAC 정책이 실제 로봇에서 무작위 단일 큐브를 집어 올리고,
목표 영역으로 운반·내려놓기·완전 해제한 뒤 밑면 전체가 영역 안에 2초 유지되도록 하는 것이다.
시작부터 유지 완료까지 30초 이내이며, 제출에는 최종 정책의 Seed 0~9 시뮬레이션 영상과
보고서·소스·모델·설정을 포함한다.

| 단계 | 현재 상태 |
| --- | --- |
| 수동 물리 검증 | 검증 Seed 1000~1009에서 8/10회 전체 동작 통과. RL 결과가 아님 |
| 학습 환경·보상·SAC 연결 | 구현 및 짧은 실제 학습·저장·로드·추론 검사 완료 |
| 기본/개선 보상 본 학습·비교 | bounded SAC 두 보상을 각 120,000 step 학습했다. 개발 seed 20000~20009에서 improved 30k의 파지 2/10, 상승·성공 0/10. [12월 4일 비교](coordination/B_training.md#b-full-comparison) |
| 시연 학습과 첫 파지 보정을 적용한 후속 정책 | 같은 독립 개발 seed 61000~61049에서 정책 42·43 각각 50/50, 합계 100/100. 두 후보 모두 로컬 전달 묶음에 보관했다. [12월 5일 평가](coordination/B_training.md#b-first-lift) |
| 카메라·ROS 2·실제 로봇 연동 | 아직 구현·검증하지 않음 |
| 최종 정책·10회 영상·보고서 | 현장 관측과 정책 호환성을 확인한 뒤 제출 정책 하나를 고정하고 seed 0~9 평가·전체 영상을 기록할 예정 |

## 설치

Windows PowerShell에서 실행한다. `.ps1` 실행 정책 변경은 필요 없다.

```powershell
Set-Location -LiteralPath 'C:\Users\parkj\Documents\ChatGPT\EDL'
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe -m pip check
```

검증 환경은 Python 3.10.11, MuJoCo 3.11.0, Gymnasium 1.3.0,
Stable-Baselines3 2.9.2, Torch 2.9.1+cpu다. `requirements-training.lock.txt`와
각 학습 실행 폴더의 lock 파일에 전이 의존성까지 기록했다.

## 환경

`edl_advanced.env.AdvancedEnv`는 원본에서 목표 큐브를 제거한 단일 큐브 환경이다.
원본 모델 파일을 수정하지 않으며 실제 위치 구동기·접촉으로 물체를 움직인다.
수동 Pick-and-place 스크립트의 동작 순서를 정책 대신 실행하지 않는다.
정책의 연속 행동을 받아 IK·관절 명령으로 변환한다.

초기 범위는 X [0.270, 0.330], Y [-0.060, 0.060], yaw [-π, π]다.
매 episode 빈 그리퍼·비접촉 자세로 reset한다. 기본 제어 간격은 25 physics Step ×
0.002초 = 0.05초(20 Hz), 최대 600 control Step = 물리 시간 30초다.
성공·실패와 30초 과제 마감은 terminated로 반환한다. 마감은 실제 실패이므로 이후 가치를 bootstrap하지 않는다.
이는 v2 수정 사항이며 외부 rollout cutoff인 truncation과 구분한다.
성공은 물리 substep마다 파지·상승 이력, 밑면 전체, 작업면 지지, 완전 해제와 연속 2초 유지를 확인한다.
수치 허용오차는 기존 TaskMonitor와 같다.

작업 공간 이탈·과도한 큐브 높이 오류, 들어 올린 물체를 목표 밖으로 떨어뜨린 경우는
학습 episode의 실패 종료 조건이다. 이는 팀의 학습 환경 설계이며 공식 평가의 추가 규정은 아니다.
비유한 상태나 MuJoCo solver 경고는 성능 실패로 감추지 않고 실행 오류로 중단한다.

## Observation — float32 26차원

정규화 후 [-1,1]로 제한한다. 관절 순서는 shoulder_pan, shoulder_lift, elbow_flex,
wrist_flex, wrist_roll, gripper다.

| 순서 | 항목 | 차원 |
| --- | --- | --- |
| 1 | 관절각 6개 | 6 |
| 2 | EEF base_link XYZ | 3 |
| 3 | 큐브 base_link XYZ | 3 |
| 4 | 큐브 − EEF XYZ | 3 |
| 5 | 목표 − 큐브 XY | 2 |
| 6 | 큐브 yaw의 sin(4yaw), cos(4yaw): 정사각형의 90도 대칭 | 2 |
| 7 | 이전 행동 | 6 |
| 8 | 경과 시간 비율 | 1 |

**현재 큐브 XYZ·yaw는 MuJoCo의 정확한 상태를 사용한다.** 정책 입력에 접촉력·성공 이력을
직접 넣지는 않지만, 이 상태 기반 관측을 실제 카메라·FK로 만드는 코드는 아직 없다.
특히 높이·방향 추정, 가림·검출 누락, 좌표 보정을 C 담당과 구현·검증해야 한다.
관측 불가능한 값을 임의의 상수로 채워 실물에 적용하지 않는다.

## Action — 정규화 6차원

| 인덱스 | 행동 | 한 제어 Step의 의미 |
| --- | --- | --- |
| 0~2 | EEF ΔX, ΔY, ΔZ | 최대 ±8, ±8, ±6 mm |
| 3 | 손목 굽힘 Δwrist_flex | 최대 ±0.10 rad |
| 4 | 손목 회전 Δwrist_roll | 최대 ±0.10 rad |
| 5 | 그리퍼 절대 명령 | -1 → -0.05 rad, +1 → 0.6 rad |

수동 검증에서 손목 굽힘도 필요했으므로 두 손목 축을 포함했다.
원본의 관절·구동기 범위 교집합과 arm 관절 명령 변화량 제한을 적용한다.
손목 목표를 고정하고 3개 arm 관절로 위치 IK를 풀며, 도달하지 못하면 요청 크기를 줄이거나
arm 명령을 유지한다. 그리퍼 명령은 별도로 처리한다.
규격은 simulation prototype `advanced_state26_action6_v2`이며 팀·실물 규격으로 검증 완료된 것이 아니다.
실물 제어 주기·속도 제한을 확인한 뒤 필요하면 모델을 재학습해야 한다.

## Reward

기본과 개선 방법은 환경·관측·행동·성공 판정·공통 보상·학습 설정을 공유한다.
두 방법의 차이는 추가 shaping potential이다.

기본 potential은 `Φ_base = -2·EEF–큐브 거리 -4·큐브–목표 XY 거리`다.
개선 방법은 여기에 방향 정렬, 파지 상태의 상승 높이, 상승 이력 이후 목표 접근,
올바른 배치·해제 후보 상태의 potential을 추가한다.

보상 shaping은 `γ·Φ(after) − Φ(before)`로 계산한다. γ는 SAC의 gamma와 같은 0.99다.
성공·실패의 진짜 terminal에서는 after potential을 0으로 설정한다.
외부 도구에 의한 truncation은 다음 상태 potential을 유지하지만, 본 과제의 30초 마감은
실패 terminal이므로 after potential을 0으로 하고 실패 보상도 적용한다.
보상 항목을 단순히 매 Step 누적하는 대신 potential 차이를 사용하며, 항목별 값과 합계를 기록한다.

| 공통 항목 | 초기 설정 |
| --- | --- |
| 성공 | +100 |
| 실패 | -25 |
| Step 비용 | -0.01 |
| 행동 비용 | -0.001 × 정규화 행동 제곱의 평균 |
| IK 거절 | -0.01 |
| 불필요한 접촉 | -0.05 |

이 가중치는 검증 전 초기값이며 성능이 좋다고 확인된 값이 아니다.
contact·이력 정보는 보상과 평가에 사용하며 실물 정책 입력과 구분한다.

## 짧은 연결 검사 — 완료

이미 사용한 실행 이름은 재사용하지 않는다. 같은 이름의 폴더가 있으면 덮어쓰지 않고 종료한다.

```powershell
.\.venv\Scripts\python.exe -m edl_advanced.train --reward baseline --smoke --run-name smoke_baseline_02
.\.venv\Scripts\python.exe -m edl_advanced.train --reward improved --smoke --run-name smoke_improved_02
```

smoke는 96 Step, warmup 32 Step, batch 32, 작은 [64,64] 네트워크를 사용한다.
본 학습과 설정이 다르므로 성공률 비교에 사용하지 않는다.

| 실제 실행 | Step | 가중치 갱신 | 저장·로드·추론 후 Step |
| --- | --- | --- | --- |
| smoke_baseline_01 | 96 | 64 | 통과 |
| smoke_improved_01 | 96 | 64 | 통과 |
| smoke_callback_01 | 40 | 8 | 통과 |

별도 callback 검사에서 32 Step에 검증 1회와 최선 정책 저장·로드를 확인했다.
체크포인트 ZIP도 생성됐다. 기본 smoke 모델의 Seed 20000 평가 1회는 성공하지 못했고
물리 시간 30초로 종료됐다. 이를 본 학습의 성능 결과로 해석하지 않는다.
v1에서 테스트 19개를 통과했고, 본 학습 전 마감 의미를 수정한 v2에서 테스트 20개와 두 보상의 smoke를 재확인했다.
v2 실행은 smoke_baseline_v2_01과 smoke_improved_v2_01이며 각각 96 Step·64회 갱신을 통과했다.
SB3 check_env도 통과했다. SB3 checker 내부의 Seed 0 reset은 API 검사이며,
최종 정책의 Seed 0~9 성능 시험은 아직 수행하지 않았다.

## 본 학습

`baseline_01`은 9,000 Step에서 중단됐다. 새 실행은 일반 PowerShell에서 baseline_02를 사용한다.
[복구·게시 안내](recovery_and_publish.md)에 지속 실행·재개 절차를 기록했다.

baseline_02는 이미 실행 중임을 확인했다. 아래 시작 명령을 중복 실행하지 않는다.

첫 비교의 기본 학습 예산은 각각 120,000 Step이다. 공식 텀프로젝트의 고정 학습량이 아니라
팀의 초기 비교 예산이며, 두 방법에 동일하게 적용한다.

```powershell
.\.venv\Scripts\python.exe scripts\run_experiment.py --reward baseline --steps 120000 --seed 42 --run-name baseline_02
.\.venv\Scripts\python.exe scripts\run_experiment.py --reward improved --steps 120000 --seed 42 --run-name improved_01
```

환경·네트워크·학습률·학습 Step·Seed·검증 배치를 동일하게 사용한다.
진행률은 1,000 Step마다 출력한다. 이 실행기는 1,000 Step마다 정책·복구 상태를 저장하고,
30,000 Step마다 Seed 10000~10004로 검증한다. 성공률 우선, 같은 성공률에서는
평균 최종 목표 거리로 최선 정책을 선택한다. 최종 제출용 Seed로 모델을 선택하지 않는다.
최선 정책은 검증이 한 번 이상 실행된 후에만 생성된다.

각 실행 폴더에는 모델·설정·관측/행동 규격·의존성 lock·소스 snapshot/해시·로그·검증 이력을 보관한다.
복구 상태는 replay buffer와 CPU 난수 상태도 포함한다. 중단 episode는 초기화하므로
중단 없는 실행과 완전히 같은 결과는 아니며 부모 실행·재개 지점을 기록한다.

## 정책 평가

```powershell
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir runs\baseline_02 --model best --episodes 10 --seed-start 20000
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir runs\improved_01 --model best --episodes 10 --seed-start 20000
```

run에 저장된 설정으로 환경을 만들고 관측·행동 signature와 관련 소스·모델 자산을 확인한다.
다른 규격의 정책은 거부한다. 모든 회차의 시작 배치·성공 여부·물리 시간·종료 원인을 기록한다.
결과 파일이 이미 있으면 새 `--output`을 지정해야 한다.

본 학습이 끝나기 전의 체크포인트는 --policy로 지정할 수 있다.

```powershell
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir runs\baseline_02 --policy runs\baseline_02\checkpoints\sac_10000_steps.zip --episodes 5 --seed-start 20000
```

지정 파일이 실제 저장된 뒤 실행한다. 보고서는 checkpoint_evaluations에 별도 저장하고
모델 Step·갱신 횟수·ZIP SHA-256을 기록한다. 실제 1,000 Step checkpoint 평가 1회 연결을 확인했으며,
이 정책은 초기 수집 구간이라 갱신 횟수가 0이고 성공 없이 시간 초과했다.

최종 정책을 고정한 뒤 Seed 0~9만 사용하는 평가는 다음 명령이다.

```powershell
.\.venv\Scripts\python.exe -m edl_advanced.evaluate --run-dir runs\선정한실행 --model best --final
```

smoke 모델은 --final을 거부한다. 현재 CLI는 결과 기록까지 구현했으며,
제출용 10회 영상의 녹화·자막·최종 결과 화면은 아직 구현하지 않았다.

## 실물까지 남은 연결

1. 기본·개선 보상을 본 학습하고 실패 유형·체크포인트를 비교한다.
2. 실제 카메라·관절 상태로 같은 26개 관측을 만들 수 있는지 확인하고, 불가능하면 규격을 수정한다.
3. 정책 행동을 실물 IK·ROS 2·Servo 명령과 연결한다. 관측 유실 정지·속도/관절 제한·비상 정지를 검증한다.
4. 실물 반복시험과 오차 보정을 거쳐 최종 정책·설정을 고정한다.
5. 최종 10회 영상, 보고서 PDF, 실행 가능한 소스·정책·설정을 정리한다.
