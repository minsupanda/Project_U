# Project_U

Unreal Engine 게임 개발을 위한 저장소다. 현재 단계는 스튜디오 운영 기반 구축이며 첫 엔진 버전과 게임 기획은 승인 대기 중이다.

## 시작

저장소 루트에서 실행한다. 전체 구성 검사는 TOML을 읽을 수 있는 Python을 사용한다. 이 PC의 Windows 실행기는 번들 Python 3.11을 찾는다. Python 3.11 이상은 표준 라이브러리를 사용하며, 구버전은 실행기에 이미 제공된 `tomli`가 필요하다.

이 PC의 일반 Windows PowerShell에서는 아래 명령을 사용한다. 실행기가 설치된 Python 또는 Unreal 번들 Python을 찾고, 현재 명령에 필요한 Git과 Visual Studio x64 환경을 준비한다. 첫 명령은 PC 진단 JSON을 출력한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\windows.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\windows.ps1 tools/validate.py
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\windows.ps1 -m unittest discover -s tests -v
```

Python과 도구 체인이 이미 설정된 셸에서는 직접 실행할 수 있다.

```sh
python tools/doctor.py
python tools/validate.py
python -m unittest discover -s tests -v
```

진단은 실행한 컴퓨터에서 Git/LFS와 도구 경로를 확인하고, 발견된 컴파일러로 임시 C++ 프로그램을 빌드·실행하며 Blender의 백그라운드 Python을 호출한다. 별도 설치 경로는 `--engine-root`와 `--blender`로 지정한다. 자동 탐색으로 찾지 못한 항목은 조사 범위와 함께 해석한다. PC 진단 원본 보관에는 Git에서 제외한 `.project-u-local/`을 사용한다.

새 체크아웃의 훅은 [훅 운영 문서](Docs/HOOKS.md)를 따른다. Unreal 설치와 승인된 프로젝트가 준비된 뒤에는 `python tools/ue_verify.py --help`에서 빌드 타깃과 자동 테스트를 선택한다.

## 인계 문서

- [작업 규칙](AGENTS.md)과 [작업 목록](TASKS.md)에서 현재 승인 범위, 담당자와 차단 사유를 확인한다.
- [공식 기획 원본](Docs/GAME_DESIGN.md)과 [기획 변경 절차](GAME_DESIGN.md), [아트](ART_BIBLE.md), [기술](TECHNICAL_DESIGN.md), [품질 기준](QUALITY_STANDARDS.md)은 제작과 평가에 사용한다.
- [로드맵](ROADMAP.md), [결정 이력](DECISIONS.md), [개발 로그](DEVELOPMENT_LOG.md)는 다음 세션의 기준점이다.
- [환경 조사표](Docs/ENVIRONMENT.md)와 [Blender 렌더 증거](Docs/evidence/blender-probe.png)에서 실제 실행 범위를 확인한다.

전문 담당 선택은 [AGENTS.md](AGENTS.md), 모델의 다각도 검사와 비교 명령은 [시각 검토 절차](Docs/VISUAL_REVIEW.md)를 따른다.
