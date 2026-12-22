import os
import sys
import math
import time
import traceback
import numpy as np
import bpy
import bmesh

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
BLEND_IN = os.path.join(PROJECT_DIR, "Classroom MW 550.blend")
BLEND_BAKED_OUT = os.path.join(PROJECT_DIR, "Classroom MW 550_baked.blend")
BAKE_DIR = os.path.join(PROJECT_DIR, "baked_maps")
GLB_OUT = os.path.join(PROJECT_DIR, "web", "public", "models", "classroom_mw550.glb")
LOG_PATH = os.path.join(PROJECT_DIR, "bake_log.txt")


GLASS_PARTITION_NAMES = {f"GlassPartition_Panel_{i}" for i in range(4)}
GLASS_WINDOW_NAMES = {
    "BackWin0_Glass_0", "BackWin0_Glass_1",
    "BackWin1_Glass_0", "BackWin1_Glass_1",
}
ALL_GLASS_NAMES = GLASS_PARTITION_NAMES | GLASS_WINDOW_NAMES


def log(msg):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def generate_frosted_stripes_png(out_path):
    """Generate an RGBA PNG matching the 4-panel horizontal frosted privacy glass stripes."""
    w, h = 256, 1024
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    zs = np.linspace(2.26, 0.02, h)

    for r, z in enumerate(zs):
        in_band = (0.30 <= z <= 2.02)
        phase = (z * 21.0) % 1.0
        is_frosted = in_band and (phase >= 0.28)
        if is_frosted:
            rgba[r, :, 0] = 198
            rgba[r, :, 1] = 212
            rgba[r, :, 2] = 205
            rgba[r, :, 3] = 178
        else:
            rgba[r, :, 0] = 118
            rgba[r, :, 1] = 160
            rgba[r, :, 2] = 148
            rgba[r, :, 3] = 74

    img = bpy.data.images.new("tex_frosted_stripes_baked", width=w, height=h, alpha=True)
    flipped = np.flipud(rgba).astype(np.float32) / 255.0
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = out_path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def ensure_explicit_uvmap_on_textured_materials():
    """Pin all existing image-textured materials to 'UVMap' so baking to 'BakeUV' reads the right UVs."""
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        for node in list(nt.nodes):
            if node.type == 'TEX_IMAGE' and not node.inputs["Vector"].is_linked:
                uv_node = nt.nodes.new("ShaderNodeUVMap")
                uv_node.uv_map = "UVMap"
                uv_node.location = (node.location.x - 220, node.location.y)
                nt.links.new(uv_node.outputs["UV"], node.inputs["Vector"])


def classify_mesh_objects():
    """Group all mesh objects into 6 opaque lightmap atlases + translucent glass."""
    groups = {
        "Atlas_WallsFloor": [],
        "Atlas_Ceiling": [],
        "Atlas_Furniture": [],
        "Atlas_Chairs_A": [],
        "Atlas_Chairs_B": [],
        "Atlas_Chairs_C": [],
    }
    chairs = []

    ceiling_prefixes = (
        "Ceiling_", "AdjBack_Ceiling", "AdjRight_Ceiling",
        "Troffer_", "HVAC_", "Sprinkler_", "Corner_Dome_",
        "BackWall_PTZ_", "AdjBack_Light_", "AdjRight_Light_",
    )
    furniture_col = bpy.data.collections.get("03_Furniture_Props")
    furniture_names = {o.name for o in furniture_col.objects} if furniture_col else set()

    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != 'MESH':
            continue
        if obj.name in ALL_GLASS_NAMES:
            continue
        if obj.name.startswith("Chair_"):
            chairs.append(obj)
        elif obj.name in furniture_names or obj.name.startswith("AdjRoom_Chair_"):
            if obj.name == "Ceiling_Projector":
                groups["Atlas_Ceiling"].append(obj)
            else:
                groups["Atlas_Furniture"].append(obj)
        elif obj.name.startswith(ceiling_prefixes):
            groups["Atlas_Ceiling"].append(obj)
        else:
            groups["Atlas_WallsFloor"].append(obj)

    # Split 41 chairs into 3 atlases: 16 + 16 + 9 (clean 4x4, 4x4, 3x3 UV grids!)
    for idx, ch in enumerate(chairs):
        if idx < 16:
            groups["Atlas_Chairs_A"].append(ch)
        elif idx < 32:
            groups["Atlas_Chairs_B"].append(ch)
        else:
            groups["Atlas_Chairs_C"].append(ch)

    return groups


def make_meshes_single_user(objs):
    for obj in objs:
        if obj.type == 'MESH' and obj.data.users > 1:
            obj.data = obj.data.copy()


def prepare_group_bake_uv_smart(group_name, objs):
    """Fast Smart UV Project across architectural/furniture groups (already packs into [0,1])."""
    t0 = time.time()
    make_meshes_single_user(objs)
    for obj in objs:
        me = obj.data
        if "UVMap" not in me.uv_layers:
            uv0 = me.uv_layers.new(name="UVMap")
            uv0.active_render = True
        else:
            me.uv_layers["UVMap"].active_render = True
        if "BakeUV" in me.uv_layers:
            me.uv_layers.remove(me.uv_layers["BakeUV"])
        bake_uv = me.uv_layers.new(name="BakeUV")
        me.uv_layers.active = bake_uv

    bpy.ops.object.select_all(action='DESELECT')
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        island_margin=0.005,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode='OBJECT')
    log(f"UV unwrapped {group_name} ({len(objs)} objs) in {time.time() - t0:.2f}s")


def prepare_chairs_tiled_uvs(chair_groups):
    """Unwrap the shared master chair mesh ONCE, then tile-offset each chair's UV into a clean grid!"""
    t0 = time.time()
    all_chairs = [c for grp in chair_groups.values() for c in grp]
    if not all_chairs:
        return

    # All 41 chairs initially share Mesh_ClassroomChair! Unwrap it ONCE on the first chair!
    sample = all_chairs[0]
    me = sample.data
    if "UVMap" not in me.uv_layers:
        uv0 = me.uv_layers.new(name="UVMap")
        uv0.active_render = True
    else:
        me.uv_layers["UVMap"].active_render = True
    if "BakeUV" in me.uv_layers:
        me.uv_layers.remove(me.uv_layers["BakeUV"])
    bake_uv = me.uv_layers.new(name="BakeUV")
    me.uv_layers.active = bake_uv

    bpy.ops.object.select_all(action='DESELECT')
    sample.select_set(True)
    bpy.context.view_layer.objects.active = sample
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        island_margin=0.012,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode='OBJECT')

    # Read normalized [0,1] base UVs from the single unwrapped chair mesh
    uv_data = me.uv_layers["BakeUV"].data
    n_loops = len(uv_data)
    base_uv = np.empty(n_loops * 2, dtype=np.float32)
    uv_data.foreach_get("uv", base_uv)
    base_uv = base_uv.reshape((-1, 2))
    # Normalize strictly into [0, 1]
    uv_min = base_uv.min(axis=0)
    uv_span = np.maximum(base_uv.max(axis=0) - uv_min, 1e-6)
    base_uv = (base_uv - uv_min) / uv_span

    # Now duplicate mesh per chair and map each chair into its own dedicated non-overlapping tile!
    for gname, chairs in chair_groups.items():
        grid_n = math.ceil(math.sqrt(len(chairs)))  # 4 for 16 chairs, 3 for 9 chairs
        cell = 1.0 / grid_n
        pad = 0.008  # ~16px gutter on 2048x2048 atlas -> zero bleed!
        inner = cell - 2.0 * pad

        for idx, ch in enumerate(chairs):
            # Preserve any object-level material override (e.g. Chair_09_R1C4_Grey)
            slot_overrides = [
                (i, s.material) for i, s in enumerate(ch.material_slots) if s.link == 'OBJECT'
            ]
            ch.data = me.copy()
            for i, m in slot_overrides:
                ch.material_slots[i].link = 'OBJECT'
                ch.material_slots[i].material = m

            col_i = idx % grid_n
            row_i = idx // grid_n
            off_u = col_i * cell + pad
            off_v = row_i * cell + pad

            tiled = np.empty_like(base_uv)
            tiled[:, 0] = off_u + base_uv[:, 0] * inner
            tiled[:, 1] = off_v + base_uv[:, 1] * inner
            ch.data.uv_layers["BakeUV"].data.foreach_set("uv", tiled.ravel())
            ch.data.uv_layers["UVMap"].active_render = True
            ch.data.uv_layers.active = ch.data.uv_layers["BakeUV"]

        log(f"Tiled UVs for {gname} ({len(chairs)} chairs in {grid_n}x{grid_n} grid)")

    if me.users == 0:
        bpy.data.meshes.remove(me)
    log(f"All 41 chair UVs prepared in {time.time() - t0:.2f}s")


def _create_bake_proxy(group_name, objs):
    """Build ONE temporary combined mesh for a bake group (preserving UVMap, BakeUV, and all materials)
    so Cycles runs a single GPU bake/denoise/margin pass per atlas instead of N separate passes!"""
    bpy.context.view_layer.update()
    combined_bm = bmesh.new()
    uv_src_dst = combined_bm.loops.layers.uv.new("UVMap")
    uv_bake_dst = combined_bm.loops.layers.uv.new("BakeUV")
    mat_list = []
    mat_to_idx = {}

    for obj in objs:
        me = obj.data
        local_to_global = {}
        for slot_idx, slot in enumerate(obj.material_slots):
            mat = slot.material
            if mat is None:
                continue
            if mat.name not in mat_to_idx:
                mat_to_idx[mat.name] = len(mat_list)
                mat_list.append(mat)
            local_to_global[slot_idx] = mat_to_idx[mat.name]

        src_bm = bmesh.new()
        src_bm.from_mesh(me)
        bmesh.ops.transform(src_bm, matrix=obj.matrix_world, verts=src_bm.verts)

        s_uv0 = src_bm.loops.layers.uv.get("UVMap")
        s_uvb = src_bm.loops.layers.uv.get("BakeUV")

        vmap = {v: combined_bm.verts.new(v.co) for v in src_bm.verts}
        for f in src_bm.faces:
            try:
                nf = combined_bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = local_to_global.get(f.material_index, 0)
            for sl, dl in zip(f.loops, nf.loops):
                if s_uv0 is not None:
                    dl[uv_src_dst].uv = sl[s_uv0].uv
                if s_uvb is not None:
                    dl[uv_bake_dst].uv = sl[s_uvb].uv
        src_bm.free()

    proxy_mesh = bpy.data.meshes.new(f"_ProxyMesh_{group_name}")
    combined_bm.to_mesh(proxy_mesh)
    combined_bm.free()
    for mat in mat_list:
        proxy_mesh.materials.append(mat)
    proxy_mesh.uv_layers["UVMap"].active_render = True
    proxy_mesh.uv_layers.active = proxy_mesh.uv_layers["BakeUV"]

    proxy_obj = bpy.data.objects.new(f"_Proxy_{group_name}", proxy_mesh)
    bpy.context.scene.collection.objects.link(proxy_obj)
    return proxy_obj, mat_list


def bake_group_combined(group_name, objs, res):
    """Bake full Cycles COMBINED lighting (GI + AO + textures + reflections) in 1 single GPU pass."""
    t0 = time.time()
    proxy_obj, group_mats = _create_bake_proxy(group_name, objs)

    img_hdr = bpy.data.images.new(
        name=f"_HDR_{group_name}",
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

    # Hide originals from Cycles rays while proxy stands in at exact world coordinates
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

    # Restore originals & delete temporary proxy
    for obj in objs:
        obj.hide_render = False
    proxy_mesh = proxy_obj.data
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(proxy_mesh)

    for nt, tex_n in temp_nodes:
        nt.nodes.remove(tex_n)

    os.makedirs(BAKE_DIR, exist_ok=True)
    png_path = os.path.join(BAKE_DIR, f"{group_name}.png")
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    img_hdr.save_render(filepath=png_path, scene=scene)
    bpy.data.images.remove(img_hdr)

    dt = time.time() - t0
    log(f"Baked {group_name} ({res}x{res}, {len(objs)} objs) in {dt:.1f}s -> {png_path}")
    return png_path


def make_baked_principled_material(group_name, png_path):
    """Create a Principled BSDF material displaying the exact AgX-baked lightmap."""
    mat_name = f"Mat_Baked_{group_name}"
    if mat_name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[mat_name], do_unlink=True)

    img = bpy.data.images.load(png_path)
    img.name = f"Tex_{group_name}"
    img.colorspace_settings.name = 'sRGB'
    img.pack()

    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-200, 0)
    tex.image = img

    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bsdf.inputs["Emission Strength"].default_value = 1.0

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def setup_realtime_glass_materials(frosted_png_path):
    """Configure crisp glTF-compatible Principled BSDF translucent glass for WebGL walkthrough."""
    img_frost = generate_frosted_stripes_png(frosted_png_path)

    mat_f = bpy.data.materials.new("Mat_Realtime_Glass_Frosted")
    mat_f.use_nodes = True
    nt = mat_f.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img_frost
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Emission Strength"].default_value = 0.22
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for name in GLASS_PARTITION_NAMES:
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        me = obj.data
        while len(me.uv_layers) > 0:
            me.uv_layers.remove(me.uv_layers[0])
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                u = (v.y + 0.675) / 1.35
                vv = (v.z - 0.02) / 2.24
                uvl.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, vv)))
        me.materials.clear()
        me.materials.append(mat_f)

    mat_w = bpy.data.materials.new("Mat_Realtime_Glass_Emerald")
    mat_w.use_nodes = True
    nt = mat_w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.34, 0.26, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.10, 0.24, 0.19, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["Alpha"].default_value = 0.38
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for name in GLASS_WINDOW_NAMES:
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        me = obj.data
        me.materials.clear()
        me.materials.append(mat_w)


def assign_baked_material_and_clean_uvs(objs, baked_mat):
    for obj in objs:
        me = obj.data
        obj.data.materials.clear()
        obj.data.materials.append(baked_mat)
        for slot in obj.material_slots:
            slot.link = 'DATA'

        if "BakeUV" in me.uv_layers:
            if "UVMap" in me.uv_layers:
                me.uv_layers.remove(me.uv_layers["UVMap"])
            me.uv_layers["BakeUV"].name = "UVMap"
            me.uv_layers["UVMap"].active = True
            me.uv_layers["UVMap"].active_render = True


def main():
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("=== Classroom MW 550 Cycles Lightmap Bake ===\n")

    t_start = time.time()
    try:
        log(f"Opening {BLEND_IN}")
        bpy.ops.wm.open_mainfile(filepath=BLEND_IN)

        scene = bpy.context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'GPU'
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'OPTIX')

        scene.cycles.samples = 192
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_min_samples = 32
        scene.cycles.adaptive_threshold = 0.01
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

        ensure_explicit_uvmap_on_textured_materials()
        groups = classify_mesh_objects()

        # Fast unwrap for architecture, ceiling, and furniture
        for gname in ("Atlas_WallsFloor", "Atlas_Ceiling", "Atlas_Furniture"):
            prepare_group_bake_uv_smart(gname, groups[gname])

        # Ultra-fast 1-chair unwrap + clean grid tile packing for all 41 chairs!
        prepare_chairs_tiled_uvs({
            "Atlas_Chairs_A": groups["Atlas_Chairs_A"],
            "Atlas_Chairs_B": groups["Atlas_Chairs_B"],
            "Atlas_Chairs_C": groups["Atlas_Chairs_C"],
        })

        # Bake all 6 atlases BEFORE swapping materials so every bounce & reflection is physically accurate!
        atlas_res = {
            "Atlas_WallsFloor": 3072,
            "Atlas_Ceiling": 2048,
            "Atlas_Furniture": 2048,
            "Atlas_Chairs_A": 2048,
            "Atlas_Chairs_B": 2048,
            "Atlas_Chairs_C": 2048,
        }
        baked_paths = {}
        for gname, gobjs in groups.items():
            if not gobjs:
                continue
            if gname.startswith("Atlas_Chairs_"):
                scene.cycles.samples = 128
                scene.cycles.adaptive_threshold = 0.012
            else:
                scene.cycles.samples = 192
                scene.cycles.adaptive_threshold = 0.01
            baked_paths[gname] = bake_group_combined(gname, gobjs, atlas_res[gname])

        for gname, gobjs in groups.items():
            if not gobjs:
                continue
            bmat = make_baked_principled_material(gname, baked_paths[gname])
            assign_baked_material_and_clean_uvs(gobjs, bmat)

        frosted_png = os.path.join(BAKE_DIR, "tex_frosted_stripes.png")
        setup_realtime_glass_materials(frosted_png)

        # Remove lights from baked blend (all lighting is now baked!) & purge unused old materials
        for obj in list(bpy.data.objects):
            if obj.type == 'LIGHT':
                bpy.data.objects.remove(obj, do_unlink=True)
        for mat in list(bpy.data.materials):
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        for img in list(bpy.data.images):
            if img.users == 0:
                bpy.data.images.remove(img)

        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND_BAKED_OUT)
        log(f"Saved baked blend: {BLEND_BAKED_OUT} ({len(bpy.data.materials)} materials, {len(bpy.data.objects)} objects)")

        os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=GLB_OUT,
            export_format='GLB',
            export_image_format='WEBP',
            export_image_quality=90,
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
        log(f"Exported GLB: {GLB_OUT} ({glb_mb:.2f} MB)")
        log(f"TOTAL TIME: {time.time() - t_start:.1f}s")
        log("SUCCESS")
    except Exception as e:
        log("ERROR: " + str(e))
        log(traceback.format_exc())
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
