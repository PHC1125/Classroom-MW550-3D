import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


ROOM = {
    "x_left": -3.80,
    "x_right_pier": 3.80,
    "x_right_recess": 4.35,
    "x_adj_right": 7.60,
    "y_back": 0.00,
    "y_adj_back": -2.80,
    "y_front": 9.60,
    "z_floor": 0.00,
    "z_ceil": 2.88,
    "z_baseboard": 0.125,
}


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def add_box(col, name, center, size, mat, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    """Create a box mesh at center with dimensions (sx, sy, sz)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=2,
            affect='EDGES',
            clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Add simple box UVs for image-textured surfaces
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def add_uv_plane_x(col, name, x, y_center, z_center, width_y, height_z, facing_sign, mat):
    """Create a UV-mapped vertical plane facing +X (facing_sign=+1) or -X (facing_sign=-1)."""
    hw = width_y * 0.5
    hh = height_z * 0.5
    if facing_sign > 0:
        verts = [
            (0.0, -hw, -hh),
            (0.0,  hw, -hh),
            (0.0,  hw,  hh),
            (0.0, -hw,  hh),
        ]
    else:
        verts = [
            (0.0,  hw, -hh),
            (0.0, -hw, -hh),
            (0.0, -hw,  hh),
            (0.0,  hw,  hh),
        ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], [(0, 1, 2, 3)])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop_idx, uv in enumerate(uvs):
        uv_layer.data[loop_idx].uv = uv
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = (x, y_center, z_center)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def add_cylinder(col, name, center, radius, depth, mat, segments=24, rot=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def join_parts(col, name, objs, origin_world, rotation_euler=(0.0, 0.0, 0.0)):
    """Evaluate modifiers and combine multiple mesh objects into one clean multi-material mesh object
    with its origin cleanly placed at origin_world (and optional rotation_euler)."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    inv_target = (
        Matrix.Translation(Vector(origin_world))
        @ Euler(rotation_euler, 'XYZ').to_matrix().to_4x4()
    ).inverted()

    combined_bm = bmesh.new()
    uv_dst = combined_bm.loops.layers.uv.new("UVMap")
    mat_list = []
    mat_to_idx = {}

    for obj in objs:
        if obj is None or obj.type != 'MESH':
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        temp_mesh = bpy.data.meshes.new_from_object(eval_obj)

        local_to_global = {}
        for slot_idx, mat in enumerate(temp_mesh.materials):
            if mat is None:
                continue
            if mat.name not in mat_to_idx:
                mat_to_idx[mat.name] = len(mat_list)
                mat_list.append(mat)
            local_to_global[slot_idx] = mat_to_idx[mat.name]

        xform = inv_target @ obj.matrix_world
        src_bm = bmesh.new()
        src_bm.from_mesh(temp_mesh)
        bmesh.ops.transform(src_bm, matrix=xform, verts=src_bm.verts)
        src_uv = src_bm.loops.layers.uv.active

        vert_map = {}
        for v in src_bm.verts:
            vert_map[v] = combined_bm.verts.new(v.co)
        for f in src_bm.faces:
            try:
                nf = combined_bm.faces.new([vert_map[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = local_to_global.get(f.material_index, 0)
            if src_uv is not None:
                for sl, dl in zip(f.loops, nf.loops):
                    dl[uv_dst].uv = sl[src_uv].uv

        src_bm.free()
        bpy.data.meshes.remove(temp_mesh)

    old_meshes = []
    for obj in objs:
        if obj is None:
            continue
        if obj.type == 'MESH' and obj.data is not None:
            old_meshes.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    for m in set(old_meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)

    mesh = bpy.data.meshes.new(f"Mesh_{name}")
    combined_bm.to_mesh(mesh)
    combined_bm.free()
    for mat in mat_list:
        mesh.materials.append(mat)

    out_obj = bpy.data.objects.new(name, mesh)
    out_obj.location = Vector(origin_world)
    out_obj.rotation_euler = rotation_euler
    col.objects.link(out_obj)
    return out_obj


def _build_door(col, name, x_plane, y_center, width, height, mats, has_vision_panel=True, handle_side=1, has_notices=False):
    """Build a dark espresso wooden classroom door as one clean multi-material object."""
    frame_t = 0.055
    frame_d = 0.14
    leaf_t = 0.045
    parts = []

    parts.append(add_box(col, f"{name}_FrameL", (x_plane, y_center - width/2 - frame_t/2, height/2),
            (frame_d, frame_t, height), mats["door_wood"], bevel=0.004))
    parts.append(add_box(col, f"{name}_FrameR", (x_plane, y_center + width/2 + frame_t/2, height/2),
            (frame_d, frame_t, height), mats["door_wood"], bevel=0.004))
    parts.append(add_box(col, f"{name}_FrameTop", (x_plane, y_center, height + frame_t/2),
            (frame_d, width + 2*frame_t, frame_t), mats["door_wood"], bevel=0.004))

    if has_vision_panel:
        vg_w = 0.20
        vg_h = 1.05
        vg_y_off = handle_side * 0.20
        vg_z_bot = 0.88
        vg_z_top = vg_z_bot + vg_h

        parts.append(add_box(col, f"{name}_LeafBot", (x_plane + 0.015, y_center, vg_z_bot/2),
                (leaf_t, width, vg_z_bot), mats["door_wood"], bevel=0.003))
        top_h = height - vg_z_top
        parts.append(add_box(col, f"{name}_LeafTop", (x_plane + 0.015, y_center, vg_z_top + top_h/2),
                (leaf_t, width, top_h), mats["door_wood"], bevel=0.003))

        y0 = y_center - width/2
        y1 = y_center + width/2
        vy0 = y_center + vg_y_off - vg_w/2
        vy1 = y_center + vg_y_off + vg_w/2

        parts.append(add_box(col, f"{name}_StileA", (x_plane + 0.015, (y0 + vy0)/2, vg_z_bot + vg_h/2),
                (leaf_t, vy0 - y0, vg_h), mats["door_wood"], bevel=0.003))
        parts.append(add_box(col, f"{name}_StileB", (x_plane + 0.015, (vy1 + y1)/2, vg_z_bot + vg_h/2),
                (leaf_t, y1 - vy1, vg_h), mats["door_wood"], bevel=0.003))
        parts.append(add_box(col, f"{name}_VisionGlass", (x_plane + 0.015, y_center + vg_y_off, vg_z_bot + vg_h/2),
                (0.008, vg_w, vg_h), mats["glass_clear"]))
    else:
        parts.append(add_box(col, f"{name}_Leaf", (x_plane + 0.015, y_center, height/2),
                (leaf_t, width, height), mats["door_wood"], bevel=0.003))

    hy = y_center + handle_side * (width/2 - 0.085)
    hz = 1.00
    hx = x_plane - 0.012
    parts.append(add_cylinder(col, f"{name}_Rosette", (hx, hy, hz), 0.026, 0.010,
                 mats["stainless"], rot=(0.0, math.pi/2, 0.0)))
    parts.append(add_cylinder(col, f"{name}_HandleNeck", (hx - 0.028, hy, hz), 0.010, 0.052,
                 mats["stainless"], rot=(0.0, math.pi/2, 0.0)))
    parts.append(add_cylinder(col, f"{name}_HandleLever", (hx - 0.052, hy - handle_side * 0.055, hz),
                 0.010, 0.12, mats["stainless"], rot=(math.pi/2, 0.0, 0.0)))
    parts.append(add_cylinder(col, f"{name}_Keyhole", (hx, hy, hz - 0.072), 0.022, 0.008,
                 mats["stainless"], rot=(0.0, math.pi/2, 0.0)))

    if has_notices:
        parts.append(add_uv_plane_x(col, f"{name}_Notice1", x_plane - 0.011, y_center + 0.02, 1.56,
                       0.21, 0.28, -1, mats["notice_door"]))
        parts.append(add_uv_plane_x(col, f"{name}_Notice2", x_plane - 0.011, y_center + 0.02, 1.24,
                       0.21, 0.26, -1, mats["notice_security"]))

    return join_parts(col, name, parts, (x_plane, y_center, 0.0))


def _build_light_troffer(col, light_col, name, cx, cy, z_ceil, mats):
    """Build a realistic 1.20m x 0.30m recessed parabolic louver fluorescent light fixture as one mesh."""
    lx, ly = 1.18, 0.285
    depth = 0.095
    flange_w = 0.018
    parts = [
        add_box(col, f"{name}_FlangeN", (cx, cy + ly/2, z_ceil - 0.003),
                (lx + 2*flange_w, flange_w, 0.006), mats["ceiling_tbar"]),
        add_box(col, f"{name}_FlangeS", (cx, cy - ly/2, z_ceil - 0.003),
                (lx + 2*flange_w, flange_w, 0.006), mats["ceiling_tbar"]),
        add_box(col, f"{name}_FlangeE", (cx + lx/2, cy, z_ceil - 0.003),
                (flange_w, ly, 0.006), mats["ceiling_tbar"]),
        add_box(col, f"{name}_FlangeW", (cx - lx/2, cy, z_ceil - 0.003),
                (flange_w, ly, 0.006), mats["ceiling_tbar"]),
        add_box(col, f"{name}_BackEmissive", (cx, cy, z_ceil + depth),
                (lx, ly, 0.012), mats["light_emissive"]),
        add_box(col, f"{name}_SideN", (cx, cy + ly/2, z_ceil + depth/2),
                (lx, 0.008, depth), mats["parabolic_aluminum"]),
        add_box(col, f"{name}_SideS", (cx, cy - ly/2, z_ceil + depth/2),
                (lx, 0.008, depth), mats["parabolic_aluminum"]),
        add_box(col, f"{name}_SideE", (cx + lx/2, cy, z_ceil + depth/2),
                (0.008, ly, depth), mats["parabolic_aluminum"]),
        add_box(col, f"{name}_SideW", (cx - lx/2, cy, z_ceil + depth/2),
                (0.008, ly, depth), mats["parabolic_aluminum"]),
        add_box(col, f"{name}_MidRib", (cx, cy, z_ceil + 0.026),
                (lx - 0.01, 0.018, 0.052), mats["parabolic_aluminum"]),
    ]

    for y_off in (-0.068, 0.068):
        parts.append(add_cylinder(col, f"{name}_Tube_{'N' if y_off > 0 else 'S'}",
                     (cx, cy + y_off, z_ceil + 0.068), 0.014, lx - 0.04,
                     mats["light_emissive"], segments=12, rot=(0.0, math.pi/2, 0.0)))

    num_cross = 12
    for i in range(1, num_cross):
        bx = cx - lx/2 + i * (lx / num_cross)
        parts.append(add_box(col, f"{name}_Baffle_{i}", (bx, cy, z_ceil + 0.024),
                (0.012, ly - 0.008, 0.048), mats["parabolic_aluminum"]))

    join_parts(col, name, parts, (cx, cy, z_ceil))

    ldata = bpy.data.lights.new(name=f"{name}_AreaLight", type='AREA')
    ldata.shape = 'RECTANGLE'
    ldata.size = 1.12
    ldata.size_y = 0.24
    ldata.energy = 68.0
    ldata.color = (1.0, 0.96, 0.89)
    ldata.spread = math.radians(98.0)
    lobj = bpy.data.objects.new(name=f"{name}_AreaLight", object_data=ldata)
    lobj.location = (cx, cy, z_ceil - 0.018)
    lobj.rotation_euler = (0.0, 0.0, 0.0)
    lobj.visible_camera = False
    lobj.visible_glossy = False
    lobj.visible_transmission = False
    light_col.objects.link(lobj)


def _build_hvac_diffuser(col, name, cx, cy, z_ceil, mats):
    """Build a 0.60m x 0.60m 4-way concentric louvered HVAC ceiling diffuser as one mesh."""
    parts = [
        add_box(col, f"{name}_Plenum", (cx, cy, z_ceil + 0.045),
                (0.56, 0.56, 0.08), mats["hvac_dark"]),
        add_box(col, f"{name}_Cap", (cx, cy, z_ceil - 0.010), (0.08, 0.08, 0.010), mats["hvac_white"]),
    ]
    for idx, sz in enumerate([0.58, 0.44, 0.30, 0.16]):
        t = 0.024
        z = z_ceil - 0.004 - idx * 0.002
        parts.append(add_box(col, f"{name}_R{idx}N", (cx, cy + sz/2 - t/2, z), (sz, t, 0.012), mats["hvac_white"]))
        parts.append(add_box(col, f"{name}_R{idx}S", (cx, cy - sz/2 + t/2, z), (sz, t, 0.012), mats["hvac_white"]))
        parts.append(add_box(col, f"{name}_R{idx}E", (cx + sz/2 - t/2, cy, z), (t, sz - 2*t, 0.012), mats["hvac_white"]))
        parts.append(add_box(col, f"{name}_R{idx}W", (cx - sz/2 + t/2, cy, z), (t, sz - 2*t, 0.012), mats["hvac_white"]))
    return join_parts(col, name, parts, (cx, cy, z_ceil))


def _build_return_grille(col, name, cx, cy, z_ceil, mats):
    """Build a 0.60m x 0.60m linear-slotted air return grille as one mesh."""
    parts = [
        add_box(col, f"{name}_Back", (cx, cy, z_ceil + 0.03), (0.56, 0.56, 0.05), mats["hvac_dark"]),
        add_box(col, f"{name}_FN", (cx, cy + 0.28, z_ceil - 0.003), (0.58, 0.025, 0.008), mats["hvac_white"]),
        add_box(col, f"{name}_FS", (cx, cy - 0.28, z_ceil - 0.003), (0.58, 0.025, 0.008), mats["hvac_white"]),
        add_box(col, f"{name}_FE", (cx + 0.28, cy, z_ceil - 0.003), (0.025, 0.56, 0.008), mats["hvac_white"]),
        add_box(col, f"{name}_FW", (cx - 0.28, cy, z_ceil - 0.003), (0.025, 0.56, 0.008), mats["hvac_white"]),
    ]
    for i in range(-8, 9):
        parts.append(add_box(col, f"{name}_B{i}", (cx + i * 0.03, cy, z_ceil - 0.002),
                (0.006, 0.54, 0.014), mats["hvac_white"]))
    return join_parts(col, name, parts, (cx, cy, z_ceil))


def _build_sprinkler(col, name, cx, cy, z_ceil, mats):
    parts = [
        add_cylinder(col, f"{name}_Esc", (cx, cy, z_ceil - 0.004), 0.028, 0.006, mats["stainless"], segments=16),
        add_cylinder(col, f"{name}_Head", (cx, cy, z_ceil - 0.026), 0.009, 0.042, mats["chair_metal"], segments=12),
        add_cylinder(col, f"{name}_Defl", (cx, cy, z_ceil - 0.048), 0.016, 0.004, mats["stainless"], segments=14),
    ]
    return join_parts(col, name, parts, (cx, cy, z_ceil))


def _build_wall_switches_and_outlets(col, mats):
    """Build 3 light switches + A4 security notice on front pier, UK twin outlet on back pier, front notice."""
    xp = ROOM["x_right_pier"]
    for idx, sy in enumerate([7.82, 7.93, 8.04]):
        sw_parts = [
            add_box(col, f"LightSwitch_Plate_{idx}", (xp - 0.006, sy, 1.32),
                    (0.012, 0.086, 0.086), mats["plastic_white"], bevel=0.003),
            add_box(col, f"LightSwitch_Rocker_{idx}", (xp - 0.014, sy, 1.32),
                    (0.009, 0.022, 0.036), mats["plastic_white"], bevel=0.002),
        ]
        join_parts(col, f"LightSwitch_{idx + 1:02d}", sw_parts, (xp, sy, 1.32))

    add_uv_plane_x(col, "Notice_Security", xp - 0.003, 7.93, 1.54,
                   0.30, 0.22, -1, mats["notice_security"])

    sock_parts = [
        add_box(col, "UK_Socket_Plate", (xp - 0.006, 1.72, 0.25),
                (0.012, 0.146, 0.086), mats["plastic_white"], bevel=0.003),
    ]
    for off in (-0.035, 0.035):
        sock_parts.append(add_box(col, f"UK_Socket_S_{off:.2f}", (xp - 0.013, 1.72 + off, 0.25),
                (0.006, 0.024, 0.032), mats["hvac_dark"]))
    join_parts(col, "UK_Twin_Socket", sock_parts, (xp, 1.72, 0.25))

    add_box(col, "Wall_Thermostat", (xp + 0.22, 2.256, 1.42),
            (0.085, 0.018, 0.085), mats["plastic_white"], bevel=0.003)

    add_uv_plane_x(col, "Notice_FrontWall", ROOM["x_left"] + 0.004, 8.95, 1.56,
                   0.34, 0.25, +1, mats["notice_front"])


def _build_back_wall_camera_and_sensors(col, mats):
    """Build the high back-wall black PTZ tracking camera (Photos 3,4,5) & corner white dome sensor."""
    cx, cy, cz = 0.22, 0.0, 2.52
    ptz_parts = [
        add_box(col, "PTZ_WallPlate", (cx, cy + 0.01, cz), (0.09, 0.02, 0.14), mats["chair_metal"], bevel=0.003),
        add_box(col, "PTZ_Bracket", (cx, cy + 0.09, cz - 0.04), (0.08, 0.16, 0.018), mats["chair_metal"], bevel=0.002),
        add_box(col, "PTZ_Base", (cx, cy + 0.11, cz + 0.01), (0.11, 0.12, 0.08), mats["chair_metal"], bevel=0.008),
        add_cylinder(col, "PTZ_Head", (cx, cy + 0.13, cz + 0.065), 0.042, 0.075, mats["chair_metal"], segments=18),
        add_cylinder(col, "PTZ_Lens", (cx, cy + 0.175, cz + 0.065), 0.024, 0.025, mats["projector_lens"],
                     segments=18, rot=(math.pi/2, 0.0, 0.0)),
    ]
    join_parts(col, "BackWall_PTZ_Camera", ptz_parts, (cx, cy, cz))

    add_cylinder(col, "Corner_Dome_Sensor", (ROOM["x_left"] + 0.06, 0.06, ROOM["z_ceil"] - 0.02),
                 0.038, 0.035, mats["plastic_white"], segments=16)

    add_cylinder(col, "Ceiling_FireDetector", (-0.65, 3.25, ROOM["z_ceil"] - 0.022),
                 0.052, 0.044, mats["alarm_red"], segments=20)
    add_cylinder(col, "Ceiling_SmokeDetector", (1.65, 2.80, ROOM["z_ceil"] - 0.018),
                 0.055, 0.036, mats["plastic_white"], segments=20)


def build_room(mats):
    """Build complete classroom architecture, windows, frosted glass wall, doors, ceiling, and adjacent rooms."""
    col = get_or_create_collection("01_Architecture")
    light_col = get_or_create_collection("04_Lighting")

    xl = ROOM["x_left"]
    xrp = ROOM["x_right_pier"]
    xrr = ROOM["x_right_recess"]
    xar = ROOM["x_adj_right"]
    yb = ROOM["y_back"]
    yab = ROOM["y_adj_back"]
    yf = ROOM["y_front"]
    zf = ROOM["z_floor"]
    zc = ROOM["z_ceil"]
    zb = ROOM["z_baseboard"]
    wt = 0.22  # solid wall thickness

    # ------------------------------------------------------------------
    # 1. FLOOR (Main classroom + adjacent corridor & side room)
    # ------------------------------------------------------------------
    add_box(col, "Floor_Main", ((xl + xrr)/2, (yb + yf)/2, -0.05),
            (xrr - xl + 0.4, yf - yb + 0.4, 0.10), mats["floor"])
    # Adjacent right classroom floor (behind frosted glass)
    add_box(col, "Floor_AdjRight", ((xrr + xar)/2, (yb + yf)/2, -0.05),
            (xar - xrr + 0.2, yf - yb + 0.4, 0.10), mats["floor"])
    # Adjacent back corridor floor (behind back windows)
    add_box(col, "Floor_AdjBack", ((xl + xrr)/2, (yab + yb)/2, -0.05),
            (xrr - xl + 0.6, yb - yab + 0.2, 0.10), mats["floor"])

    # ------------------------------------------------------------------
    # 2. LEFT WALL (-X, Whiteboard Wall) & FRONT WALL (+Y, Projection Screen Wall)
    # ------------------------------------------------------------------
    add_box(col, "Wall_Left", (xl - wt/2, (yb + yf)/2, zc/2),
            (wt, yf - yb + 2*wt, zc + 0.2), mats["wall"])
    add_box(col, "Baseboard_Left", (xl + 0.008, (yb + yf)/2, zb/2),
            (0.016, yf - yb, zb), mats["baseboard"], bevel=0.002)

    add_box(col, "Wall_Front", ((xl + xrp)/2, yf + wt/2, zc/2),
            (xrp - xl + 2*wt, wt, zc + 0.2), mats["wall"])
    add_box(col, "Baseboard_Front", ((xl + xrp)/2, yf - 0.008, zb/2),
            (xrp - xl, 0.016, zb), mats["baseboard"], bevel=0.002)

    # ------------------------------------------------------------------
    # 3. BACK WALL (-Y) WITH 2 RECESSED GREEN-TINTED CORRIDOR WINDOWS
    # ------------------------------------------------------------------
    # Window 1 (+X side): X in [0.95, 3.75], Z in [1.14, 2.20]
    # Window 2 (-X side): X in [-2.25, -0.55], Z in [1.14, 2.20]
    w_z0, w_z1 = 1.14, 2.20
    # Lower wall below windows (full width xl..xrr)
    add_box(col, "Wall_Back_Lower", ((xl + xrr)/2, yb - wt/2, w_z0/2),
            (xrr - xl + 0.2, wt, w_z0), mats["wall"])
    # Upper wall above windows (full width xl..xrr)
    add_box(col, "Wall_Back_Upper", ((xl + xrr)/2, yb - wt/2, (w_z1 + zc)/2),
            (xrr - xl + 0.2, wt, zc - w_z1 + 0.2), mats["wall"])
    # Solid vertical piers between/around windows
    back_piers = [
        ("Wall_Back_PierL", xl - 0.1, -2.25),
        ("Wall_Back_PierMid", -0.55, 0.95),
        ("Wall_Back_PierR", 3.75, xrr + 0.1),
    ]
    for pname, x0, x1 in back_piers:
        add_box(col, pname, ((x0 + x1)/2, yb - wt/2, (w_z0 + w_z1)/2),
                (x1 - x0, wt, w_z1 - w_z0), mats["wall"])

    # Baseboard along back wall
    add_box(col, "Baseboard_Back", ((xl + xrr)/2, yb + 0.008, zb/2),
            (xrr - xl, 0.016, zb), mats["baseboard"], bevel=0.002)

    # Build the 2 recessed green-tinted windows (2 panes each + dark perimeter frame)
    for w_idx, (wx0, wx1) in enumerate([(0.95, 3.75), (-2.25, -0.55)]):
        ww = wx1 - wx0
        wh = w_z1 - w_z0
        wcx = (wx0 + wx1) / 2
        wcz = (w_z0 + w_z1) / 2
        wy = yb - 0.13  # recessed halfway into the 22cm wall

        # Thin dark metallic perimeter trim inside reveal
        ft = 0.022
        fd = 0.045
        add_box(col, f"BackWin{w_idx}_Bot", (wcx, wy, w_z0 + ft/2), (ww, fd, ft), mats["window_frame"])
        add_box(col, f"BackWin{w_idx}_Top", (wcx, wy, w_z1 - ft/2), (ww, fd, ft), mats["window_frame"])
        add_box(col, f"BackWin{w_idx}_L", (wx0 + ft/2, wy, wcz), (ft, fd, wh), mats["window_frame"])
        add_box(col, f"BackWin{w_idx}_R", (wx1 - ft/2, wy, wcz), (ft, fd, wh), mats["window_frame"])

        # Two single-surface thin-wall glass panes (eliminates double-refraction fireflies!) + center seam
        pw = (ww - 2*ft - 0.004) / 2
        gh = wh - 2*ft
        for p_idx, px_c in enumerate((wcx - pw/2 - 0.002, wcx + pw/2 + 0.002)):
            bm_g = bmesh.new()
            v0 = bm_g.verts.new((-pw/2, 0.0, -gh/2))
            v1 = bm_g.verts.new(( pw/2, 0.0, -gh/2))
            v2 = bm_g.verts.new(( pw/2, 0.0,  gh/2))
            v3 = bm_g.verts.new((-pw/2, 0.0,  gh/2))
            bm_g.faces.new((v0, v1, v2, v3))
            mg = bpy.data.meshes.new(f"BackWin{w_idx}_Glass_{p_idx}")
            bm_g.to_mesh(mg)
            bm_g.free()
            og = bpy.data.objects.new(f"BackWin{w_idx}_Glass_{p_idx}", mg)
            og.location = (px_c, wy, wcz)
            og.data.materials.append(mats["glass_window"])
            col.objects.link(og)
        add_box(col, f"BackWin{w_idx}_Seam", (wcx, wy, wcz),
                (0.005, 0.012, gh), mats["glass_silicone"])

    # ------------------------------------------------------------------
    # 4. RIGHT WALL (+X): BACK DOOR ALCOVE, BACK PIER, 4-PANEL FROSTED
    #    STRIPED GLASS PARTITION, FRONT PIER, AND FRONT DOOR
    # ------------------------------------------------------------------
    # 4a. Back Door Alcove (Y in [0.00, 1.30] at X = xrr = 4.35)
    # Door opening Y in [0.18, 1.10], Z in [0.00, 2.08]
    add_box(col, "Wall_Right_BackAlcove_Top", (xrr + wt/2, 0.65, (2.08 + zc)/2),
            (wt, 1.30, zc - 2.08 + 0.2), mats["wall"])
    add_box(col, "Wall_Right_BackAlcove_S", (xrr + wt/2, 0.09, 1.04),
            (wt, 0.18, 2.08), mats["wall"])
    add_box(col, "Wall_Right_BackAlcove_N", (xrr + wt/2, 1.20, 1.04),
            (wt, 0.20, 2.08), mats["wall"])
    _build_door(col, "Door_Back", xrr, 0.64, 0.92, 2.08, mats,
                has_vision_panel=False, handle_side=1, has_notices=True)

    # 4b. Back Protruding Pier (Y in [1.30, 2.25], X from xrp=3.80 to xrr=4.35+wt)
    pier_depth = (xrr + wt) - xrp
    add_box(col, "Pier_Back", (xrp + pier_depth/2, 1.775, zc/2),
            (pier_depth, 0.95, zc + 0.2), mats["wall"])
    # Baseboards around 3 exposed faces of back pier
    add_box(col, "BB_BackPier_Face", (xrp - 0.008, 1.775, zb/2), (0.016, 0.95, zb), mats["baseboard"])
    add_box(col, "BB_BackPier_S", ((xrp + xrr)/2, 1.292, zb/2), (xrr - xrp, 0.016, zb), mats["baseboard"])
    add_box(col, "BB_BackPier_N", ((xrp + xrr)/2, 2.258, zb/2), (xrr - xrp, 0.016, zb), mats["baseboard"])

    # 4c. Recessed 4-Panel Frosted-Stripe Glass Partition (Y in [2.25, 7.65] at X = xrr)
    g_y0, g_y1 = 2.25, 7.65
    g_h = 2.28
    # Header bulkhead wall above glass (Z in [2.28, zc])
    add_box(col, "Wall_GlassHeader", (xrr + wt/2, (g_y0 + g_y1)/2, (g_h + zc)/2),
            (wt, g_y1 - g_y0 + 0.04, zc - g_h + 0.2), mats["wall"])
    # Brushed aluminum floor & header U-channels
    add_box(col, "GlassTrack_Bot", (xrr, (g_y0 + g_y1)/2, 0.014),
            (0.032, g_y1 - g_y0, 0.028), mats["aluminum"])
    add_box(col, "GlassTrack_Top", (xrr, (g_y0 + g_y1)/2, g_h - 0.014),
            (0.032, g_y1 - g_y0, 0.028), mats["aluminum"])

    # 4 single-surface thin-wall glass panels (origin at Z=0 so Object Z matches frosted-stripe shader!)
    num_panels = 4
    panel_span = (g_y1 - g_y0) / num_panels
    for i in range(num_panels):
        py_c = g_y0 + (i + 0.5) * panel_span
        bm = bmesh.new()
        hpw = (panel_span - 0.005) / 2.0
        v0 = bm.verts.new((0.0, -hpw, 0.02))
        v1 = bm.verts.new((0.0,  hpw, 0.02))
        v2 = bm.verts.new((0.0,  hpw, g_h - 0.02))
        v3 = bm.verts.new((0.0, -hpw, g_h - 0.02))
        bm.faces.new((v0, v1, v2, v3))
        mesh = bpy.data.meshes.new(f"GlassPartition_Panel_{i}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"GlassPartition_Panel_{i}", mesh)
        obj.location = (xrr, py_c, 0.0)
        obj.data.materials.append(mats["glass_frosted"])
        col.objects.link(obj)

        if i < num_panels - 1:
            seam_y = g_y0 + (i + 1) * panel_span
            add_box(col, f"GlassPartition_Seam_{i}", (xrr, seam_y, g_h / 2),
                    (0.012, 0.005, g_h - 0.04), mats["glass_silicone"])

    # 4d. Front Protruding Pier & Front Door (Y in [7.65, 9.60] at X = xrp = 3.80)
    # Solid pier section Y in [7.65, 8.42] (holds 3 light switches + Security Notice!)
    add_box(col, "Pier_Front_Solid", (xrp + pier_depth/2, 8.035, zc/2),
            (pier_depth, 0.77, zc + 0.2), mats["wall"])
    add_box(col, "BB_FrontPier_Face", (xrp - 0.008, 8.035, zb/2), (0.016, 0.77, zb), mats["baseboard"])
    add_box(col, "BB_FrontPier_S", ((xrp + xrr)/2, 7.642, zb/2), (xrr - xrp, 0.016, zb), mats["baseboard"])

    # Front Door section Y in [8.42, 9.42] (width 0.94m, centered at 8.92)
    add_box(col, "Wall_FrontDoor_Top", (xrp + wt/2, 8.92, (2.08 + zc)/2),
            (wt, 1.00, zc - 2.08 + 0.2), mats["wall"])
    add_box(col, "Wall_FrontDoor_Corner", (xrp + wt/2, 9.51, zc/2),
            (wt, 0.24, zc + 0.2), mats["wall"])
    _build_door(col, "Door_Front", xrp, 8.92, 0.92, 2.08, mats,
                has_vision_panel=True, handle_side=-1, has_notices=False)

    # ------------------------------------------------------------------
    # 5. ADJACENT BACK CORRIDOR & ADJACENT RIGHT CLASSROOM (For Realistic Glass Depth!)
    # ------------------------------------------------------------------
    # Back corridor enclosure (seen through the 2 green-tinted back windows)
    add_box(col, "AdjBack_FarWall", ((xl + xrr)/2, yab, zc/2),
            (xrr - xl + 1.0, 0.2, zc + 0.2), mats["wall_corridor"])
    add_box(col, "AdjBack_LeftWall", (xl - 0.3, (yab + yb)/2, zc/2),
            (0.2, yb - yab + 0.4, zc + 0.2), mats["wall_corridor"])
    add_box(col, "AdjBack_RightWall", (xrr + 0.3, (yab + yb)/2, zc/2),
            (0.2, yb - yab + 0.4, zc + 0.2), mats["wall_corridor"])
    add_box(col, "AdjBack_Ceiling", ((xl + xrr)/2, (yab + yb)/2, zc + 0.05),
            (xrr - xl + 1.0, yb - yab + 0.4, 0.1), mats["ceiling_tile"])
    # Framed corridor wall whiteboard / architectural panels visible through back windows (Photos 3,4,5!)
    add_box(col, "AdjBack_WallBoard1", (2.15, yab + 0.14, 1.60),
            (2.20, 0.04, 1.25), mats["wall_corridor"], bevel=0.01)
    add_box(col, "AdjBack_WallFrame1", (2.15, yab + 0.12, 1.60),
            (2.26, 0.03, 1.31), mats["window_frame"])
    for px in (-2.1, -1.35, -0.6):
        add_box(col, f"AdjBack_DoorOutline_{px:.1f}", (px, yab + 0.12, 1.15),
                (0.62, 0.03, 1.95), mats["window_frame"])
        add_box(col, f"AdjBack_DoorInset_{px:.1f}", (px, yab + 0.14, 1.15),
                (0.56, 0.03, 1.88), mats["wall_corridor"])

    # Dim greenish-white corridor strip lights (Principled BSDF emissive + soft Area lights)
    for lx in (-1.4, 2.2):
        add_box(col, f"AdjBack_Light_{lx:.1f}", (lx, -1.35, zc - 0.02),
                (1.10, 0.25, 0.03), mats["light_corridor_emissive"])
        ld = bpy.data.lights.new(f"AdjBack_Area_{lx:.1f}", type='AREA')
        ld.shape = 'RECTANGLE'
        ld.size = 1.0
        ld.size_y = 0.25
        ld.energy = 16.0
        ld.color = (0.70, 1.0, 0.86)
        lo = bpy.data.objects.new(f"AdjBack_Area_{lx:.1f}", ld)
        lo.location = (lx, -1.35, zc - 0.05)
        lo.visible_camera = False
        light_col.objects.link(lo)

    # Adjacent right classroom (seen softly through the 4-panel frosted striped glass wall in Photo 2!)
    add_box(col, "AdjRight_FarWall", (xar, (yb + yf)/2, zc/2),
            (0.2, yf - yb + 0.4, zc + 0.2), mats["wall_adj_room"])
    add_box(col, "AdjRight_BackWall", ((xrr + xar)/2, yb - 0.1, zc/2),
            (xar - xrr + 0.4, 0.2, zc + 0.2), mats["wall_adj_room"])
    add_box(col, "AdjRight_FrontWall", ((xrr + xar)/2, yf + 0.1, zc/2),
            (xar - xrr + 0.4, 0.2, zc + 0.2), mats["wall_adj_room"])
    add_box(col, "AdjRight_Ceiling", ((xrr + xar)/2, (yb + yf)/2, zc + 0.05),
            (xar - xrr + 0.4, yf - yb + 0.4, 0.1), mats["ceiling_tile"])

    for ly in (3.2, 6.2):
        add_box(col, f"AdjRight_Light_{ly:.1f}", (5.8, ly, zc - 0.02),
                (1.20, 0.28, 0.03), mats["light_corridor_emissive"])
        ld = bpy.data.lights.new(f"AdjRight_Area_{ly:.1f}", type='AREA')
        ld.shape = 'RECTANGLE'
        ld.size = 1.1
        ld.size_y = 0.28
        ld.energy = 24.0
        ld.color = (0.82, 0.96, 0.90)
        lo = bpy.data.objects.new(f"AdjRight_Area_{ly:.1f}", ld)
        lo.location = (5.8, ly, zc - 0.05)
        lo.visible_camera = False
        light_col.objects.link(lo)

    # Faint silhouette row of chairs in adjacent right classroom (each a single clean object)
    adj_chair_idx = 0
    for r_idx in range(5):
        for c_idx in range(3):
            adj_chair_idx += 1
            sx = 5.15 + c_idx * 0.72
            sy = 3.20 + r_idx * 0.88
            ac_parts = [
                add_box(col, f"AdjChair_Seat_{r_idx}_{c_idx}", (sx, sy, 0.45),
                        (0.42, 0.42, 0.04), mats["chair_grey"]),
                add_box(col, f"AdjChair_Back_{r_idx}_{c_idx}", (sx, sy - 0.19, 0.65),
                        (0.40, 0.04, 0.36), mats["chair_grey"]),
            ]
            for lx_o in (-0.18, 0.18):
                for ly_o in (-0.18, 0.18):
                    ac_parts.append(add_box(col, f"AdjChair_Leg_{r_idx}_{c_idx}_{lx_o:.1f}_{ly_o:.1f}",
                            (sx + lx_o, sy + ly_o, 0.22), (0.025, 0.025, 0.44), mats["chair_metal"]))
            join_parts(col, f"AdjRoom_Chair_{adj_chair_idx:02d}", ac_parts, (sx, sy, 0.0))

    # ------------------------------------------------------------------
    # 6. SUSPENDED 600mm x 600mm T-BAR ACOUSTIC CEILING, 12 TROFFERS, HVAC
    # ------------------------------------------------------------------
    tile = 0.60
    x_origin = -3.80
    y_origin = 0.00
    nx = 14  # covers -3.80 to +4.60 (extends cleanly over recessed glass & back door alcove)
    ny = 16  # covers 0.00 to +9.60

    # Define troffer slots: 3 X-columns x 4 Y-rows (each troffer spans 2 tiles in X, half tile in Y)
    # Using tile indices (ix0, ix1, iy) -> center X = x_origin + (ix0 + 1)*tile, center Y = y_origin + (iy + 0.5)*tile
    troffer_slots = []
    for ix0 in (2, 6, 10):        # centers at -2.00, +0.40, +2.80
        for iy in (2, 6, 10, 14): # centers at 1.50, 3.90, 6.30, 8.70
            troffer_slots.append((ix0, iy))
    troffer_occupied = set()
    for ix0, iy in troffer_slots:
        troffer_occupied.add((ix0, iy))
        troffer_occupied.add((ix0 + 1, iy))

    # HVAC 4-way square diffusers (tile coords ix, iy)
    hvac_slots = {
        (5, 3),   # near center-back
        (9, 7),   # mid-right
        (4, 11),  # front-left-center
        (11, 12), # front-right near glass/door
        (1, 13),  # front-left
    }
    # Linear return grilles
    return_slots = {
        (11, 8),
        (11, 13),
        (1, 1),
    }

    # Combine ceiling tiles into one clean batched bmesh for speed & low object count!
    bm_tiles = bmesh.new()
    bm_tbar = bmesh.new()

    for ix in range(nx):
        for iy in range(ny):
            tx0 = x_origin + ix * tile
            ty0 = y_origin + iy * tile
            tcx = tx0 + tile * 0.5
            tcy = ty0 + tile * 0.5

            if (ix, iy) in hvac_slots or (ix, iy) in return_slots:
                continue
            elif (ix, iy) in troffer_occupied:
                # Two narrow quarter-tile acoustic strips north & south of the 0.30m wide troffer
                for sy_off in (-0.225, 0.225):
                    mat_tr = Matrix.Translation((tcx, tcy + sy_off, zc + 0.012)) @ Matrix.Diagonal((tile - 0.026, 0.135, 0.018, 1.0))
                    bmesh.ops.create_cube(bm_tiles, size=1.0, matrix=mat_tr)
            else:
                mat_tr = Matrix.Translation((tcx, tcy, zc + 0.012)) @ Matrix.Diagonal((tile - 0.026, tile - 0.026, 0.018, 1.0))
                bmesh.ops.create_cube(bm_tiles, size=1.0, matrix=mat_tr)

    # T-Bar grid rails (along X and along Y)
    grid_len_x = nx * tile
    grid_len_y = ny * tile
    for ix in range(nx + 1):
        gx = x_origin + ix * tile
        mat_tr = Matrix.Translation((gx, y_origin + grid_len_y/2, zc + 0.002)) @ Matrix.Diagonal((0.024, grid_len_y, 0.006, 1.0))
        bmesh.ops.create_cube(bm_tbar, size=1.0, matrix=mat_tr)
    for iy in range(ny + 1):
        gy = y_origin + iy * tile
        mat_tr = Matrix.Translation((x_origin + grid_len_x/2, gy, zc + 0.002)) @ Matrix.Diagonal((grid_len_x, 0.024, 0.006, 1.0))
        bmesh.ops.create_cube(bm_tbar, size=1.0, matrix=mat_tr)

    m_tiles = bpy.data.meshes.new("Ceiling_Tiles_All")
    bm_tiles.to_mesh(m_tiles)
    bm_tiles.free()
    o_tiles = bpy.data.objects.new("Ceiling_Tiles_All", m_tiles)
    o_tiles.data.materials.append(mats["ceiling_tile"])
    col.objects.link(o_tiles)

    m_tbar = bpy.data.meshes.new("Ceiling_TBar_Grid")
    bm_tbar.to_mesh(m_tbar)
    bm_tbar.free()
    o_tbar = bpy.data.objects.new("Ceiling_TBar_Grid", m_tbar)
    o_tbar.data.materials.append(mats["ceiling_tbar"])
    col.objects.link(o_tbar)

    # Dark plenum cap above suspended ceiling so zero sky light ever leaks in
    add_box(col, "Ceiling_Plenum_Roof", ((xl + xrr)/2, (yb + yf)/2, zc + 0.16),
            (xrr - xl + 1.0, yf - yb + 1.0, 0.06), mats["hvac_dark"])

    # Build the 12 parabolic louver fluorescent troffers + area lights
    for idx, (ix0, iy) in enumerate(troffer_slots):
        cx = x_origin + (ix0 + 1.0) * tile
        cy = y_origin + (iy + 0.5) * tile
        _build_light_troffer(col, light_col, f"Troffer_{idx:02d}", cx, cy, zc, mats)

    # Build HVAC diffusers & return grilles
    for idx, (ix, iy) in enumerate(sorted(hvac_slots)):
        cx = x_origin + (ix + 0.5) * tile
        cy = y_origin + (iy + 0.5) * tile
        _build_hvac_diffuser(col, f"HVAC_Diffuser_{idx:02d}", cx, cy, zc, mats)

    for idx, (ix, iy) in enumerate(sorted(return_slots)):
        cx = x_origin + (ix + 0.5) * tile
        cy = y_origin + (iy + 0.5) * tile
        _build_return_grille(col, f"HVAC_Return_{idx:02d}", cx, cy, zc, mats)

    # Ceiling sprinklers
    sprinkler_coords = [
        (-2.3, 2.7), (0.4, 2.7), (2.5, 2.7),
        (-2.3, 5.7), (0.4, 5.7), (2.5, 5.7),
        (-2.3, 8.1), (0.4, 8.1), (2.5, 8.1),
    ]
    for idx, (sx, sy) in enumerate(sprinkler_coords):
        _build_sprinkler(col, f"Sprinkler_{idx:02d}", sx, sy, zc, mats)

    # Wall switches, UK power outlets, notices, PTZ camera, fire detector
    _build_wall_switches_and_outlets(col, mats)
    _build_back_wall_camera_and_sensors(col, mats)
