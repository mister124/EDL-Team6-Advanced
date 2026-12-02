# 취합·업데이트 — push → PR → main merge → pull

**명령과 담당별 공유 파일은 [팀 정보 공유](../coordination/README.md)를 따른다.** 이 문서는 코드 취합 후 점검을 설명한다. 날짜별 보고서·메모장 기록은 선택이다.

## 1. 내 변경 공유

내 담당 파일(A 환경 / B 학습 / C 하드웨어) 하나를 갱신한다. 명령과 결과는 짧게 요약하고 전체 로그는 도구가 저장한 원본으로 보존한다. 코드가 달라졌으면 변경 이유와 영향도 PR에 적는다. 확인한 파일만 stage하고 commit·push한다.

## 2. PR 확인과 merge

base main, compare 자기 브랜치로 PR을 만든다. 관련 담당자는 값·실행 결과를 자기 파트와 대조하고 차이를 댓글/리뷰로 남긴다. 현황 공유와 규격 변경을 구분하며, 규격을 바꾸면 관련 변환·재학습 영향도 확인한다. 검토한 PR을 main에 merge한다. 열린 같은 브랜치 PR에는 추가 push가 반영된다.

## 3. 다른 사람의 정보 받기

저장소 루트에서 `git status --short --branch`로 상태를 확인한다. 수정/학습/제어가 없는 폴더에서:

```bash
git switch main
git pull --ff-only origin main
```

기존 A 브랜치에 반영하는 예:

```bash
git switch a/environment
git merge main
```

B/C는 자기 브랜치 이름을 사용한다. 최초 브랜치는 `git switch -c 이름`으로 만든다. 수정 파일이 있으면 먼저 담당 브랜치에 커밋한다. 사용하지 않는 파일을 삭제할 필요는 없다. 충돌 시 담당자와 최종 내용을 확인하고 해결한다. 해결하기 어렵다면 `git merge --abort`로 해당 merge만 취소한다. 강제 덮어쓰기는 하지 않는다.

**main에 아직 merge되지 않은 다른 브랜치의 변경은 main pull로 받지 못한다.** 그 내용은 PR의 Files changed에서 먼저 읽는다.

## 4. 학교 PC·Jetson 반영

실행 중인 제어를 C가 종료한 뒤 배포 폴더 상태를 확인한다. 깨끗한 main에서 pull하고 `git rev-parse HEAD`로 버전을 확인한다. 이 저장소를 pull해도 별도 수업 ROS workspace나 실행 중인 프로세스가 자동 갱신되지는 않는다.

## 5. 취합 후 실행

| 변경 | 검사 |
| --- | --- |
| 설명·현황 문서만 | 링크·값·확인 질문 검토 |
| 환경·제어·보상 코드 | 관련 테스트, 모델 검사, 필요한 동작 진단 |
| 실제 관측 연결 | 센서·좌표와 모터 명령 없는 추론 |
| 실제 제어 연결 | C 조작으로 제한된 동작 검증 후 전체 시험 |

환경 검사 전체 명령과 실제 연결의 통과 조건은 [팀 진행표 단계 6~8](team_workflow.md)을 따른다. 전체 Python 검사는 학습 의존성까지 설치된 환경에서 실행한다.

Windows:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bash:

```bash
./.venv/bin/python -m unittest discover -s tests -v
```

## 6. 모델 전달

모델·체크포인트·상세 로그는 일반 Git 커밋에서 제외한다. B가 선정 정책, run_config, 의존성, 소스 버전/스냅샷, 해시와 평가 원본을 별도 전달하고 [B 담당 파일](../coordination/B_training.md)에 위치·식별 정보를 남긴다. 모델 파일 하나만으로 실제 제어가 준비되지는 않는다.

## 기존 게시 도구

`scripts/publish.py`는 소유자가 검토한 main 변경을 일괄 게시할 때 사용하는 별도 도구다. 일반 팀 작업은 담당 브랜치·PR 절차를 사용한다.
