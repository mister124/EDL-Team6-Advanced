# 정책이 직접 행동을 결정하는 학습 기준 — 2026-12-06

**결과 자료: B-R8 — 규칙 보정 없는 6D 학습 정책·행동 출처 검사·개발 평가 근거.**

근거는 사용자가 2026-12-06 전달한 **다른 분반 안내 사진**이다. 사진은 RL agent가 관절 목표 또는 EE pose를 출력하고, 그리퍼도 정책이 결정하는 구성을 권장한다. 기존 제어 또는 기존 제어 + residual RL은 교육 목표에 맞지 않아 권장하지 않는다고 설명한다. 보조보상·커리큘럼·특권정보 학습은 검토 가능한 방법이지 모두 필수라는 뜻이 아니다. 원문 발신자/우리 분반의 공식 적용 여부는 확인하지 않았다. 아래는 이를 반영한 **팀의 보수적인 개발·제출 후보 점검 기준**이며 교수자의 공식 승인 판정기가 아니다.

## 유지하는 구조와 구분할 구조

| 구분 | 판단과 처리 |
| --- | --- |
| 표준 SAC actor → XYZ 증분·손목 2축·그리퍼 절대 목표 → bounded IK/FK → 관절 명령 | 기존 26D/6D 구조 유지. 정책이 6개 행동을 고르고 IK가 기구학/제한만 처리한다. EE pose 증분 사용의 우리 분반 적용은 별도 확인 가능 |
| 관절·작업공간 제한, IK 수락/거부·명령 보간 | 행동 표현/제한 처리. 접근·닫기·운반·해제 단계를 대신 결정하지 않는다 |
| 큐브 위치/높이로 닫기 강제, 면 정렬 행동 덮어쓰기, 규칙으로 파지/놓기 head 전환 | 개발용 규칙 보조 정책으로 분리. 성공률이 높아도 RL만으로 학습한 과제 성공으로 표시하지 않는다 |
| scripted 전체 과제 | 물리·접촉·도달성 진단용으로 유지. 학습 성능과 분리 |
| 지도학습/시연 가중치와 SAC ZIP | ZIP 형식이나 SAC 클래스·저장된 학습 counter만으로 RL 학습 경위를 증명할 수 없다. 시연/수정 단계와 추가 SAC 학습을 따로 기록 |

### 최신 main에서 확인한 내용

- `BoundedControlCandidate._command`는 정책의 6D를 변환하며 cube 위치나 task stage로 파지/운반을 선택하지 않는다. cube 배치/단계가 달라도 같은 로봇 상태·행동이면 같은 명령인지 회귀 검사한다. 기본/후보 인터페이스와 물리·보상·초기화·종료 판정은 바꾸지 않았다.
- `PlacementPolicy`는 cube 높이/목표 거리로 두 learned head를 전환하고 그리퍼 출력을 시연 endpoint로 변환한다.
- `FirstLiftPolicy`는 면/높이 임계값으로 닫기를 덮어쓰며, 옵션에 따라 XY·손목 보정 또는 네트워크 입력 yaw 보정이 추가된다.
- 따라서 기존 100/100·모서리 24/24는 **시연 학습 + 규칙 보조를 포함한 개발 정책의 물리 성과**로 보존한다. 12/4의 SAC 단독 후보 0/10과 같은 종류의 RL 성과로 합치지 않는다. 이번 세션에서 B의 원본 ZIP을 재실행한 것은 아니며, 현재 main 소스와 기존 인계 기록을 대조한 판단이다.

## 행동 출처 검사와 결과 읽기

2026-12-07에는 후보 42의 시연과 학생 방문 상태로 지도학습한 뒤 PPO 보상 학습을 거친 표준 단일 신경망을 추가했다. 검사기는 이 학생의 6D 선형 출력, 입력·신경망 구성, 실행 함수 교체 여부와 PPO 행동 출력층의 실제 optimizer 갱신 수를 확인한다. 시연만 마친 체크포인트의 PPO 갱신 수는 0이다. 시연 이력은 run 설정의 `training_method` 출력 및 `training.json`에서 별도로 확인한다. [학생 정책 독립 평가 49/50](../coordination/B_training.md#b-student-42)

저장소 루트에서 실제 run과 **신뢰할 수 있는 정책 ZIP**을 지정한다. 모델 로딩은 코드를 복원하므로 출처 불명 ZIP은 사용하지 않는다. 개인/학교 장비의 `.venv`를 사용한다.

**Windows PowerShell**

```powershell
$run = Read-Host "실제 run 폴더 경로"
$policy = Read-Host "해당 run의 신뢰할 수 있는 정책 ZIP 경로"
.\.venv\Scripts\python.exe scripts/check_policy_action_source.py --run-dir $run --policy $policy --device cpu
```

**Ubuntu / macOS Bash·zsh**

```bash
printf '%s' '실제 run 폴더 경로: '
IFS= read -r run
printf '%s' '해당 run의 신뢰할 수 있는 정책 ZIP 경로: '
IFS= read -r policy
./.venv/bin/python scripts/check_policy_action_source.py --run-dir "$run" --policy "$policy" --device cpu
```

**정상 결과:** JSON이 나오며 `offline_only: true`, `physics_steps: 0`, `motor_commands_sent: false`다. 이 명령은 학습·평가 rollout·모터 송신을 하지 않는다. `--output`을 쓰면 새 JSON을 보존하며 기존 결과를 덮어쓰지 않는다.

| 출력 | 의미 / 다음 단계 |
| --- | --- |
| policy_action_authority = learned_actor | 현재 로딩된 actor 구조가 표준 SAC이며 임계값 후처리를 발견하지 않았음 |
| rule_assisted_learned_actor | 규칙 보조 있음. task_rules를 읽고 개발 결과로 보존, 제출 후보로 승격하지 않음 |
| unreviewed_custom | 커스텀/변경된 구현을 자동 승인하지 않음. 에이전트에게 실제 행동 출처 검토 요청 |
| policy_review.final_action_gate_passed = true | 표준 actor, 양수 counter, 알려진 시연/조립 표식 없음의 구조 검사 통과. 실제 학습 경위·성공률·공식 승인은 별도 |
| training_provenance_verified / course_approval_verified = false | 검사기가 증명하지 못하는 범위를 명시한 정상 출력. 이 값을 수동으로 true로 바꾸지 않음 |

`--require-learned-actions`를 추가하면 구조 기준 미달 시 비정상 종료한다. report만 출력하는 기본 모드는 문제를 발견해도 분류 결과를 정상 출력하므로 **명령 종료 = 기준 통과**로 판단하지 않는다.

`edl_advanced.evaluate --final`과 최종 녹화는 실제 로딩한 모델을 검사해 규칙 보조·미검토 custom·업데이트 없는 모델을 거부한다. 개발 평가와 개발 녹화는 유지한다. 개발 JSON의 `learned_policy_used`와 `rl_policy_used`를 구분하고 `policy_review`를 함께 읽는다. 이는 물리 성공 판정을 바꾸는 것이 아니다.

평가기/검사 코드가 바뀌었으므로 새 녹화에는 새 이름의 평가 JSON이 필요하다. 이전 JSON·영상은 삭제/덮어쓰기하지 않는다. 기존 정책 가중치·source snapshot을 고쳐 검사에 맞추지 않는다. 기존 core source 해시와 controller 서명 검증은 그대로 유지한다.

## B가 이어갈 학습 개선

1. 기존 baseline/improved SAC와 규칙 보조 후속 후보를 각각 보존하고, 위 검사로 action 출처를 분류한다. 100/100만 근거로 기존 모델을 제출 확정하지 않는다.
2. 시연 정책의 성공 동작은 보상/데이터 분석에 참고한다. 자동 닫기·단계 전환 코드를 그대로 제출 actor에 넣거나 residual로 과제를 대신 해결하지 않는다.
3. 표준 actor가 매 step 6D 전체를 결정하도록 학습한다. 커리큘럼이 필요하면 학습용 시작 분포만 별도 실험으로 설계하고, 기본·개선 비교의 예산과 seed를 기록한다. 공식 평가의 초기 범위·빈 그리퍼·30초·전체 과제/2초 유지 조건은 줄이지 않는다.
4. BC 사전학습을 검토한다면 그 단계와 이후 SAC 업데이트·새 run·원본 소스/가중치 출처를 분리한다. 현재 표준 train CLI에 없는 `--init-policy` 같은 옵션을 있다고 가정하지 않는다. 필요한 기능은 별도 구현/검사 후 사용한다. 이번 변경에서 새 BC/SAC 장기 실험을 수행하지 않았다.
5. 특권정보/접촉은 보상·진단용과 실제 actor 관측을 구분한다. 실제 카메라가 주지 못하는 XYZ/yaw를 상수로 채우지 않는다. C의 관측/지연 검증은 별도다.
6. 새 후보가 실제 준비되면 행동 출처 → 별도 개발 seed의 전체 과제/실패 분석 → 최종 정책 고정 → seed 0~9/전체 영상 순서로 진행한다. 구조 검사 통과나 smoke 성공을 과제 성공으로 표시하지 않는다.

공유 파일 작성·상태 갱신·실제 장비가 없는 항목의 미완료 처리는 [B-P5 두 트랙 안내](tasks/B.md#b-p5)의 에이전트 요청문으로 수행한다.
