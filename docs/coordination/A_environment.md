# A — 환경·관측·행동 정보

담당: **박진성**. 이 파일 하나를 갱신하고 담당 영역 변경을 검증한 뒤 main에 직접 공유한다. 공통 파일은 A가 취합한다. [공유 방법](README.md).

큐브 면 정렬과 제한 IK, 보상 비교, 카메라 좌표 보정에 관한 논문과 팀의 개발 평가를 함께 볼 수 있다. [큐브 집기·옮기기 선행연구](../pick_place_related_work.md)

## README 진행판 입력 — 작업·자료 체크

이 두 표를 갱신해 main에 push하면 GitHub Actions가 README 진행판을 재생성한다. 완료 시 `[ ]`를 `[x]`로 바꾸고 실제 근거를 적는다. 자료는 `확보/일부/미확인/미확보` 중 하나와 공유 위치를 기록한다. 다른 역할 자료를 임의로 확보 처리하지 않는다. 아래 체크는 담당자의 개인 실험을 추측한 값이 아니며 현재 문서에 확인된 결과만 반영한다.

<!-- TEAM_MATERIALS_START -->
| 자료 ID | 자료·결과 | 상태 | 근거·공유 위치 / 필요한 내용 |
| --- | --- | --- | --- |
| A-R1 | 프로젝트 코드·bounded 학습/평가/복구 경로 | 확보 | [B 실행 안내](../practice/B.md), [환경 선택 코드](../../edl_advanced/environment_factory.py). 개인 장비별 설치는 별도 점검 |
| A-R2 | 26D 관측/6D 행동·좌표/단위 규격 | 확보 | [공통 규격](../practice/contract.md). 기본 제어와 bounded 후보 서명을 구분 |
| A-R3 | bounded 물리 검증·수업 규격 분석 | 확보 | [A 검증 기록](A_environment.md), [수업 근거](../practice/course_contract_evidence.md). 기존 scripted 10/10은 이전 기기 기록; 2026-12-03 이 데스크톱 중앙 배치 1/1 별도 재현. RL 성능 아님 |
| A-R4 | 실제 관측 JSON 형식·오프라인 검사기 | 확보 | [입력 형식과 검사 방법](../practice/contract_replay.md). XYZ/yaw 누락·픽셀·stale 입력 거부 |
| A-R5 | B 정책의 환경·IK·접촉 실패 원인 분석 | 확보 | [학습 seed 42·43과 닫기 보조 실험](#a-p4-seed43-steady-close) · [네 회차 실패 재현](#a-p4-bounded-grasp) · [중앙 자세 스크립트 측정](../../scripts/check_grasp_stages.py). 자세별 원본은 평가 PC에 보관 |
| A-R6 | 실제 관측·관절/그리퍼와 시뮬레이션 대응 검증 | 미확보 | C 실측 입력 대기. [바닥·공중 자세 오차 집계기](../../scripts/check_cube_pose_errors.py)로 기준 자세와 추정값을 대조할 수 있다. 관절·지연·그리퍼 실측도 필요 |
| A-R7 | 최종 관측·제어 변경 합의 근거와 재학습 영향 | 미확보 | A-L2 결과. B/C 확인 근거·변경 전후·최종 버전/서명·재검사/재학습 영향 필요 |
| A-R8 | 최종 정책·평가/영상·제출물 검수 결과 | 미확보 | A-L3 결과. 선정 정책 SHA·최종 평가/영상·소스/설정/의존성·제출물 검수 필요 |
<!-- TEAM_MATERIALS_END -->

**필요한 자료 ID는 입력, 완료 시 결과 자료 ID는 생성·갱신할 산출물이다.** 같은 ID를 여러 작업에서 보완할 수 있다. 일부 준비만 끝났다면 자료 상태는 `일부`로 유지하고 근거에 완료 범위를 적는다. 결과 열을 추가했다고 자동으로 확보/완료가 되지는 않는다.

<!-- TEAM_TASKS_START -->
| 작업 ID | 구간 | 작업 | 권장 기기 | 필요한 자료 ID | 완료 시 결과 자료 ID | 완료 | 근거·결과 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-P1 | 이전 | [학습 환경·bounded 선택·규격 정리](../practice/tasks/A.md#a-p1) | 개인 PC/노트북 | A-R1,A-R2 | A-R1,A-R2 | [x] | 학습·평가·복구 CLI와 서명 불일치 거부 검사 완료 |
| A-P2 | 이전 | [bounded 환경에서 전체 물리 과제 검증](../practice/tasks/A.md#a-p2) | 개인 PC/노트북 | A-R1,A-R3 | A-R3 | [x] | 이전 기기 중앙+신규 무작위 9개 scripted 10/10, 13.508~15.108초; 이 데스크톱 중앙 1/1 별도 재현. 실물·RL 결과 아님 |
| A-P3 | 이전 | [외부 관측 26D 구성·행동 변환 오프라인 점검](../practice/tasks/A.md#a-p3) | 개인 PC/노트북 | A-R2,A-R4 | A-R4 | [x] | 관절 이름 정렬·FK·정규화 일치와 누락/오래된 입력 거부 확인 |
| A-P4 | 이전 | [B 정책 실패를 환경·IK·접촉 문제와 대조](../practice/tasks/A.md#a-p4) | 개인 PC/노트북 | B-R1,B-R2 | A-R5 | [x] | [두 학습 seed의 원정책·닫기 보조 대조](#a-p4-seed43-steady-close). 보조가 40회 중 3회 작동해 양쪽 접촉이 한 회차 늘었고, 학습 정책과 보조 모두 상승 0회 |
| A-L1 | 현장 | [실제 좌표·관절·그리퍼와 시뮬레이션 대응 확인](../practice/tasks/A.md#a-l1) | 개인 노트북 분석 + 실습실 PC 시각화; Jetson 수집은 C | A-R2,C-R4,C-R5 | A-R6 | [ ] | 미등록 |
| A-L2 | 현장 | [최종 관측·제어 차이 취합 및 변경 영향 정리](../practice/tasks/A.md#a-l2) | 개인 노트북 + 실습실 PC | B-R2,C-R4,C-R5 | A-R2,A-R7 | [ ] | 미등록 |
| A-L3 | 현장 | [최종 정책 기준 환경·평가/영상·제출물 검수](../practice/tasks/A.md#a-l3) | 실습실 PC 또는 개인 PC; 현장 확인 이후 | B-R3,B-R4,C-R6 | A-R8 | [ ] | 미등록 |
<!-- TEAM_TASKS_END -->

<a id="a-p4-seed43-steady-close"></a>

## 2026-12-05 학습 seed를 바꾼 파지 비교와 닫기 보조 결과 (A-P4)

**닫는 동안 손을 고정하면 한 자세에서 양쪽 손가락에 새로 힘이 걸렸지만 큐브를 들어 올리지는 못했다.** 보조를 켠 40회 중 작동 조건에 들어간 것은 3회였다. 같은 두 묶음의 스크립트 대조군은 각각 10/10으로 파지·상승·배치 후 2초 유지까지 마쳤다.

12월 4일 평가 PC에서 두 보상을 학습 seed 43으로 처음부터 각각 30,000스텝 학습했다. bounded 제어기·SAC 설정·CUDA 장치·10,000스텝 체크포인트 간격을 기존 B 실행과 맞췄다. 두 run 모두 25,000회 가중치를 갱신하고 저장·재로딩·추론을 검증했다. 동일 예산 비교에는 기존 학습 seed 42의 10,000·20,000·30,000스텝 파일을 사용했다. 개발 배치는 `20000~20009`, 추가 배치는 `21000~21009`이며, 각 seed의 초기 XY·yaw는 모든 방식에서 같았다. [B의 원래 학습 조건](B_training.md#b-full-comparison)

### 자율 SAC 평가

각 칸은 열 회차 중 한 번이라도 양쪽 하중이 생긴 횟수다. 표의 모든 칸에서 공식 상승과 전체 성공은 각각 0/10이었다. 개발 배치는 1만·2만·3만 스텝에서 평가했고, 추가 배치는 주 비교점인 3만 스텝에서 평가했다.

| 학습 seed | 보상 | 1만 개발 | 2만 개발 | 3만 개발 | 3만 추가 |
| --- | --- | ---: | ---: | ---: | ---: |
| 42 | baseline | 0 | 0 | 0 | 1 |
| 42 | improved | 0 | 1 | 2 | 0 |
| 43 | baseline | 0 | 0 | 0 | 0 |
| 43 | improved | 0 | 2 | 0 | 1 |

학습 seed 43의 improved는 2만 스텝에서 20000·20008에 양쪽 하중을 만들었고, 3만에서는 같은 개발 배치의 파지가 0회였다. 3만의 추가 배치에서 파지한 21004는 최장 양쪽 하중이 4ms였다. 두 학습 seed로 확인한 범위에서 improved는 간헐적으로 접촉을 만들었고, 첫 상승까지 이어지는 개선은 관측되지 않았다.

### 3만 스텝 improved에 닫기 보조를 켠 짝비교

그리퍼 기준점이 큐브 중심에서 25mm 이내이고 정책의 그리퍼 목표가 현재 각도보다 0.03rad 이상 작을 때, 회차당 한 번만 보조를 켰다. 보조는 1초간 그때의 손 위치·손목 각도를 유지하도록 bounded 행동을 계산하고 그리퍼를 0rad로 명령했다. 이후 여섯 행동을 정책에 돌려줬다. 시행 중 접촉력은 측정에만 사용했다. [정책 계측·보조 구현](../../scripts/check_policy_grasp_stages.py)

| 학습 seed | 배치 | 보조 작동 | 원정책 → 보조 파지 | 원정책 → 보조 상승 | 배치 내 최장 양쪽 하중 |
| --- | --- | ---: | ---: | ---: | ---: |
| 42 | 개발 | 3/10 | 2 → 3 | 0 → 0 | 48 → 20ms |
| 42 | 추가 | 0/10 | 0 → 0 | 0 → 0 | 0 → 0ms |
| 43 | 개발 | 0/10 | 0 → 0 | 0 → 0 | 0 → 0ms |
| 43 | 추가 | 0/10 | 1 → 1 | 0 → 0 | 4 → 4ms |

20005에서는 가까이에서 닫을 때 50ms당 손끝 변위 중앙값이 **5.81 → 0.94mm**로 줄었고 양쪽 하중이 **0 → 20ms**로 늘었다. 20002도 **7.05 → 0.64mm**로 줄었지만 양쪽 하중은 양쪽 실행 모두 0ms였다. 20003은 양쪽 하중이 **48 → 10ms**로 짧아졌다. 보조가 작동하지 않은 37회는 같은 원정책 회차와 종결 상태·보상·계측값이 일치했다. 이 보조를 채택할 만큼 상승이 늘었다는 근거는 없다. 다음에는 성공 스크립트와 같은 자세에서 닫기 직전 큐브 중심이 두 턱 사이 어디에 있는지를 대조할 수 있다.

손끝 변위는 50ms 제어 구간의 시작·끝 위치 간 3차원 거리다. 닫기를 요청하고 실제 그리퍼 각도가 감소한 구간을 사용하며, 시작 거리가 25mm 이내인 구간의 중앙값을 별도로 냈다. 해당 구간이 없는 회차는 결측으로 보관했다. 양쪽 하중은 2ms 물리 표본으로 세고, 상승은 기존 과제 판정을 사용했다. 성공 스크립트의 회차별 최장 양쪽 하중 중앙값은 개발 배치 **9.946초**, 추가 배치 **9.582초**였다. [상승·성공 판정](../../edl_advanced/task.py)

**재현 자료**는 평가 PC의 `runs/checks/grasp_seed43_20261204-114613-320132/`에 있다. `protocol.json`과 `steady_close_protocol.json`에 평가 전에 정한 조건을, `results_summary.json`에 20개 정책 조건과 두 스크립트 대조군의 결과·원본 해시를 보관했다. 개발 평가만 수행했다. [체크포인트 재생 절차](../practice/tasks/A.md#a-p4)

**C 실물 오차**는 기준 자세와 카메라 추정값을 짝지은 자료가 없어 아직 미측정이다. 같은 폴더의 `camera_heldout_pairs.csv`는 현장 입력용 빈 양식이다. [오프라인 집계기](../../scripts/check_cube_pose_errors.py)는 `base_link`의 m·rad를 받아 바닥과 알려진 높이의 XY·Z 오차(mm), 90° 대칭 yaw 오차(°), 검출률을 따로 계산한다. 같은 위치 ID가 보정과 검증에 동시에 들어가면 오류를 내고, 관측이 없는 그룹의 오차는 결측으로 둔다.

<a id="a-p4-bounded-grasp"></a>

## 2026-12-04 bounded SAC가 첫 상승에 실패한 지점 (A-P4)

baseline 3만 스텝 정책에서는 손이 처음부터 큐브에서 멀어진 회차와 마지막 순간에 열린 채 근접한 회차가 있었다. improved 3만 스텝 정책에서 파지로 집계된 두 회차도 양쪽 손가락에 힘이 실린 동안 큐브가 계속 바닥에 닿아 있었다. 같은 배치에서 스크립트는 열 번 모두 파지·상승부터 완전 해제 후 2초 유지까지 마쳤다.

### 같은 조건의 보상 비교

B는 같은 bounded 제어기·SAC 설정·학습 seed 42로 각 보상을 12만 스텝 학습했다. 아래는 저장한 후보별 결정론적 CUDA 추론 결과다. 각 칸은 **파지 / 상승 / 전체 성공** 회차이며 분모는 10이다. 파지는 시뮬레이션의 한 물리 스텝이라도 양쪽 턱에 동시에 하중이 걸린 이력이다. [B의 전체 비교와 후보 선정 기준](B_training.md#b-full-comparison) · [물리 판정 구현](../../edl_advanced/task.py)

| 개발 배치 | 정책 | baseline | improved |
| --- | --- | --- | --- |
| 20000~20009 | 3만 스텝 | 0 / 0 / 0 | 2 / 0 / 0 |
| 같은 배치 | 6만 스텝 | 0 / 0 / 0 | 1 / 0 / 0 |
| 같은 배치 | 9만 스텝 | 0 / 0 / 0 | 0 / 0 / 0 |
| 같은 배치 | 보상별 주기 검증 best | 1 / 0 / 0 | 1 / 0 / 0 |
| 같은 배치 | 12만 스텝 final | 0 / 0 / 0 | 0 / 0 / 0 |
| 추가 배치 21000~21009 | 같은 3만 스텝 정책 | 1 / 0 / 0 | 0 / 0 / 0 |

기존 후보 10개는 같은 열 자세를 반복 평가했다. best는 baseline 12만, improved 6만에서 마지막 학습 갱신 전에 저장한 파일이다. 추가 배치는 두 3만 스텝 정책을 정한 뒤 양쪽에 똑같이 적용했다. 이때 파지한 회차는 baseline의 21004였다. 두 배치 모두 모든 회차가 30초 시간 제한으로 끝났다. 배치에 따라 파지 횟수의 순서가 바뀌므로, 학습 seed 한 개로 어느 보상이 일관되게 낫다고 판정하기는 이르다. 최종 제출용 seed 0~9는 정책 고정 후 평가한다.

### 같은 자세에서 확인한 실패

원 평가와 같은 체크포인트 SHA256·bounded 서명·CUDA 장치로 네 회차를 재생했다. 초기·최소·최종 거리, IK 거부 수, 파지·상승 판정, 종료 사유, 최종 큐브 위치와 총보상이 원본과 일치했다. 정책 명령은 50ms마다, 양쪽 하중과 바닥 접촉은 2ms 물리 스텝마다 읽었다. 거리는 그리퍼 기준점과 큐브 중심 사이의 3차원 거리다. [그리퍼와 접촉 측정](../../edl_advanced/env.py) · [bounded 명령 처리](../../edl_advanced/control_candidate.py)

| 정책·seed | 재현에서 관찰한 동작 | 먼저 확인할 지점 |
| --- | --- | --- |
| baseline 3만 · 20001 | 가장 가까운 18.5mm는 마지막 제어 스텝(30.0초)이었다. 큐브 면과 그리퍼의 수평각 차이는 1.2°였고, 그리퍼 목표 0.596rad는 완전 열림 0.600rad에 가까웠다. 실제 각도는 0.457rad였다. IK 거부는 18/600회, 양쪽 하중은 0회였다. | 면 방향은 맞아도 파지할 위치에 제때 도달해 닫는지는 별도다. 같은 자세의 스크립트는 3.0초에 닫기 단계를 마쳤고 실제 각도 0.001rad, 고정·가동 턱에 각각 11.9N·10.8N이 걸렸다. |
| baseline 3만 · 20006 | 76.9mm가 시작 거리이자 최소 거리였다. 첫 1초의 XYZ 요청 20개 모두 큐브 반대 방향 성분을 가졌고 그중 10개가 IK에서 거부됐다. 첫 명령에서 큐브 방향으로 투영한 요청·실제 변위는 각각 −7.4mm·−6.1mm였다. 최종 거리는 225.5mm, 전체 IK 거부는 423/600회였다. | 거부 횟수와 함께 정책이 요청한 방향을 본다. 첫 명령은 수락됐고 실제 손도 멀어졌다. |
| improved 3만 · 20003 | 2.904초부터 양쪽 하중이 24개 물리 표본(약 48ms) 연속 관측됐다. 그 구간의 제어 명령은 Z +5.9mm, 그리퍼 목표 0.587rad였고 큐브는 바닥에 닿아 있었다. | 손을 올리면서 그리퍼를 열린 각도로 명령했다. 상승 요청과 닫기 유지가 함께 일어나는지 본다. |
| improved 3만 · 20009 | 0.412초부터 양쪽 하중이 8개 물리 표본(약 16ms) 관측됐다. 당시 Z 요청은 −4.6mm였고 양쪽 하중이 사라진 뒤 위쪽 요청이 나왔다. IK 거부는 0/600회였다. | 50ms 제어 스텝 끝에서만 읽으면 이 접촉을 놓친다. 양쪽 하중이 유지되는 동안 첫 상승을 요청하는지 본다. |

기존 개발 seed 20000~20009 각각의 큐브 초기 XY와 yaw를 스크립트에 그대로 넘겼다. 같은 bounded 환경에서 스크립트는 **10/10 성공**, 완료 시각 13.508~15.108초, 전 회차 IK 거부 0회를 기록했다. 이 결과는 그 열 자세의 물리 가능성을 확인하는 대조군이다. [스크립트](../../scripts/check_bounded_mission.py)

### 접근을 도와주면 정책이 큐브를 잡는가

위 네 자세에서 성공 스크립트의 접근·하강만 2.0초(40스텝) 실행했다. 그때 그리퍼는 0.600rad로 열려 있었고 파지 이력은 없었다. 이후 남은 28초 동안 각 3만 스텝 정책이 여섯 행동을 모두 결정했다. 두 정책에 넘긴 26차원 관측은 자세별로 동일했고, 그리퍼·큐브 위치와 관절각도 성공 스크립트의 같은 시점과 일치했다.

이 진단에서 **baseline과 improved 모두 파지 0/4, 상승 0/4**였다. improved의 20009는 제어를 넘겨받은 첫 스텝에서 닫기 목표 −0.012rad를 내면서 동시에 손끝 XYZ 이동을 (+6.9, −7.9, +5.0)mm 요청했다. 이 네 자세에서는 접근을 도와주고 정책이 닫기 명령까지 낸 경우에도 파지가 완성되지 않았다. 이 수치는 스크립트의 접근 이력이 포함된 원인 진단 결과다.

**다음 학습 비교**의 우선 지표는 닫는 동안의 실제 손끝 변위, 양쪽 하중의 연속 시간, **하중을 유지한 채 바닥을 떠난 회차 수**다. A·B는 같은 초기 배치의 성공 스크립트와 이 구간을 대조하고 학습 seed를 바꿔 두 보상을 반복 비교할 수 있다. 두 보상에서 모두 첫 파지가 관측됐으므로 초기 XY 범위를 좁히는 커리큘럼은 접근 실패가 반복되는 배치를 대상으로 후속 비교할 수 있다.

**C의 실물 관측 검증**에는 별도 실측이 필요하다. 이번 정책 평가의 26차원 관측에는 시뮬레이터의 큐브 XYZ와 yaw가 들어갔다. C는 보정에 쓰지 않은 위치에서 바닥과 알려진 높이에 있는 큐브를 각각 재고, 수평·높이 오차(mm)와 90° 대칭을 반영한 yaw 오차(°)를 기록할 수 있다. 25mm 큐브가 수평면에서 45° 돌아가면 50mm 목표 안에서 중심이 벗어날 수 있는 범위는 축당 ±7.32mm다. 카메라 추정·손끝 추종·놓기 오차가 이 여유를 함께 사용한다. [관측 규격](../practice/contract.md) · [C의 실측 자료 상태](C_hardware.md)

**원시 자료**는 평가 PC의 `runs/checks/grasp_stage_review_20261204_fr37mn7s/`에 보관했다. `*_trace.json` 4개에는 제어 요청·실제 변위·물리 접촉 구간이, `scripted_matched.json`에는 자세별 스크립트 대조 결과가 있다. `scripted_approach_then_policy.json`은 접근 보조 진단, `*_30000_seed21000.json` 2개는 추가 배치의 자율 정책 평가다. 원래 선정 배치의 평가 파일은 `runs/B_full_20261204-002304_development/`에 있다.

## 데스크톱 최신 코드·파지 측정 보강 — 2026-12-04

- `4edd0ee`에서 `9b57f02`까지 fast-forward pull했다. 시작 시 추적 파일 수정과 실행 중 Python 프로세스는 조회되지 않았다. 최신 코드의 이 PC 전체 검사는 78개 중 76개 통과·2개 건너뛰기였고, 진단 추가 후에는 **80개 중 78개 통과·2개 건너뛰기**였다. 이전 기기의 CUDA 검사 통과를 이 PC 결과로 대체하지 않았다.
- A 관리 도구 `scripts/check_grasp_stages.py`를 추가했다. 기본 bounded의 관측 hook에서 각 물리 스텝 접촉을 읽고, 그리퍼 목표가 현재 실측 각도보다 1e-6rad 이상 작은 제어 스텝의 실제 EEF 변위를 기록한다. reset 표본은 제외하고, 접촉 중단은 연속 시간을 끊는다. 기존 bounded와 같은 행동 2회에 대해 qpos/qvel 정확 일치·서명 일치·reset 기록 초기화를 검사했다.
- 중앙 `[0.3, 0, 0]` scripted 진단 1회에서 전체 과제 성공, 물리 표본 6,754개(2ms), 양쪽 하중 최장 연속 9.212초, 양쪽 하중+바닥 접촉 없음 합계 8.326초, 최초 시각 3.022초를 확인했다. 로컬 제외 결과: `runs/checks/grasp_stages_desktop_20261204_01.json`. RL 정책 평가나 신규 10회 검증은 아니다.
- 닫기 요청 조건을 만족한 제어 스텝은 187개, 해당 스텝 끝점 변위 합계 0.180205m·최대 0.010339m였다. 이 조건은 운반 중 닫기 유지 요청도 포함한다. 닫기 단계만의 수치나 연속 궤적 길이로 해석하지 않는다. 바닥 접촉 없음은 기존 TaskMonitor의 lift 판정과 별개다.
- 환경·보상·물리·관측/행동·서명은 변경하지 않았다. 기존 학습 소스는 그대로여서 이 진단 추가에 따른 재학습은 필요 없다. B의 실제 정책과 원시 trace는 평가 PC에만 있어 이 데스크톱에서 새 정책 비교는 수행하지 않았다. A-R5는 기존 분석 확보 상태를 유지한다. 후속 비교에는 B-R1/B-R2의 정책·설정·소스/서명과 원본 trace가 필요하다. A-L1/L2는 C-R4/C-R5 실측 대기다.

재실행은 새 출력 경로로 수행한다. JSON에 `success: true`와 `summary.physics_samples > 0`을 확인하고, 오류나 출력 경로 중복이면 멈춘다.

**Windows PowerShell**

```powershell
$report = "runs/checks/grasp_stages_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_grasp_stages.py --output $report
```

**Ubuntu/macOS Bash·zsh**

```bash
report="runs/checks/grasp_stages_$(date +%Y%m%d-%H%M%S).json"
./.venv/bin/python scripts/check_grasp_stages.py --output "$report"
```

`--pose X Y YAW`로 동일한 초기 자세를 지정할 수 있다. 새 도구는 scripted 비교 기준을 생성하며 정책 로딩/추론은 하지 않는다. B 정책에 같은 `GraspStageCandidate` hook을 적용할 때는 저장된 설정·서명·소스 검증을 먼저 유지해야 한다.

## 이 데스크톱 인계 점검 — 2026-12-03

- Windows 11 Home 64비트(10.0.26200), PowerShell, 프로젝트 `.venv` Python 3.10.11을 확인했다. `git fetch origin main` 후 로컬 `main`과 `origin/main`은 모두 `35a6a7e9daf263b9a77a6a243829e41970f3f60f`였고, 시작 시 추적 파일 수정은 없었다. `main..origin/a/environment`에 남은 커밋도 없었다. 시작 시 `runs/`는 없었고 Python 실행 프로세스도 조회되지 않았다. 현재 새 결과만 `runs/checks/`에 있으며 Git 제외 상태다.
- 이 PC의 프로젝트 Python으로 `scripts/check_simulation.py`를 실행해 `model_check_passed`, `model_loaded: true`, MuJoCo 3.11.0을 확인했다. `scripts/check_contract_replay.py --demo --candidate-ik`는 합성 시뮬레이터 입력에서 float32 26D 관측과 bounded 후보 IK 수락을 확인했다. 이 검사는 `hardware_verified: false`, `motor_commands_sent: false`, `physics_steps: 0`이다.
- `python -m unittest discover -s tests -v`는 이 PC에서 **70개, OK**였다. `scripts/update_team_dashboard.py --check`도 일치했다. 이는 노트북의 이전 검사 기록과 별개의 데스크톱 결과다.
- `scripts/check_bounded_mission.py --episodes 1 --seed-start 12400`을 새 출력 이름으로 실행했다. 중앙 배치 scripted **1/1**, grasp/lift 참, 최종 hold 2.000초, 성공 시각 13.508초였다. 결과는 로컬 Git 제외 파일 `runs/checks/desktop_bounded_mission_20261203-145721.json`과 같은 이름의 `.trials.jsonl`에 있다. `rl_policy_used: false`, `world_target_anchor_used: false`이며 B 정책 성능이나 새로운 무작위 10회 검증으로 세지 않는다. 기존 환경·관측/행동·물리 계약은 변경하지 않았다.
- 다음 A-P4 정책 실패 원인 대조에는 B 장건호의 `B-R1`(새 bounded 학습 run·정책·설정)과 `B-R2`(동일 조건 평가·단계별 실패 로그)가 필요하며 현재 두 자료는 B 문서에서 `미확인`이다. A-L1에는 C 이효진의 `C-R4`(보정된 base_link cube XYZ/yaw·오차)와 `C-R5`(관절·그리퍼·속도/지연 실측)가 필요하고 둘 다 `미확보`다. 이 자료가 오기 전에는 A-R5/A-R6 및 해당 작업 완료 체크를 바꾸지 않는다.

## 현재 인계 요약 — 2026-12-03

- README에 실습실 이전/현장·역할별 작업·기기·자료 상태 진행판을 추가했다. 각 역할의 위 두 표가 원본이며 `scripts/update_team_dashboard.py`가 README를 생성한다. main push 시 GitHub Actions가 최신 main에서 README만 취합하도록 구성했다. 로컬 생성/검사 및 전체 unittest **61개(기존 54+진행판 7) 통과**. 원격 자동 게시 성공은 이번 변경을 게시한 후 Actions에서 확인해야 한다. 학습·제어·물리 설정은 변경하지 않았다.
- B가 학습하는 **동일한 bounded 제어**의 전체 물리 동작을 확인했다. 중앙 배치(개발 확인과 반복) + 신규 배치 생성 seed 12401~12409의 9개에서 scripted **10/10**, 파지·상승 각 10/10, 완전 해제 후 목표 전체 밑면 2초 유지, 13.508~15.108초에 완료했다. 저장 anchor·실행 중 pose 강제 변경·접착·물리 상수 변경 없이 `BoundedControlCandidate.step(action6)`만 사용했다. 아래 상세 근거를 참조한다. RL 성능·실물 성능은 아니다.
- `scripts/check_bounded_mission.py`와 정확한 학습 환경/step 일치 검사를 추가했다. **물리 진단 추가 당시 전체 unittest 54개 통과**. 환경·보상·제어 구현과 interface 서명은 유지했으므로 이번 진단 추가 때문에 B의 학습을 재시작할 필요는 없다. 사용자가 해당 검증 결과/코드·문서의 main 게시 완료를 확인했다.
- 사용자 요청에 따라 B 영역의 학습·평가·launcher까지 취합해 `--controller bounded` 경로를 연결했다. 공통 `environment_factory.py`는 A가 관리한다. 기본 환경/서명은 보존하고 후보는 별도 서명·소스 검증을 적용한다. 평가·복구는 저장된 controller를 재구성하며 다른 제어로 전환하는 요청은 거부한다.
- 학습 연결 추가 당시 전체 unittest **53개 통과**, 이후 물리 진단 추가 후 54개, 진행판 추가 후 61개 통과. 실제 표준 CLI 검사: bounded baseline 96 step/64회 갱신, 새 run으로 복구해 총 128 step/96회 갱신, improved 96 step/64회 갱신. 모두 저장·재로딩·추론/환경 step 통과. 평가 CLI 1회도 완료(0/1, smoke 연결 검사이며 성능 판단 자료 아님). controller가 다른 평가·재개 요청의 거부도 확인했다.
- 검사 run 접두어는 `bounded_cli_{baseline,resume,improved}_20261202_161045_505090`; 로그·모델·설정은 해당 PC의 runs에 보존한다. 결과 요약은 `.tooling/bounded_training_cli_20261202_161045_505090.json`. B의 다음 일은 본 학습·동일 조건 개선 비교·정책 선정이며 학습 경로 구현을 기다릴 필요는 없다. 장기 학습은 일반 터미널에서 수행한다.
- B의 첫 새 학습 후보로 **저장 anchor 없는 `BoundedControlCandidate`(26D/6D)**를 권고한다. 최종 명령 FK 검사와 현재 관측 규격을 함께 유지하기 위한 선택이다. world-target 후보는 별도 anchor 상태 검토가 필요해 첫 권고에서 제외했다. 기본 제어 채택·B/C 합의 완료가 아니다.
- 앞선 별도 후보 SAC 연결 검사: `A_bounded_learning_smoke_20261202_160410_024012`, **200 step / 168회 갱신**, 저장·재로딩·후보 서명 검사·추론→0.05초 step 통과. 성공률 미평가이며 표준 B run/복구 형식은 아니다. 이후 위 표준 CLI 학습·평가·복구 경로까지 연결했다. [B 시작 기준](B_training.md)에 정확한 서명과 근거를 전달했다.
- 기본 v2의 별도 시작 점검 `B_startcheck_baseline_20261202_160046_465927`은 200번째 step의 5-episode 검증 도중 중단했다. 완료·저장/평가 성공으로 집계하지 않는다. 함께 계획한 improved 점검도 완료로 기록하지 않는다. 기존 결과와 이번 중간 로그·복구 파일은 보존했다. 위 후보 연결 검사는 별도 실행으로 정상 완료했다.
- 사용자 결정으로 B는 현재 A 결과를 출발점으로 **새 baseline부터 학습**한다. 기존 모델 인계는 선행 조건에서 제외하고 이전 실험은 참고 이력으로 보존한다. [B 시작 기준](B_training.md)과 [실행 절차](../practice/B.md)를 갱신했다. 학습할 기본/후보 제어·환경 버전은 A/B 확정 전이며, 이번 문서 변경으로 후보를 채택하거나 새 학습을 실행하지 않았다.
- 수업 규격을 반영한 [오프라인 관측/행동 대조](../practice/contract_replay.md)를 구현했다. `edl_advanced/contract_replay.py`, `scripts/check_contract_replay.py`, `tests/test_contract_replay.py`는 A가 관리한다. C의 ROS/실제 제어 경로는 건드리지 않았다.
- 완전한 외부 JSON의 관절 이름 정렬·rad/한계/시각/프레임 검사→현재 gripperframe FK→기존과 같은 26D 관측→6D 의미 해석이 가능하다. XYZ/yaw 누락, 픽셀 좌표, 미검출, 오래된 값은 거부한다. 별도 bounded IK 미리보기는 명시적 옵션이며 실패 시 관절 목표를 노출하지 않는다. 모터 송신·실제 정책 추론·실물 검증은 아직 아니다.
- 최신 전체 검사 **48개 통과**(기존 42 + 오프라인 대조 6). 합성 입력의 순서를 뒤집어도 기존 관측과 float32 값이 정확히 일치한다. CLI의 외부 JSON·XYZ 이동 IK·누락 yaw 거부·기존 출력 보존도 확인했다. 기본 환경/학습 경로·규격은 유지했다.
- 보고서 9개·수업 배포 자료로 [공통 규격 근거](../practice/course_contract_evidence.md)를 복원했다. ROS/6관절/rad/JointState/IK·FK/픽셀 검출은 과거 실행 또는 코드 근거가 있다. C 문서의 미확정 표와 별도로 이 근거를 우선 대조한다. 최신 설치본·물체 XYZ/yaw·정책 연결·팀 합의 확인은 남아 있다.
- 7주차 FK와 현재 gripperframe의 21자세 모델 비교에서 최대 위치 차이 약 0.0033mm. Pose 회전 기준은 약 90도 차이이므로 quaternion/pitch를 그대로 호환 처리하지 않는다. 실물 측정 결과가 아니다. 드라이버별 주기/토크/timeout 차이와 그리퍼 open 목표 0.80rad(수업)/0.60rad(sim)도 근거표에 정리했다. 개폐 방향 반전 근거는 없다.
- 기본 환경·학습/평가 경로·관측 26D/행동 6D는 유지했다. 아래 후보는 기본 환경으로 채택하지 않았다.
- 같은 중앙 위치 + 신규 검증 seed 9개의 scripted 전체 과제 비교: 기존 계획 **5/10**, 회전 맞춤 초기 파지 + 기존 운반 계획 **9/10**. 기존 성공 5개를 모두 유지하고 실패 4개가 성공으로 바뀌었다. RL/실물 성능이 아니다.
- 별도 검증 세트(같은 중앙 위치 + 신규 seed 9개, 12301~12309)의 높이 비교에서는 조합 계획의 grasp Z 14mm/12mm가 각각 **10/10** 성공했다. 이 세트에서는 높이별 개선·악화가 없으므로 12mm의 일반적 우월성을 주장하지 않으며 기본 높이는 14mm로 유지한다.
- 이전 개발 실패 3개 조건도 조합 계획에서 모두 성공했다. 개발 재현과 신규 검증을 합산하지 않는다.
- 12205의 `transport_4` 파지 소실은 후반 접촉 기록으로 재현했고, Z 12mm의 개발 재현 1회는 성공했다. 기존 9/10에 합산하지 않았고 모든 결과를 보존했다.
- 앞선 제어 후보 검증 시 전체 unittest 42개 통과, 이후 오프라인 대조 추가 후 최신 전체 48개 통과. A 단독의 후보 구현·방향/고장/전체 과제 비교 결과는 검토 가능한 상태이며, 기본 환경 채택/정책 재학습/실물 연결은 아래 담당 확인을 거친다.
- B 검토: 저장 목표 anchor를 포함한 관측/제어 상태와 재학습 조건. C 검토: 실제 cube yaw/좌표와 관절·그리퍼·지연/정지 규격. 팀 확인 전에는 확정으로 표시하지 않는다.

## 학습용 bounded 제어의 전체 물리 동작 검증 — 2026-12-03

기존 scripted 9/10·10/10은 world-target 제어 결과였으므로 현재 B가 선택하는 bounded에서 별도로 검사했다. `scripts/check_bounded_mission.py`는 `make_environment("bounded")`를 그대로 사용하며, 목표 anchor를 저장하지 않고 매번 측정 EEF/손목에서 action6을 계산한다. 계획기는 기존 HybridMission의 초기 면 정렬 파지와 운반 계획을 재사용한다. 실제 로봇/큐브 data는 env.step으로만 진행하고 계획용 qpos 쓰기는 별도의 probe/IK data에만 수행한다.

| 배치 생성 seed | 전체 scripted 성공 | 완료 물리 시간(s) |
| --- | --- | --- |
| 12400, 중앙 (0.300,0), yaw=0 | 성공 | 13.508 |
| 12401 | 성공 | 14.308 |
| 12402 | 성공 | 15.108 |
| 12403 | 성공 | 13.508 |
| 12404 | 성공 | 13.508 |
| 12405 | 성공 | 13.508 |
| 12406 | 성공 | 13.508 |
| 12407 | 성공 | 14.308 |
| 12408 | 성공 | 13.508 |
| 12409 | 성공 | 14.308 |

- 초기 X/Y/yaw는 과제 범위에서 생성했고 실제 초기 pose는 보고서에 보존했다. 각 pose는 env.reset의 명시적 options로 설정하며 환경 reset seed 자체는 공통 12000이다. 평가용 seed 0~9는 사용하지 않았다.
- 중앙 1회는 먼저 개발 확인 후 같은 조건을 반복했다. 따라서 10개 전체를 새 독립 검증이라고 표현하지 않고 **알려진 중앙 1개 + 신규 무작위 9개**로 구분한다. 앞선 world-target 결과와 배치가 다르므로 제어 우월성 비교로 쓰지 않는다.
- 파지·상승 각 10/10, 최종 hold 최소 2.000초. IK 거부 control step 0개, 수락된 최종 명령의 최대 FK 오차 약 0.00989mm. 이는 관절 명령의 FK 오차이며 실제 물리 EEF 추종 오차와 다르다.
- 기록된 control step 말단의 unsafe_collision 표시는 0회다. 모든 물리 substep의 충돌 기록이 아니므로 무충돌·실물 안전 보증으로 쓰지 않는다. 과제 판정 자체는 기존 환경의 physics-step TaskMonitor를 사용한다.
- 실제 상태를 아는 oracle 계획기이며 파지 확인 등 추가 진단 정보도 사용한다. RL 정책이나 26D 관측만으로 성공하는 정책을 검증한 결과가 아니다. 후보/학습 기본값·보상·물리·성공 판정은 변경하지 않았다.

원본 결과(해당 PC, Git 제외): `runs/checks/bounded_mission_central_20261203_a.json`, `runs/checks/bounded_mission_validation_20261203_a.json`. 완료된 각 trial은 같은 이름의 `.trials.jsonl`에도 즉시 보존했다. 실패가 있으면 중간 결과도 남기도록 구현했다.

재실행할 때는 새 출력 이름을 사용한다.

```powershell
$boundedCheck = "runs/checks/bounded_mission_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_bounded_mission.py --episodes 10 --seed-start 12400 --output $boundedCheck
```

검사 `test_bounded_mission_matches_training_step_without_world_anchor`는 진단 1 step과 원래 bounded 환경의 같은 action 1 step에 대해 실제 qpos/qvel이 정확히 일치함을 확인한다. 최신 전체 54개 OK. B는 동일 환경에서 학습을 계속하고, 정책의 파지·상승·운반 실패는 별도로 평가한다. C의 실제 관측·제어 대조는 여전히 장비 자료가 필요하다.

## 현재 남은 A 업무와 진행 조건

| 남은 업무 | 지금 진행 가능 여부 | 필요 정보 / 제공 담당 |
| --- | --- | --- |
| 변경 코드·문서 main 게시, B/C에 기준 전달 | 가능. Git 메타데이터 쓰기가 허용된 일반 PowerShell에서 게시 | B는 [새 학습 명령](../practice/B.md), C는 [수업 근거](../practice/course_contract_evidence.md)와 [JSON 형식](../practice/contract_replay.md) 사용 |
| 환경 유지·제어 회귀검사, 후보 문제 수정 | 가능. 구현·재현 자료가 있음 | B가 새 실패를 발견하면 seed·run 설정·종료 원인/trace 전달 |
| B 학습 실패의 환경/물리 원인 대조 | 검사 준비 가능, 실제 새 정책 분석은 B 결과 대기 | B: 정책 ZIP·run_config·서명/소스 버전·검증 seed·grasp/lift/실패 단계 |
| 실제 관측과 26D 구성 검증 | 형식 검사는 가능, 실측 검증은 C 자료 대기 | C: 같은 시계의 관절/cube timestamp, 보정된 base_link XYZ/yaw, 검출 상태, 기준 위치와 추정 오차. 픽셀만으로 전체 관측 대체 불가 |
| 실물 제어와 시뮬레이션 대응 조정 | 코드 대조 가능, 실제 적용 판정은 C 자료 대기 | C: 선택 driver/설치 설정, 현재 영점·부호 차이, 그리퍼 각도/파지 결과, 속도·주기·지연·timeout 동작 |
| 최종 제어·관측 규격 취합 및 후보 채택 | 실험 경로는 사용 가능, 최종 채택은 B/C 근거 필요 | B 정책 평가 + C 관측/제어 실측. 실물 관측 설계 변경 시 B 재학습 영향 검토 |
| 최종 시뮬레이션 검수·제출 취합 | 기존 A 근거 정리는 가능, 최종 정책 기준 검수는 대기 | B 최종 모델·동일 조건 비교·seed 0~9 평가/영상, C 실물 연결 검증 기록 |

B는 C 정보를 기다리지 않고 현재 시뮬레이션 규격의 학습을 진행할 수 있다. 다만 최종 실물 관측에 Z/yaw를 어떻게 제공할지는 C가 먼저 확인해야 하며, 관측 변경이 필요하면 최종 정책 학습 전에 A/B가 대조한다. 같은 자료를 새 보고서로 반복 작성하지 않고 각자 인계 문서를 갱신한다.

## 큐브 회전에 맞춘 파지와 단계별 자세 계획 (2026-12-02~03)

`scripts/check_yaw_aligned_grasp.py`, `scripts/check_hybrid_grasp.py`를 추가했다. 기본 환경·원본 물리·관절/힘 한계·성공 판정은 보존하며 oracle 목표 계획만 별도 진단으로 비교한다. 기존 RL 정책을 사용하거나 기본 planner를 교체하지 않았다.

### 계획 방법과 범위

- 큐브의 네 면 방향(yaw + 90도 배수) 중 로봇의 radial 접근과 가장 가까운 방향을 jaw 닫기 heading으로 선택한다. 초기 grasp EEF XY를 큐브 중심에서 그 방향으로 15mm 떨어진 위치에 둔다. 기존의 yaw에 따른 projected radial offset과 다른 계획이다.
- 초기 IK는 위치 + jaw heading + 도구 shaft의 수직 성분을 맞춘다. 원래 전체 shaft-axis vector 조건과 같지 않으며, 같은 5개 관절 제한 안에서 풀었다. 원래 축 방향을 그대로 유지하면서 임의의 yaw를 추가로 정확히 맞췄다고 주장하지 않는다.
- 위치 오차와 heading/수직 성분 오차를 실제 반환 q의 FK로 다시 비교하는 unit 검사를 추가했다. 제한된 관절 범위·90도 큐브 대칭·가장 가까운 면 방향 선택도 검사했다.
- 별도 조합 planner는 초기 grasp 목표에서만 face 정렬을 사용하고, 이후 운반/내려놓기 목표 계산에는 기존 full shaft-axis planner를 사용한다. 실제 모든 움직임은 기존과 같은 `WorldTargetCandidate.step(action6)`이며 실제 qpos를 reset 후 쓰지 않는다.

### 기존 실패 3개 조건에서의 개발 비교

| 목표 계획 | 전체 과제 성공 | 실패/관찰 |
| --- | --- | --- |
| 기존 radial grasp | 0/3 | 첫 운반 중 낙하 |
| 면 정렬 + 끝까지 고정 heading | 0/3 | 파지는 유지했지만 목표 근처 planner가 허용오차 해를 찾지 못함 |
| 면 정렬 + 이후 heading ±30도 완화 | 1/3 | 12109 성공, 나머지는 목표 근처 계획 실패 |
| 면 정렬 grasp + 기존 운반 축 계획 | 3/3 | 12101/12107/12109 모두 전체 과제 완료 |

고정 heading 방식은 닫기 직후 큐브의 gripper Y 치우침을 각각 약 -0.659/-0.114/-0.193mm로 줄였고, 세 회 모두 운반 후반까지 양쪽 jaw loading을 유지했다. 기존 약 +6.12/-8.74/-9.00mm와 비교해 초기 파지 기하가 달라졌다는 근거다. 하지만 offset·방향·IK 방향 조건이 함께 바뀌었으므로 yaw 단일 요인의 인과 효과로 해석하지 않는다.

고정 heading 실패는 10.900/10.900/10.100초의 `unreachable_pose` 또는 `unreachable_lowering_pose`였다. 이는 사용한 solver·초깃값·허용오차에서 해를 찾지 못했다는 뜻이며 기구학적 도달 불가능을 증명한 결과가 아니다. heading 완화는 초기 grasp 이후에만 기본 heading 대비 최대 ±30도, 5도 단위로 검토하고 실패 시 이전 heading을 복원한다.

조합 planner의 세 성공은 각각 15.108/14.308/14.308초였다. 모두 grasp/lift 이력·완전 해제·목표 영역의 전체 밑면·2초 유지를 충족했고 기존 unsafe_collision flag가 켜진 physics step은 0이었다. 이 3/3은 실패 위치를 이용한 개발 재현이며 기존 7/10 결과를 합쳐 10/10로 수정하지 않는다.

### 같은 신규 조건을 사용한 paired 비교 — 2026-12-03 확인

중앙 위치와 seed 12201~12209의 새 9개 위치/회전을 두 계획에 동일하게 적용했다. seed·초기 pose가 행별로 일치하는지 검사했다. 이 중 중앙 위치는 이미 사용한 기준 조건이며 10개 모두가 새로운 독립 holdout이라고 표현하지 않는다. 기존 7/10 결과의 seed 12101~12109와도 별도로 보존한다.

| 계획 | scripted 전체 과제 성공 | 미성공 |
| --- | --- | --- |
| 기존 radial 초기 파지 + 기존 운반 계획 | 5/10 | 12202/12203/12204/12205/12208 |
| 회전 맞춤 초기 파지 + 기존 운반 계획 | 9/10 | 12205 |

기존 성공 12200/12201/12206/12207/12209는 모두 유지됐다. 기존 실패 12202/12203/12204/12208의 4개 조건은 조합 방식에서 성공으로 바뀌었고 반대로 성공에서 실패로 바뀐 조건은 없었다. 두 실행 중 파라미터를 바꾸거나 실패를 제외하지 않았다.

조합 방식의 성공 9회는 13.508~14.308초에 완료하고 모두 최종 유지 2.000초를 충족했다. 조합 10회 전체에서 기존 unsafe_collision flag가 켜진 물리 step은 0이었다. 새 후보 기록의 범위 내 관찰이며 실물/모든 충돌 유형/학습 정책 안정성 보장은 아니다.

남은 12205는 초기 `[0.3169545, 0.0317104, -2.2348963]`에서 grasp/lift 후 9.300초, `transport_4` 종료 시 양쪽 jaw loading을 유지하지 못해 중단됐다. 기존 방식은 같은 조건에서 lift 단계부터 실패했다. 성공 판정을 완화하지 않았고 9/10을 보장된 성공률로 일반화하지 않는다.

기록: `runs/checks/A_hybrid_baseline_20261202_01_validation.json`, `runs/checks/A_hybrid_grasp_20261202_02_validation.json`. 일반 Git 커밋 제외. 새 조건에서 검증한 결과와 기존 실패 조건을 사용한 개발 결과를 구분한다.

### 남은 seed 12205의 후반 운반 기록과 깊이 후보

기존 상세 접촉 로그는 첫 두 운반 구간까지만 포함하므로 `--trace-all-transport` 선택 옵션을 추가했다. 기본 기록 범위는 유지하며 선택 시 후반 운반도 10ms 및 bilateral loading 변화 시점에 기록한다. 기록 확대 전후 같은 행동의 물리 상태가 일치하는 unit 검사를 유지했다.

seed 12205를 14mm 높이로 다시 실행하면 같은 9.300초 `lost_grasp:transport_4`가 재현됐다. 닫기 직후 큐브의 gripper Y는 약 +0.206mm로 작았고, close~transport_3 동안 gripper 기준 평면 heading 오차(90도 대칭 반영)는 약 0.2도 이내였다. 반면 cube의 gripper Z는 close 종료 -106.81mm에서 transport_3 종료 -110.66mm로 이동했다. transport_4의 8.674초에 moving jaw 힘이 먼저 0이 되고 이후 큐브가 그리퍼 축 방향으로 크게 이동했다. 마지막 EEF 목표 오차는 약 0.305mm였다.

따라서 앞선 초기 큰 Y 치우침과는 다른 양상이며, 평면 heading 정렬만으로 축 방향 파지 유지를 보장할 수 없었다. 이 관찰이 마찰·3D 기울기·접촉 면적 중 어느 한 요인을 단독 원인으로 확정하는 것은 아니다.

초기 grasp EEF의 base_link Z만 0.014→0.012m로 낮추는 선택 옵션 `--grasp-height 0.012`를 추가했다. 높은 접근/이후 운반/놓기 목표와 물리·제어 한계는 그대로이며 기본 옵션은 0.014m다. 같은 12205 개발 재현은 13.508초에 전체 과제를 완료했고 최종 2초 유지, unsafe flag 0을 확인했다. 이는 실패 조건에 맞춰 검사한 1회 개발 결과라 기존 9/10에 합산하지 않는다.

기록: `runs/checks/A_hybrid_grasp_20261203_01_remaining_failure.json`, `A_hybrid_grasp_20261203_02_depth_development.json`. 전자는 높이 선택 옵션 추가 전, 후자는 추가 후 실행 소스의 해시를 각각 보존했다.

### 별도 신규 조건에서의 높이 paired 비교

실패 12205에서 선택한 깊이 후보를 평가하기 위해 중앙 위치와 사용하지 않았던 seed 12301~12309의 9개 위치/회전을 14mm/12mm에 동일하게 적용했다. 같은 seed·초기 pose가 짝마다 일치하는지 확인했으며, 실행 도중 파라미터를 바꾸지 않았다. 중앙 위치는 기존 기준 조건이므로 10개 전부가 새로운 독립 표본이라고 표현하지 않는다.

| 초기 grasp EEF base_link Z | scripted 전체 과제 성공 | 최종 유지 | 경과 시간 | unsafe flag physics step |
| --- | --- | --- | --- | --- |
| 0.014m (기본) | 10/10 | 모두 2.000초 | 13.508~15.108초 | 0 |
| 0.012m (선택 후보) | 10/10 | 모두 2.000초 | 13.508~15.108초 | 0 |

동일 신규 세트에서 성공→실패와 실패→성공의 변화는 모두 0이었다. 이 결과는 12mm가 일반적으로 우월하다는 근거가 아니며 14mm 기본값을 바꾸지 않았다. 12205의 단일 개발 재현에서 얻은 효과와 분리해 해석한다. 표본 수가 작고 oracle 위치/yaw·목표 계획에 의존하므로 RL·실물·모든 시작 조건의 성공 보장은 아니다.

기록: `runs/checks/A_hybrid_grasp_20261203_03_height14_validation.json`, `A_hybrid_grasp_20261203_04_height12_validation.json`. 이전 seed 12200 세트의 5/10 대 9/10과 섞어 비율을 다시 계산하지 않는다.

### 실행

```powershell
$report = "runs/checks/A_aligned_development_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_yaw_aligned_grasp.py --source-report runs/checks/A_candidate_mission_20261202_02.json --output $report
$report = "runs/checks/A_hybrid_development_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_hybrid_grasp.py --source-report runs/checks/A_candidate_mission_20261202_02.json --output $report
$report = "runs/checks/A_hybrid_validation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_hybrid_grasp.py --episodes 10 --seed-start 12200 --output $report
$report = "runs/checks/A_hybrid_depth_validation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_hybrid_grasp.py --grasp-height 0.012 --episodes 10 --seed-start 12300 --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 개발 결과: `runs/checks/A_yaw_aligned_grasp_20261202_01_development.json`, `A_yaw_aligned_grasp_20261202_02_relaxed_development.json`, `A_hybrid_grasp_20261202_01_development.json` (모두 runs/checks/ 아래이며 일반 커밋 제외).
- 정렬 01은 heading 완화 추가 전 소스의 해시 checkpoint를 보존했다. 정렬 02와 조합 진단은 해당 실행 소스와 구분한다.
- 최초 paired 비교 및 개발 재현의 `check_hybrid_grasp.py`/접촉 관찰 소스는 전 운반 trace·깊이 선택 옵션 추가 전 checkpoint를 각각 보존했다. 12mm 개발 재현과 12300 높이 비교는 현재 실행 소스 해시와 일치한다.
- 전체 unittest 42개 통과. 기본 학습/평가 환경 채택과 anchor 관측·실제 카메라 yaw·실제 제어 규격은 B/C 확인 전이다. oracle cube 위치/yaw를 이용한 scripted 진단이며 RL 성능이 아니다.
- B에게 필요한 다음 판단: 저장 목표 anchor를 관측에 추가할지/제어기 내부로 둘지, 후보 버전의 학습·비교 조건, scripted 성공과 정책 평가의 분리. C에게 필요한 다음 판단: 실측 yaw/XYZ·좌표 보정과 관절/그리퍼 부호·범위·주기·누락/정지 시 목표 초기화 규칙. 확인 없이 새 기본 규격으로 반영하지 않는다.

## 실패 3개 조건의 접촉 진단·변경 후보 비교 (2026-12-02)

`scripts/check_failed_grasp_contacts.py`를 추가했다. 기존 10회 검증에서 실패한 seed 12101/12107/12109만 재현한 **개발용 비교**이며 새 검증 성공률로 해석하지 않는다. 기존 7/10 결과와 섞거나 덮어쓰지 않았다. 후보 환경·물리·기본 설정은 보존했다.

### 접촉과 상대 자세 기록

파지/상승/공중 유지/첫 운반 구간에서 매 5 physics step(10ms) 및 양쪽 jaw loading 상태 변화 시점에 jaw normal force, 그리퍼 좌표의 큐브 중심/회전, 접촉점·접촉 거리와 관절 자세를 기록했다. 실제 힘/마찰 방향의 인과 분해까지 완료한 검사는 아니다. 기록만 켠 환경과 원래 환경의 동일 행동 후 qpos/qvel이 일치하는 unit 검사로 관찰 코드가 물리를 바꾸지 않는지 확인했다.

기존 방식의 주요 관찰:

| seed | 닫기 직후 큐브 중심의 gripper Y | 운반 직전 gripper Y | 첫 bilateral loading 소실 |
| --- | --- | --- | --- |
| 12101 | +6.12mm | +10.20mm | 6.250초, fixed jaw 힘이 먼저 0 |
| 12107 | -8.74mm | -10.20mm | 6.264초, moving jaw 힘이 먼저 0 |
| 12109 | -9.00mm | -10.27mm | 6.570초, moving jaw 힘이 먼저 0 |

이는 gripper body 좌표의 값으로 world Y 위치와 다르다. 이후 큐브가 그리퍼 안에서 축 방향으로 크게 이동하고 바닥에 닿았다. 힘이 사라진 순간에도 일부 MuJoCo contact 항목과 음수 contact distance가 남아 있었으므로, 기하학적 contact 목록 존재와 양쪽 jaw의 실제 loading은 구분한다. 기존 TaskMonitor의 힘 기반 파지 기준은 바꾸지 않았다.

### 같은 실패 조건에서 비교한 후보

| 진단 방식 | 실패 조건 3개 중 전체 과제 성공 | 관찰 |
| --- | --- | --- |
| 기존 목표 계획 | 0/3 | 기존 실패 시각 6.322/6.330/6.632초 재현 |
| 운반 중 손목 관절 목표 고정 | 0/3 | 첫 운반 중 모두 낙하 |
| 운반 단계 시간 2배 + 목표 보간 | 0/3 | 첫 운반 중 모두 낙하 |
| 초기 grasp EEF 높이 14→12mm | 1/3 | 12101만 15.108초에 전체 과제 성공 |
| 초기 grasp EEF 높이 14→10mm | 1/3 | 12101만 15.108초에 전체 과제 성공 |

깊이 변경은 최초 grasp 목표를 계산할 때만 적용하며 높은 접근 자세·이후 운반/놓기 목표는 변경하지 않는다. 높이 12/10mm의 12101 닫기 직후 gripper Y는 각각 +3.86/+2.46mm로 줄었지만, 다른 두 seed는 약 -8.5~-9.2mm로 남았다. 위치·깊이·접촉 면적/방향이 함께 달라지므로 Y 치우침만을 유일한 원인으로 확정하지 않는다. 두 깊이 후보의 6회에서 기존 unsafe_collision flag가 켜진 physics step은 0이었다. 이것이 실물 충돌·힘 한계 검증을 대신하지 않는다.

이번 결과로 손목 목표 고정·속도 완화·단일 높이 변경을 공통 해결책으로 채택하지 않았다. 높이 변경의 1/3은 기존 실패 위치에 맞춘 개발 결과이며 독립적인 위치/회전 검증 없이 기존 전체 성공률을 8/10 등으로 다시 쓰지 않는다.

재현(출력 경로는 새 이름 사용):

```powershell
$report = "runs/checks/A_failed_contacts_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_failed_grasp_contacts.py --source-report runs/checks/A_candidate_mission_20261202_02.json --output $report
$report = "runs/checks/A_failed_depth_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_failed_grasp_contacts.py --variants deeper_grasp_2mm deeper_grasp_4mm --source-report runs/checks/A_candidate_mission_20261202_02.json --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_failed_grasp_contacts_20261202_01.json` (기존/손목 고정/저속 보간 9회), `runs/checks/A_failed_grasp_contacts_20261202_02_depth.json` (깊이 6회). 일반 Git 커밋 제외.
- 01은 깊이 옵션과 전 구간 unsafe 집계 추가 전 소스이며 해당 해시의 로컬 checkpoint를 보존했다. 02는 현재 실행 소스와 일치한다. 기존 mission 보고서의 실행 소스도 수정 전 checkpoint 및 Git commit과 구분한다.
- 전체 unittest 38개 통과. 새 검사는 관찰 코드의 물리 비변경, transport 손목 목표 고정 범위, 최초 grasp 높이만 변경하는지와 후속 목표 보존을 확인한다. `CandidateMission.wrist_goal()`은 진단용 확장 hook이며 기본 반환값은 기존 목표 그대로다.
- 다음 A 작업: 큐브 yaw와 jaw의 닫기 방향/접촉 위치 대응을 분석하고, 물체 회전에 맞춘 파지 목표 후보를 별도로 검토한다. 원본 마찰·모터 힘을 임의로 올리거나 실패 사례를 제외하지 않는다. B/C 규격 합의·실물 검증·학습 정책 성능은 미확정이다.

## 단독 검증: 이동 방향·고장 주입과 전체 과제 (2026-12-02)

후보를 기본 환경에 연결하지 않고 `scripts/check_candidate_robustness.py`, `scripts/check_candidate_mission.py`를 추가했다. B/C 합의·관측 규격 변경·실물 적용을 기다리는 동안 실행할 수 있는 시뮬레이션 검증이다.

### 이동 방향·고장 주입 32회

기존 네 공중 파지 상태에서 ±X/±Y(각 40mm), ±Z(각 15mm)를 20Hz로 1초 요청해 24회 검사했다. 추가로 각 상태에서 초기 3 step 팔 명령 지연, 초기 3 step IK 거부를 주입해 8회 검사했다. 물리 파라미터는 바꾸지 않았다.

명령 지연은 후보가 계산한 팔 명령 대신 기존 actuator target을 반환하는 **검사 전용 post-controller override**이며 실제 센서/모터 지연을 측정한 결과가 아니다. 그리퍼는 0.00rad 요청을 계속 전달했다. IK 거부는 FK 수락 검사를 강제로 실패시키며 거부 중 anchor가 바뀌지 않는지 직접 확인했다.

| 검사 | 완료 / 파지 소실 | 누적 제한 발동 step | IK 거부 step | 마지막 anchor-EEF 차이 최대 | 요청 경로 오차 최대 |
| --- | --- | --- | --- | --- | --- |
| 일반 방향 24회 | 24/24 / 0 | 0 | 0 | 1.842mm | 1.842mm |
| 지연 주입 4회 | 4/4 / 0 | 4 | 28 | 6.461mm | 32.940mm |
| 강제 거부 4회 | 4/4 / 0 | 0 | 12 | 0.381mm | 6.329mm |

전체 32회 바닥 접촉·unsafe_collision·조기 종료는 0이었다. 지연/거부 해제 후에는 모든 회에서 정상 명령 수락이 재개됐다. 그러나 지연 조건의 경로 오차가 남았으므로 원래 요청 경로를 완전히 회복했다는 뜻은 아니다. 누적 제한·IK 거부로 버린 요청은 자동 재실행하지 않는 후보 의미와 구분한다.

지연 조건의 순간 anchor-EEF 차이는 최대 약 16.000mm였고 문턱 12mm를 넘었다. 12mm는 직전 차이를 기준으로 새 증분을 멈추는 값이며 모든 순간의 최대 거리를 보장하는 hard cap이 아님을 실제 검사에서도 확인했다. 두 시작 상태는 제한 문턱이 발동했고 다른 두 상태는 IK 거부로 누적이 제한됐다. 정지/복구 설계를 실물에 적용하기 전 C와 별도 기준이 필요하다.

### 후보의 6D 행동으로 전체 과제 실행

기존 수동 진단의 oracle 목표 자세 계획을 재사용하되 **실제 로봇·큐브의 모든 물리 step은 `WorldTargetCandidate.step(action6)`으로만 실행**했다. planner의 qpos 쓰기는 별도 FK/IK 계산용 데이터에만 적용하며 실제 환경의 robot/cube qpos는 reset 뒤 직접 쓰지 않는다. 관측은 시뮬레이터 상태를 사용하고 정책 학습·실제 카메라는 사용하지 않는다.

기존 자세 계획의 목표 EEF 위치와 손목 관절을 추종하는 scripted feedback이며 그리퍼 닫기는 0.00rad, 손목 요청은 최대 ±0.05rad/step로 제한한다. 파지·lift·해제·전체 밑면의 목표 영역 포함·2초 유지·30초 마감은 후보 환경의 기존 `TaskMonitor`와 시간 처리를 사용한다. 초기 snapshot에서 시작하는 짧은 운반 시험과 달리 실제 초기 비접촉 reset부터 집기/놓기까지 수행했다.

초기 점검은 중앙 위치와 seed 12001/12002의 3회 모두 성공했다. 경과 시간은 각각 13.508/14.308/15.108초, 최종 유지는 모두 2.000초였으며 grasp/lift 이력이 확인됐다. 이는 기존 원본 관절 경로 수동 8/10 결과 및 RL 성능과 구분되는 **후보 6D scripted 진단**이다.

### 전체 과제 확대 검증 및 실패 재현

초기 3회와 별도로 중앙 위치 + 새 검증 seed 12101~12109의 10회를 실행했다. **7/10 scripted 성공**이며 성공 회는 모두 파지/lift 이력·완전 해제·목표 내부 밑면·2초 유지·30초 마감을 충족했다. 최종 제출용 seed 0~9는 사용하지 않았다. 초기 3회와 확대 10회의 중앙 위치가 중복되므로 합쳐서 독립적인 13회 성공률로 계산하지 않는다.

| 실패 seed | 초기 [X, Y, yaw] (m/rad) | 종료 시각 | 실패 단계 | 단계 마지막 EEF 목표 오차 |
| --- | --- | --- | --- | --- |
| 12101 | [0.270576, -0.057186, 0.362596] | 6.322초 | transport_1 | 0.195mm |
| 12107 | [0.299665, 0.036676, 1.016446] | 6.330초 | transport_1 | 0.237mm |
| 12109 | [0.278545, 0.025445, 2.610392] | 6.632초 | transport_1 | 0.193mm |

실패 3회 모두 grasp/lift 이력이 있었고 첫 운반 단계에서 jaw 접촉이 사라진 뒤 `dropped_outside_goal`로 종료됐다. 해당 회의 IK 거부·누적 제한 발동은 0이었다. 작은 EEF 위치 오차를 파지 안정성의 충분 조건으로 볼 수 없다. 자세 변화·접촉 방향·물체의 손 안 상대 위치에 대한 추가 확인이 필요하며 위치 오차만을 원인으로 확정하지 않는다.

실패한 같은 3개 조건에 한해 목표 XYZ와 손목을 단계 시간의 70% 동안 보간하는 `--smooth-waypoints`를 추가해 재현했다. 결과는 0/3 성공이며 세 회 모두 첫 운반 단계에서 다시 낙하했다. 이는 실패 위치를 사용한 개발 재현이며 새 holdout 평가가 아니다. 급격한 목표 변경을 완화하는 것만으로 해결되지 않았고 기본 방식은 변경하지 않았다.

재현 예(각 출력은 새 이름 사용):

```powershell
.\.venv\Scripts\python.exe scripts/check_candidate_mission.py --smooth-waypoints --replay-failures runs/checks/A_candidate_mission_20261202_02.json --output runs/checks/A_candidate_failed_replay_NEW.json
```

실패 위치를 기존 수동 관절 경로 제어(`scripts/test_pick_place.py`의 `run_trial`)로도 대조했다. seed 12101은 `transport_3`, 12107/12109는 `tighten_in_air`에서 파지를 잃어 모두 실패했다. 후보만의 문제라고 단정할 근거는 없으며 이 위치·회전에서 기존 파지/운반 계획도 안정적이지 않았다. 다만 기존 제어는 관절 경로·그리퍼 닫기 순서가 후보와 달라 단일 요인을 분리한 인과 검사는 아니다.

이 결과의 7/10은 oracle 목표 계획을 이용한 시뮬레이션 후보 진단이며 RL 성공률도 실물 성공률도 아니다. 문서에 전체 과제를 실행했다고 해서 모든 조건의 검증이 통과한 것으로 해석하지 않는다. 아직 기본 환경 채택 조건은 미충족이다.

### 실행과 남은 범위

```powershell
$report = "runs/checks/A_candidate_robustness_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_candidate_robustness.py --output $report
$report = "runs/checks/A_candidate_mission_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_candidate_mission.py --episodes 10 --seed-start 12100 --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_candidate_robustness_20261202_01.json`, `runs/checks/A_candidate_mission_20261202_01.json` (초기 3회), `runs/checks/A_candidate_mission_20261202_02.json` (확대 10회), `runs/checks/A_candidate_mission_20261202_03_replay.json` (실패 조건 보간 재현). 일반 Git 커밋 제외.
- mission 01/02는 보간 옵션 추가 전 실행 소스이며 해시가 일치하는 로컬 checkpoint를 보존했다. 03은 현재 실행 소스와 일치한다. 기존 결과 파일을 덮어쓰지 않았다.
- 기존 수동 경로 대조는 `runs/checks/A_candidate_mission_20261202_04_reference.json`에 같은 실패 seed·위치·원본 소스 해시와 함께 보존했다. 앞선 결과와 혼합해 성공률을 다시 계산하지 않는다.
- 전체 unittest 36개 통과. 추가 검사는 강제 거부 중 anchor 보존과 해제 후 수락 재개, 전체 과제 adapter가 후보 step을 사용하고 동일한 monitor를 공유하는지 확인한다.
- 본 검사는 실제 카메라 입력·실물 실행·학습 정책 성능·접촉 경로 전체의 일반적 안정성을 보증하지 않는다. 기본 환경 채택과 anchor 관측/정책 호환·재학습은 B/C 확인 전이다.
- 다음 단독 A 작업: 실패한 3개 위치·회전의 파지 상대 위치/접촉 방향과 첫 운반 자세를 분리 측정해 원인별 후보를 검토한다. 위치 목표 오차가 작은데도 낙하한 사실과 기존 수동 경로에서도 실패한 사실을 함께 사용하며, 보간만으로 개선됐다고 보고하지 않는다.

## World 목표 누적 제어 후보 비교 (2026-12-02)

후보 `edl_advanced/target_candidate.py`의 `WorldTargetCandidate`, 진단 `scripts/check_target_accumulation.py`를 추가했다. 이유는 기존 방식의 작은 step 추종 오차가 반복되며 요청 world 경로와 실제 경로의 차이가 누적됐기 때문이다. 기존 v2·bounded·기본 설정·원본 물리·학습/평가 진입점은 보존했다.

### 후보의 의미와 상태 처리

- XYZ 요청을 매번 측정 EEF가 아니라 **이전에 수락한 world 목표**에 더한다. 손목 요청은 기존 방식처럼 측정 관절 기준이며, 그리퍼는 기존 절대 목표 의미를 유지한다.
- bounded 후보의 관절 범위·step 한계·최종 명령 FK 검사를 유지한다. 1/2·1/4·1/8로 축소해 수락하면 실제로 수락한 목표만 저장하며, 거부한 전체 요청은 누적하지 않는다.
- 명령 미리보기 `_command()`는 저장 목표를 전진시키지 않는다. 정상 `step()`이 완료된 뒤에만 pending 목표를 반영한다. reset은 이전 목표를 지운다.
- 직전 저장 목표와 측정 EEF 차이가 12mm보다 크면 새 XYZ 증분을 잠시 받지 않고 기존 목표를 향한 제한된 IK를 검토한다. 이 값은 후보의 누적 제한 문턱이며 모든 순간의 거리/충돌을 보장하는 hard limit이 아니다.
- 별도 규격 서명 `bounded_world_target_candidate_v1`을 사용하며 기존 정책 서명은 거부한다. **내부 저장 목표는 현재 26D 관측에 들어 있지 않다.** 채택 전 B/C와 관측/제어 상태 및 재학습 영향을 검토해야 하며 같은 26D/6D라는 이유로 기존 정책과 호환된다고 판단하지 않는다.

### 같은 운반 동작에서 측정한 결과

기존 4개 공중 파지 상태, 그리퍼 0.00rad, 손목 고정/왕복, 기존 v2/bounded/누적 후보를 비교해 전체 24회 검사했다. 앞선 운반 harness를 그대로 사용한다: 0.25초 고정 팔 닫기 → 1초 정상 IK 이동(X +40/Y -20/Z 0mm) → 1.75초 마지막 관절 목표 고정. 후보 anchor는 닫기 종료 후 첫 이동 명령에서 초기화하며 이동 중에만 누적한다.

아래는 각 행의 4개 시작 상태 중 최대값이다. 경로 오차는 시작 world 위치에 전체 요청 XYZ를 누적한 기준과 실제 EEF 차이다.

| 제어 | 손목 | 최대 경로 오차 | 마지막 경로 오차 | 3초 완료 / 파지 소실 |
| --- | --- | --- | --- | --- |
| 기존 v2 | 고정 | 7.114mm | 7.105mm | 4/4 / 0/4 |
| bounded | 고정 | 7.114mm | 7.105mm | 4/4 / 0/4 |
| 목표 누적 후보 | 고정 | 2.073mm | 2.072mm | 4/4 / 0/4 |
| 기존 v2 | 왕복 | 11.386mm | 11.386mm | 4/4 / 0/4 |
| bounded | 왕복 | 11.382mm | 11.382mm | 4/4 / 0/4 |
| 목표 누적 후보 | 왕복 | 5.009mm | 0.420mm | 4/4 / 0/4 |

후보의 step 말단 명령 FK 추종 오차 최대는 손목 고정 0.391mm, 왕복 5.011mm였다. 최종 경로 오차가 작아도 중간 순간 오차가 사라진 것은 아니다. 손목 고정 일부 상태에는 약 2.07mm의 잔여 오차가 있어 정확한 전체 경로 수행을 보장하지 않는다. 손목 왕복 후보의 EEF 최종 이동은 X 약 +39.90mm/Y -20.01~-19.99mm/Z -0.41~-0.25mm였다.

전체 24회 모두 3초 완료, 파지 소실·바닥 접촉·unsafe_collision·IK 거부 0이었다. 후보의 XYZ 누적 제한 문턱은 실제 8회에서 발동하지 않았다. 따라서 큰 추종 지연에서의 제한 효과는 이번 물리 실행으로 검증하지 않았으며, 강제 지연 상태의 unit 검사와 구분한다. 네 물리 상태의 단기 이동 비교이지 전체 집기·놓기·해제·2초 유지 또는 RL 성공률이 아니다.

재현(새 출력 이름 사용):

```powershell
$report = "runs/checks/A_target_accumulation_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_target_accumulation.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_target_accumulation_20261202_01.json` (일반 커밋 제외). 24회 결과와 실행 소스 해시 일치 확인.
- 전체 unittest 34개 통과. 추가 검사는 미리보기 중복 누적 방지·step 후 반영·reset, 거부 시 목표 보존·추종 차이 문턱에서 새 XYZ 누적 중지, 기존 정책 서명 거부를 확인한다.
- B 확인 요청: 내부 anchor 상태를 관측에 포함하거나 정책/제어 경계를 재설계할지, 새 환경 버전·재학습·비교 조건을 어떻게 둘지 검토 필요. 현재 미확정이며 기본 train/evaluate에 후보를 연결하지 않았다.
- C 확인 요청: 저장 목표·측정 위치의 차이 처리, 실제 IK/관절 제한·지연·정지·관측 누락 시 anchor 초기화 규칙 검토 필요. 실물 검증 전이다.
- 다음 A 작업: 다양한 이동 방향·크기·시작 자세와 큰 추종 지연/IK 거부 후 회복에서 누적 목표가 안정적으로 제한되는지 검사한다. 전체 과제 검증과 B/C 규격 검토 전에는 기본 환경으로 채택하지 않는다.

## 그리퍼 0.00rad 유지 상태의 운반 비교 (2026-12-02)

`scripts/check_gripper_transport.py`를 추가했다. 기존 네 공중 파지 상태에서 그리퍼 0.08/0.00rad, 손목 고정/왕복, v2/bounded를 조합해 32회 검사했다. 기존 기본 환경·설정·물리는 변경하지 않았으며 진단 전용 규격 서명을 사용한다.

각 회는 20Hz로 다음 세 단계를 실행했다.

1. 0.25초: 시작 전 팔·손목 목표를 고정한 채 지정 그리퍼 목표로 닫기.
2. 1.00초: 정상 환경의 IK/제한 처리를 사용해 X +40mm, Y -20mm, Z 0 이동 요청. 손목 왕복 조건은 flex +0.05rad/step 5회, -0.05rad/step 5회 후 0 요청.
3. 1.75초: 이동 마지막 관절 목표를 고정하며 그리퍼 목표 유지.

아래는 기존 v2의 4개 시작 상태별 결과다. bounded도 완료·파지 소실·낙하·바닥 접촉 수가 같았고 오차 수치는 유사했다. 실제 IK 경로는 이동 단계에서만 사용하며, 닫기/최종 유지는 진단용 고정 관절 목표다.

| 그리퍼 목표 | 손목 | 3초 완료 | 파지 소실 / 낙하 | 최대 step 말단 추종 오차 | 최대 누적 경로 오차 |
| --- | --- | --- | --- | --- | --- |
| 0.08rad | 고정 | 0/4 | 4/4 / 4/4 | 0.383mm | 7.127mm |
| 0.08rad | 왕복 | 0/4 | 4/4 / 4/4 | 5.569mm | 11.306mm |
| 0.00rad | 고정 | 4/4 | 0/4 / 0/4 | 0.381mm | 7.114mm |
| 0.00rad | 왕복 | 4/4 | 0/4 / 0/4 | 5.572mm | 11.386mm |

0.00rad는 두 제어기 각각 8/8회 완료, 양쪽 jaw 접촉 유지, 바닥 접촉 0이었다. 0.08rad는 각각 8/8회 `dropped_outside_goal`로 종료되고 바닥 접촉이 있었다. 전체 32회에서 unsafe_collision과 IK 거부는 모두 0이었다. 두 번째 제어기 결과를 독립적인 무작위 검증 표본으로 간주하지 않는다.

step 말단 추종 오차는 그 step의 명령 FK와 실제 EEF 차이이며, 누적 경로 오차는 시작 world 위치에 요청 XYZ를 누적한 기준과 실제 EEF 차이다. 작은 step 오차와 IK 수락만으로 전체 경로 정확성을 보장하지 못한다. 0.00rad/손목 고정의 EEF 최종 이동은 X 약 +36.73~37.04mm, Y -19.48~-19.10mm, Z -6.40~-4.11mm로 요청과 차이가 남았다.

0.00rad 조건의 EEF 기준 큐브 상대 위치 변화 최대는 손목 고정 약 5.54mm, 왕복 약 5.15mm였다. 닫는 과정의 자리 이동과 EEF 회전도 포함하므로 전부 미끄러짐이라고 단정하지 않는다. 본 시험은 이미 잡은 상태부터의 짧은 이동이며 새로 집기·목표 영역 놓기·완전 해제·2초 유지까지의 성공 또는 RL 결과가 아니다.

재현(새 출력 이름 사용):

```powershell
$report = "runs/checks/A_gripper_transport_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_gripper_transport.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_gripper_transport_20261202_01.json` (일반 커밋 제외). 실행 소스 해시 일치, 네 시작 상태 준비 완료 확인.
- 전체 unittest 32개 통과. 새 검사는 닫기/정상 이동/고정 유지 단계 전환, 누적 world 기준, 마지막 관절 목표 유지, 매 물리 step의 힘 기록과 원본 snapshot 보존을 확인한다. starter 327개 파일 SHA256 일치.
- B 전달: 0.00rad는 현재 행동 범위 안의 요청이며 grasp/transport 단계에서의 짧은 물리 진단 결과다. 정책이 해당 요청을 선택하는지, 이동·놓기까지 성공하는지는 평가가 필요하다.
- C 전달: 0.00rad·접촉 힘·이동 결과는 시뮬레이션 값이다. 실물 기준 방향·범위·허용 속도·정지·관측 누락 처리는 미확정이다.
- 다음 A 작업: 측정 EEF에 매 step 이동 요청을 더하는 방식과 이전에 수락한 world 목표를 누적하는 별도 제어 후보를 비교해 누적 경로 오차를 줄일 수 있는지 검토한다. 기본 제어 변경·정책 호환/재학습은 B/C 확인 전이며 기존 실험을 보존한다.

## 그리퍼 0.08/0.00rad 파지 유지 비교 (2026-12-02)

`scripts/check_gripper_hold.py`를 추가했다. 같은 공중 파지 상태에서 팔·손목의 기존 관절 목표를 고정하고 그리퍼의 절대 목표만 0.08rad 또는 0.00rad로 바꿨다. 물리 파라미터·기본 환경·학습/평가 진입점은 변경하지 않았다.

- 시작 조건: 중앙 및 `(0.320, 0.045, -0.7)` 큐브의 `hold_lift`, `transport_4`, 총 4개 물리 상태. 각 상태에서 두 그리퍼 목표를 기존 v2/bounded 진단 클래스에 적용해 전체 16회 검사했다.
- 매 회 최대 60 step(3초), 실패 조건이면 즉시 종료했다. 팔·손목은 고정 목표 진단 경로를 사용하므로 이 시험에서 v2/bounded IK의 성능을 비교한 것은 아니다. 두 클래스의 결과는 같았다.
- jaw별 normal force, 접촉 소실·바닥 접촉·unsafe_collision·clearance를 매 물리 step 기록했다. EEF·큐브 이동은 20Hz로 기록했다.

아래는 각 진단 클래스의 4개 시작 상태 기준이다.

| 그리퍼 목표 | 3초 완료 | 파지 소실 / 낙하 종료 | 큐브 최대 이동 | EEF 최대 이동 |
| --- | --- | --- | --- | --- |
| 0.08rad | 0/4 | 4/4 / 4/4 | 37.755mm | 0.0137mm |
| 0.00rad | 4/4 | 0/4 / 0/4 | 4.871mm | 0.00276mm |

0.08rad 조건은 시작 후 약 1.288~2.242초에 `dropped_outside_goal`로 종료됐다. 0.00rad는 모든 상태에서 양쪽 jaw 접촉을 유지하며 3초를 완료했고 바닥 접촉도 없었다. 모든 조건에서 unsafe_collision은 0이었다. 큐브 이동에는 닫는 과정의 자리 이동도 포함되며 전부 미끄러짐으로 해석하지 않는다.

접촉 힘은 실패 회와 완료 회의 길이 차이를 피하기 위해 모든 회가 존재하는 **0.25~1.00초 동일 구간**에서 원본 force trace로 다시 계산했다. 아래 범위는 4개 상태의 jaw별 구간 평균 최솟값~최댓값이며 순간 peak와 다르다.

| 그리퍼 목표 | fixed jaw 평균 normal force | moving jaw 평균 normal force |
| --- | --- | --- |
| 0.08rad | 1.924~2.385N | 1.895~2.376N |
| 0.00rad | 7.869~9.224N | 7.919~9.066N |

전체 기록의 순간 force peak는 0.00rad에서 최대 약 16.49N이었다. 이 값들은 원본 시뮬레이터의 접촉 normal force이며 실제 장비에서 측정·검증한 힘이 아니다. JSON의 `mean_*_after_025s_n` 필드는 0.25초부터 각 회의 실제 종료까지의 평균이므로 위 동일 구간 통계와 구분한다.

이번 고정 팔·손목/4개 상태/3초 조건에서는 닫기 목표 변경이 접촉 힘 증가 및 낙하 방지와 함께 관찰됐다. 전체 운반·놓기 성공, 실제 로봇 적용, RL 성능 개선을 확인한 결과는 아니다. 0.08rad가 모든 자세에서 실패하거나 0.00rad가 항상 충분하다는 일반화도 하지 않는다.

재현(매번 새 출력 이름 사용):

```powershell
$report = "runs/checks/A_gripper_hold_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_gripper_hold.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_gripper_hold_20261202_01.json` (일반 커밋 제외). 실행 소스 해시 일치 확인.
- 전체 unittest 31개 통과. 추가 검사는 그리퍼 목표만 바뀌고 팔·손목 목표는 고정되는지, 힘 trace가 모든 물리 step에 존재하는지, 원본 snapshot 보존과 잘못된 목표 거부를 확인한다.
- B 전달: 현재 행동 변환에서 그리퍼 0.08rad는 action[5] 약 -0.600, 0.00rad는 약 -0.846이다. 이는 기존 행동 범위 안의 다른 명령이며 관측/행동 차원·기본 규격은 바꾸지 않았다. 정책이 이런 동작을 학습했는지는 별도 평가가 필요하다.
- C 전달: 위 값은 시뮬레이션 각도/힘이며 실제 닫기 방향·변환·한계·접촉 힘은 아직 미확정이다.
- 다음 A 작업: 그리퍼 0.00rad 파지를 유지하면서 이동을 적용해, 정지 유지에서의 개선이 운반 중에도 유지되는지 별도 진단한다. 기본 제어 채택이나 재학습 계획은 이번 결과만으로 확정하지 않는다.

## 정지 입력에서 목표 유지 방식 비교 (2026-12-02)

`scripts/check_hold_drift.py`를 추가했다. 중앙 및 `(0.320, 0.045, -0.7)` 큐브의 `hold_lift`, `transport_4` 물리 상태 4개에서 기존 v2/bounded 각각 세 가지 정지 제어를 비교했다. 매 회 최대 60 step(3초), 종료 조건 발생 시 즉시 중단한다. 기본 환경·설정·원본 물리·학습 코드는 변경하지 않았다.

| 정지 방식 | 팔·손목 목표 |
| --- | --- |
| measured_zero | 매 step 측정 자세를 기준으로 기존 0 행동 처리 |
| latch_measured | 시작 시 측정 관절 자세를 한 번 저장하고 고정 |
| previous_target | 시작 전에 사용하던 관절 제어 목표를 그대로 유지 |

고정 목표 방식은 진단 전용이며 팔·손목의 0 이외 행동을 거부한다. 모드별 규격 서명을 분리했으며 일반 학습/평가 경로에는 연결하지 않았다. grasp/lift 이력은 시작 상태로 재구성했으므로 전체 과제의 성능 평가는 아니다. 접촉·바닥·unsafe_collision은 매 물리 step 관찰했다.

첫 비교는 **세 방식 모두 그리퍼의 시작 측정 각도를 같은 절대 목표로 사용**했다. 전체 24회이며 기존 v2와 bounded의 측정 결과는 같았다. 아래는 제어기별 4회 기준, 시작부터 종료 또는 3초까지의 최대 이동이다.

| 팔·손목 방식 | EEF 최대 이동 | 큐브 최대 이동 | 파지 소실 / 낙하 종료 |
| --- | --- | --- | --- |
| measured_zero | 16.899mm | 32.643mm | 2/4 / 2/4 |
| latch_measured | 0.331mm | 31.878mm | 2/4 / 2/4 |
| previous_target | 0.00956mm | 31.579mm | 2/4 / 2/4 |

관절 목표를 고정하면 반복 정지 입력에서 EEF가 내려가는 현상이 크게 줄었다. 그러나 모든 방식에서 `hold_lift`의 두 시작 상태는 큐브를 놓쳐 `dropped_outside_goal`로 종료됐다. `transport_4`의 두 상태만 모든 방식에서 3초를 완료했다. 따라서 EEF 위치 유지 개선을 파지 유지 성공으로 해석하지 않는다. 2초/3초 시점의 최대치에는 이미 종료된 회가 포함되지 않으므로 시점별 비교의 표본 수도 구분한다.

### 그리퍼 목표 출처 추가 대조

그리퍼만 시작 전 제어 목표를 유지하는 조건으로 같은 24회를 추가 실행했다. 기존 v2와 bounded의 결과는 같았다.

| 팔·손목 방식 | EEF 최대 이동 | 큐브 최대 이동 | 파지 소실 / 낙하 종료 |
| --- | --- | --- | --- |
| measured_zero | 16.920mm | 32.501mm | 2/4 / 2/4 |
| latch_measured | 0.331mm | 31.852mm | 2/4 / 2/4 |
| previous_target | 0.00971mm | 33.114mm | 2/4 / 2/4 |

그리퍼를 측정 각도에서 기존 제어 목표로 되돌리는 것만으로 낙하가 해결되지 않았다. 시작 상태의 측정 그리퍼/기존 목표는 `hold_lift`에서 약 0.0802/0.0800rad, `transport_4`에서 약 0.0005~0.0007/0rad였다. 두 그리퍼 출처의 차이는 작았다. 기존 목표 유지와 더 강하게 닫는 요청은 다른 비교다.

총 48회에서 팔 목표 고정의 EEF 위치 유지 효과는 일관됐지만 파지 안정성 개선은 확인하지 못했다. 낙하는 항상 `hold_lift` 두 상태에서 발생했고 `transport_4` 두 상태는 3초를 완료했다. 모든 회에서 unsafe_collision은 0이었다. 자세·물체 접촉 상태도 다르므로 그리퍼 각도 차이만을 낙하 원인으로 확정하지 않는다.

- 로컬 결과: `runs/checks/A_hold_drift_20261202_01.json` (측정 그리퍼 목표), `runs/checks/A_hold_drift_20261202_02.json` (기존 그리퍼 목표). 일반 Git 커밋 제외.
- 01 결과의 실행 소스는 그리퍼 출처 옵션 추가 전 버전이며 원본 소스 해시를 보존한 로컬 checkpoint로 확인했다. 02 결과는 현재 실행 소스 해시와 일치한다. 두 결과를 덮어쓰지 않았다.
- 전체 unittest 30개 통과. 추가 검사는 두 고정 방식이 서로 다른 시작 목표를 정확히 유지하는지, 움직임 요청을 거부하는지, 규격 서명이 다른지, 그리퍼 출처 선택과 원본 snapshot 보존을 확인한다. starter 327개 파일 SHA256 일치.
- 다음 A 작업: 같은 `hold_lift` 상태에서 팔의 기존 목표를 고정한 채 그리퍼 닫기 목표 0.08rad와 0.00rad를 비교해 파지 유지·바닥 접촉·접촉 힘을 분리 측정한다. 기본 환경 채택·기존 정책 호환·실물 적용은 미확정이며 B/C 확인 전이다.

재현(출력 경로는 매번 새로 지정):

```powershell
$report = "runs/checks/A_hold_drift_measured_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_hold_drift.py --gripper-target measured --output $report
$report = "runs/checks/A_hold_drift_previous_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_hold_drift.py --gripper-target previous_target --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 20Hz 연속 손목·이동 비교 (2026-12-02)

`scripts/check_wrist_rollout.py`를 추가했다. 기존 v2와 bounded 후보에 대해 손목 한계 ±0.10/±0.05rad를 **각 환경 인스턴스의 설정만 바꿔** 비교했다. 기본 설정·학습/평가 진입점·원본 물리는 변경하지 않았다. 한계별 인터페이스 서명은 서로 다르므로 기존 정책을 같은 환경으로 간주하지 않는다.

- 큐브 시작 조건은 중앙 및 `(0.320, 0.045, -0.7)`이며 기존 수동 준비 동작의 `hold_lift`, `transport_4`에서 복사한 4개 공중 파지 상태를 사용했다.
- 각 상태에서 정지, flex 왕복, roll 왕복, XY 이동+flex 왕복, 물리적 손목 요청 일치 대조군의 5개 동작을 수행했다. 조건별 20회, 전체 80회이며 각 회는 최대 20 step(1초)이다.
- 왕복은 +1 입력 5 step → -1 입력 5 step → 0 입력 10 step이다. 이동 동작은 X +0.25/Y -0.125 입력을 계속 주므로 전체 이동 요청은 +40/-20mm다.
- 기본 비교는 같은 정규화 입력을 사용하므로 한계가 작으면 손목 회전 속도/회전량도 작다. 대조군은 ±0.10 설정에 ±0.5 입력, ±0.05 설정에 ±1 입력으로 같은 ±0.05rad 요청을 줬다. 대조군 EEF 경로는 두 한계에서 동일했다. 동일 회전 속도에서 새 알고리즘이 우수하다는 결론은 아니다.
- 매 물리 step에서 jaw 접촉·바닥 접촉·unsafe_collision·최소 clearance를 관찰했다. 파지/lift 이력은 시작 상태의 접촉·clearance로 재구성했으며 원래 과제 이력 전체를 복구한 평가는 아니다.

| 조건 | 파지 접촉 소실 | 낙하 종료 | 바닥 접촉 관찰 | 최대 step 말단 추종 오차 |
| --- | --- | --- | --- | --- |
| 기존 v2, ±0.10rad | 2/20 | 2/20 | 4/20 | 16.644mm |
| 기존 v2, ±0.05rad | 0/20 | 0/20 | 0/20 | 5.948mm |
| bounded, ±0.10rad | 2/20 | 2/20 | 2/20 | 16.644mm |
| bounded, ±0.05rad | 0/20 | 0/20 | 0/20 | 5.948mm |

낙하 종료는 `dropped_outside_goal`이며 해당 회는 종료 시점에서 멈췄다. 기존 v2와 bounded의 ±0.10rad 조건은 각각 총 398 step, ±0.05rad는 각각 400 step이었다. 모든 조건에서 unsafe_collision은 0이었다. 바닥 접촉 수와 낙하 종료 수는 정의가 달라 같은 값일 필요가 없다.

기존 v2의 고정 world 기준 경로 대비 누적 오차(각 동작의 4개 시작 상태 중 최대):

| 동작 | ±0.10rad | ±0.05rad |
| --- | --- | --- |
| 정지 | 5.645mm | 5.645mm |
| flex 왕복 | 32.662mm | 5.843mm |
| XY 이동+flex | 53.069mm | 11.355mm |

경로 기준은 시작 EEF 좌표에 요청 XYZ 이동을 누적해 계산했다. IK 축소/관절 제한/동적 추종을 포함한 전체 차이이며 solver 수락 오차를 뜻하지 않는다. 두 설정의 회전 속도가 달라 이 수치를 그대로 공정한 정책 성능 비교로 쓰지 않는다.

정지에서도 매 step 끝의 명령 추종 오차는 최대 약 0.288mm지만 1초 뒤 시작 위치와 차이는 최대 5.645mm였다. 해당 경우 EEF Z 변화는 약 -5.34mm였으며, 관찰된 반복 drift는 측정 자세에 목표를 재설정하는 제어와 부하 추종 오차의 누적 가능성을 추가 점검할 근거다. 그 메커니즘의 단독 원인 확정은 아니다. 손목 한계를 줄이는 것만으로 고정 위치 유지 문제가 해결되지는 않았다.

재현(새 결과 경로 사용):

```powershell
$report = "runs/checks/A_wrist_rollout_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_wrist_rollout.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_wrist_rollout_20261202_01.json` (일반 커밋 제외).
- 전체 unittest 29개 통과. 새 검사는 한계별 규격 서명이 다른지, 물리적 요청이 같은 대조군의 최종 상태가 같은지, 20 step이 1초인지와 원본 snapshot 보존을 확인한다.
- ±0.05rad는 별도 검증 후보로 유지한다. 기본 채택·실물 적용·정책 재학습은 미확정이며 B/C 확인이 필요하다. 80회는 정해진 단기 동작 검사이며 RL 성공률·전체 pick-and-place 성공률이 아니다.
- 다음 A 작업: 정지 입력에서 매번 측정 자세로 목표를 재설정하는 경우와 이전 관절 목표를 유지하는 경우의 누적 drift를 분리 비교한다. 기존 환경·학습 결과는 보존한다.

## 손목 추종 지연 분리 측정 (2026-12-02)

`scripts/check_wrist_tracking.py`를 추가했다. 중앙 및 `(0.320, 0.045, -0.7)` 큐브에서 기존 수동 동작으로 만든 `close`, `hold_lift`, `transport_4` 상태를 사용했다. 제어기별 84회, 총 168회 독립 검사다. 기존 v2/후보·물리·기본 설정은 변경하지 않았다.

- 첫 0.05초는 기존 `env.step()` 그대로 실행하고 이후에는 **동일한 관절 목표를 고정**하여 0.10/0.25/0.50초 시점을 측정했다. 같은 손목 행동을 반복하거나 매번 측정 자세에 0 행동을 적용한 시험이 아니다.
- 손목 flex/roll을 각각 0, ±0.025, ±0.05, ±0.10rad 요청했다. 그리퍼는 시작 시 측정 각도를 목표로 유지했다.
- 아래 값은 각 크기의 모든 자세·방향·손목 축에서 관찰한 최대치다. 기본/후보 결과는 표시한 정밀도에서 동일하다.

| 손목 요청 크기 | 0.05초 뒤 최대 추종 오차 | 0.25초 뒤 최대 추종 오차 |
| --- | --- | --- |
| 0rad | 0.288mm | 0.319mm |
| ±0.025rad | 0.310mm | 0.320mm |
| ±0.05rad | 0.678mm | 0.323mm |
| ±0.10rad | 16.644mm | 0.349mm |

기존 최악 사례인 두 번째 큐브 위치 `transport_4`, flex +0.10rad의 기존 v2 결과:

| 목표 고정 후 경과 | 실제 EEF와 명령 FK 사이 오차 |
| --- | --- |
| 0.05초 | 16.644mm |
| 0.10초 | 5.206mm |
| 0.25초 | 0.279mm |
| 0.50초 | 0.317mm |

이 사례에서 손목 +0.10rad를 보상하는 IK 명령은 shoulder_lift 약 +0.097rad, elbow_flex -0.180rad를 요청했다. 0.05초 뒤 elbow_flex는 목표 대비 약 +0.0725rad 차이가 남았다. 시작 시 기존 목표 추종 오차는 약 0.319mm였다. 따라서 이 사례의 큰 순간 오차에는 보상 관절의 물리 추종 지연이 포함되며, 목표 FK 정확도만으로 해결되지 않는다. 모터 힘 제한·접촉·관성의 기여도는 각각 분리하지 않았으므로 특정 요인을 단독 원인으로 확정하지 않는다.

168회 모두 시작 시 양쪽 jaw 접촉이 있었고, 0.05초 시점 및 이후 매 물리 step에서 접촉 소실/unsafe_collision은 관찰되지 않았다. 첫 0.05초 내부의 순간 소실은 검사하지 않았다. 0.5초 목표 고정은 반복되는 20Hz 정책 제어와 다르며 실제 장비·학습 성능 결과가 아니다.

재현(출력 경로는 매번 새 이름 사용):

```powershell
$report = "runs/checks/A_wrist_tracking_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_wrist_tracking.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_wrist_tracking_20261202_01.json` (일반 커밋 제외).
- 전체 unittest 28개 통과. 새 검사는 첫 step 이후 목표를 재계산하지 않고 고정하는지, 복사 원본을 보존하는지 확인한다.
- 다음 A 작업: 20Hz 연속 행동에서 기본 손목 한계와 더 작은 한계의 별도 후보를 비교해 누적 오차·접촉·운반 경로를 검토한다. 이번 결과만으로 기본 손목 한계나 제어 주기를 바꾸지 않는다.
- B 확인 필요: 손목 한계 변경 후보의 환경 서명·재학습 및 공정한 비교 조건. C 확인 필요: 실제 관절 추종 시간·제어 주기·허용 한계. 현재 모두 확인 요청이며 팀 합의로 간주하지 않는다.

## 추가 점검 — 다양한 자세·접촉 상태 (2026-12-02)

`scripts/check_control_sweep.py`로 기존 수동 동작 중 물리 상태를 복사해 제어기별로 독립적인 1 step(0.05초) 검사를 수행했다. 기존 v2/후보 제어와 기본 학습 환경은 변경하지 않았다. 후보의 전체 pick-and-place 성공률이나 학습 정책 평가가 아니다.

- 큐브 시작 위치·yaw(m/rad): `(0.300, 0, 0)`, `(0.280, -0.045, 0.7)`, `(0.320, 0.045, -0.7)`.
- 준비 동작에서 각각 16/6/16단계, 총 38개 물리 상태 확보. 두 번째 조건은 `tighten_in_air`에서 파지를 잃어 준비가 중단됐다. 이후 단계는 검사하지 않았다.
- 각 상태에서 XYZ/손목 각 ±방향 10개, 그리퍼 열기/닫기 2개, 혼합 행동 2개 검사. XYZ/손목 검사에서는 측정된 그리퍼 각도를 목표로 유지했다.

| 측정값 | 기존 v2 | 후보 |
| --- | --- | --- |
| 독립적인 1 step 검사 / 수락 | 532 / 532 | 532 / 532 (모두 축소 비율 1.0) |
| 명령 관절 범위 / 팔 변화량 제한 위반 | 0 / 0 | 0 / 0 |
| 전체 요청점 대비 명령 FK 오차 최대 | 0.1457mm | 0.1455mm |
| 수락 목표 대비 FK 허용오차 위반 | 해당 목표 기록 없음 | 0 |
| 0.05초 뒤 실제 EEF와 명령 FK 사이 오차 최대 | 16.6436mm | 16.6437mm |
| 시작 시 양쪽 jaw 접촉이 있던 검사 | 350 | 350 |
| 1 step 뒤 양쪽 jaw 접촉 소실 | 44 | 44 |
| 마지막 시점 unsafe_collision / 비유한 관측·보상 | 0 / 0 | 0 / 0 |

접촉 소실은 모두 열기 행동이었다(`gripper_+1` 25건, `mixed_open` 19건). 유지/닫기 행동에서 소실은 관찰되지 않았지만 장기 파지 보장은 아니다. 추종 오차 최대는 세 번째 위치의 `transport_4` 상태에서 손목 flex +0.10rad 요청 시 발생했다. 명령 FK 정확도와 물리 추종 정확도는 별개이며, 이번 조건에서 후보의 추종 개선 근거는 없다. 초기 자세의 제한 후 FK 문제와 구분한다. JSON의 기존 v2 `accepted_target_fk_violations=0`은 대상 목표가 기록되지 않아 집계 대상이 없는 값이며 검증 통과를 뜻하지 않는다.

재현(저장소 루트 PowerShell, 새 출력 이름 사용):

```powershell
$report = "runs/checks/A_control_sweep_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_control_sweep.py --output $report
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 로컬 결과: `runs/checks/A_control_sweep_20261202_01.json` (일반 Git 커밋 제외). 실행 소스 해시 일치 확인.
- unittest 전체 27개 통과. 추가 검사는 동일 상태 재실행의 결과 일치와 원본 snapshot 보존을 확인한다.
- manifest의 starter 파일 327개 SHA256 일치.
- 다음 A 작업: 파지 중 손목 행동의 물리 추종 지연·간섭을 연속 동작에서 분리 측정. 후보 채택/B 재학습/C 제어 규격은 미확정.
- 공유 이력: 점검 당시 세션의 `.git` 쓰기 제한으로 Git 작업이 막혔으며 이후 결과가 `5a43c27`로 역할 브랜치에 게시된 것을 GitHub에서 확인했다. 이번 협업 방식 변경과 함께 해당 검증 commit을 main에 반영한다.

## 현재 규격 — 코드 확인됨, 실제 연결은 검토 요청

| 항목 | 현재 내용 | 근거/확인 범위 |
| --- | --- | --- |
| 환경 | advanced_state26_action6_v2 | edl_advanced/env.py, 기존 학습 기준 |
| 관절 순서 | shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper | 시뮬레이션 코드, 실물 방향/순서는 C 확인 |
| 좌표/단위 | base_link / m / rad | 현재 모델의 baseframe은 원점·단위회전, 실제 보정 미확정 |
| 입력 | float32 26개, 정규화 [-1,1] | observation.py, 정확한 시뮬레이터 큐브 상태 사용 |
| 출력 | XYZ 이동 요청 3개 + 손목 증분 2개 + 그리퍼 절대 목표 1개 | 관절 목표 배열과 다름 |
| 이동 요청 | XYZ 최대 ±8/8/6mm/step | IK·한계 처리로 축소/거부 가능 |
| 손목/그리퍼 | 손목 ±0.10rad/step, 그리퍼 -1→-0.05rad / +1→0.6rad | 실제 방향·범위는 C 확인 필요 |
| 주기/시간 | 20Hz / 30초 | 0.05초/step, 최대 600 step |
| 성공 | 파지·lift 후 운반, 완전 해제, 바닥 전체 목표 안에서 2초 유지 | task.py와 요구사항 |

관측 배열과 행동 세부 순서는 [규격표](../practice/contract.md)를 기준으로 확인한다. 제어 후보는 [13주차 변경 기준](../week13_adaptation.md)의 별도 실험이며 기본 v2에 자동 적용되지 않는다.

## 실행과 확인 결과

| 명령/자료 | 확인된 결과 | 한계 |
| --- | --- | --- |
| scripts/check_simulation.py | 모델·자산·관절/액추에이터·100 physics step 통과 | 파지 검사 아님 |
| scripts/test_pick_place.py --central | 2026-12-02 중앙 수동 진단 1/1 성공, 15.5초 | 고정 위치 1회, 학습 정책 결과 아님 |
| [A 실습 기록](../lab_reports/20261202-172401_A.md) | 사용자가 실행한 결과와 질문 | 최초 준비 기록, 이후 현황은 본 파일 갱신 |
| [A 제어 점검](../lab_reports/20261202_A_preflight.md) | IK 이후 제한 오차 사례와 정책 동작 추적 | 실제 장비·전체 성공률 검증 아님 |

## B/C에게 확인 요청

| 항목 | 요청 대상 | 상태 | 필요한 답/증거 |
| --- | --- | --- | --- |
| 모델 호환 | B 장건호 | 검토 요청 | 모델·환경 버전·관측/행동 서명·평가 결과 |
| 실제 관절 | C 이효진 | 미확정 | name/position 출력, rad 변환 코드와 방향 |
| 카메라 | C 이효진 | 미확정 | XYZ/yaw 획득 가능 여부, base_link 변환·보정 결과 |
| 실제 행동 적용 | C 이효진 | 구현/확인 필요 | IK·관절 제한·손목·그리퍼·누락 처리 |
| 후보 채택 | A/B/C | 미확정 | 제어 검증 범위, 규격 변경/재학습 영향 |

## 변경할 때

현재 값·실행 결과·다른 파트 영향을 해당 행에 갱신한다. 규격 변경은 B/C 담당 문서의 근거를 확인한 뒤 A가 공통 규격표에 반영한다. 별도 날짜별 보고서는 필수가 아니다.

## 제어 후보 비교 결과 — 2026-12-02

- 상태: 시뮬레이션 초기 자세의 명령 FK 비교와 회귀 테스트 통과.
- 기본 v2 환경에 후보를 적용하지 않았으며 기존 학습 결과는 보존함.

| X -8mm 요청 | 기존 v2 | 수정 후보 |
| --- | --- | --- |
| 계산된 X 이동 | 약 -15.99mm | 약 -4.003mm |
| 계산된 Z 변화 | 약 -10.87mm | 약 -0.0047mm |
| 요청 처리 | 그대로 수락 | 0.5배로 축소해 수락 |
| 축소된 목표에 대한 오차 | 별도 검사 없음 | 약 0.0057mm |

- 기존 제어 검사와 후보 검사 실행 완료.
- unittest 전체 26개 통과.
- 후보는 원래 8mm 대신 4mm 요청을 수행한 결과임.
- 실제 물리 추종·파지 성능과 다양한 자세에서의 검증은 추가로 필요함.
- 기존 v2 정책과 후보의 규격 서명은 다르므로 그대로 혼용하지 않음.

### B/C 확인 요청
- B 장건호: 후보 채택 시 새 제어 조건의 학습·비교 계획 확인.
- C 이효진: 실제 제어에서 요청 축소·관절 제한·최종 목표 검사를 어떻게 대응할지 확인.
- 후보의 기본 환경 채택은 아직 미확정.

## 작업별 두 트랙 안내 — 2026-12-03

- A/B/C 작업 23개의 이름을 역할별 [작업 안내](../practice/tasks/A.md)에 연결했다. 각 작업은 위쪽 `트랙 1. Codex·에이전트로 작업하기`, 아래쪽 `트랙 2. 사용자가 직접 작업하기` 중 하나를 선택한다.
- [공통 시작 안내](../practice/ai_task_workflow.md)에 저장소 루트·설치·프롬프트·오류 해결·결과 기록·게시 절차를 정리했다. 문서 추가만으로 기존 작업/자료 상태를 완료 처리하지 않았다.
- 명령 검토 중 `diagnose_policy.py`가 bounded 정책에도 기본 환경을 생성하던 오류를 수정했다. 저장된 controller와 규격 서명을 확인하며 학습 환경·보상·물리는 변경하지 않았다.
- 검증: 프로젝트 `.venv` 전체 unittest 68개 통과, 작업 링크/두 트랙 순서/CLI 옵션 검사 5개 포함. README 진행판 생성 결과 일치. 실제 장비와 학습 성능 검증은 별도다.
- 진단 CLI 실실행: 기존 96-step smoke 정책의 seed 20010을 bounded 환경에서 600 step 추적해 JSONL 생성 완료 (`runs/checks/bounded_policy_trace_guides_20261203_02.jsonl`, 로컬 제외 자료). 결과는 time_limit 실패이며 진단 연결 확인용으로, RL 성공을 의미하지 않는다.

## OS별 실행 안내와 단계별 명령 배치 — 2026-12-03

- A/B/C 23개 작업의 AI 우선·직접 실행 두 트랙을 유지하고, 직접 실행에서는 각 단계 설명 바로 아래에 필요한 PowerShell/Bash·zsh 명령을 배치했다. 명령이 없는 검토·자료 전달 단계에는 가짜 CLI를 추가하지 않았다.
- [공통 준비](../practice/ai_task_workflow.md)에 Ubuntu x86_64·macOS 개인 PC 설치와 Jetson Ubuntu의 기존 ROS/NVIDIA 환경 보존을 구분했다. 입력·날짜·파일 확인·SHA256·인라인 Python도 OS별로 안내한다. Mac의 MuJoCo passive viewer는 공식 mjpython 안내를 참고한다.
- 검사: Windows 프로젝트 .venv 전체 unittest 68개 통과, 작업 안내 검사 5개 및 README 생성 일치 확인. Bash 명령 블록은 토큰 검사·인라인 Python 컴파일을 확인했다. 현 세션에서는 Bash 프로세스 기동이 차단되어 실행 검증은 하지 못했다. Mac/Jetson 설치·실행은 실제 기기에서 확인해야 한다. 기존 자료·작업 완료 상태는 유지했다.

## 직접 실행·결과 확인·에이전트 최종 검사 안내 — 2026-12-03

- A/B/C 23개 직접 작업 안내를 명령 → 정상 결과/다음 단계 기준 → 실패 시 중단 순서로 정리했다. 검사 0개, smoke, 정책 평가 실행/목표 성능, 실제 장비 검증을 구분한다.
- 공유 파일/설정/분석표 작성과 역할 상태 갱신은 각 작업 끝의 복사 가능한 에이전트 요청문으로 이동했다. 실행 CLI가 없는 작업은 에이전트가 준비한 실제 명령을 수행한 뒤 최종 검사를 받는다.
- 모든 작업 끝에 증거 기반 에이전트 판정·검사표·사용자 재확인 명령/정상 결과·생성 파일 링크를 요청하고 사용자 최종 확인 체크를 제공한다. 문서 추가로 기존 작업/자료를 완료 처리하지 않았다.

## 작업별 입력·결과 자료 연결 — 2026-12-03

- 담당 작업 표를 필요한 자료 ID → 완료 시 결과 자료 ID의 8열 형식으로 확장하고, 23개 작업 첫머리와 AI/직접 작업 최종 요청문에 결과 ID·자료명을 명시했다. README 생성기도 같은 산출물을 표시한다.
- 기존 자료에 없는 결과에 A-R5~A-R8, B-R6~B-R7, C-R7~C-R8을 미확보 상태로 등록했다. 이전 자료 상태/작업 체크는 보존했으며 같은 자료를 여러 작업에서 준비·보완할 수 있다.
- 결과 자료가 존재하지 않거나 다른 역할 소유 ID를 결과로 선언하는 경우를 생성기에서 거부한다. 예정된 결과는 자료 확보나 작업 완료를 자동으로 바꾸지 않는다.
- 검증: 전체 unittest 70개 통과, 23개 작업의 결과 ID·안내 첫머리·프롬프트 일치 검사 통과. 기존 자료 상태/작업 체크 보존과 README 생성 일치 확인.
