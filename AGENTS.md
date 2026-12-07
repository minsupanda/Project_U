# Project_U 작업 규칙

## 인수인계와 승인 범위

새 작업은 `git status --short --branch`로 시작한다. [TASKS.md](TASKS.md)에서 의존성과 담당자를 확인하고 [DECISIONS.md](DECISIONS.md)와 [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md)의 최신 항목을 읽는다. 다른 채팅에만 있는 기획은 접근 가능한 원문 또는 사용자의 최신 지시를 확인한 뒤 근거와 함께 반영한다. 공식 기획 원본은 [Docs/GAME_DESIGN.md](Docs/GAME_DESIGN.md)다. 루트 GAME_DESIGN.md는 변경 절차를 안내한다. 원본의 해당 절과 승인된 작업 범위를 인계에 명시한다. 현재 승인 범위는 스튜디오 운영 기반이다. 장르·시스템·비주얼·엔진 버전·플랫폼 확정과 콘텐츠 제작에는 해당 결정을 먼저 기록한다.

각 작업에 목표, 담당 파일, 선행 작업, 완료 조건, 검증 환경을 적는다. 기존 변경은 먼저 식별한다. 복구에는 확인된 기준 커밋과 작은 로컬 커밋을 사용한다. 공개 저장소 푸시·배포, 비용, 인증·관리자 작업, 파괴적 변경과 핵심 방향 변경은 사용자의 확인을 받는다.

## 제작과 검토 분담

Lead는 작업의 인수 조건에서 주된 산출물 하나를 골라 아래 담당자에게 맡긴다. 여러 분야가 얽히면 파일 소유권과 선행 결과가 다른 경우에만 분담한다. 호스팅 채팅에서는 이름 지정 역할을 지원하는지 확인하고 사용한 실제 역할을 기록한다.

| 주된 산출물 | 제작 담당 | 우선 읽을 스킬 |
|---|---|---|
| 레벨 목표·동선·블록아웃 검증 | `studio_level_designer` | `project-u-design` |
| 3D 모델·UV·재질·임포트·렌더 증거 | `studio_technical_artist` | `project-u-environment-art` |
| C++·Blueprint·런타임 동작 또는 확인된 병목 수정 | `studio_gameplay_engineer` | `project-u-unreal` |
| 애니메이션·UI/UX·사운드·VFX 피드백 | `studio_presentation_artist` | `project-u-presentation` |
| 범용 통합·운영 도구 | `studio_maker` | 산출물과 직접 관련된 스킬 |
| 독립 재현·성능 측정·시각 판정 | `studio_reviewer` | `project-u-qa`와 검토할 산출물의 절차 |

제작자와 다른 리뷰어에게 기준 리비전, 원본·레퍼런스, 기대값, 재현 명령과 증거를 전달한다. 리뷰어는 승인·수정 요청·차단 중 하나를 근거와 함께 반환한다. 수정은 원 제작자가 맡고 리뷰어가 같은 조건에서 다시 판정한다. 바이너리는 파일당 작성자 한 명을 둔다. 독립 세션을 쓸 수 없으면 검토 수준과 보류 사유를 기록한다.

## 작업 완료 조건

1. 기획은 [공식 원본](Docs/GAME_DESIGN.md), 시각 기준은 [ART_BIBLE.md](ART_BIBLE.md), 기술 의존성은 [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md)를 대조한다. 출처·라이선스와 에셋 담당자를 기록한다.
2. 변경 후 `python tools/validate.py`를 실행한다. 도구 변경 시 `python -m unittest discover -s tests -v`와 관련 도구의 실제 진입점을 시험한다. Git 훅 구성과 수동 대체는 [Docs/HOOKS.md](Docs/HOOKS.md)를 따른다.
3. 기능 통합 시 [QUALITY_STANDARDS.md](QUALITY_STANDARDS.md)에 따른 실행·시각·성능 증거를 확보한다. 프로젝트와 엔진이 준비되면 `python tools/ue_verify.py --help`에서 실제 대상의 빌드/자동화 옵션을 선택한다. PIE, 패키징, 네트워크, GPU 측정 결과는 각각 실행한 조건에서만 기록한다.
4. 리뷰 발견 사항에 심각도·재현 방법·수정·재검증 결과를 붙인다. 차단된 검사는 원인, 재개 조건, 담당자를 남긴다. 같은 실패가 반복되면 해당 스킬이나 검증 절차도 수정해 다시 실행한다.
5. 새 의사결정은 DECISIONS.md, 단계와 의존성은 [ROADMAP.md](ROADMAP.md)와 TASKS.md, 수행 결과는 DEVELOPMENT_LOG.md에 반영한다. 마지막으로 변경 목록과 근거를 다시 대조한다.

PC 진단 원본, 개인 경로, 인증 정보는 로컬에 보관한다. 공유 이력에는 작업에 필요한 버전·결과·제한만 기록한다.
