# Project_U 개발 환경 조사

## Windows PC 실측 · 2026-12-07

Windows 11 Home x64에서 바탕 화면에 전달된 `doctor.py`를 읽고 저장소의 `tools/doctor.py`와 Git blob이 같음을 확인했다. 실제 체크아웃을 `--project-root`로 지정해 일반 셸과 Visual Studio x64 개발 환경에서 각각 실행했다. 개인 경로가 담긴 JSON과 로그는 Git에서 제외한 `.project-u-local/`에 보관한다.

| 대상 | 확인한 결과 |
| --- | --- |
| Unreal Engine 5.8.4 | 명령줄 에디터에서 프로젝트 없이 Python 커맨드릿을 실행해 엔진 버전을 읽고 종료 코드 0을 확인했다. Build.bat와 RunUAT.bat가 있으며, 설치 엔진의 UnrealBuildTool에서 `-Mode=ValidatePlatforms -Platforms=Win64 -OutputSDKs`를 실행해 `Win64 VALID 10.0.22621.0`를 확인했다. |
| Visual Studio Community 2026 18.10 | x64 개발 환경에서 MSVC 19.51.36257과 Clang 22.1.3으로 C++ 오브젝트 생성·링크·실행에 성공했다. 일반 셸에서는 MSVC 링크가 실패하므로 x64 개발 환경을 사용한다. MSBuild 18.10, CMake 4.3.1, Ninja 1.13.2도 실행했다. |
| Windows SDK | 10.0.22621.0과 10.0.26100.0 각각에서 엔진 선호 계열의 MSVC 14.50.35738로 Windows 헤더·리소스·라이브러리를 사용하는 임시 프로그램을 빌드하고 실행했다. |
| Blender 5.2.1 LTS | 백그라운드에서 bpy 버전을 확인했다. 저장소의 Cycles 검사로 256×64 PNG를 저장해 다시 읽고 sRGB 샘플 4개를 모두 검증했다. |
| Python·Git | 엔진에 포함된 Python 3.11.8로 진단과 단위 테스트를 실행했다. Codex 세션에서 Git 2.56.0.windows.4와 Git LFS 3.8.1을 확인하고 로컬 필터와 훅을 설치했다. |
| 프로젝트 검증 | 체크아웃에 Unreal 프로젝트 0개. 검증 도구가 이 조건에서 종료 코드 2를 반환했다. Editor 타깃 빌드, PIE, 패키징, 게임 Automation Test는 프로젝트 생성 승인 이후에 진행한다. |

## Cloud 구축 당시 기록 · 2026-12-07

2026-12-07 서울 기준. 아래 실측 호스트는 Codex Cloud의 Debian GNU/Linux 13 x86_64, 체크아웃은 `/workspace/Project_U`다. `git ls-remote origin HEAD`와 로컬 기준 커밋은 `522b3a73e87bb27ebc2263da3ef387bdf284445f`로 일치했다. 당시 추적 파일은 README.md와 .gitignore 두 개였다. GitHub 연결에서 저장소 및 공개 범위를 조회했다.

데스크톱 프로젝트 목록에는 Windows의 Project_U 폴더가 등록돼 있고 목록의 Git 플래그는 false였다. 현재 셸에서 해당 드라이브를 열거나 명령을 실행할 연결은 제공되지 않았다. PC 원격 진입이나 자격 증명은 설정하지 않았다. PC의 운영체제 세부 버전, 설치 디렉터리와 SDK 호환성은 HOST-01에서 직접 측정한다.

| 대상 | 상태 | 실측 범위 및 후속 검증 |
| --- | --- | --- |
| Cloud Python, C++ | 사용 가능 | Python 3.12.14, G++ 14.2.0. 임시 오브젝트 생성, 링크 및 프로세스 실행까지 성공. UE용 컴파일러/SDK 호환성은 엔진 결정 후 확인. |
| Cloud Blender 및 Python API | 사용 가능 | Blender 4.3.2를 factory startup으로 실행. bpy 버전 조회 및 Cycles CPU 렌더, 디스크 PNG 재읽기와 색상 4개 검증. GPU 렌더·Unreal 임포트는 후속 항목. |
| Git·GitHub | 사용 가능 | Git 2.56.1. GitHub 커넥터 저장소 조회와 origin HEAD 읽기 확인. 원격은 공개 저장소여서 변경은 Cloud 로컬 커밋으로 인계. |
| Git LFS | 사용 가능 | git-lfs 3.6.1. 속성, 로컬 필터, 훅 검사는 [훅 운영](HOOKS.md) 참조. 서버 업로드, 다운로드, 원격 잠금은 별도 검증 대상. |
| Cloud Unreal·프로젝트 | 설정 필요 | PATH·기본 설치 디렉터리·등록 정보에서 엔진 미발견. 체크아웃에서 .uproject, .uplugin, C++ 게임 코드, uasset, umap, blend 원본 0개. 에디터 제어와 실제 UBT/UAT, Blueprint, PIE, 패키징은 대기. |
| 추가 빌드 도구 | 설정 필요 | Cloud의 PATH에서 cmake, ninja, dotnet 미발견. 미래에 선택한 엔진의 번들 도구·요구 SDK와 별도로 대조한다. |
| 사용자 PC | 접근 불가 (현재 채팅) | 등록된 폴더 정보만 확인. 아래의 로컬 실행 결과로 설치 여부를 판정한다. |
| Skills·Subagents | 사용 가능 | Cloud CLI의 app-server에서 저장소 스킬 5개를 재탐색. 공식 skill-creator 검증기 통과. 호스팅 채팅의 실제 서브에이전트로 구현과 독립 평가 분담. 로컬 역할 TOML 2개는 필수 필드와 이름을 검사했다. 이 환경의 config/read에는 역할명이 노출되지 않아 해당 프리셋으로의 실제 호출은 로컬 신뢰 세션에서 확인한다. |
| Git 훅·Codex 훅 | 사용 가능 / 설정 필요 | Cloud Git pre-commit과 명시적 Python 진입점 사용. Codex 로컬 명령 훅에는 클라이언트의 프로젝트 신뢰 및 훅 승인이 적용된다. 호스트별 실측은 [훅 운영](HOOKS.md) 참조. |
| Unreal·Blender MCP | 대체 가능 | 현재 채팅의 callable 도구와 플러그인 검색 결과에서 해당 편집 서버를 발견하지 못했다. 별도 Cloud CLI에서도 `codex mcp list` 결과 등록 0개. Blender CLI/bpy 실행 경로 확보. UE 에디터·Python·Editor Utility·Commandlet은 프로젝트 생성 후 검증. |
| 문서와 이미지 | 사용 가능 (범위별) | Markdown 문서를 Git으로 관리. 이미지 분석 도구로 렌더 증거를 열어 확인. ImageGen 도구 등록은 확인했으며 게임 기획·에셋 생성은 승인 대기라 생성 호출은 미실행. 연결 목록에는 외부 문서 도구도 있지만 프로젝트 문서 쓰기는 이 저장소에서 검증. |
| 외부 연결 | 제한 있음 | Cloud 네트워크는 허용 호스트 방식. GitHub 읽기 성공. 추가 플러그인·패키지 설치나 비용 있는 호출 없이 제공된 도구 사용. 서드파티 도입 전 엔진 버전 호환, 유지보수, 라이선스, 실행 권한, 제거 방법을 기록한다. |

## PC 조사

체크아웃 루트에서 `py -3 tools/doctor.py --json`을 실행한다. 기본 경로가 아닌 UE 설치는 `--engine-root "D:\Apps\UE_Custom"`, Blender는 `--blender "D:\Tools\Blender\blender.exe"`처럼 추가할 수 있다. 스크립트만 별도로 받았다면 `--project-root .`로 조사할 저장소를 지정한다. 실제 파일을 실행하고 그 출력에서 에디터 파일 발견, 컴파일, 링크, 실행 결과를 각각 확인한다. 선택된 엔진 자체를 시작하는 단계는 프로젝트 생성 뒤 별도 진행한다. JSON의 `not_found`는 조사한 범위 안의 결과다. MSVC 링크 실패 시 해당 VS 버전의 x64 Native Tools Command Prompt에서도 같은 검사를 실행해 일반 셸과 결과를 비교한다.

## 렌더 재검사

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/blender_smoke.py -- --output .project-u-local/verify.png
```

도구는 새 출력 경로에만 저장한다. Blender의 별도 메모리 장면에서 빨강·초록·파랑·선형 18% 회색을 렌더한다. 저장된 8비트 PNG에서 네 중앙 샘플의 sRGB 값을 검사한다. 기준 파일은 [blender-probe.png](evidence/blender-probe.png)다. 이 검사는 표현 경로만 확인하며 게임의 색채·스타일과는 독립적이다.
