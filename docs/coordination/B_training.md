# B — A 환경에서 새 학습 시작

담당: **장건호**. 2026-12-03 사용자 결정에 따라 **현재 A의 검증 결과를 출발점으로 새 baseline → 개선 비교 → 최종 정책 선정**을 진행한다. 기존 모델 인계·분석은 시작의 필수 조건이 아니다. [B 실습](../practice/B.md), [공유 방법](README.md).

## 1. 시작 기준

| 항목 | 현재 기준 / 상태 |
| --- | --- |
| 출발 자료 | [A 환경·검증 결과](A_environment.md), [공통 규격](../practice/contract.md) |
| 현재 구현된 기본 환경 | `advanced_state26_action6_v2`, 관측 26D / 행동 6D |
| A가 권고하는 새 학습 후보 | `BoundedControlCandidate`, `bounded_ik_post_fk_candidate_v1`, 관측 26D / 행동 6D |
| 새 본 학습 적용 상태 | `--controller bounded` 선택 경로 구현. 기본 제어는 유지하며 본 학습·성능 비교는 아직 미실행 |
| 새 실험의 코드 커밋·interface 서명 | 환경·제어 확정 후 기록 |
| 새 학습 상태 | 미시작. 기존 학습량·모델을 새 baseline에 합산하지 않음 |
| 선택한 최종 정책 | 미선정 |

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

## 3. 실행하면서 이 표만 갱신

| 기록 | baseline | improved |
| --- | --- | --- |
| 새 실험 이름 | 미시작 | 미시작 |
| 코드 커밋 / 환경 버전 / interface 서명 | 확정 후 기록 | baseline과 비교 가능성 확인 |
| 실행 명령 / seed / 학습량 | 실행 후 기록 | 실행 후 기록 |
| 진행 상태 | 미시작 | 미시작 |
| 검증 seed / 성공률 / 주요 실패 단계 | 미평가 | 미평가 |
| 선정 정책 / SHA256 / 공유 위치 | 미선정 | 미선정 |

관련 A/C 질문과 필요한 변경은 이 파일에 짧게 덧붙인다. 실험마다 새 인계 문서나 일지를 만들 필요는 없다. 상세 로그와 모델은 runs에 보존하고 일반 Git 커밋에서 제외한다.

## 이전 실험 — 참고 이력

`baseline_02`와 `improved_20261202-141907`은 이전 기본 v2에서 각각 120,000 step을 수행했고 마지막 주기 검증은 각각 0/5였다. 새 출발의 baseline·선정 정책으로 사용하지 않는다. [기존 baseline 분석](../lab_reports/20261202_B_baseline_analysis.md), 모델·로그·보고서는 삭제하지 않고 보존한다. 필요할 때만 참고하며 인계 대기 때문에 새 작업을 멈추지 않는다.
