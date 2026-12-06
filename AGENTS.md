# Project_U 작업 규칙

## 인수인계와 승인 범위

새 작업은 `git status --short --branch`로 시작한다. [TASKS.md](TASKS.md)에서 의존성과 담당자를 확인하고 [DECISIONS.md](DECISIONS.md)와 [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md)의 최신 항목을 읽는다. 다른 채팅에만 있는 기획은 접근 가능한 원문 또는 사용자의 최신 지시를 확인한 뒤 근거와 함께 반영한다. 현재 승인 범위는 스튜디오 운영 기반이다. 장르·시스템·비주얼·엔진 버전·플랫폼 확정과 콘텐츠 제작에는 해당 결정을 먼저 기록한다.

각 작업에 목표, 담당 파일, 선행 작업, 완료 조건, 검증 환경을 적는다. 기존 변경은 먼저 식별한다. 복구에는 확인된 기준 커밋과 작은 로컬 커밋을 사용한다. 공개 저장소 푸시·배포, 비용, 인증·관리자 작업, 파괴적 변경과 핵심 방향 변경은 사용자의 확인을 받는다.

## 제작과 검토 분담

독립적으로 나눌 수 있는 복합 작업은 Lead가 분야별 서브에이전트에 분배한다. 로컬 Codex용 역할은 `.codex/agents/`의 `studio_maker`와 `studio_reviewer`이며 호스팅 채팅에서는 같은 업무 지시로 실제 제공되는 서브에이전트를 호출한다. 담당 파일과 증거 제출 형식을 지정한다. 레벨·애니메이션·원본 모델 등 바이너리 하나에 한 명의 작성자를 배정한다. 충돌 위험 작업은 선행 변경 통합 뒤 시작한다.

업무 성격에 맞춰 `.agents/skills/`에서 기획, Unreal, 환경 아트, 프레젠테이션, QA 스킬을 고른다. 제작 담당자는 정상 경로로 실행해 증거를 제출하고 평가 담당자는 기준과 증거를 대조한다. 별도 에이전트가 없는 환경에서는 리뷰와 재검사를 순서대로 구분해 기록한다.

## 작업 완료 조건

1. 기획은 [GAME_DESIGN.md](GAME_DESIGN.md), 시각 기준은 [ART_BIBLE.md](ART_BIBLE.md), 기술 의존성은 [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md)를 대조한다. 출처·라이선스와 에셋 담당자를 기록한다.
2. 변경 후 `python tools/validate.py`를 실행한다. 도구 변경 시 `python -m unittest discover -s tests -v`와 관련 도구의 실제 진입점을 시험한다. Git 훅 구성과 수동 대체는 [Docs/HOOKS.md](Docs/HOOKS.md)를 따른다.
3. 기능 통합 시 [QUALITY_STANDARDS.md](QUALITY_STANDARDS.md)에 따른 실행·시각·성능 증거를 확보한다. 프로젝트와 엔진이 준비되면 `python tools/ue_verify.py --help`에서 실제 대상의 빌드/자동화 옵션을 선택한다. PIE, 패키징, 네트워크, GPU 측정 결과는 각각 실행한 조건에서만 기록한다.
4. 리뷰 발견 사항에 심각도·재현 방법·수정·재검증 결과를 붙인다. 차단된 검사는 원인, 재개 조건, 담당자를 남긴다. 같은 실패가 반복되면 해당 스킬이나 검증 절차도 수정해 다시 실행한다.
5. 새 의사결정은 DECISIONS.md, 단계와 의존성은 [ROADMAP.md](ROADMAP.md)와 TASKS.md, 수행 결과는 DEVELOPMENT_LOG.md에 반영한다. 마지막으로 변경 목록과 근거를 다시 대조한다.

PC 진단 원본, 개인 경로, 인증 정보는 로컬에 보관한다. 공유 이력에는 작업에 필요한 버전·결과·제한만 기록한다.
