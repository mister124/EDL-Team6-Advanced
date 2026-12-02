# 시뮬레이션 환경과 모델 검사

## 현재 결과

- 프로젝트 전용 `.venv` 생성 완료. 사용 Python은 3.10.11이다.
- 전역 Python 패키지는 변경하지 않았다.
- 모델 XML 3개, 참조 파일 313개와 6개 관절·구동기 이름을 정적으로 확인했다.
- 수업 코드에 남아 있는 TODO 6개를 검사 결과에 표시한다.
- 사용자 PowerShell에서 requirements-simulation.txt 설치 완료 후 `pip check`를 통과했다.
- 설치 버전: numpy 1.26.4, mujoco 3.11.0, gymnasium 1.3.0, PyYAML 6.0.3.
- MuJoCo 모델 로딩 성공: nq=20, nv=18, nu=6.
- 그리퍼 관절 범위 5점의 FK 검사에서 손끝 위치 변화가 확인됐다.
- 준비 자세에서 100 물리 Step(0.2초)을 경고·비유한 상태 없이 통과했다.
- `runs/checks/runtime_model.json`의 상태는 `model_check_passed`다.
- 별도 `scripts/test_grasp.py`에서 중앙 고정 배치의 수동 파지·상승을 검증했다.
  상세 결과는 [파지 진단](grasp_diagnostic.md)을 참조한다.
- 이후 `test_pick_place.py`의 단일 큐브 수동 제어로 무작위 10회 중 8회의 전체 동작을 확인했다.
  [전체 동작 진단](pick_place_diagnostic.md)에 운반·해제·최종 배치와 실패 기록을 정리했다.

이 문서의 check_simulation 검사는 파일 존재·모델 로딩·관절 FK·짧은 물리 실행만 검사한다.
별도의 test_grasp 진단과 검사 범위를 구분한다.

## 일반 PowerShell에서 이어서 실행

프로젝트 폴더에서 다음 명령을 실행한다. 가상환경 활성화 없이 해당 Python을 직접 사용한다.
관리자 권한은 필요하지 않다.

```powershell
Set-Location -LiteralPath 'C:\Users\parkj\Documents\ChatGPT\EDL'
.\.venv\Scripts\python.exe -m pip install -r requirements-simulation.txt
```

앞 명령이 성공하면 모델 검사를 실행한다.

```powershell
.\.venv\Scripts\python.exe scripts\check_simulation.py --output runs\checks\runtime_model.json
```

`requirements-simulation.txt`는 수업 requirements에서 모델·환경 검사에 필요한 4개를
그대로 선택한 것이다. Windows Python 3.10.11에서 설치 및 본문의 모델 검사를 통과했다.
현재 설치된 전이 의존성까지 `requirements-simulation.lock.txt`에 기록했다.
이는 SAC 학습 환경의 호환성을 검증한 결과는 아니다.

초기에는 에이전트의 패키지 다운로드와 PyPI HTTPS 검사에 DNS 오류가 있었으나,
사용자의 일반 PowerShell 설치로 해결했다. 다른 PC에서 문제가 생기면 인터넷 접속과
실제 Python·패키지 요구 버전을 확인하며 임의로 전체 패키지를 최신 버전으로 바꾸지 않는다.

## 검사 범위

기본 검사는 제공된 원본 `push_scene.xml`을 사용하며 Viewer 창을 열지 않는다.

1. XML include와 메시·텍스처 파일 존재 및 관절·구동기 이름 확인.
2. MuJoCo 모델 로딩.
3. 관절 좌표를 지정한 그리퍼 정기구학(FK) 5점 검사와 손끝 위치 변화 확인.
4. 원본 준비 자세에서 100 물리 Step 동안 유한한 상태·경고 여부 확인.

그리퍼 FK 검사는 관절 좌표를 직접 지정한다. 실제 구동기의 목표 추종이나 파지 힘을
검증하지 않는다. 검사 보고서의 `grasp_verified`는 False다.
`model_check_passed`가 나와도 Advanced 과제 성공을 뜻하지 않는다.
실제 파지 검증에는 제어 명령으로 접근·양쪽 접촉·상승·유지·해제를 수행하는 별도 절차가 필요하다.

의존성이 없어도 정적 검사만 실행할 수 있다.

```powershell
.\.venv\Scripts\python.exe scripts\check_simulation.py --static-only --output runs\checks\static_model.json
```

검사 보고서는 `runs/checks/`에 저장하며 Git에는 포함하지 않는다.

## 이후 진행 상태

- 단일 큐브 Advanced 환경·기본/개선 보상·관측·행동·성공 조건을 구현했다.
- stable-baselines3·CPU Torch 등 학습 의존성을 설치하고 두 보상의 짧은 학습·정책 저장/로드를 확인했다.
- 본 학습과 성능 비교는 아직 실행하지 않았다. [학습 안내](training.md)의 명령과 현재 결과를 참조한다.
- 원본 주차 실습의 성공률을 Advanced 결과로 사용하지 않는다.
