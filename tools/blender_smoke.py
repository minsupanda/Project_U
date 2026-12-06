"""Render four reference tones and check the saved PNG through Blender's image API."""

import argparse
from pathlib import Path
from shutil import copyfileobj
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector


def render(output, temporary):
    if not bpy.app.background:
        raise RuntimeError("Run the probe in a separate background Blender process")
    if output.suffix.lower() != ".png":
        raise ValueError("Use a PNG output path")
    if output.exists():
        raise FileExistsError(output)

    scene = bpy.data.scenes.new("Project_U_RenderProbe")
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 256
    scene.render.resolution_y = 64
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.dither_intensity = 0
    camera = bpy.data.cameras.new("Orthographic")
    camera.type = "ORTHO"
    camera.ortho_scale = 4
    scene.camera = bpy.data.objects.new("Camera", camera)
    scene.collection.objects.link(scene.camera)
    scene.camera.location = Vector((0, 0, 2))

    tones = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0.18, 0.18, 0.18)]
    for index, color in enumerate(tones):
        x = index - 2
        mesh = bpy.data.meshes.new("Sample")
        mesh.from_pydata([(x, -1, 0), (x + 1, -1, 0), (x + 1, 1, 0), (x, 1, 0)], [], [(0, 1, 2, 3)])
        material = bpy.data.materials.new("Sample")
        material.use_nodes = True
        nodes = material.node_tree.nodes
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (*color, 1)
        material.node_tree.links.new(emission.outputs[0], nodes["Material Output"].inputs["Surface"])
        mesh.materials.append(material)
        scene.collection.objects.link(bpy.data.objects.new("Sample", mesh))

    output.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(temporary)
    bpy.ops.render.render(scene=scene.name, write_still=True)
    saved = bpy.data.images.load(str(temporary), check_existing=False)
    saved.colorspace_settings.name = "Non-Color"
    if tuple(saved.size) != (256, 64):
        raise RuntimeError(f"Unexpected dimensions {tuple(saved.size)}")
    pixels = saved.pixels[:]
    for index, color in enumerate(tones):
        offset = (32 * 256 + 32 + 64 * index) * 4
        actual = pixels[offset:offset + 3]
        encoded = [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in color]
        if any(abs(a - b) > 1.1 / 255 for a, b in zip(actual, encoded)):
            raise RuntimeError(f"Sample {index}: got {actual}, expected sRGB {encoded}")
    with temporary.open("rb") as source, output.open("xb") as dest:
        copyfileobj(source, dest)
    print(f"PASS Blender {bpy.app.version_string}, Cycles, 256x64 PNG, 4/4 sRGB samples")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    with TemporaryDirectory() as folder:
        render(args.output.resolve(), Path(folder) / "samples.png")
