# 25 mm 큐브를 집어 50 mm 목표에 놓는 로봇팔의 선행연구

2026-12-04 · EDL 6조 Advanced · 시뮬레이션, 강화학습, 실물 검증

우리 과제와 동작이 가장 비슷한 실물 연구는 James 등의 **큐브를 집어 바구니에 넣기**다. 연구진은 로봇이 큐브 가까이 갔는지, 실제로 들어 올렸는지, 바구니에 넣었는지를 같은 시행에서 따로 셌다. 우리 팀도 이 구분을 적용하면 실패한 회차에서 무엇을 고쳐야 할지 좁힐 수 있다. 다만 우리 과제에서는 내려놓은 뒤의 위치와 유지 시간까지 평가한다. [James 등, CoRL 2017, 표 1](https://proceedings.mlr.press/v78/james17a.html) · [수업 평가 기준](requirements.md)

## 어떤 동작을 성공으로 셌나

| 연구 또는 프로젝트 | 제어와 평가 조건 | 해석할 때 중요한 차이 |
| --- | --- | --- |
| James, Davison, Johns (CoRL 2017) | 시뮬레이터가 생성한 시범 궤적으로 영상·관절각에서 모터 속도를 예측하도록 학습했다. 실물에서 조명을 움직인 조건의 32회 중 큐브에 약 2 cm까지 접근한 비율은 84%, 들어 올린 비율과 바구니에 넣은 비율은 각각 56%였다. | 접근에 성공해도 파지가 실패할 수 있다. 최종 동작은 바구니 안에 떨어뜨리기다. [Transferring End-to-End Visuomotor Control from Simulation to Real World for a Multi-Stage Task](https://proceedings.mlr.press/v78/james17a.html) |
| Plappert 등, FetchPickAndPlace (기술보고서, 2018) | MuJoCo에서 두 손가락 로봇팔에 손끝 XYZ 이동과 그리퍼 개폐를 명령했다. 상자를 탁자 위 또는 공중의 목표 위치에서 5 cm 이내로 옮기면 목표에 도달한 것으로 판정했다. | 상대 위치를 관측하고 연속 행동을 주는 설계를 참고할 수 있다. 공중에서 물체를 쥔 채 목표에 도달해도 이 벤치마크의 조건을 만족한다. [Multi-Goal Reinforcement Learning, §1.1](https://arxiv.org/abs/1802.09464) |
| EDL 6조 Advanced | 무작위 위치·회전의 25 mm 큐브를 파지·상승·운반한 뒤 완전히 놓는다. 큐브 밑면 네 꼭짓점이 한 변 50 mm의 목표 정사각형 안에 있고 작업면에 놓인 상태를 연속 2초 유지해야 한다. 유지 완료까지 물리 시간 30초다. | 큐브가 수평이면 한 축에서 허용되는 중심 오차는 목표와 면이 나란할 때 ±12.5 mm, 45° 돌아가면 약 ±7.3 mm다. 위치 추정과 손끝 추종 오차를 mm 단위로 살펴볼 이유다. [성공 판정 코드](../edl_advanced/task.py) |

마지막 행의 수치는 과제 치수에서 계산했다. 큐브가 수평일 때 한 축에 투영되는 반폭은 `12.5 × (|cos θ| + |sin θ|) mm`이므로, 목표 중심에서 허용되는 편차는 25 mm에서 그 반폭을 뺀 값이다. 실제 시뮬레이터는 큐브의 3차원 자세에서 지지면의 네 꼭짓점을 구하고 작업면 접촉과 해제도 검사한다. [판정 구현](../edl_advanced/task.py)

## A · 어느 방향에서 잡았고 명령한 위치까지 갔나

**Mahler 등, Dex-Net 2.0 (RSS 2017).** 두 손가락이 물체의 서로 마주 보는 면을 잡는 후보를 깊이 영상에서 만들고, 합성 데이터로 학습한 모델로 파지의 견고함을 예측했다. 실물 ABB YuMi에서 보고한 93%는 학습 때 본 형상 8종에 대한 **파지 성공률**이다. 우리 큐브에서는 최초 파지 순간의 면과 손가락 사이 각도, 두 손가락에 동시에 힘이 실린 시점, 운반 중 한쪽 힘이 먼저 사라진 시점을 연결해 보면 회전 정렬이 어느 단계에 영향을 줬는지 알 수 있다. [Dex-Net 2.0 원문](https://www.roboticsproceedings.org/rss13/p58.html)

**Flacco, De Luca, Khatib, Control of Redundant Robots Under Hard Joint Constraints (IEEE Transactions on Robotics, 2015).** 여유 자유도가 있는 로봇에서 관절 한계를 지키면서 역기구학을 풀고, 원래 요청을 실현하기 어려울 때 작업 속도를 축소하는 방법을 제시했다. 팀의 bounded 제어는 손목 목표를 반영해 팔의 세 관절을 풀고, 축소된 후보까지 최종 관절 명령의 순기구학(FK)으로 검사한다. 두 구현의 알고리즘은 다르지만, 요청한 손끝 이동량·수락한 이동량·실제 이동량을 따로 보는 관점은 공유한다. FK 오차가 작아도 접촉 중 실제 손끝은 목표에서 벗어날 수 있다. [Flacco 등 원문](https://iris.uniroma1.it/handle/11573/780461) · [팀 제어기](../edl_advanced/control_candidate.py)

## B · SAC가 첫 파지와 후속 단계를 경험하는가

**Haarnoja 등, Soft Actor-Critic (ICML 2018).** SAC는 확률적 정책으로 누적 보상과 행동 분포의 엔트로피를 함께 최적화하고, 저장한 경험을 재사용하는 연속 제어 알고리즘이다. 논문의 실험은 연속 제어 벤치마크에서 이루어졌다. 팀의 보상 비교에서는 두 정책에 같은 bounded 제어기, 학습량, 학습 seed, 개발 배치를 적용해야 보상 변경의 효과를 해석할 수 있다. [SAC 원문](https://proceedings.mlr.press/v80/haarnoja18b.html) · [B의 비교 조건](coordination/B_training.md)

**Ng, Harada, Russell, Policy Invariance Under Reward Transformations (ICML 1999).** 상태의 바람직함을 나타내는 함수 Φ를 두고 매 전이에 `γΦ(s′) − Φ(s)`를 더하면, 논문의 마르코프 결정 과정 조건에서 최적 정책을 보존할 수 있음을 보였다. 팀의 baseline은 손끝–큐브와 큐브–목표 거리로 Φ를 만들고, improved는 면 정렬·양쪽 파지 중 상승·상승 후 목표 접근·유효 배치 항을 더한다. 이론이 보장하는 성질과 유한한 학습 예산에서의 성공률은 다른 질문이다. 두 보상은 동일 배치에서 최초 파지·상승·최종 성공이 몇 회였는지로 비교할 수 있다. [Ng 등 원문](https://people.eecs.berkeley.edu/~russell/papers/icml99-shaping.pdf) · [보상 구현](../edl_advanced/reward.py)

**Breyer 등, Comparing Task Simplifications to Learn Closed-Loop Object Picking Using Deep Reinforcement Learning (IEEE Robotics and Automation Letters, 2019).** 손목 깊이 카메라로 접근·파지·상승을 학습했다. 쉬운 작업공간에서 시작해 난도를 높이면 희소 보상으로도 단계 보상을 쓴 조건과 비슷한 속도로 파지를 학습했다. 이 결과를 팀에서 시험한다면, 같은 보상으로 시작 배치의 범위만 달리한 별도 학습이 한 가지 방법이다. 두 방식 모두 원래의 전체 배치 범위에서 평가해야 한다. [Breyer 등 원문](https://arxiv.org/abs/1803.04996)

## C · 카메라에서 큐브의 위치와 회전을 어떻게 얻나

**Zhang, A Flexible New Technique for Camera Calibration (IEEE TPAMI, 2000).** 크기가 알려진 평면 패턴을 여러 기울기에서 촬영해 카메라 내부 파라미터와 렌즈 왜곡을 추정했다. 팀에서는 보정 후 작업판 기준점으로 카메라와 로봇 기준좌표계(`base_link`)의 관계를 정하고, 보정에 쓰지 않은 위치에서 XY 오차를 mm로 잴 수 있다. 작업판에 맞춘 픽셀–평면 변환은 그 높이에서 유효하다. 큐브 윗면이나 들어 올린 큐브에 적용하려면 관측점의 높이를 반영해야 한다. [Zhang 원문](https://www.microsoft.com/en-us/research/publication/a-flexible-new-technique-for-camera-calibration/)

**Collins, Bartoli, Infinitesimal Plane-Based Pose Estimation (IJCV 2014).** 크기를 아는 평면 위 점들과 영상 속 대응점으로 자세를 복원하고, 서로 다른 두 자세가 비슷한 영상으로 보일 수 있는 조건을 분석했다. 우리 큐브는 한 면의 네 꼭짓점을 구별해 추적할 수 있는 프레임에서 25 mm 치수로 면의 자세를 구하고, 면 중심에서 큐브 중심으로 변환하는 방법을 시험할 수 있다. 표식 없는 정사각형은 90° 회전한 방향들이 동등하므로 팀 관측의 `sin(4yaw), cos(4yaw)`에 맞춰 각도 오차를 평가한다. 그리퍼가 꼭짓점을 가린 구간은 유효 검출률과 마지막 유효 관측 후 경과 시간도 기록해야 한다. [IPPE 원문](https://encov.ip.uca.fr/publications/pubfiles/2014_Collins_etal_IJCV_plane.pdf) · [관측 규격](practice/contract.md)

### 실물 결과와 시뮬레이션 결과를 짝지어 본 연구

**Li 등, Evaluating Real-World Robot Manipulation Policies in Simulation (CoRL 2024, 논문집 2025).** SIMPLER는 두 로봇과 여덟 과제군에서 시뮬레이션과 실물 조건을 짝지어 1,500회 넘게 평가했다. 영상 외형뿐 아니라 같은 명령에 로봇이 어떻게 움직이는지 맞춘 뒤 정책 간 성능의 상관을 확인했다. 팀에서도 시작 위치·회전과 명령을 맞추고, 두 환경에서 손끝 변위와 파지가 처음 풀리는 단계를 비교할 수 있다. [SIMPLER 원문](https://proceedings.mlr.press/v270/li25c.html)

**Hickok, SO-101 Bench: Accessible Spatial Manipulation (2026년 10월 arXiv 사전공개본).** 저가형 SO-101의 Isaac Lab 모델과 실물에 같은 정책 다섯 개를 적용했다. 해당 실험에서는 정책 순위가 일치했지만 시뮬레이션의 절대 성공률이 더 높았다. 이 연구의 입력은 언어·영상이고 팀의 정책 입력은 상태 벡터다. 실물에서 같은 가중치와 시험 배치를 대응시킨 평가 방식을 참고할 만하다. [SO-101 Bench 원문](https://arxiv.org/abs/2610.36420)

## 팀 기록에 대입하면

| 기존 Task | 확인된 출발점 | 문헌을 바탕으로 확인할 질문 |
| --- | --- | --- |
| A-P2 · A-P4 물리·실패 분석 | 초기 수동 스크립트는 개발 배치 8/10, 별도 bounded 스크립트는 알려진 중앙 1개와 신규 배치 9개에서 10/10이었다. 두 결과는 각 제어기가 시뮬레이션에서 과제를 수행한 기록이다. | 같은 초기 자세에서 학습 정책과 스크립트의 손끝–큐브 거리, 닫기 명령 시점, 양쪽 손가락 하중을 겹쳐 보면 동작이 처음 갈리는 지점은 어디인가? [수동 진단](pick_place_diagnostic.md) · [bounded 진단](coordination/A_environment.md) · [A-P4](practice/tasks/A.md#a-p4) |
| B-P2 · B-P3 개발 평가 | bounded SAC baseline의 30,000·60,000 스텝 정책을 같은 개발 seed 20000~20009에서 검사한 결과, 각각 파지 0/10, 상승 0/10, 전체 성공 0/10이었다. 두 평가 모두 10회 전부 30초 시간 제한으로 종료됐다. | 600 제어 스텝 중 IK 거부 횟수는 회차별로 30k에서 15~423, 60k에서 41~598이었다. 거부가 적은 회차도 파지에 실패했다. 같은 배치에서 손끝이 어디까지 접근했고, 그때 그리퍼가 열려 있었는지 확인하면 접근·제어·닫기 중 어느 단계가 어긋났는지 좁힐 수 있다. [B-P2](practice/tasks/B.md#b-p2) · [B-P3](practice/tasks/B.md#b-p3) |
| C-P3 · C-L3 · C-L4 실물 관측 | 26차원 관측과 6차원 행동은 시뮬레이션용이다. 큐브 XYZ와 yaw는 시뮬레이터가 제공하며, 실물 카메라의 추정과 보정 오차는 검증할 항목이다. | 알려진 위치에서 큐브의 높이와 회전을 바꾸면 XY·Z 오차와 90° 대칭을 반영한 yaw 오차는 얼마인가? 손가락에 가려질 때 유효한 관측은 얼마나 자주 들어오는가? 실측한 기록은 모터 송신 없는 정책 입력 점검에도 쓸 수 있다. [C-L3](practice/tasks/C.md#c-l3) · [C-L4](practice/tasks/C.md#c-l4) |

B의 수치는 2026-12-04 로컬 개발 평가 파일 `runs/B_full_20261204-002304_development/B_bounded_baseline_cuda_20261204-002304/step_30000.json`과 같은 폴더의 `step_60000.json`에 근거한다. 두 결과는 같은 열 개 배치를 반복한 중간 평가다. 최종 제출 평가는 선정한 고정 정책으로 seed 0~9에서 수행한다. [최종 평가 기준](requirements.md)
