import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from geometry_room import get_or_create_collection, add_box, add_cylinder, join_parts, ROOM


def _add_tube_path(bm, points, radius, segments=12, cap_ends=True):
    """Sweep a smooth circular tube along a 3D polyline inside an existing bmesh."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return

    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t1 = (pts[i] - pts[i - 1]).normalized()
            t2 = (pts[i + 1] - pts[i]).normalized()
            t = (t1 + t2)
            if t.length < 1e-6:
                t = t1
            else:
                t.normalize()

        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(ref).normalized()
        else:
            n = prev_n - t * prev_n.dot(t)
            if n.length < 1e-6:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                n = t.cross(ref).normalized()
            else:
                n.normalize()
        b = t.cross(n).normalized()
        prev_n = n

        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            offset = (math.cos(ang) * n + math.sin(ang) * b) * radius
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _set_smooth(mesh):
    for p in mesh.polygons:
        p.use_smooth = True


# ======================================================================
# HERO ASSET 1: SCULPTED TABLET-ARM CLASSROOM CHAIR (1 CLEAN OBJECT PER CHAIR!)
# ======================================================================
def _build_chair_seat_mesh():
    """Build an ergonomic sculpted polypropylene classroom chair seat shell."""
    bm = bmesh.new()
    nu, nv = 16, 14
    verts = []

    for j in range(nv + 1):
        v = -1.0 + 2.0 * j / nv
        row = []
        for i in range(nu + 1):
            u = -1.0 + 2.0 * i / nu
            su = u * (1.0 - 0.08 * (v ** 4))
            sv = v * (1.0 - 0.07 * (u ** 4))
            half_w = 0.228 + 0.012 * sv
            half_d = 0.215
            x = su * half_w
            y = sv * half_d + 0.025

            z = 0.448
            z += 0.016 * (su * su)
            if sv > 0.55:
                t = (sv - 0.55) / 0.45
                z -= 0.036 * (t * t)
            else:
                z -= 0.012 * (1.0 - (sv + 0.25) ** 2)
                z -= 0.008 * sv

            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    for j in range(nv):
        for i in range(nu):
            bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new("_tmp_Chair_Seat")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth(mesh)
    return mesh


def _build_chair_backrest_mesh():
    """Build curved polypropylene backrest with clean axis-aligned quad cutouts for smooth pill/oval slots."""
    bm = bmesh.new()
    nu, nv = 20, 20
    verts = []

    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = -1.0 + 2.0 * i / nu
            half_w = (0.218 - 0.040 * (v ** 1.6)) * (1.0 - 0.045 * ((v - 0.5) * 2) ** 4)
            x = u * half_w

            z_top_curve = 0.024 * (1.0 - u * u) * (v ** 3)
            z_bot_curve = 0.012 * (u * u) * ((1.0 - v) ** 3)
            z = 0.495 + v * 0.315 + z_top_curve + z_bot_curve

            recline_y = -0.185 - v * 0.078
            wrap_y = 0.048 * (u * u)
            lumbar_y = 0.014 * math.sin(v * math.pi)
            y = recline_y + wrap_y + lumbar_y

            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    for j in range(nv):
        for i in range(nu):
            in_top_hole = (7 <= i <= 12) and (16 <= j <= 17)
            in_low_hole = (7 <= i <= 12) and (j == 2)
            if in_top_hole or in_low_hole:
                continue
            bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))

    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    mesh = bpy.data.meshes.new("_tmp_Chair_Backrest")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth(mesh)
    return mesh


def _build_chair_frame_and_casters_mesh():
    """Build tubular black A-frame folding legs, backrest spines, brackets, and 4 swivel casters."""
    bm = bmesh.new()
    r_leg = 0.0105

    for side in (-1.0, 1.0):
        fx, fy = side * 0.238, 0.225
        rx, ry = side * 0.242, -0.235
        jx, jy, jz = side * 0.205, 0.04, 0.425

        _add_tube_path(bm, [
            (fx, fy, 0.046),
            (side * 0.222, 0.145, 0.24),
            (jx, jy + 0.03, jz),
            (jx, jy - 0.06, jz - 0.005),
        ], r_leg, segments=12)

        _add_tube_path(bm, [
            (rx, ry, 0.046),
            (side * 0.225, -0.14, 0.23),
            (jx, jy - 0.05, jz - 0.008),
        ], r_leg, segments=12)

        _add_tube_path(bm, [
            (side * 0.214, 0.115, 0.355),
            (side * 0.214, -0.115, 0.355),
        ], 0.0085, segments=10)

        _add_tube_path(bm, [
            (side * 0.165, -0.05, 0.415),
            (side * 0.145, -0.155, 0.435),
            (side * 0.125, -0.195, 0.515),
            (side * 0.115, -0.232, 0.640),
        ], 0.0095, segments=10)

        for cx, cy in [(fx, fy), (rx, ry)]:
            m_stem = Matrix.Translation((cx, cy, 0.040))
            bmesh.ops.create_cone(bm, cap_ends=True, segments=10,
                                  radius1=0.009, radius2=0.011, depth=0.022, matrix=m_stem)
            m_hood = Matrix.Translation((cx, cy - 0.008, 0.026)) @ Matrix.Diagonal((0.028, 0.032, 0.024, 1.0))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m_hood)
            m_whl = Matrix.Translation((cx, cy - 0.010, 0.021)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16,
                                  radius1=0.021, radius2=0.021, depth=0.024, matrix=m_whl)

    _add_tube_path(bm, [(-0.205, 0.07, 0.422), (0.205, 0.07, 0.422)], 0.010, segments=10)
    _add_tube_path(bm, [(-0.205, -0.08, 0.418), (0.205, -0.08, 0.418)], 0.010, segments=10)

    _add_tube_path(bm, [
        (0.208, 0.085, 0.422),
        (0.248, 0.125, 0.465),
        (0.268, 0.195, 0.565),
        (0.258, 0.245, 0.652),
        (0.180, 0.255, 0.662),
    ], 0.011, segments=12)
    _add_tube_path(bm, [
        (0.210, -0.045, 0.418),
        (0.252, -0.025, 0.525),
        (0.262, 0.015, 0.655),
    ], 0.010, segments=12)

    m_br = Matrix.Translation((0.23, 0.22, 0.665)) @ Matrix.Diagonal((0.14, 0.10, 0.018, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m_br)

    mesh = bpy.data.meshes.new("_tmp_Chair_Frame")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth(mesh)
    return mesh


def _build_chair_tablet_mesh():
    """Build ergonomic asymmetric paddle/kidney black folding tablet arm (right side +X)."""
    outline = [
        (0.205, -0.085),
        (0.265, -0.095),
        (0.312, -0.070),
        (0.325, -0.015),
        (0.332,  0.080),
        (0.342,  0.190),
        (0.348,  0.310),
        (0.338,  0.395),
        (0.300,  0.440),
        (0.220,  0.452),
        (0.090,  0.448),
        (-0.015, 0.430),
        (-0.065, 0.395),
        (-0.082, 0.335),
        (-0.072, 0.265),
        (-0.032, 0.215),
        (0.045,  0.192),
        (0.125,  0.180),
        (0.178,  0.150),
        (0.196,  0.090),
        (0.196, -0.015),
    ]

    bm = bmesh.new()
    z_bot = 0.674
    z_top = 0.692

    bot_verts = [bm.verts.new((x, y, z_bot)) for (x, y) in outline]
    top_verts = [bm.verts.new((x, y, z_top)) for (x, y) in outline]
    n = len(outline)

    bm.faces.new(list(reversed(bot_verts)))
    bm.faces.new(top_verts)
    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((bot_verts[i], bot_verts[inext], top_verts[inext], top_verts[i]))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    rim_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
    bmesh.ops.bevel(bm, geom=rim_edges, offset=0.0045, segments=2, affect='EDGES', clamp_overlap=True)

    mesh = bpy.data.meshes.new("_tmp_Chair_Tablet")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.92)
    return mesh


def _build_qr_sticker_mesh():
    """Small UV-mapped rectangular QR sticker flush on top of the right elbow armrest."""
    cx, cy, cz = 0.262, 0.010, 0.6928
    hw, hd = 0.026, 0.039
    verts = [
        (cx - hw, cy - hd, cz),
        (cx + hw, cy - hd, cz),
        (cx + hw, cy + hd, cz),
        (cx - hw, cy + hd, cz),
    ]
    mesh = bpy.data.meshes.new("_tmp_Chair_QRSticker")
    mesh.from_pydata(verts, [], [(0, 1, 2, 3)])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for idx, uv in enumerate([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        uv_layer.data[idx].uv = uv
    mesh.update()
    return mesh


def _build_master_chair_mesh(col, mats):
    """Build ONE clean, high-detail multi-material chair mesh (with Solidify + Subsurf baked onto seat/back)."""
    m_seat = _build_chair_seat_mesh()
    m_seat.materials.append(mats["chair_blue"])
    m_back = _build_chair_backrest_mesh()
    m_back.materials.append(mats["chair_blue"])
    m_frame = _build_chair_frame_and_casters_mesh()
    m_frame.materials.append(mats["chair_metal"])
    m_tablet = _build_chair_tablet_mesh()
    m_tablet.materials.append(mats["chair_tablet"])
    m_qr = _build_qr_sticker_mesh()
    m_qr.materials.append(mats["qr_sticker"])

    tmp_objs = []
    for pname, mesh, is_shell in [
        ("_tmp_Seat", m_seat, True),
        ("_tmp_Back", m_back, True),
        ("_tmp_Frame", m_frame, False),
        ("_tmp_Tablet", m_tablet, False),
        ("_tmp_QR", m_qr, False),
    ]:
        o = bpy.data.objects.new(pname, mesh)
        if is_shell:
            sol = o.modifiers.new(name="Solidify", type='SOLIDIFY')
            sol.thickness = 0.011
            sol.offset = 0.0
            sol.use_even_offset = True
            sub = o.modifiers.new(name="Subsurf", type='SUBSURF')
            sub.levels = 2
            sub.render_levels = 2
        col.objects.link(o)
        tmp_objs.append(o)

    master_obj = join_parts(col, "_MasterChair_Temp", tmp_objs, (0.0, 0.0, 0.0))
    master_mesh = master_obj.data
    master_mesh.name = "Mesh_ClassroomChair"
    bpy.data.objects.remove(master_obj, do_unlink=True)
    return master_mesh


def build_all_chairs(mats):
    """Build 41 separate standalone selectable chair objects sharing the sculpted multi-material chair mesh."""
    col = get_or_create_collection("02_Chairs")
    chair_mesh = _build_master_chair_mesh(col, mats)

    # Locate which material slot holds chair_blue so we can cleanly override it for the 1 grey chair!
    blue_slot_idx = 0
    for idx, m in enumerate(chair_mesh.materials):
        if m == mats["chair_blue"]:
            blue_slot_idx = idx
            break

    rng = random.Random(2026)
    placements = []

    # Column 0 along the -X whiteboard wall (6 chairs)
    for r in range(6):
        placements.append((r, 0, -3.05, 0.90 + r * 0.88, False))

    # Main block across X
    col_xs = [-1.95, -1.18, -0.40, 0.38, 1.16, 1.94]
    for r in range(6):
        y_base = 0.85 + r * 0.90
        for c_idx, x_base in enumerate(col_xs):
            if r == 5 and c_idx == 5:
                continue
            y_base_use = y_base - 0.08 if (r == 4 and c_idx == 5) else y_base
            is_grey = (r == 0 and c_idx == 2)
            placements.append((r, c_idx + 1, x_base, y_base_use, is_grey))

    for idx, (r, c, xb, yb, is_grey) in enumerate(placements):
        jx = rng.uniform(-0.045, 0.045)
        jy = rng.uniform(-0.045, 0.045)
        yaw = math.radians(rng.uniform(-4.5, 4.5))
        if c == 0:
            yaw += math.radians(rng.uniform(-2.0, 2.0))
            jx *= 0.45

        name = f"Chair_{idx + 1:02d}_R{r + 1}C{c + 1}" + ("_Grey" if is_grey else "")
        chair_obj = bpy.data.objects.new(name, chair_mesh)
        chair_obj.location = (xb + jx, yb + jy, 0.0)
        chair_obj.rotation_euler = (0.0, 0.0, yaw)
        if is_grey:
            chair_obj.material_slots[blue_slot_idx].link = 'OBJECT'
            chair_obj.material_slots[blue_slot_idx].material = mats["chair_grey"]
        col.objects.link(chair_obj)


# ======================================================================
# HERO ASSET 2: 3 SEPARATE WHITEBOARDS + SEPARATE ERASERS & MARKERS (-X WALL)
# ======================================================================
def build_whiteboards(mats):
    col = get_or_create_collection("03_Furniture_Props")
    xl = ROOM["x_left"]

    wb_w = 1.84
    wb_h = 1.18
    wb_z = 1.62
    frame_w = 0.022
    frame_d = 0.018

    for idx, wy in enumerate([1.85, 4.55, 7.25]):
        num = idx + 1
        name = f"Whiteboard_{num:02d}"
        tray_z = wb_z - wb_h/2 + 0.006

        # Whiteboard body + frame + tray + clips as ONE clean object
        wb_parts = [
            add_box(col, f"{name}_Surface", (xl + 0.008, wy, wb_z),
                    (0.012, wb_w - 2*frame_w, wb_h - 2*frame_w), mats["whiteboard"]),
            add_box(col, f"{name}_FrameTop", (xl + frame_d/2, wy, wb_z + wb_h/2 - frame_w/2),
                    (frame_d, wb_w, frame_w), mats["aluminum"], bevel=0.002),
            add_box(col, f"{name}_FrameBot", (xl + frame_d/2, wy, wb_z - wb_h/2 + frame_w/2),
                    (frame_d, wb_w, frame_w), mats["aluminum"], bevel=0.002),
            add_box(col, f"{name}_FrameS", (xl + frame_d/2, wy - wb_w/2 + frame_w/2, wb_z),
                    (frame_d, frame_w, wb_h), mats["aluminum"], bevel=0.002),
            add_box(col, f"{name}_FrameN", (xl + frame_d/2, wy + wb_w/2 - frame_w/2, wb_z),
                    (frame_d, frame_w, wb_h), mats["aluminum"], bevel=0.002),
            add_box(col, f"{name}_Tray", (xl + 0.042, wy, tray_z),
                    (0.064, wb_w - 0.04, 0.010), mats["aluminum"], bevel=0.002),
            add_box(col, f"{name}_TrayLip", (xl + 0.072, wy, tray_z + 0.007),
                    (0.006, wb_w - 0.04, 0.014), mats["aluminum"], bevel=0.001),
        ]
        for cy_off in (-0.55, 0.0, 0.55):
            wb_parts.append(add_box(col, f"{name}_Clip_{cy_off:.1f}",
                    (xl + 0.014, wy + cy_off, wb_z + wb_h/2 + 0.012),
                    (0.022, 0.045, 0.028), mats["plastic_white"], bevel=0.003))
        join_parts(col, name, wb_parts, (xl, wy, wb_z))

        # Magnetic Eraser as its own separate selectable object
        er_parts = [
            add_box(col, f"{name}_EraserBase", (xl + 0.042, wy + 0.58, tray_z + 0.020),
                    (0.048, 0.145, 0.028), mats["eraser_blue"], bevel=0.005),
            add_box(col, f"{name}_EraserFelt", (xl + 0.042, wy + 0.58, tray_z + 0.008),
                    (0.046, 0.142, 0.008), mats["chair_metal"]),
        ]
        join_parts(col, f"Whiteboard_{num:02d}_Eraser", er_parts, (xl + 0.042, wy + 0.58, tray_z + 0.005))

        # Each dry-erase marker as its own separate selectable object
        marker_specs = [
            (wy - 0.35, "marker_black", "Black"),
            (wy - 0.12, "marker_blue", "Blue"),
            (wy + 0.12, "marker_red", "Red"),
            (wy + 0.32, "marker_green", "Green"),
        ]
        for my, m_key, color_label in marker_specs:
            mk_parts = [
                add_cylinder(col, f"{name}_MkBody_{color_label}", (xl + 0.040, my, tray_z + 0.014),
                             0.0085, 0.10, mats["plastic_white"], segments=12, rot=(math.pi/2, 0.0, 0.0)),
                add_cylinder(col, f"{name}_MkCap_{color_label}", (xl + 0.040, my + 0.062, tray_z + 0.014),
                             0.0092, 0.036, mats[m_key], segments=12, rot=(math.pi/2, 0.0, 0.0)),
            ]
            join_parts(col, f"Whiteboard_{num:02d}_Marker_{color_label}", mk_parts, (xl + 0.040, my + 0.015, tray_z + 0.005))


# ======================================================================
# HERO ASSET 3: FRONT PROJECTION SCREEN & CORNER AV SPEAKER (SEPARATE OBJECTS)
# ======================================================================
def build_projection_screen_and_speaker(mats):
    col = get_or_create_collection("03_Furniture_Props")
    yf = ROOM["y_front"]

    sx, sw, sh, sz, bw = 1.05, 3.45, 1.72, 1.90, 0.055
    scr_parts = [
        add_box(col, "ProjScreen_Canvas", (sx, yf - 0.038, sz),
                (sw - 2*bw, 0.008, sh - 2*bw), mats["screen_canvas"]),
        add_box(col, "ProjScreen_TopB", (sx, yf - 0.040, sz + sh/2 - bw/2), (sw, 0.014, bw), mats["screen_black"]),
        add_box(col, "ProjScreen_BotB", (sx, yf - 0.040, sz - sh/2 + bw/2), (sw, 0.014, bw), mats["screen_black"]),
        add_box(col, "ProjScreen_LeftB", (sx - sw/2 + bw/2, yf - 0.040, sz), (bw, 0.014, sh), mats["screen_black"]),
        add_box(col, "ProjScreen_RightB", (sx + sw/2 - bw/2, yf - 0.040, sz), (bw, 0.014, sh), mats["screen_black"]),
        add_box(col, "ProjScreen_Casing", (sx, yf - 0.065, sz + sh/2 + 0.045),
                (sw + 0.14, 0.11, 0.095), mats["screen_black"], bevel=0.006),
        add_cylinder(col, "ProjScreen_BotBar", (sx, yf - 0.044, sz - sh/2 - 0.012),
                     0.016, sw + 0.04, mats["screen_black"], segments=16, rot=(0.0, math.pi/2, 0.0)),
    ]
    join_parts(col, "Projection_Screen", scr_parts, (sx, yf - 0.04, sz + sh/2 + 0.045))

    # Corner-mounted AV speaker box as ONE clean standalone object
    av_loc = (-3.38, yf - 0.34, 2.52)
    av_rot = (math.radians(8.0), 0.0, math.radians(-38.0))
    av_root = bpy.data.objects.new("_tmp_CornerAV_Root", None)
    av_root.location = av_loc
    av_root.rotation_euler = av_rot
    col.objects.link(av_root)

    av_parts = [
        add_box(col, "CornerAV_Body", (0.0, 0.0, 0.0), (0.48, 0.36, 0.36), mats["speaker_beige"], bevel=0.015),
        add_box(col, "CornerAV_Grille", (0.0, -0.175, 0.0), (0.38, 0.03, 0.28), mats["hvac_dark"], bevel=0.008),
        add_box(col, "CornerAV_Bracket", (0.0, 0.04, -0.20), (0.44, 0.34, 0.024), mats["aluminum"], bevel=0.003),
    ]
    for p in av_parts:
        p.parent = av_root
    join_parts(col, "Corner_AV_Speaker", av_parts, av_loc, rotation_euler=av_rot)
    bpy.data.objects.remove(av_root, do_unlink=True)


# ======================================================================
# HERO ASSET 4: CEILING-MOUNTED DATA PROJECTOR (1 CLEAN STANDALONE OBJECT)
# ======================================================================
def build_ceiling_projector(mats):
    col = get_or_create_collection("03_Furniture_Props")
    px, py, pz = 0.55, 4.75, 2.56
    zc = ROOM["z_ceil"]

    parts = [
        add_box(col, "Projector_Body", (px, py, pz), (0.42, 0.34, 0.125), mats["projector_white"], bevel=0.012),
        add_box(col, "Projector_LensBay", (px - 0.04, py + 0.162, pz - 0.005),
                (0.14, 0.032, 0.095), mats["hvac_dark"], bevel=0.005),
        add_cylinder(col, "Projector_LensBarrel", (px - 0.04, py + 0.172, pz - 0.005),
                     0.040, 0.028, mats["chair_metal"], segments=24, rot=(math.pi/2, 0.0, 0.0)),
        add_cylinder(col, "Projector_LensGlass", (px - 0.04, py + 0.184, pz - 0.005),
                     0.032, 0.010, mats["projector_lens"], segments=24, rot=(math.pi/2, 0.0, 0.0)),
        add_box(col, "Projector_BackPorts", (px, py - 0.168, pz), (0.28, 0.012, 0.065), mats["hvac_dark"]),
        add_cylinder(col, "Projector_MountPlate", (px, py, zc - 0.006), 0.065, 0.012, mats["aluminum"], segments=20),
        add_cylinder(col, "Projector_MountPole", (px, py, (pz + 0.065 + zc)/2), 0.022, zc - (pz + 0.065),
                     mats["aluminum"], segments=16),
    ]
    for i in range(6):
        parts.append(add_box(col, f"Projector_Vent_{i}", (px + 0.095 + i * 0.016, py + 0.168, pz - 0.005),
                (0.006, 0.012, 0.075), mats["hvac_dark"]))
    for ax, ay in [(-0.10, -0.08), (0.10, -0.08), (-0.10, 0.08), (0.10, 0.08)]:
        parts.append(add_box(col, f"Projector_Arm_{ax:.2f}_{ay:.2f}", (px + ax/2, py + ay/2, pz + 0.078),
                (0.14, 0.020, 0.012), mats["aluminum"], rot=(0.0, 0.0, math.atan2(ay, ax))))

    bm = bmesh.new()
    _add_tube_path(bm, [
        (px - 0.05, py - 0.17, pz),
        (px - 0.06, py - 0.21, pz + 0.08),
        (px - 0.04, py - 0.14, pz + 0.22),
        (px - 0.03, py - 0.08, zc + 0.01),
    ], 0.009, segments=10)
    m_cab = bpy.data.meshes.new("_tmp_Projector_Cables")
    bm.to_mesh(m_cab)
    bm.free()
    _set_smooth(m_cab)
    o_cab = bpy.data.objects.new("_tmp_Projector_Cables", m_cab)
    o_cab.data.materials.append(mats["chair_metal"])
    col.objects.link(o_cab)
    parts.append(o_cab)

    join_parts(col, "Ceiling_Projector", parts, (px, py, zc))


# ======================================================================
# HERO ASSET 5: INSTRUCTOR PODIUM, EACH DESK DEVICE, OFFICE CHAIR, STOOL & FRONT TABLE
#               (EVERY SINGLE ITEM IS ITS OWN SEPARATE SELECTABLE OBJECT!)
# ======================================================================
def build_instructor_area_and_tables(mats):
    col = get_or_create_collection("03_Furniture_Props")

    px, py = -2.65, 8.15
    desk_h = 0.90
    dw, dd = 1.24, 0.64
    pod_rot = (0.0, 0.0, math.radians(-10.0))

    # Temporary transform helper empty to place podium and desk items in the same local desk space
    tmp_parent = bpy.data.objects.new("_tmp_Podium_Frame", None)
    tmp_parent.location = (px, py, 0.0)
    tmp_parent.rotation_euler = pod_rot
    col.objects.link(tmp_parent)
    bpy.context.view_layer.update()
    pod_mat = tmp_parent.matrix_world.copy()

    def _pbox(name, loc, sz, mat, bevel=0.003, rot=(0.0, 0.0, 0.0)):
        o = add_box(col, name, loc, sz, mat, bevel=bevel, rot=rot)
        o.parent = tmp_parent
        return o

    def _pcyl(name, loc, rad, dep, mat, rot=(0.0, 0.0, 0.0)):
        o = add_cylinder(col, name, loc, rad, dep, mat, segments=16, rot=rot)
        o.parent = tmp_parent
        return o

    # 1. Instructor_Podium_Desk (standalone object, origin at floor center)
    desk_parts = [
        _pbox("Podium_Top", (0.0, 0.0, desk_h), (dw, dd, 0.028), mats["laminate_grey"], bevel=0.004),
        _pbox("Podium_ModestyFront", (0.0, -dd/2 + 0.04, desk_h - 0.24), (dw - 0.08, 0.022, 0.44),
              mats["podium_modesty"], bevel=0.003),
        _pbox("Podium_ModestySideL", (-dw/2 + 0.04, 0.0, desk_h - 0.24), (0.022, dd - 0.08, 0.44),
              mats["podium_modesty"], bevel=0.003),
        _pbox("Podium_CrossBeam", (0.0, 0.0, 0.14), (dw - 0.28, 0.045, 0.045), mats["laminate_grey"], bevel=0.003),
    ]
    for sx in (-dw/2 + 0.14, dw/2 - 0.14):
        desk_parts.append(_pbox(f"Podium_LegCol_{sx:.1f}", (sx, 0.0, desk_h/2), (0.075, 0.075, desk_h - 0.08),
              mats["laminate_grey"], bevel=0.005))
        desk_parts.append(_pbox(f"Podium_FootBar_{sx:.1f}", (sx, 0.0, 0.055), (0.065, dd - 0.06, 0.036),
              mats["laminate_grey"], bevel=0.004))
        for fy in (-dd/2 + 0.06, dd/2 - 0.06):
            desk_parts.append(_pcyl(f"Podium_Caster_{sx:.1f}_{fy:.1f}", (sx, fy, 0.022), 0.022, 0.024,
                  mats["chair_metal"], rot=(0.0, math.pi/2, 0.0)))
    for k in range(11):
        desk_parts.append(_pbox(f"Podium_CableLink_{k}", (0.12, 0.08 + 0.015 * math.sin(k * 0.5), 0.08 + k * 0.072),
              (0.055, 0.042, 0.055), mats["plastic_white"], bevel=0.006))
    join_parts(col, "Instructor_Podium_Desk", desk_parts, (px, py, 0.0), rotation_euler=pod_rot)

    # 2. Podium_Monitor (standalone object, origin at monitor base on desk)
    mon_parts = [
        _pbox("Monitor_Base", (-0.18, -0.06, desk_h + 0.022), (0.22, 0.18, 0.014), mats["chair_metal"], bevel=0.003),
        _pbox("Monitor_Neck", (-0.18, -0.10, desk_h + 0.18), (0.048, 0.032, 0.30), mats["chair_metal"], bevel=0.003),
        _pbox("Monitor_Bezel", (-0.18, -0.08, desk_h + 0.31), (0.54, 0.032, 0.33),
              mats["chair_metal"], bevel=0.005, rot=(math.radians(-6.0), 0.0, math.radians(-14.0))),
        _pbox("Monitor_Panel", (-0.18, -0.062, desk_h + 0.31), (0.51, 0.006, 0.30),
              mats["monitor_screen"], rot=(math.radians(-6.0), 0.0, math.radians(-14.0))),
    ]
    mon_origin = pod_mat @ Vector((-0.18, -0.06, desk_h + 0.014))
    join_parts(col, "Podium_Monitor", mon_parts, mon_origin, rotation_euler=pod_rot)

    # 3. Podium_Keyboard (standalone object)
    kb_part = _pbox("Podium_Keyboard_Tmp", (-0.12, 0.14, desk_h + 0.022), (0.42, 0.14, 0.016),
                    mats["chair_metal"], bevel=0.003, rot=(0.0, 0.0, math.radians(-8.0)))
    kb_origin = pod_mat @ Vector((-0.12, 0.14, desk_h + 0.014))
    join_parts(col, "Podium_Keyboard", [kb_part], kb_origin, rotation_euler=(0.0, 0.0, math.radians(-18.0)))

    # 4. Podium_Mouse (standalone object)
    ms_part = _pbox("Podium_Mouse_Tmp", (0.18, 0.14, desk_h + 0.025), (0.062, 0.105, 0.028),
                    mats["chair_metal"], bevel=0.010)
    ms_origin = pod_mat @ Vector((0.18, 0.14, desk_h + 0.014))
    join_parts(col, "Podium_Mouse", [ms_part], ms_origin, rotation_euler=pod_rot)

    # 5. Podium_Document_Camera (standalone object)
    bm_dc = bmesh.new()
    _add_tube_path(bm_dc, [
        (0.36, -0.12, desk_h + 0.04),
        (0.38, -0.18, desk_h + 0.22),
        (0.36, -0.10, desk_h + 0.42),
        (0.32,  0.04, desk_h + 0.46),
        (0.30,  0.08, desk_h + 0.42),
    ], 0.011, segments=12)
    m_dc = bpy.data.meshes.new("_tmp_DocCam_Arm")
    bm_dc.to_mesh(m_dc)
    bm_dc.free()
    _set_smooth(m_dc)
    o_dc = bpy.data.objects.new("_tmp_DocCam_Arm", m_dc)
    o_dc.data.materials.append(mats["marker_red"])
    o_dc.parent = tmp_parent
    col.objects.link(o_dc)

    dc_parts = [
        _pbox("DocCam_Base", (0.36, -0.04, desk_h + 0.032), (0.20, 0.22, 0.036), mats["chair_metal"], bevel=0.006),
        o_dc,
        _pbox("DocCam_Head", (0.30, 0.08, desk_h + 0.40), (0.075, 0.095, 0.048), mats["chair_metal"], bevel=0.008),
    ]
    dc_origin = pod_mat @ Vector((0.36, -0.04, desk_h + 0.014))
    join_parts(col, "Podium_Document_Camera", dc_parts, dc_origin, rotation_euler=pod_rot)

    # 6. Podium_AV_TouchPanel (standalone object)
    tp_part = _pbox("AV_TouchPanel_Tmp", (-0.48, 0.06, desk_h + 0.055), (0.15, 0.12, 0.08),
                    mats["chair_metal"], bevel=0.006, rot=(math.radians(32.0), 0.0, 0.0))
    tp_origin = pod_mat @ Vector((-0.48, 0.06, desk_h + 0.014))
    join_parts(col, "Podium_AV_TouchPanel", [tp_part], tp_origin, rotation_euler=pod_rot)

    bpy.data.objects.remove(tmp_parent, do_unlink=True)

    # 7. Instructor_Office_Chair (standalone object, origin at floor center)
    oc_x, oc_y = -2.42, 8.84
    oc_rot = (0.0, 0.0, math.radians(162.0))
    oc_tmp = bpy.data.objects.new("_tmp_OfficeChair", None)
    oc_tmp.location = (oc_x, oc_y, 0.0)
    oc_tmp.rotation_euler = oc_rot
    col.objects.link(oc_tmp)

    oc_parts = [
        add_cylinder(col, "OC_Post", (0.0, 0.0, 0.27), 0.026, 0.36, mats["chair_metal"]),
        add_box(col, "OC_Seat", (0.0, 0.0, 0.47), (0.48, 0.46, 0.075), mats["office_fabric"], bevel=0.025),
        add_box(col, "OC_Back", (0.0, -0.23, 0.78), (0.44, 0.075, 0.52),
                mats["office_fabric"], bevel=0.028, rot=(math.radians(-8.0), 0.0, 0.0)),
    ]
    for k in range(5):
        ang = 2.0 * math.pi * k / 5.0
        lx, ly = math.cos(ang) * 0.28, math.sin(ang) * 0.28
        oc_parts.append(add_box(col, f"OC_Star_{k}", (lx/2, ly/2, 0.075), (0.28, 0.036, 0.032),
                        mats["chair_metal"], bevel=0.005, rot=(0.0, 0.0, ang)))
        oc_parts.append(add_cylinder(col, f"OC_Wheel_{k}", (lx, ly, 0.026), 0.026, 0.030,
                        mats["chair_metal"], rot=(0.0, math.pi/2, ang)))
    for sx in (-0.26, 0.26):
        oc_parts.append(add_box(col, f"OC_ArmV_{sx:.1f}", (sx, -0.02, 0.56), (0.032, 0.036, 0.20),
                        mats["chair_metal"], bevel=0.005))
        oc_parts.append(add_box(col, f"OC_ArmT_{sx:.1f}", (sx, 0.02, 0.66), (0.055, 0.26, 0.026),
                        mats["chair_metal"], bevel=0.008))
    for p in oc_parts:
        p.parent = oc_tmp
    join_parts(col, "Instructor_Office_Chair", oc_parts, (oc_x, oc_y, 0.0), rotation_euler=oc_rot)
    bpy.data.objects.remove(oc_tmp, do_unlink=True)

    # 8. Instructor_Drafting_Stool (standalone object, origin at floor center)
    st_x, st_y = -1.78, 8.92
    st_parts = [
        add_cylinder(col, "Stool_Post", (st_x, st_y, 0.34), 0.022, 0.54, mats["chair_metal"]),
        add_cylinder(col, "Stool_FootRing", (st_x, st_y, 0.22), 0.19, 0.016, mats["chair_metal"], segments=24),
        add_cylinder(col, "Stool_Seat", (st_x, st_y, 0.63), 0.185, 0.068, mats["office_fabric"], segments=24),
    ]
    for k in range(5):
        ang = 2.0 * math.pi * k / 5.0
        lx, ly = math.cos(ang) * 0.24, math.sin(ang) * 0.24
        st_parts.append(add_box(col, f"Stool_Leg_{k}", (st_x + lx/2, st_y + ly/2, 0.065), (0.24, 0.028, 0.026),
                        mats["chair_metal"], bevel=0.004, rot=(0.0, 0.0, ang)))
        st_parts.append(add_cylinder(col, f"Stool_Wheel_{k}", (st_x + lx, st_y + ly, 0.022), 0.022, 0.024,
                        mats["chair_metal"], rot=(0.0, math.pi/2, ang)))
    join_parts(col, "Instructor_Drafting_Stool", st_parts, (st_x, st_y, 0.0))

    # 9. Front_Folding_Table (standalone object, origin at floor center)
    tx, ty = 2.92, 9.18
    tw, td, th = 1.52, 0.62, 0.74
    tb_parts = [
        add_box(col, "FrontTable_Top", (tx, ty, th), (tw, td, 0.026), mats["laminate_grey"], bevel=0.004),
        add_box(col, "FrontTable_Apron", (tx, ty, th - 0.032), (tw - 0.12, td - 0.14, 0.038), mats["chair_metal"]),
    ]
    for sx in (-tw/2 + 0.09, tw/2 - 0.09):
        for sy in (-td/2 + 0.07, td/2 - 0.07):
            tb_parts.append(add_cylinder(col, f"FrontTable_Leg_{sx:.1f}_{sy:.1f}", (tx + sx, ty + sy, th/2),
                         0.016, th - 0.05, mats["aluminum"], segments=14))
            tb_parts.append(add_cylinder(col, f"FrontTable_Caster_{sx:.1f}_{sy:.1f}", (tx + sx, ty + sy, 0.020),
                         0.020, 0.024, mats["chair_metal"], segments=12, rot=(0.0, math.pi/2, 0.0)))
    join_parts(col, "Front_Folding_Table", tb_parts, (tx, ty, 0.0))


# ======================================================================
# HERO ASSET 6: GREY SWING-LID TRASH BIN (1 CLEAN STANDALONE OBJECT)
# ======================================================================
def build_trash_bin(mats):
    col = get_or_create_collection("03_Furniture_Props")
    bx, by = 3.56, 0.34
    h_body = 0.46

    bm = bmesh.new()
    b_w, b_d = 0.155, 0.120
    t_w, t_d = 0.195, 0.150
    vb = [
        bm.verts.new((-b_w, -b_d, 0.0)),
        bm.verts.new(( b_w, -b_d, 0.0)),
        bm.verts.new(( b_w,  b_d, 0.0)),
        bm.verts.new((-b_w,  b_d, 0.0)),
    ]
    vt = [
        bm.verts.new((-t_w, -t_d, h_body)),
        bm.verts.new(( t_w, -t_d, h_body)),
        bm.verts.new(( t_w,  t_d, h_body)),
        bm.verts.new((-t_w,  t_d, h_body)),
    ]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(4):
        inext = (i + 1) % 4
        bm.faces.new((vb[i], vb[inext], vt[inext], vt[i]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.024, segments=3, affect='EDGES', clamp_overlap=True)
    m_bin = bpy.data.meshes.new("_tmp_TrashBin_Body")
    bm.to_mesh(m_bin)
    bm.free()
    _set_smooth(m_bin)
    o_bin = bpy.data.objects.new("_tmp_TrashBin_Body", m_bin)
    o_bin.location = (bx, by, 0.0)
    o_bin.data.materials.append(mats["trash_grey"])
    col.objects.link(o_bin)

    bm_bag = bmesh.new()
    n_seg = 28
    ring_top, ring_bot = [], []
    rng = random.Random(99)
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        rx = 0.205 * (abs(ca) ** 0.65) * (1 if ca >= 0 else -1)
        ry = 0.160 * (abs(sa) ** 0.65) * (1 if sa >= 0 else -1)
        crinkle = rng.uniform(-0.012, 0.016)
        drop = rng.uniform(0.08, 0.16)
        ring_top.append(bm_bag.verts.new((rx * 0.98, ry * 0.98, h_body + 0.015)))
        ring_bot.append(bm_bag.verts.new((rx + crinkle, ry + crinkle, h_body - drop)))
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        bm_bag.faces.new((ring_top[i], ring_top[inext], ring_bot[inext], ring_bot[i]))
    bmesh.ops.solidify(bm_bag, geom=list(bm_bag.faces), thickness=0.003)
    m_bag = bpy.data.meshes.new("_tmp_TrashBin_LinerBag")
    bm_bag.to_mesh(m_bag)
    bm_bag.free()
    _set_smooth(m_bag)
    o_bag = bpy.data.objects.new("_tmp_TrashBin_LinerBag", m_bag)
    o_bag.location = (bx, by, 0.0)
    o_bag.data.materials.append(mats["trash_bag"])
    col.objects.link(o_bag)

    parts = [
        o_bin,
        o_bag,
        add_box(col, "TrashBin_LidCollar", (bx, by, h_body + 0.025),
                (0.40, 0.31, 0.055), mats["trash_grey"], bevel=0.016),
        add_box(col, "TrashBin_LidDome", (bx, by, h_body + 0.085),
                (0.36, 0.25, 0.10), mats["trash_grey"], bevel=0.042),
        add_box(col, "TrashBin_SwingFlap", (bx, by + 0.05, h_body + 0.085),
                (0.28, 0.12, 0.07), mats["hvac_dark"], bevel=0.015),
    ]
    join_parts(col, "Trash_Bin", parts, (bx, by, 0.0))


def build_all_furniture(mats):
    build_all_chairs(mats)
    build_whiteboards(mats)
    build_projection_screen_and_speaker(mats)
    build_ceiling_projector(mats)
    build_instructor_area_and_tables(mats)
    build_trash_bin(mats)
