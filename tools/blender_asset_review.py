"""Measure one evaluated Blender mesh and render four comparable neutral-clay views."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector


# Camera positions relative to the target, in Blender world axes (+Z up).
VIEWS = {"front": (0, -1, 0), "right": (1, 0, 0), "top": (0, 0, 1), "iso": (1, -1, 0.8)}
SCHEMA = 1


def vector_list(v):
    return [float(n) for n in v]


def inspect_mesh(mesh, transform):
    points = [transform @ v.co for v in mesh.vertices]
    if not points or not mesh.polygons:
        raise ValueError("The evaluated object needs vertices and faces.")
    if not all(math.isfinite(c) for point in points for c in point):
        raise ValueError("Non-finite evaluated world coordinates.")
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center = (low + high) * 0.5
    size = high - low
    mesh.calc_loop_triangles()
    # Counts use face traversal, including boundaries on intentionally open sheets.
    uses = [0] * len(mesh.edges)
    directions = [0] * len(mesh.edges)
    for face in mesh.polygons:
        indices = list(face.loop_indices)
        for current, following in zip(indices, indices[1:] + indices[:1]):
            loop = mesh.loops[current]
            uses[loop.edge_index] += 1
            directions[loop.edge_index] += 1 if loop.vertex_index < mesh.loops[following].vertex_index else -1
    inconsistent = sum(n == 2 and d != 0 for n, d in zip(uses, directions))
    origin = mesh.vertices[0].co
    signed_volume = 0.0
    zero_area = 0
    area_tol = size.length_squared * 1e-12
    for tri in mesh.loop_triangles:
        i, j, k = tri.vertices
        area = (points[j] - points[i]).cross(points[k] - points[i]).length * 0.5
        zero_area += area <= area_tol
        a, b, c = (mesh.vertices[index].co - origin for index in (i, j, k))
        signed_volume += a.dot(b.cross(c)) / 6
    closed = bool(uses) and all(n == 2 for n in uses) and not inconsistent and not zero_area
    layers = []
    for layer in mesh.uv_layers:
        coords = [v.vector.copy() for v in layer.uv]
        if not all(math.isfinite(c) for uv in coords for c in uv):
            raise ValueError(f"Non-finite UV coordinate in {layer.name}")
        collapsed = mirrored = 0
        for tri in mesh.loop_triangles:
            a, b, c = (coords[i] for i in tri.loops)
            twice_area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
            collapsed += abs(twice_area) <= 1e-12
            mirrored += twice_area < -1e-12
        layers.append({"name": layer.name, "active": layer.active, "render_active": layer.active_render,
                       "degenerate_triangles": collapsed, "mirrored_triangles": mirrored,
                       "outside_unit_tile_corners": sum(not (0 <= u <= 1 and 0 <= v <= 1) for u, v in coords)})
    data = {
        "vertices": len(points), "edges": len(mesh.edges), "polygons": len(mesh.polygons),
        "triangles": len(mesh.loop_triangles), "bounds_world": [vector_list(low), vector_list(high)],
        "dimensions_world": vector_list(size), "pivot_world": vector_list(transform.translation),
        "pivot_offset_from_bounds_center": vector_list(transform.translation - center),
        "transform_determinant": transform.to_3x3().determinant(),
        "degenerate_triangles": zero_area, "world_triangle_area_tolerance": area_tol,
        "wire_edges": uses.count(0), "boundary_edges": uses.count(1),
        "edges_over_two_faces": sum(n > 2 for n in uses),
        "normals": {"inconsistent_winding_edges": inconsistent, "custom_split_normals": mesh.has_custom_normals,
                    "zero_face_normals": sum(p.normal.length_squared == 0 for p in mesh.polygons),
                    "signed_volume_local_if_closed": signed_volume if closed else None},
        "uv_layers": layers,
    }
    findings = []
    def flag(code, message):
        findings.append({"code": code, "message": message})
    if not layers:
        flag("MISSING_UV", "The evaluated mesh has no UV layer; check the material workflow.")
    if any(layer["degenerate_triangles"] for layer in layers):
        flag("DEGENERATE_UV", "One or more UV triangles collapse; inspect the named UV layers.")
    if zero_area:
        flag("DEGENERATE_GEOMETRY", "Triangles at or below the reported world-space area tolerance.")
    if inconsistent:
        flag("INCONSISTENT_WINDING", "Adjacent faces traverse a shared two-face edge in the same direction.")
    if closed and signed_volume < 0:
        flag("NEGATIVE_VOLUME", "Net closed local volume is negative. Inspect shell orientation and cavities.")
    if data["edges_over_two_faces"]:
        flag("NONMANIFOLD_EDGE", "At least one edge belongs to more than two faces.")
    if data["transform_determinant"] < 0:
        flag("MIRRORED_TRANSFORM", "World transform has negative determinant; inspect export orientation.")
    return data, findings, center, size.length, points


def framing(previous, center, diagonal, resolution):
    if previous:
        prior = json.loads(previous.read_text(encoding="utf-8"))
        if prior.get("schema_version") != SCHEMA:
            raise ValueError("Unsupported prior review schema.")
        frame = prior["framing"]
        coords = frame["center"]
        if len(coords) != 3 or not all(type(c) in (float, int) and math.isfinite(c) for c in coords):
            raise ValueError("Invalid prior framing center.")
        scale = frame["ortho_scale"]
        if type(scale) not in (float, int) or not math.isfinite(scale) or scale <= 0:
            raise ValueError("Invalid prior orthographic scale.")
        if resolution is not None and resolution != frame["resolution"]:
            raise ValueError("Resolution conflicts with the prior review.")
        center, resolution = Vector(coords), frame["resolution"]
    else:
        scale = diagonal * 1.20
        if not scale:
            raise ValueError("All vertices coincide; provide prior framing or repair the input.")
        resolution = 384 if resolution is None else resolution
    if type(resolution) is not int or not 32 <= resolution <= 4096:
        raise ValueError("Resolution must be an integer from 32 to 4096.")
    return {"center": vector_list(center), "ortho_scale": scale, "resolution": resolution}


def link(scene, name, data):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def render_views(mesh, transform, frame, points, folder):
    scene = bpy.data.scenes.new("Mesh inspection")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.seed = 0
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = frame["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.dither_intensity = 0
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.world = bpy.data.worlds.new("Review background")
    scene.world.color = (0.16, 0.16, 0.16)
    target = link(scene, "Evaluated geometry", mesh)
    # Assigning matrix_world to an unparented object decomposes shear into TRS.
    # Keep the evaluated affine matrix intact for children of nonuniformly scaled parents.
    target.parent = link(scene, "World basis", None)
    target.matrix_parent_inverse = transform
    clay = bpy.data.materials.new("Review clay")
    clay.diffuse_color = (0.55, 0.55, 0.55, 1)
    mesh.materials.clear()
    mesh.materials.append(clay)
    for polygon in mesh.polygons:
        polygon.material_index = 0
    # A sun uses constant illumination independent of the mesh's position and dimensions.
    for name, direction, power in (("Key", (3, -5, 6), 3.0), ("Fill", (-3, 2, 3), 1.2)):
        light = bpy.data.lights.new(name, "SUN")
        light.energy = power
        link(scene, name, light).rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.cameras.new("Orthographic inspection")
    scene.camera = link(scene, camera.name, camera)
    scale = frame["ortho_scale"]
    camera.type, camera.ortho_scale = "ORTHO", scale
    camera.clip_start, camera.clip_end = scale * 0.001, scale * 10
    center = Vector(frame["center"])
    clipped = []
    for name, direction in VIEWS.items():
        axis = Vector(direction).normalized()
        scene.camera.location = center + axis * (3 * scale)
        scene.camera.rotation_euler = (0, 0, 0) if name == "top" else (-axis).to_track_quat("-Z", "Y").to_euler()
        inverse = scene.camera.rotation_euler.to_matrix().transposed()
        for point in points:
            x, y, z = inverse @ (point - scene.camera.location)
            if max(abs(x), abs(y)) > scale * 0.5 or not camera.clip_start <= -z <= camera.clip_end:
                clipped.append(name)
                break
        image = folder / (name + ".png")
        scene.render.filepath = str(image)
        result = bpy.ops.render.render(scene=scene.name, write_still=True)
        if "FINISHED" not in result or not image.is_file() or not image.stat().st_size:
            raise RuntimeError(f"Missing or incomplete render for {name}.")
    return clipped


def review(args):
    source, output = args.input.resolve(), args.output.resolve()
    if not bpy.app.background or source.suffix.lower() != ".blend" or not source.is_file():
        raise ValueError("Use background Blender with an existing .blend input.")
    if args.output.is_symlink() or output.exists():
        raise FileExistsError(f"Choose a fresh output directory: {output}")
    with source.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    obj = bpy.context.view_layer.objects.get(args.object)
    if obj is None or obj.type != "MESH":
        raise ValueError(f"Mesh {args.object!r} is unavailable in the saved active scene/view layer.")
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    transform = evaluated.matrix_world.copy()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    metrics, findings, center, diagonal, points = inspect_mesh(mesh, transform)
    frame = framing(args.framing_from, center, diagonal, args.resolution)
    manifest = {"schema_version": SCHEMA, "object": obj.name, "source_file": source.name,
                "source_sha256": digest.hexdigest(), "blender_version": bpy.app.version_string,
                "scene": scene.name, "frame": scene.frame_current, "unit_system": scene.unit_settings.system,
                "unit_scale_length": scene.unit_settings.scale_length, "mesh": metrics, "findings": findings,
                "framing": frame, "views": {key: key + ".png" for key in VIEWS}}
    output.parent.mkdir(parents=True, exist_ok=True)
    # Render beside the destination; publish only a complete bundle. Concurrent publishers
    # cannot replace a completed (nonempty) directory.
    with TemporaryDirectory(prefix=".mesh-review-", dir=output.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir()
        clipped = render_views(mesh, transform, frame, points, bundle)
        if clipped:
            findings.append({"code": "OUTSIDE_FRAMING", "message": "Geometry extends beyond the fixed camera.",
                             "views": clipped})
        (bundle / "review.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False)
                                             + "\n", encoding="utf-8")
        if output.exists():
            raise FileExistsError(output)
        bundle.rename(output)
    print(f"Inspection: {len(VIEWS)} views, {len(findings)} finding(s); {output / 'review.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="source .blend (opened read-only in memory)")
    parser.add_argument("--object", required=True, help="exact mesh object name in the saved active view layer")
    parser.add_argument("--output", required=True, type=Path, help="new evidence directory")
    parser.add_argument("--resolution", type=int, help="square image size (default 384; inherited from prior)")
    parser.add_argument("--framing-from", type=Path, help="reuse another review.json's exact world framing")
    review(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
