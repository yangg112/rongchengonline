"""Render the review cameras from the audited detail scene without saving changes."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

views = [
    ("museum-neighbors", "chengdu-museum", 1920, 1350, (5.4,-4.7,15.6), (-20.5,8.65,5.39), 25.5),
    ("ifs-four", "ifs-towers", 1700, 1830, (103.25,-.5,30.5), (144,26.6,11.65), 48.6),
    ("ifs-garden", "ifs-roof", 1780, 1080, (132.4,13.7,13.8), (143.85,26.3,2.77), 28.5),
]
if "--chunxi" in sys.argv:
    views = [
        ("chunxi-east", "ifs-front", 1800, 1152, (120.25,19.92,1.85), (129.35,25.10,1.30), 21),
        ("chunxi-west", "ifs-front", 1800, 1152, (130.95,26.1,3.5), (122.75,21.35,.8), 21),
    ]


def view_point(x, z, elevation):
    return Vector((x,-z,elevation))


scene = bpy.context.scene
out = Path(bpy.data.filepath).parent / "exteriors"
out.mkdir(exist_ok=True)
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 95
scene.render.image_settings.color_mode = "RGB"
for name, camera, width, height, eye, target, focal in views:
    cam = bpy.data.objects["Review | "+camera]
    scene.camera = cam
    cam.location = view_point(*eye)
    cam.rotation_euler = (view_point(*target)-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.lens = focal
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = str(out / (name+".jpg"))
    bpy.ops.render.render(write_still=True)
