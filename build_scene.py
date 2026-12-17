import os
import sys
import math
import traceback

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import bpy
from mathutils import Vector

from textures import generate_all_textures
from materials import build_all_materials, verify_all_principled_bsdf
from geometry_room import build_room, get_or_create_collection
from geometry_furniture import build_all_furniture


def clear_scene():
    """Remove all default objects, meshes, materials, lights, cameras, and collections cleanly."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for block in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.images,
    ):
        for item in list(block):
            item.use_fake_user = False
            block.remove(item, do_unlink=True)


def setup_world():
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Classroom_World")
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.01, 0.01, 0.012, 1.0)
    bg.inputs["Strength"].default_value = 0.05
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_aimed_camera(col, name, location, target, lens_mm=18.0, sensor_w=36.0, roll_deg=0.0):
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.sensor_width = sensor_w
    cdata.clip_start = 0.05
    cdata.clip_end = 100.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cobj.rotation_euler = rot_quat.to_euler()
    if abs(roll_deg) > 1e-4:
        cobj.rotation_euler.rotate_axis('Z', math.radians(roll_deg))
    col.objects.link(cobj)
    return cobj


def setup_cameras():
    cam_col = get_or_create_collection("05_Cameras")
    cams = []

    # Camera 1: Matches Reference Photo 1 (back-left looking diagonally to front projection screen & podium)
    cams.append(add_aimed_camera(
        cam_col,
        "Cam_01_BackLeft_To_Front",
        location=(-3.32, 0.28, 1.48),
        target=(0.10, 6.80, 1.24),
        lens_mm=17.5,
    ))

    # Camera 2: Matches Reference Photo 2 (front-left-center looking across front door + switches + 4-panel frosted glass + back door + projector)
    cams.append(add_aimed_camera(
        cam_col,
        "Cam_02_Front_To_GlassWall",
        location=(-0.55, 9.28, 1.56),
        target=(3.45, 3.65, 1.28),
        lens_mm=16.5,
    ))

    # Camera 3: Matches Reference Photo 3 (front-right corner wide view looking back across podium, 3 whiteboards & back windows)
    cams.append(add_aimed_camera(
        cam_col,
        "Cam_03_FrontRight_Wide",
        location=(3.10, 9.10, 1.66),
        target=(-0.85, 2.75, 1.15),
        lens_mm=15.5,
    ))

    # Camera 4: Matches Reference Photos 4 & 5 (front-right-center medium-wide view across chairs to back windows & whiteboards)
    cams.append(add_aimed_camera(
        cam_col,
        "Cam_04_FrontCenter_To_Back",
        location=(2.15, 7.55, 1.56),
        target=(-0.82, 2.25, 1.22),
        lens_mm=21.0,
    ))

    bpy.context.scene.camera = cams[0]
    return cams


def setup_render(mode="preview"):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'

    # Configure RTX 4070 OPTIX GPU rendering
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    gpu_enabled = False
    for d in prefs.devices:
        if d.type == 'OPTIX':
            d.use = True
            gpu_enabled = True
        else:
            d.use = False
    if not gpu_enabled:
        prefs.compute_device_type = 'CUDA'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'CUDA')
    scene.cycles.device = 'GPU'

    # Quality & path tracing settings
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015 if mode == "final" else 0.03
    scene.cycles.samples = 192 if mode == "final" else 48
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPTIX'
    except Exception:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'

    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_direct = 12.0
    scene.cycles.sample_clamp_indirect = 8.0

    # Color management: AgX for natural photographic dynamic range
    scene.view_settings.view_transform = 'AgX'
    for look_name in ('AgX - Medium High Contrast', 'AgX - Base Contrast', 'None'):
        try:
            scene.view_settings.look = look_name
            break
        except Exception:
            continue
    scene.view_settings.exposure = -0.02
    scene.view_settings.gamma = 1.0

    # Resolution
    if mode == "final":
        scene.render.resolution_x = 1600
        scene.render.resolution_y = 900
    else:
        scene.render.resolution_x = 1024
        scene.render.resolution_y = 576
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'


def main():
    log_path = os.path.join(PROJECT_DIR, "build_log.txt")
    logs = []
    try:
        mode = "preview"
        if "--mode" in sys.argv:
            idx = sys.argv.index("--mode")
            if idx + 1 < len(sys.argv):
                mode = sys.argv[idx + 1]

        logs.append(f"Starting Classroom 3D build (mode={mode})")
        clear_scene()
        setup_world()

        tex_dir = os.path.join(PROJECT_DIR, "textures")
        textures = generate_all_textures(tex_dir)
        logs.append(f"Generated {len(textures)} packed textures.")

        mats = build_all_materials(textures)
        logs.append(f"Created {len(mats)} Principled BSDF materials.")

        build_room(mats)
        build_all_furniture(mats)
        cams = setup_cameras()
        setup_render(mode=mode)

        # Verify 100% of materials use ONLY Principled BSDF
        issues = verify_all_principled_bsdf()
        logs.append(f"Total materials in file: {len(bpy.data.materials)}")
        logs.append(f"Principled BSDF audit issues: {issues}")
        if issues:
            raise RuntimeError(f"Non-Principled materials found: {issues}")

        # Log clean collection/object structure audit
        logs.append(f"Total objects in scene: {len(bpy.data.objects)}")
        for col in bpy.data.collections:
            names = sorted(o.name for o in col.objects)
            logs.append(f"  Collection [{col.name}] ({len(names)} objects): {', '.join(names[:12])}{' ...' if len(names) > 12 else ''}")
        leftover_tmp = [o.name for o in bpy.data.objects if "_tmp_" in o.name or o.type == 'EMPTY']
        if leftover_tmp:
            raise RuntimeError(f"Unexpected temporary/empty objects remaining: {leftover_tmp}")

        # Pack all external data and save .blend
        bpy.ops.file.pack_all()
        blend_path = os.path.join(PROJECT_DIR, "Classroom MW 550.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        logs.append(f"Saved blend file: {blend_path}")

        # Render all 4 reference-matching angles
        render_dir = os.path.join(PROJECT_DIR, "renders", mode)
        os.makedirs(render_dir, exist_ok=True)
        for cam in cams:
            bpy.context.scene.camera = cam
            out_file = os.path.join(render_dir, f"{cam.name}.png")
            bpy.context.scene.render.filepath = out_file
            bpy.ops.render.render(write_still=True)
            logs.append(f"Rendered: {out_file}")

        logs.append("SUCCESS")
    except Exception as e:
        logs.append("ERROR: " + str(e))
        logs.append(traceback.format_exc())
    finally:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(logs) + "\n")
        os._exit(0)


if __name__ == "__main__":
    main()
