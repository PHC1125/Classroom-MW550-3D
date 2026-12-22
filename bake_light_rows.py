import os
import sys
import json
import time
import traceback
import numpy as np
import bpy

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from bake_and_export import (
    ensure_explicit_uvmap_on_textured_materials,
    prepare_group_bake_uv_smart,
    prepare_chairs_tiled_uvs,
    _create_bake_proxy,
    setup_realtime_glass_materials,
    assign_baked_material_and_clean_uvs,
)
from build_and_bake_variants import (
    _make_off_fluorescent_material,
    apply_slides_and_whiteboards,
    classify_mesh_objects_with_displays,
    prepare_displays_atlas_uv,
)

BLEND_BASE = os.path.join(PROJECT_DIR, "Classroom MW 550.blend")
LOG_PATH = os.path.join(PROJECT_DIR, "light_rows_bake_log.txt")
RENDERS_DIR = os.path.join(PROJECT_DIR, "renders", "lighting")
LIGHTMAPS_DIR = os.path.join(PROJECT_DIR, "web", "public", "lightmaps")
GLB_OUT = os.path.join(PROJECT_DIR, "web", "public", "models", "classroom_mw550_interactive.glb")

MAX_RAD = 6.0
GAMMA = 2.2
EXPOSURE = -0.02

# 4 ceiling rows from front (+Y=8.70m) to back (+Y=1.50m)
ROW_TROFFERS = {
    1: ("Troffer_03", "Troffer_07", "Troffer_11"),
    2: ("Troffer_02", "Troffer_06", "Troffer_10"),
    3: ("Troffer_01", "Troffer_05", "Troffer_09"),
    4: ("Troffer_00", "Troffer_04", "Troffer_08"),
}

BASE_AREA_LIGHTS = {
    "AdjRight_Area_6.2": 24.0,
    "AdjRight_Area_3.2": 24.0,
    "AdjBack_Area_-1.4": 16.0,
    "AdjBack_Area_2.2": 16.0,
}


def log(msg):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def _set_material_emission(mat_name, strength):
    mat = bpy.data.materials.get(mat_name)
    if mat and mat.use_nodes:
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs["Emission Strength"].default_value = strength


def set_lighting_state(active_rows_set, base_on, mat_on, mat_off, troffer_tube_slot):
    """Configure exact emissive troffers, area lights, and base emitters for a lighting state."""
    for r in (1, 2, 3, 4):
        is_on = r in active_rows_set
        target_mat = mat_on if is_on else mat_off
        energy = 68.0 if is_on else 0.0
        for tname in ROW_TROFFERS[r]:
            tobj = bpy.data.objects.get(tname)
            if tobj and tobj.type == 'MESH' and tname in troffer_tube_slot:
                tobj.data.materials[troffer_tube_slot[tname]] = target_mat
            lobj = bpy.data.objects.get(f"{tname}_AreaLight")
            if lobj and lobj.type == 'LIGHT':
                lobj.data.energy = energy

    for lname, nom_energy in BASE_AREA_LIGHTS.items():
        lobj = bpy.data.objects.get(lname)
        if lobj and lobj.type == 'LIGHT':
            lobj.data.energy = nom_energy if base_on else 0.0

    _set_material_emission("Mat_Light_Corridor_Emissive", 4.5 if base_on else 0.0)
    _set_material_emission("Mat_Screen_Slides", 1.45 if base_on else 0.0)
    _set_material_emission("Mat_Projector_Lens", 9.0 if base_on else 0.0)

    world = bpy.context.scene.world
    if world and world.use_nodes:
        bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if bg:
            bg.inputs["Strength"].default_value = 0.05 if base_on else 0.0


def save_linear_webp(img_hdr, out_path, res):
    """Encode HDR linear bake array with gamma 2.2 / MAX_RAD and save cleanly as lossless-range WEBP."""
    scene = bpy.context.scene
    vs = scene.view_settings
    prev_vt = vs.view_transform
    prev_look = vs.look
    prev_exp = vs.exposure
    prev_gam = vs.gamma

    n_pix = res * res * 4
    arr = np.empty(n_pix, dtype=np.float32)
    img_hdr.pixels.foreach_get(arr)
    arr = arr.reshape((res, res, 4))

    rgb = np.clip(arr[:, :, :3], 0.0, MAX_RAD) / MAX_RAD
    enc = np.power(rgb, 1.0 / GAMMA)
    out_arr = np.ones((res, res, 4), dtype=np.float32)
    out_arr[:, :, :3] = enc

    img_out = bpy.data.images.new(
        name="_WEBP_TMP",
        width=res,
        height=res,
        alpha=False,
        float_buffer=False,
    )
    img_out.colorspace_settings.name = 'Non-Color'
    img_out.pixels.foreach_set(out_arr.ravel())

    vs.view_transform = 'Raw'
    try:
        vs.look = 'None'
    except Exception:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.quality = 95
    img_out.save_render(filepath=out_path, scene=scene)
    bpy.data.images.remove(img_out)

    # Restore photographic AgX view settings
    vs.view_transform = prev_vt
    try:
        vs.look = prev_look
    except Exception:
        pass
    vs.exposure = prev_exp
    vs.gamma = prev_gam


def bake_pass_atlas(pass_name, group_name, objs, res, out_name=None, samples=192, threshold=0.01):
    """Bake one additive linear light pass for one atlas group and write WebP."""
    t0 = time.time()
    save_name = out_name or group_name
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.adaptive_threshold = threshold
    proxy_obj, group_mats = _create_bake_proxy(f"{pass_name}_{save_name}", objs)

    img_hdr = bpy.data.images.new(
        name=f"_HDR_{pass_name}_{save_name}",
        width=res,
        height=res,
        alpha=False,
        float_buffer=True,
    )

    temp_nodes = []
    for mat in group_mats:
        if not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        for n in nt.nodes:
            n.select = False
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.name = "__BAKE_TARGET__"
        tex_n.image = img_hdr
        tex_n.location = (600, -400)
        tex_n.select = True
        nt.nodes.active = tex_n
        temp_nodes.append((nt, tex_n))

    for obj in objs:
        obj.hide_render = True

    bpy.ops.object.select_all(action='DESELECT')
    proxy_obj.select_set(True)
    bpy.context.view_layer.objects.active = proxy_obj

    scene = bpy.context.scene
    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_diffuse = True
    scene.render.bake.use_pass_glossy = True
    scene.render.bake.use_pass_transmission = True
    scene.render.bake.use_pass_emit = True
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = 'EXTEND'
    scene.render.bake.view_from = 'ABOVE_SURFACE'

    bpy.ops.object.bake(type='COMBINED')

    for obj in objs:
        obj.hide_render = False
    proxy_mesh = proxy_obj.data
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(proxy_mesh)

    for nt, tex_n in temp_nodes:
        nt.nodes.remove(tex_n)

    out_webp = os.path.join(LIGHTMAPS_DIR, pass_name, f"{save_name}.webp")
    save_linear_webp(img_hdr, out_webp, res)
    bpy.data.images.remove(img_hdr)

    log(f"    [{pass_name}] {save_name} ({res}x{res}, {samples} spp) in {time.time() - t0:.1f}s")


def make_placeholder_baked_material(group_name):
    """Lightweight Principled BSDF placeholder material for the interactive GLB (maps bound in Three.js)."""
    mat_name = f"Mat_Baked_{group_name}"
    if mat_name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[mat_name], do_unlink=True)
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = (0.5, 0.5, 0.5, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def main():
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=== Classroom MW 550 Multi-Row Lighting Bake & Renders ===\n")

    t_start = time.time()
    try:
        log(f"Opening {BLEND_BASE}")
        bpy.ops.wm.open_mainfile(filepath=BLEND_BASE)

        scene = bpy.context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'GPU'
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'OPTIX')

        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_min_samples = 32
        scene.cycles.use_denoising = True
        try:
            scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        except Exception:
            scene.cycles.denoiser = 'OPTIX'
        if hasattr(scene.cycles, 'denoising_input_passes'):
            try:
                scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
            except Exception:
                pass
        if hasattr(scene.cycles, 'denoising_prefilter'):
            try:
                scene.cycles.denoising_prefilter = 'ACCURATE'
            except Exception:
                pass
        if hasattr(scene.cycles, 'denoising_use_gpu'):
            try:
                scene.cycles.denoising_use_gpu = True
            except Exception:
                pass
        log(
            f"Denoiser={scene.cycles.denoiser}, "
            f"passes={getattr(scene.cycles, 'denoising_input_passes', 'n/a')}, "
            f"prefilter={getattr(scene.cycles, 'denoising_prefilter', 'n/a')}, "
            f"use_gpu={getattr(scene.cycles, 'denoising_use_gpu', 'n/a')}"
        )
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 8

        scene.view_settings.view_transform = 'AgX'
        for look_name in ('AgX - Medium High Contrast', 'AgX - Base Contrast', 'None'):
            try:
                scene.view_settings.look = look_name
                break
            except Exception:
                continue
        scene.view_settings.exposure = EXPOSURE
        scene.view_settings.gamma = 1.0

        # Apply slides & whiteboards (keep all 4 rows ON initially)
        apply_slides_and_whiteboards(front_row_off=False)
        _set_material_emission("Mat_Screen_Slides", 1.45)

        mat_on = bpy.data.materials.get("Mat_Light_Fluorescent_Emissive")
        mat_off = _make_off_fluorescent_material()
        if mat_on is None:
            raise RuntimeError("Mat_Light_Fluorescent_Emissive not found")

        # Record which material slot on each Troffer_* mesh holds the emissive tube shader
        troffer_tube_slot = {}
        for r, tnames in ROW_TROFFERS.items():
            for tname in tnames:
                tobj = bpy.data.objects.get(tname)
                if tobj and tobj.type == 'MESH':
                    for idx, m in enumerate(tobj.data.materials):
                        if m and m.name == "Mat_Light_Fluorescent_Emissive":
                            troffer_tube_slot[tname] = idx
                            break
        log(f"Indexed {len(troffer_tube_slot)} troffer tube slots across 4 rows.")

        with_stills = "--with-stills" in sys.argv
        if with_stills:
            # ------------------------------------------------------------------
            # 1. Save 3 new unbaked .blend lighting presets
            # ------------------------------------------------------------------
            blend_presets = [
                ("Classroom MW 550_slides_rows12_off.blend", {3, 4}),
                ("Classroom MW 550_slides_rows123_off.blend", {4}),
                ("Classroom MW 550_slides_projector_only.blend", set()),
            ]
            for bname, rows in blend_presets:
                set_lighting_state(rows, True, mat_on, mat_off, troffer_tube_slot)
                out_b = os.path.join(PROJECT_DIR, bname)
                bpy.ops.file.pack_all()
                bpy.ops.wm.save_as_mainfile(filepath=out_b)
                log(f"Saved preset blend: {bname}")

            # ------------------------------------------------------------------
            # 2. Render 5 Cycles reference PNGs (1280x720, 96 samples)
            # ------------------------------------------------------------------
            os.makedirs(RENDERS_DIR, exist_ok=True)
            cam = bpy.data.objects.get("Cam_01_BackLeft_To_Front")
            if cam:
                scene.camera = cam
            scene.render.resolution_x = 1280
            scene.render.resolution_y = 720
            scene.render.resolution_percentage = 100
            scene.render.image_settings.file_format = 'PNG'
            scene.render.image_settings.color_mode = 'RGB'
            scene.cycles.samples = 96
            scene.cycles.adaptive_threshold = 0.02

            render_states = [
                ("01_all_rows_on.png", {1, 2, 3, 4}),
                ("02_row1_off.png", {2, 3, 4}),
                ("03_rows12_off.png", {3, 4}),
                ("04_rows123_off.png", {4}),
                ("05_projector_only.png", set()),
            ]
            for rname, rows in render_states:
                t_r = time.time()
                set_lighting_state(rows, True, mat_on, mat_off, troffer_tube_slot)
                rpath = os.path.join(RENDERS_DIR, rname)
                scene.render.filepath = rpath
                bpy.ops.render.render(write_still=True)
                log(f"Rendered {rname} in {time.time() - t_r:.1f}s")
        else:
            log("Skipping preset blends & reference PNG stills (pass --with-stills to regenerate).")

        # ------------------------------------------------------------------
        # 3. Unwrap all 7 atlases ONCE so all 5 additive passes share exact UVs
        # ------------------------------------------------------------------
        ensure_explicit_uvmap_on_textured_materials()
        groups = classify_mesh_objects_with_displays()
        for gname in ("Atlas_WallsFloor", "Atlas_Ceiling", "Atlas_Furniture"):
            prepare_group_bake_uv_smart(gname, groups[gname])
        prepare_displays_atlas_uv(groups["Atlas_Displays"])
        prepare_chairs_tiled_uvs({
            "Atlas_Chairs_A": groups["Atlas_Chairs_A"],
            "Atlas_Chairs_B": groups["Atlas_Chairs_B"],
            "Atlas_Chairs_C": groups["Atlas_Chairs_C"],
        })

        # ------------------------------------------------------------------
        # 4. Bake 5 additive linear lightmap passes (high-sample OIDN) + chair-free floor
        # ------------------------------------------------------------------
        atlas_res = {
            "Atlas_WallsFloor": 2048,
            "Atlas_Displays": 2048,
            "Atlas_Ceiling": 1536,
            "Atlas_Furniture": 1536,
            "Atlas_Chairs_A": 1536,
            "Atlas_Chairs_B": 1536,
            "Atlas_Chairs_C": 1536,
        }
        atlas_samples = {
            "Atlas_WallsFloor": (192, 0.01),
            "Atlas_Displays": (192, 0.01),
            "Atlas_Ceiling": (192, 0.01),
            "Atlas_Furniture": (192, 0.01),
            "Atlas_Chairs_A": (128, 0.012),
            "Atlas_Chairs_B": (128, 0.012),
            "Atlas_Chairs_C": (128, 0.012),
        }
        bake_passes = [
            ("base", set(), True),
            ("row1", {1}, False),
            ("row2", {2}, False),
            ("row3", {3}, False),
            ("row4", {4}, False),
        ]
        for pass_name, rows, base_on in bake_passes:
            t_p = time.time()
            log(f"Baking pass [{pass_name}] (rows={sorted(rows)}, base_on={base_on})...")
            set_lighting_state(rows, base_on, mat_on, mat_off, troffer_tube_slot)
            for gname, gobjs in groups.items():
                if not gobjs:
                    continue
                spp, thr = atlas_samples[gname]
                bake_pass_atlas(pass_name, gname, gobjs, atlas_res[gname], samples=spp, threshold=thr)
            log(f"  Pass [{pass_name}] complete in {time.time() - t_p:.1f}s")

        # Bake spotless chair-free Atlas_WallsFloor_noc for Co-creation Mode
        chair_objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('Chair_')]
        log(f"Hiding {len(chair_objs)} Chair_* objects to bake chair-free Atlas_WallsFloor_noc...")
        for ch in chair_objs:
            ch.hide_render = True
        for pass_name, rows, base_on in bake_passes:
            set_lighting_state(rows, base_on, mat_on, mat_off, troffer_tube_slot)
            bake_pass_atlas(
                pass_name,
                "Atlas_WallsFloor",
                groups["Atlas_WallsFloor"],
                atlas_res["Atlas_WallsFloor"],
                out_name="Atlas_WallsFloor_noc",
                samples=192,
                threshold=0.01,
            )
        for ch in chair_objs:
            ch.hide_render = False

        # Write lightmap manifest JSON for Three.js
        os.makedirs(LIGHTMAPS_DIR, exist_ok=True)
        manifest_path = os.path.join(LIGHTMAPS_DIR, "manifest.json")
        manifest = {
            "maxRad": MAX_RAD,
            "gamma": GAMMA,
            "exposure": EXPOSURE,
            "passes": ["base", "row1", "row2", "row3", "row4"],
            "atlases": list(atlas_res.keys()),
            "coCreateFloorAtlas": "Atlas_WallsFloor_noc",
        }
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2)
        log(f"Wrote manifest: {manifest_path}")

        # ------------------------------------------------------------------
        # 5. Export lightweight interactive Draco GLB with clean BakeUV -> UVMap
        # ------------------------------------------------------------------
        for gname, gobjs in groups.items():
            if not gobjs:
                continue
            pmat = make_placeholder_baked_material(gname)
            assign_baked_material_and_clean_uvs(gobjs, pmat)

        frosted_src = os.path.join(PROJECT_DIR, "baked_maps", "tex_frosted_stripes.png")
        setup_realtime_glass_materials(frosted_src)

        for obj in list(bpy.data.objects):
            if obj.type == 'LIGHT':
                bpy.data.objects.remove(obj, do_unlink=True)
        for mat in list(bpy.data.materials):
            if mat.users == 0:
                bpy.data.materials.remove(mat)

        os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=GLB_OUT,
            export_format='GLB',
            export_image_format='WEBP',
            export_image_quality=88,
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=6,
            export_texcoords=True,
            export_normals=True,
            export_materials='EXPORT',
            export_cameras=True,
            export_lights=False,
            export_yup=True,
            export_apply=True,
        )
        glb_mb = os.path.getsize(GLB_OUT) / (1024 * 1024)
        log(f"Exported interactive Draco GLB: {GLB_OUT} ({glb_mb:.2f} MB)")
        log(f"TOTAL TIME: {time.time() - t_start:.1f}s")
        log("SUCCESS")
    except Exception as e:
        log("ERROR: " + str(e))
        log(traceback.format_exc())
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
