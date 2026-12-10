"""Render a Blender scene to transparent PNG frames for the desktop avatar."""
import argparse
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector


def add_camera_and_lights(scene):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in scene.objects:
        if obj.type == "MESH" and not obj.hide_render:
            evaluated = obj.evaluated_get(depsgraph)
            points.extend(evaluated.matrix_world @ Vector(point) for point in evaluated.bound_box)
    if not points:
        raise ValueError("The scene needs a renderable mesh or an active camera.")
    lower = Vector([min(point[i] for point in points) for i in range(3)])
    upper = Vector([max(point[i] for point in points) for i in range(3)])
    center = (lower + upper) / 2
    span = max((upper - lower).length, 0.01)

    camera = bpy.data.objects.new("Companion Camera", bpy.data.cameras.new("Companion Camera"))
    scene.collection.objects.link(camera)
    camera.location = center + Vector((1.0, -3.0, 0.7)) * span
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = span * 1.12
    camera.data.clip_end = max(1000, span * 10)
    camera.data.clip_start = min(0.01, span / 10)
    scene.camera = camera

    if not any(obj.type == "LIGHT" and not obj.hide_render for obj in scene.objects):
        for name, offset, strength in (
            ("Key", (0, -1.4, 1.8), 240),
            ("Fill", (1.3, -0.6, 0.5), 110),
            ("Rim", (-1.0, 1.3, 1.1), 180),
        ):
            data = bpy.data.lights.new(name, "AREA")
            data.energy = strength * span**2
            data.shape = "DISK"
            data.size = 1.2 * span
            light = bpy.data.objects.new(name, data)
            scene.collection.objects.link(light)
            light.location = center + Vector(offset) * span
            light.rotation_euler = (center - light.location).to_track_quat("-Z", "Y").to_euler()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=1)
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--auto-camera", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if args.end < args.start or min(args.step, args.size, args.samples) < 1:
        parser.error("Use an end frame at or after the start, and positive step, size and samples.")

    output = args.out.resolve()
    if output.exists():
        parser.error(f"Choose a new output directory. {output} already exists.")
    output.parent.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    scene.frame_set(args.start)
    if not scene.camera or args.auto_camera:
        add_camera_and_lights(scene)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.use_border = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    with tempfile.TemporaryDirectory(prefix=".render-", dir=output.parent) as temporary:
        frames = Path(temporary) / "frames"
        frames.mkdir()
        for index, frame in enumerate(range(args.start, args.end + 1, args.step), 1):
            scene.frame_set(frame)
            scene.render.filepath = str(frames / f"frame-{index:06d}.png")
            bpy.ops.render.render(write_still=True)
        if output.exists():
            raise FileExistsError(output)
        frames.rename(output)
    print(f"Sprite frames written to {output}")


if __name__ == "__main__":
    main()
