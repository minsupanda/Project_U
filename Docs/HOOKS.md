# 훅과 변경 검증

## Git

저장소 루트에서 `python tools/hooks/install.py`를 실행하면 현재 체크아웃에 pre-commit을 설치한다. 기존 pre-commit이나 사용자 지정 `core.hooksPath`가 있으면 그대로 보존하고 이유를 출력한다. 이 경우 기존 관리자를 통해 저장소 루트에서 `python tools/hooks/staged.py`를 호출할 수 있다. 전역 Git 설정을 수정할 필요는 없다.

커밋 시점의 문서·스킬·Python 소스는 Git 인덱스에서 임시 폴더로 읽는다. 일부만 스테이징한 경우에도 검사 대상이 실제 커밋과 일치한다. 변경한 LFS 대상은 인덱스의 속성과 포인터를 검사한다. `.uasset`, `.umap`, `.blend`, SourceArt의 PNG와 TGA에 LFS 규칙이 적용된다. 바이너리 편집 예약은 TASKS.md에 기록한다. 원격 LFS 잠금은 별도 서버 기능이다.

Cloud 체크아웃에는 `git lfs install --local`의 필터와 pre-push가 설치돼 있다. 새 체크아웃에서는 `git lfs version`, `git config --get filter.lfs.process`, `git rev-parse --git-path hooks/pre-push`와 해당 파일을 확인한다. 기존 훅과 충돌이 없고 필터가 필요하면 `git lfs install --local`을 실행한다. 기존 훅이 있으면 LFS의 병합 안내를 따른다. Git 훅은 클론으로 복사되지 않는다.

## Codex

Windows 새 세션에서 저장소 스킬 5개가 활성 상태였고, QA 스킬을 직접 지정했을 때 해당 인계 지시가 적용됐다. 이 채팅에서 진단과 독립 검증을 서브에이전트에 위임했다. 새 로컬 세션의 `config/read`는 실제 체크아웃의 프로젝트 설정이 미신뢰 상태라고 응답했고 `hooks/list` 결과는 0개였다. 저장소 역할 `studio_maker`와 `studio_reviewer`의 이름 지정 호출 및 SessionStart 자동 실행은 사용자 신뢰 승인 후 재확인한다. Codex에서 실제 Git 체크아웃을 열고 프로젝트 신뢰와 `git status --short --branch` 훅의 승인을 확인한다. Git pre-commit은 Codex 승인과 독립적으로 커밋 시 실행된다.

로컬 클라이언트의 프로젝트 `.codex/hooks.json`에는 SessionStart 이벤트의 `git status --short --branch` 한 건이 있다. Cloud CLI 0.172.0-alpha.2에서 hooks 기능이 stable/true였고, 이 체크아웃의 기본 신뢰 상태에서 app-server 조회 결과 활성 프로젝트 훅은 0개였다. 명령 자체는 실제 Git에서 실행했고 설정 구조와 명령을 회귀 테스트했다. 호스팅 채팅과 사용자 PC에서 SessionStart 자동 발화는 미검증이다. 로컬에서 활성화하려면 저장소와 해당 명령을 확인한 후 클라이언트의 신뢰 UI에서 승인하고 새 세션에서 브랜치 출력을 확인한다. [공식 훅 문서](https://developers.openai.com/codex/hooks/)

| 시점 | 실행 방법 |
| --- | --- |
| 시작 | SessionStart 또는 명시적으로 Git 상태와 AGENTS.md, TASKS.md 확인 |
| 변경 후 | 작업 트리에 `python tools/validate.py` 실행 |
| 담당자 작업 종료 | 담당 파일, 재현 명령, 증거, 미검증 항목을 Lead에 전달 |
| 기능 종료 | 관련 단위 테스트와 실제 프로그램 실행. 프로젝트 생성 이후에만 UE 타깃 빌드와 지정 테스트 실행 |
| 통합 직전 | `python -m unittest discover -s tests -v`, 스테이징 후 `python tools/hooks/staged.py`, 독립 검토 및 개발 로그 갱신 |

저장소 규칙과 스킬은 [공식 AGENTS.md](https://developers.openai.com/codex/guides/agents-md/)와 [공식 스킬 구조](https://developers.openai.com/codex/skills/)에 따라 배치했다. 로컬 역할 파일의 필수 항목은 [서브에이전트 문서](https://developers.openai.com/codex/subagents/)를 따른다.
