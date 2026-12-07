"""Make a standalone visual comparison from Blender review captures and a reference."""
import argparse
import base64
import html
import json
import math
import struct
import zlib
from pathlib import Path

VIEWS = {"front": "정면", "right": "우측", "top": "상단", "iso": "사선"}


def png_dimensions(data):
    """Verify the chunk boundaries and checksums before embedding a PNG."""
    offset = 8
    size = None
    has_pixels = False
    while offset + 12 <= len(data):
        length, tag = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        if end + 4 > len(data):
            break
        if zlib.crc32(memoryview(data)[offset + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("PNG chunk checksum mismatch")
        if offset == 8:
            if tag != b"IHDR" or length != 13:
                break
            size = struct.unpack_from(">II", data, offset + 8)
        if tag == b"IDAT" and length:
            has_pixels = True
        if tag == b"IEND":
            if length == 0 and has_pixels and size and all(size):
                return size
            break
        offset = end + 4
    raise ValueError("incomplete PNG image")


def check_jpeg(data):
    """Require a frame and a scan with data. Pixel decoding is done by the viewer."""
    offset = 2
    has_frame = False
    sof = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while offset < len(data) and data[offset] == 0xFF:
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset + 3 > len(data):
            break
        marker = data[offset]
        length = int.from_bytes(data[offset + 1:offset + 3], "big")
        end = offset + 1 + length
        if length < 2 or end > len(data):
            break
        if marker in sof and length >= 8:
            has_frame = all(struct.unpack_from(">HH", data, offset + 4))
        if marker == 0xDA:
            if has_frame and length >= 6 and data.rfind(b"\xff\xd9") > end:
                return
            break
        offset = end
    raise ValueError("incomplete JPEG frame or scan")


def picture(path, resolution=None):
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
        size = png_dimensions(data)
        if resolution is not None and size != (resolution, resolution):
            raise ValueError(f"{path.name}: image dimensions differ from review framing")
    elif resolution is None and data.startswith(b"\xff\xd8\xff"):
        check_jpeg(data)
        mime = "image/jpeg"
    else:
        raise ValueError(f"{path.name}: expected a PNG capture or PNG/JPEG reference")
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def read_capture(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"{path.name}: unsupported review format")
    frame = data.get("framing", {})
    if not isinstance(frame, dict):
        raise ValueError(f"{path.name}: invalid orthographic frame")
    center = frame.get("center")
    scale = frame.get("ortho_scale")
    resolution = frame.get("resolution")
    if (not isinstance(center, list) or len(center) != 3 or not all(map(number, center))
            or not number(scale) or scale <= 0 or type(resolution) != int or resolution < 1):
        raise ValueError(f"{path.name}: incomplete orthographic frame")
    views = data.get("views")
    if (not isinstance(views, dict) or not isinstance(data.get("mesh"), dict)
            or not isinstance(data.get("findings"), list)):
        raise ValueError(f"{path.name}: missing views, mesh metrics or findings")
    images = {}
    paths = set()
    folder = path.resolve().parent
    for name in VIEWS:
        filename = views.get(name)
        if not isinstance(filename, str) or not filename:
            raise ValueError(f"{path.name}: missing view {name}")
        image = (folder / filename).resolve()
        if image.parent != folder:
            raise ValueError(f"{path.name}: view {name} must be in the capture directory")
        if image in paths:
            raise ValueError(f"{path.name}: view {name} reuses another view's image")
        paths.add(image)
        images[name] = picture(image, resolution)
    return data, images


def make_report(reference, before, after, output, reference_note=""):
    if output.suffix.lower() != ".html":
        raise ValueError("output must be a new .html file")
    columns = []
    reference_img = ""
    if reference.suffix.lower() == ".json":
        columns.append(("레퍼런스", *read_capture(reference)))
    else:
        reference_img = picture(reference)
    if before:
        columns.append(("수정 전", *read_capture(before)))
    columns.append(("검토 대상" if before is None else "수정 후", *read_capture(after)))
    final_frame = columns[-1][1]["framing"]
    for label, data, _ in columns[:-1]:
        if data["framing"] != final_frame:
            raise ValueError(f"{label}: framing differs; recapture with --framing-from")
    title = "메시 시각 검토"
    page = [f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>{title}</title>',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            '<style>body{font:16px/1.5 system-ui,sans-serif;max-width:1180px;margin:auto;padding:24px}'
            'table{border-collapse:collapse;width:100%;table-layout:fixed}th,td{vertical-align:top;padding:6px}'
            'th:first-child{width:4em}img{width:100%;height:auto}.ref{max-width:560px}'
            'pre{overflow:auto;padding:1em;background:#f2f4f5}summary{cursor:pointer}</style>',
            f'<body><h1>{title}</h1>', '<p>동일 뷰에서 실루엣·면 방향·접지 위치를 대조하고 아래의 메시 측정값과 함께 판정합니다.</p>',
            '<p>레퍼런스 파일 · ' + html.escape(reference.name) + '</p>']
    if reference_note:
        page.append('<p>' + html.escape(reference_note) + '</p>')
    if reference_img:
        page.append(f'<h2>외부 레퍼런스</h2><p>원본 카메라와 조명은 별도로 확인하세요.</p>'
                    f'<img class="ref" src="{reference_img}" alt="외부 레퍼런스">')
    page.append('<table><thead><tr><th>시점</th>' + ''.join(f'<th>{label}</th>' for label, _, _ in columns) +
                '</tr></thead><tbody>')
    for key, direction in VIEWS.items():
        row = ''.join(f'<td><img src="{images[key]}" alt="{label} {direction}"></td>'
                      for label, _, images in columns)
        page.append(f'<tr><th scope="row">{direction}</th>{row}</tr>')
    page.append('</tbody></table><h2>측정값</h2>')
    units = [(data.get("unit_system"), data.get("unit_scale_length")) for _, data, _ in columns]
    if any(unit != units[0] for unit in units[1:]):
        page.append('<p><strong>단위 설정이 서로 다릅니다.</strong> 치수와 피벗은 Blender 월드 좌표입니다. '
                    '각 캡처의 단위 배율을 확인한 후 물리 치수를 판정하세요.</p>')
    page.append('<table><thead><tr><th>항목</th>' +
                ''.join(f'<th>{label}</th>' for label, _, _ in columns) + '</tr></thead><tbody>')
    for key, title in (("dimensions_world", "치수 XYZ"), ("pivot_world", "피벗 XYZ"),
                       ("triangles", "삼각형"), ("uv_layers", "UV 레이어"), ("findings", "발견 사항")):
        cells = []
        for _, data, _ in columns:
            if key == "findings":
                value = ", ".join(f["code"] for f in data[key]) or "없음"
            elif key == "uv_layers":
                value = ", ".join(layer["name"] for layer in data["mesh"][key]) or "없음"
            else:
                value = str(data["mesh"][key])
            cells.append('<td>' + html.escape(value) + '</td>')
        page.append(f'<tr><th scope="row">{title}</th>' + ''.join(cells) + '</tr>')
    page.append('</tbody></table><h2>검사 기록</h2>')
    for label, data, _ in columns:
        details = {key: value for key, value in data.items() if key not in ("views", "source_path")}
        page.append(f'<details><summary>{label} · 메시 정보 및 발견 사항</summary><pre>' +
                    html.escape(json.dumps(details, ensure_ascii=False, indent=2)) + '</pre></details>')
    page.append('</body></html>')
    with output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(page))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path, help="review.json, PNG or JPEG")
    parser.add_argument("--reference-note", default="", help="reference source and review conditions")
    parser.add_argument("--before", type=Path, help="previous review.json")
    parser.add_argument("--after", required=True, type=Path, help="candidate review.json")
    parser.add_argument("--output", required=True, type=Path, help="new standalone HTML file")
    args = parser.parse_args()
    try:
        make_report(args.reference, args.before, args.after, args.output, args.reference_note)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Comparison failed: {exc}\n")
    print(f"Review sheet: {args.output}")


if __name__ == "__main__":
    main()
