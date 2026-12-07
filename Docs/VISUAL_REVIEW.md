# 모델 시각 검토와 수정 인계

제작자는 [공식 기획 원본](GAME_DESIGN.md)의 승인된 절, [아트 기준](../ART_BIBLE.md), 레퍼런스의 출처·사용 범위와 관찰 거리를 작업에 연결한다. 검토할 메시 이름, 단위, 허용 치수, 피벗 기준과 UV 용도를 합의한다. 예를 들어 바닥 피벗을 요구했다면 월드 원점까지의 거리 대신 경계 상자 바닥 중심과 오브젝트 원점을 같은 좌표계에서 비교한다.

## 캡처

Windows 저장소 루트에서 실행한다. 아래 변수는 사용 중인 Blender와 승인된 소스 경로로 바꾼다. 출력 폴더와 HTML은 실행마다 새 이름을 쓴다.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$mesh = '검사할 메시 이름'
$run = '.project-u-local/review-001'
$capture = @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1',
             '--python','tools/blender_asset_review.py','--')
& $blender @capture --input '기준.blend' --object $mesh --output "$run/reference"
& $blender @capture --input '수정전.blend' --object $mesh --framing-from "$run/reference/review.json" --output "$run/before"
& $blender @capture --input '수정후.blend' --object $mesh --framing-from "$run/reference/review.json" --output "$run/after"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File tools/windows.ps1 tools/compare_asset_reviews.py --reference "$run/reference/review.json" --before "$run/before/review.json" --after "$run/after/review.json" --output "$run/compare.html"
```

사진·컨셉 아트만 있다면 수정 전 모델을 먼저 자동 프레이밍하고, 수정 후 캡처에 `--framing-from "$run/before/review.json"`을 준다. 비교 명령의 `--reference`에는 로컬 PNG 또는 JPEG, `--reference-note`에는 출처와 촬영 조건을 입력한다. 첫 리뷰에서는 `--before`를 생략할 수 있다. 외부 이미지의 원근·조명이 다르면 화면 안의 비율과 실루엣을 정성적으로 비교하고, 실제 치수는 측정값으로 판정한다.

## 무엇을 읽을지

- 각 출력 폴더의 `review.json`에는 입력 파일명·SHA-256, 오브젝트, Blender 버전, 장면·프레임·단위 배율, 카메라 구도와 측정값이 있다. 저장된 활성 뷰 레이어에서 메시 하나를 선택한다. 수정자를 적용한 평가 메시를 별도 장면에 복제하고 중성 재질·고정 조명으로 정면·우측·상단·사선을 렌더한다. 원본을 저장하지 않는다.
- `mesh.dimensions_world`, `pivot_world`, `bounds_world`는 Blender 월드 단위다. 물리 크기를 대조할 때 단위 시스템과 `unit_scale_length`를 함께 읽는다. UV별 퇴화·미러·기본 타일 밖 코너 수, 퇴화 면, 경계·비다양체 모서리, 면 방향 불일치와 닫힌 메시의 부호 있는 체적을 확인한다. 의도적인 열린 면·미러 UV·UDIM은 에셋 요구사항과 대조해 판단한다.
- 종료 코드 0은 검사가 실행되어 자료가 생성됐음을 뜻한다. `findings`와 HTML에 담긴 이미지를 직접 읽어 합격 여부를 정한다. `OUTSIDE_FRAMING`이면 잘린 부위를 판단에 사용하지 않는다. 필요한 경우 넓은 기준 구도를 정하고 비교할 버전을 모두 다시 캡처한다.
- 이 검사는 중성 재질에서 형상과 배치를 본다. UV 섬 중첩·텍셀 밀도, 실제 텍스처·탄젠트 음영, 애니메이션 재생, 조립물 전체, Unreal 충돌·LOD·재임포트는 별도의 검토 대상이다. 레퍼런스의 후면이나 플레이 거리에서 결함이 예상되면 해당 뷰의 추가 증거를 인계한다.

## 독립 리뷰와 재검증

1. 제작자가 레퍼런스와 입력 해시, 비교 HTML, JSON, 사용한 명령, 수용 기준을 인계한다. 리뷰어는 동일 소스와 구도에서 재현하고 뷰·부위·기대값·관찰값·심각도를 기록한다.
2. 리뷰어가 수정 요청을 반환하면 제작자는 원본을 보존한 새 버전에서 해당 원인을 고친다. 리뷰어는 같은 구도의 세 열에서 결함 및 인접 부위 회귀를 확인하고 승인·재수정·차단을 결정한다.
3. 판정과 재현 근거는 [개발 로그](../DEVELOPMENT_LOG.md), 후속 작업은 [작업 목록](../TASKS.md)에 남긴다. HTML에는 레퍼런스 원본 이미지가 내장되므로 공유 전 이용 범위를 확인한다.

합성 기준물로 절차를 재현하려면 저장소 루트에서 `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File tools/windows.ps1 -m unittest discover -s tests -p test_blender_asset_review.py -v`를 실행한다. 설치 경로를 자동으로 찾지 못하는 환경에서는 `BLENDER_EXE`에 실행 파일을 지정한다. 테스트는 임시 폴더에서 치수·UV·면 방향을 망가뜨린 뒤 복구하고, 원본 해시와 복구 렌더를 비교한다.
