# 13주차 제공 코드에서 Advanced로 변경하는 기준

현재 담당: A 박진성 / B 장건호 / C 이효진.

## 1. 원본 위치와 작업 원칙

13주차 배포 ZIP 안의 `12주차 제공 파일.zip/source_code`를 `starter/week12/`에 보존했다. 디렉터리 이름의 week12는 잘못 가져온 자료라는 뜻이 아니다. 출처는 [원본 안내](../starter/week12/README.md), 파일별 해시는 `starter/source_manifest.json`에 있다.

원본은 그대로 두고 팀 구현은 `edl_advanced/`에서 진행한다. 로봇 모델·메시와 수업의 제어 개념을 재사용하고, Advanced 조건 때문에 달라지는 부분은 아래 표로 추적한다. 기존 실험 결과와 새 제어 후보를 섞지 않는다.

## 2. 파일·기능별 비교

| 항목 | 제공 코드 | 현재 Advanced 구현 | 진행 방향/담당 |
| --- | --- | --- | --- |
| 로봇 자산 | models/push_scene.xml과 메시 | 같은 자산 사용, target_cube를 메모리 모델에서 제거 | 원본 파일 보존 / A |
| 환경 | week12_sac/env.py의 MovingJawContactEnv | edl_advanced/env.py의 AdvancedEnv | reset/step 구조와 물리 모델 재사용 / A |
| 과제 | 물체 큐브를 밀어 목표 큐브와 접촉 | 한 큐브 집기·상승·운반·놓기·해제·유지 | Advanced 요구사항 유지 / A |
| 제어 기준점 | gripperframe, moving_fingertip 별도 관측 | IK는 gripperframe, 접촉 판정은 jaw 힘 | 기준점 의미 확인 / A·C |
| 좌표 | base/world 변환 함수 제공 | 현재 모델의 baseframe은 world 원점·단위회전 | 실제 보정에 원본 변환 구조 참고 / A·C |
| 행동 | XYZ 3개, 손목·그리퍼 고정 | XYZ·손목 2개·그리퍼의 총 6개 | 파지/놓기에 필요한 자유도 검토 / 공동 |
| 관측 | 픽셀·관절·방향 등 38개 | 정확한 시뮬레이터 상태 기반 26개 | 실제로 얻을 값과 배열 합의 / 공동 |
| IK | 앞 3관절 Jacobian DLS, 요청 축소 | 같은 계열 방식, 손목·그리퍼 행동 추가 | 관절 제한 후 명령 오차 점검 / A |
| 보상 | reward.py TODO | 기본/개선 potential 보상 | 동일 환경에서 성능 비교 / B |
| 학습·평가 | 일부 TODO 포함한 SAC 실습 흐름 | 저장·복구·소스/규격 검증·평가 | 기존 실행 도구 재사용 / B |
| 성공·시간 | 두 큐브 접촉, 실습 episode 처리 | task.py의 파지/lift/완전 해제/영역/2초, 30초 마감 | 수업 접촉 성공으로 되돌리지 않음 / A |
| 실제 연결 | 원본 시뮬레이션만으로 실제 제어 완성 아님 | 카메라/정책 제어 연결 미구현 | 수업 ROS 코드와 센서 확인 후 구현 / C |

원본 38차원 픽셀 관측은 MuJoCo 카메라 투영을 포함하며, 그대로 실제 검출기와 보정값이 준비됐다는 뜻은 아니다. 또한 원본의 고정 그리퍼·3행동을 그대로 유지하면 집기/놓기 동작을 정책이 선택할 수 없다. 원본으로 돌아간다는 이유로 필요한 Advanced 기능을 제거하지 않는다.

## 3. 확인한 제어 문제

원본 `step()`도 IK 오차를 검사한 후 `np.clip`으로 관절 이동량을 제한한다. 따라서 원본 함수를 복사하는 것만으로 제한 후 FK 오차 문제가 해결되지는 않는다.

현재 v2에서 초기 X -8mm 요청은 IK 오차 약 1.19mm로 수락되지만, 관절 제한 후 명령 FK 오차는 약 13.49mm다. 상세 근거는 [A 점검 기록](lab_reports/20261202_A_preflight.md)에 있다. 이 문제 하나가 학습 실패의 유일 원인이라는 결론은 내리지 않는다.

## 4. 별도 후보 구현과 검증

후보 파일: `edl_advanced/control_candidate.py`의 `BoundedControlCandidate`.

- 원본과 같은 앞 3관절 DLS IK 구조를 사용한다.
- 관절 범위와 한 step 이동 한계를 IK 탐색 중 함께 적용한다.
- 최종 6관절 명령의 FK를 다시 계산하고 수락 목표와 비교한다.
- 요청을 1, 1/2, 1/4, 1/8로 줄여 검토한다.
- 모든 요청이 거부되면 측정한 팔/손목 자세를 유지하고 그리퍼만 별도로 처리한다.
- 별도 규격 서명을 사용하므로 기존 v2 정책을 같은 환경으로 취급하지 않는다.

이 후보는 **기본 train/evaluate 실행 경로에 적용하지 않았다.** 기존 환경·보상·관측·판정 파일과 학습 결과는 보존한다. 이 단계는 제어 수정 후보의 기계적 검사이며 학습 성능 개선·실물 적용 완료가 아니다.

초기 X 후퇴 재현 결과:

| 항목 | 기존 v2 | 후보 |
| --- | --- | --- |
| 원래 요청 | X -8mm | X -8mm |
| 명령 결과 | X 약 -15.99mm, Z 약 -10.87mm | X 약 -4.003mm, Z 약 -0.0047mm |
| 처리 | 제한 후 오차를 다시 확인하지 않고 수락 | 요청을 1/2로 축소하여 수락 |
| 원래 8mm 요청점과 오차 | 약 13.49mm | 약 4.00mm |
| 축소 후 수락 목표와 오차 | 별도 검사 없음 | 약 0.0057mm |

후보가 원래 요청 8mm를 정확히 수행한 것은 아니다. 제약을 지키면서 4mm 요청으로 축소하고 그 목표에 맞는 명령을 생성한 결과다. 실제 물리 추종 오차와 파지 성공은 추가 검사 대상이다.

재현(Windows PowerShell, 저장소 루트):

```powershell
$old = "runs/checks/v2_mapping_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_action_mapping.py --output $old
$new = "runs/checks/candidate_mapping_$(Get-Date -Format yyyyMMdd-HHmmss).json"
.\.venv\Scripts\python.exe scripts/check_action_mapping.py --candidate --output $new
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bash에서는 Python 경로를 `./.venv/bin/python`으로 바꾸고 출력 파일 이름을 새로 지정한다. 결과를 덮어쓰지 않는다. 테스트에는 원래 오차 재현, 최종 명령 FK/관절 한계, 거짓 solver 오차로 검사 우회 방지, 기존 정책 서명 거부, 짧은 물리 rollout을 포함한다.

## 5. 다음 단계와 팀원이 확인할 부분

1. 기존 baseline/improved 완료 결과를 B가 비교한다. 두 실험의 v2 환경은 그대로 재현할 수 있다.
2. A는 후보를 더 다양한 자세·행동·접촉 조건에서 검토한다. 초기 자세 6방향과 짧은 rollout만으로 파지 안정성을 보장하지 않는다.
3. C는 실제 관절·카메라·제어 규격을 제공한다.
4. A/B/C가 행동의 축소·거부 의미, 관측, 제어 주기와 한계를 합의한다.
5. 후보 채택 시 환경 버전·설정·학습/평가 진입점·실행 문서를 함께 갱신한다. 변경 환경에서는 기존 모델을 검증 없이 재사용하지 않고 새로운 비교 실험을 구성한다.

현재 사용자에게 필요한 일은 실제 장비 확인 시 C와 결과를 공유하고 팀 규격을 결정하는 것이다. 후보를 검토하기 위한 추가 패키지 설치나 새로운 장기 학습은 현재 필요하지 않다.
