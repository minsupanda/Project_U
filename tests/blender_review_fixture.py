"""Create or repair a disposable mesh for the Blender review integration test."""
from pathlib import Path
from array import array
import json
import sys

import bpy


def set_uv(mesh):
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="QA_Grid")
    for face in mesh.polygons:
        col, row = face.index % 3, face.index // 3
        for loop, (u, v) in zip(face.loop_indices, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            uv.data[loop].uv = ((col + 0.1 + 0.8 * u) / 3, (row + 0.1 + 0.8 * v) / 2)


def flip_front(mesh):
    min(mesh.polygons, key=lambda face: face.center.y).flip()
    mesh.update()


def save_new(path):
    if path.exists():
        raise FileExistsError(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=True)


def prepare(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.25, -0.5, 0.75))
    obj = bpy.context.object
    obj.name = "QA_Mesh"
    mesh = obj.data
    for vert in mesh.vertices:
        vert.co.x *= 2
        vert.co.z = vert.co.z * 1.5 + 0.75  # Base pivot, distinct from the bounds center.
    mesh.update()
    set_uv(mesh)
    obj.modifiers.new(name="QA_Triangulation", type="TRIANGULATE")
    # If the renderer leaks other scene meshes, this box obscures the subject.
    bpy.ops.mesh.primitive_cube_add(size=40, location=obj.location)
    bpy.context.object.name = "QA_Excluded"
    save_new(folder / "reference.blend")
    for vert in mesh.vertices:
        vert.co.x *= 1.25
    flip_front(mesh)
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    save_new(folder / "before.blend")


def repair(folder):
    bpy.ops.wm.open_mainfile(filepath=str(folder / "before.blend"), use_scripts=False)
    mesh = bpy.data.objects["QA_Mesh"].data
    for vert in mesh.vertices:
        vert.co.x /= 1.25
    flip_front(mesh)
    set_uv(mesh)
    save_new(folder / "after.blend")


def read_rgb(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        pixels = array("f", [0.0]) * len(image.pixels)
        image.pixels.foreach_get(pixels)
        return pixels
    finally:
        bpy.data.images.remove(image)


def measure_pixels(folder):
    # Compare decoded RGB pixels rather than PNG file hashes, which include metadata.
    measurements = {}
    for view in ("front", "right", "top", "iso"):
        reference, before, after = [
            read_rgb(folder / stage / (view + ".png")) for stage in ("reference", "before", "after")
        ]
        if len(before) != len(reference) or len(after) != len(reference) or not reference:
            raise ValueError("Expected equally sized nonempty images")
        pixel_count = len(reference) // 4
        differences = {}
        for label, other in [("before", before), ("after", after)]:
            changed = sum(
                any(abs(reference[i + channel] - other[i + channel]) > 2 / 255 for channel in range(3))
                for i in range(0, len(reference), 4)
            )
            differences[label] = changed / pixel_count
        differences["reference_red_range"] = max(reference[::4]) - min(reference[::4])
        measurements[view] = differences
    with (folder / "pixel-check.json").open("x", encoding="utf-8") as stream:
        json.dump(measurements, stream, indent=2)


if __name__ == "__main__":
    operation, directory = sys.argv[sys.argv.index("--") + 1:]
    {"prepare": prepare, "repair": repair, "measure": measure_pixels}[operation](
        Path(directory).resolve()
    )
