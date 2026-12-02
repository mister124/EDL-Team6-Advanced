> 처음 실습하는 팀원은 [practice.md](../practice.md)부터 진행한다. 담당별 실행 명령과 취합 절차는 해당 안내를 기준으로 한다. 진행 숫자는 과거 기록일 수 있으므로 현재 실험 상태는 training_status.py로 확인한다.

# Git 협업 안내

원격 저장소: https://github.com/mister124/EDL-Team6-Advanced

## 최초 참여

아래 clone은 원격에 첫 커밋이 공유된 후 팀원 PC에서 실행한다.

```powershell
git clone https://github.com/mister124/EDL-Team6-Advanced.git
cd EDL-Team6-Advanced
git switch -c feat/reward-baseline
```

현재 작업 폴더는 이미 초기화했으므로 다시 clone하거나 init할 필요가 없다.
원격 접근은 GitHub 로그인·저장소 권한이 있는지 확인한다.

## 매 작업

```powershell
git status
git fetch origin
```

진행 중 변경을 먼저 확인한다. 깨끗한 상태에서 main의 최신 내용을 받으려면:

```powershell
git switch main
git pull --ff-only origin main
git switch -c feat/작업이름
```

각자 기능 브랜치에서 담당 파일을 수정한다. 이미 있는 브랜치에 복귀할 때는
`git switch 브랜치이름`을 사용한다. 추적 브랜치가 없는 첫 커밋 이전에는 pull할 대상이 없다.

## 변경 공유

```powershell
git diff
git add 수정한파일경로
git commit -m "feat: describe the change"
git push -u origin 현재브랜치이름
```

GitHub에서 PR을 열고 변경 이유, 실행 명령·검증 결과, 미해결 문제, 다른 담당자에게
필요한 변경을 적는다. fetch는 원격 상태를 받아오며 현재 파일을 합치지 않는다.
pull은 원격 변경을 현재 브랜치에 반영하고, push는 로컬 커밋을 원격에 올린다.

## 작업 경계

| 담당 | 우선 소유 범위 | 통합 전 공유 |
| --- | --- | --- |
| A | 환경·물리·IK·관측·행동·성공 판정 | 관측/행동 규격, 물리 이벤트, 시간 처리 |
| B | 보상·SAC·평가·로그·정책 선정 | 학습 설정, 보상 구성, 비교 결과, 모델 |
| C | 카메라·좌표 변환·ROS 2·실물 제어 | 실물 관측 가능 항목, 보정값, 제어 제한 |

파일명은 실제 starter를 확인한 뒤 정한다. 공유 인터페이스를 바꾸면 영향과
모델 재학습 필요 여부를 먼저 기록한다. 모델 전달에는 정책 ZIP뿐 아니라 관측·행동 명세,
정규화 상태(사용 시), 설정·의존성·실행 명령을 포함한다.

실험 로그·영상·중간 체크포인트는 기본 Git 대상에서 제외한다. 최종 정책은 제출에
반드시 포함하며 용량을 확인한 뒤 Git LFS 또는 별도 배포 방식을 정한다.
수업자료 전체 ZIP과 자격 증명은 커밋하지 않는다.
