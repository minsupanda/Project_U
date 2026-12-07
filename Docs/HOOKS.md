# 훅과 변경 검증

## Git

저장소 루트에서 `python tools/hooks/install.py`를 실행하면 현재 체크아웃에 pre-commit을 설치한다. 기존 pre-commit이나 사용자 지정 `core.hooksPath`가 있으면 그대로 보존하고 이유를 출력한다. 이 경우 기존 관리자를 통해 저장소 루트에서 `python tools/hooks/staged.py`를 호출할 수 있다. 전역 Git 설정을 수정할 필요는 없다.

커밋 시점의 문서·스킬·Python 소스는 Git 인덱스에서 임시 폴더로 읽는다. 일부만 스테이징한 경우에도 검사 대상이 실제 커밋과 일치한다. 변경한 LFS 대상은 인덱스의 속성과 포인터를 검사한다. `.uasset`, `.umap`, `.blend`, SourceArt의 PNG와 TGA에 LFS 규칙이 적용된다. 바이너리 편집 예약은 TASKS.md에 기록한다. 원격 LFS 잠금은 별도 서버 기능이다.

Cloud 체크아웃에는 `git lfs install --local`의 필터와 pre-push가 설치돼 있다. 새 체크아웃에서는 `git lfs version`, `git config --get filter.lfs.process`, `git rev-parse --git-path hooks/pre-push`와 해당 파일을 확인한다. 기존 훅과 충돌이 없고 필터가 필요하면 `git lfs install --local`을 실행한다. 기존 훅이 있으면 LFS의 병합 안내를 따른다. Git 훅은 클론으로 복사되지 않는다.

스테이징 검사는 루트 운영 문서와 함께 `Docs/GAME_DESIGN.md`, 프로젝트 스킬, `.codex/agents/*.toml`을 인덱스에서 읽는다. 필수 역할의 이름·설명·지침을 검사하고 AGENTS.md, 기획 안내, 필수 스킬과 역할 지침이 공식 기획 원본을 가리키는지 확인한다. 구성 검사는 기획 내용에 대한 사용자 승인을 대신하지 않는다.

## Codex

Windows Codex 0.174.0-alpha.17에서 실제 Git 체크아웃의 신뢰와 프로젝트 훅 1건의 승인을 저장했다. 새 세션의 `hooks/list`가 해당 명령을 `enabled=true`, `trusted`로 보고했다. `hook/started`와 `hook/completed` 이벤트의 실행 ID가 일치했고 완료 이벤트에 실제 브랜치 상태가 담겼다. Git pre-commit은 커밋 시 독립적으로 실행된다.

다른 PC에서 처음 승인하거나 훅 내용이 바뀌었을 때는 다음 순서를 따른다.

1. Codex에서 `.git`이 있는 실제 체크아웃을 열고 `Folder access`의 경로를 확인한 뒤 `Trust and continue`를 선택한다.
2. `Hooks need review`에서 `Review hooks`를 선택한다. CLI에서는 `/hooks`, 데스크톱에서는 작성창의 `Review hooks` 또는 설정의 `Hooks`에서도 열 수 있다.
3. `SessionStart`를 열고 출처가 이 저장소의 `.codex/hooks.json`, 명령이 `git status --short --branch`, 제한 시간이 10초인지 확인한다. CLI에서는 해당 항목에서 `t`를 눌러 `Trusted` 상태를 확인한다.
4. 같은 체크아웃에서 새 세션을 시작한다. app-server에서 자동 실행을 검증할 때는 시작·완료 이벤트와 완료 이벤트의 브랜치 출력을 확인한다. 이 PC의 검증 기록은 `.project-u-local/trust-verification/`에 있다.

Windows에서 앱 번들의 `codex.exe`를 패키지 밖에서 직접 실행하면, 읽기 전용 서브에이전트의 셸이 패키지 식별자를 찾지 못할 수 있다. 이 PC에서는 Windows의 `Invoke-CommandInDesktopPackage`로 설치된 `OpenAI.Codex` 앱 컨텍스트에서 실행해 같은 읽기 전용 권한으로 두 역할의 파일 읽기와 검증 명령을 재현했다. [공식 훅 문서](https://learn.chatgpt.com/docs/hooks)

| 시점 | 실행 방법 |
| --- | --- |
| 시작 | SessionStart 또는 명시적으로 Git 상태와 AGENTS.md, TASKS.md 확인 |
| 변경 후 | 작업 트리에 `python tools/validate.py` 실행 |
| 담당자 작업 종료 | 담당 파일, 재현 명령, 증거, 미검증 항목을 Lead에 전달 |
| 기능 종료 | 관련 단위 테스트와 실제 프로그램 실행. 프로젝트 생성 이후에만 UE 타깃 빌드와 지정 테스트 실행 |
| 통합 직전 | `python -m unittest discover -s tests -v`, 스테이징 후 `python tools/hooks/staged.py`, 독립 검토 및 개발 로그 갱신 |

저장소 규칙과 스킬은 [공식 AGENTS.md](https://developers.openai.com/codex/guides/agents-md/)와 [공식 스킬 구조](https://developers.openai.com/codex/skills/)에 따라 배치했다. 로컬 역할 파일의 필수 항목은 [서브에이전트 문서](https://developers.openai.com/codex/subagents/)를 따른다.
