import bpy


def _new_principled(name):
    """Create a fresh material using ONLY a Principled BSDF connected to Material Output."""
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name], do_unlink=True)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _mix_rgba(nt, loc=(0, 0), blend_type='MIX'):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = 'RGBA'
    m.blend_type = blend_type
    m.location = loc
    fac = next(s for s in m.inputs if s.name == "Factor" and s.type == 'VALUE')
    a = next(s for s in m.inputs if s.name == "A" and s.type == 'RGBA')
    b = next(s for s in m.inputs if s.name == "B" and s.type == 'RGBA')
    res = next(s for s in m.outputs if s.name == "Result" and s.type == 'RGBA')
    return m, fac, a, b, res


def _mix_float(nt, loc=(0, 0)):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = 'FLOAT'
    m.location = loc
    fac = next(s for s in m.inputs if s.name == "Factor" and s.type == 'VALUE')
    a = next(s for s in m.inputs if s.name == "A" and s.type == 'VALUE')
    b = next(s for s in m.inputs if s.name == "B" and s.type == 'VALUE')
    res = next(s for s in m.outputs if s.name == "Result" and s.type == 'VALUE')
    return m, fac, a, b, res


def build_all_materials(textures):
    """Build every scene material exclusively with Principled BSDF."""
    mats = {}

    # ------------------------------------------------------------------
    # 1. FLOOR: Warm off-white / light-grey speckled vinyl terrazzo + weld seams
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Floor_Vinyl")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1250, 0)

    noise_big = nt.nodes.new("ShaderNodeTexNoise")
    noise_big.location = (-950, 280)
    noise_big.inputs["Scale"].default_value = 1.4
    noise_big.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], noise_big.inputs["Vector"])

    # Fine dark/mid grey terrazzo flecks (very visible in Reference Photos 1 & 3)
    vor1 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor1.location = (-950, 50)
    vor1.inputs["Scale"].default_value = 55.0
    nt.links.new(tc.outputs["Object"], vor1.inputs["Vector"])

    ramp_f1 = nt.nodes.new("ShaderNodeValToRGB")
    ramp_f1.location = (-680, 80)
    ramp_f1.color_ramp.elements[0].position = 0.0
    ramp_f1.color_ramp.elements[0].color = (0.18, 0.18, 0.175, 1.0)
    ramp_f1.color_ramp.elements[1].position = 0.25
    ramp_f1.color_ramp.elements[1].color = (0.58, 0.575, 0.555, 1.0)
    nt.links.new(vor1.outputs["Distance"], ramp_f1.inputs["Fac"])

    vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor2.location = (-950, -180)
    vor2.inputs["Scale"].default_value = 115.0
    nt.links.new(tc.outputs["Object"], vor2.inputs["Vector"])

    ramp_f2 = nt.nodes.new("ShaderNodeValToRGB")
    ramp_f2.location = (-680, -180)
    ramp_f2.color_ramp.elements[0].position = 0.0
    ramp_f2.color_ramp.elements[0].color = (0.36, 0.35, 0.33, 1.0)
    ramp_f2.color_ramp.elements[1].position = 0.20
    ramp_f2.color_ramp.elements[1].color = (0.64, 0.635, 0.615, 1.0)
    nt.links.new(vor2.outputs["Distance"], ramp_f2.inputs["Fac"])

    _, fac_m1, a_m1, b_m1, res_m1 = _mix_rgba(nt, (-400, 120), 'MULTIPLY')
    fac_m1.default_value = 0.34
    nt.links.new(ramp_f1.outputs["Color"], a_m1)
    nt.links.new(ramp_f2.outputs["Color"], b_m1)

    # Vinyl sheet weld seams every 2.0m along X (clearly visible in Photo 1 & 3)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-950, -400)
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    mod = nt.nodes.new("ShaderNodeMath")
    mod.operation = 'PINGPONG'
    mod.location = (-720, -400)
    mod.inputs[1].default_value = 1.0
    nt.links.new(sep.outputs["X"], mod.inputs[0])

    ramp_seam = nt.nodes.new("ShaderNodeValToRGB")
    ramp_seam.location = (-500, -400)
    ramp_seam.color_ramp.elements[0].position = 0.0
    ramp_seam.color_ramp.elements[0].color = (0.42, 0.415, 0.40, 1.0)
    ramp_seam.color_ramp.elements[1].position = 0.008
    ramp_seam.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(mod.outputs["Value"], ramp_seam.inputs["Fac"])

    _, fac_seam, a_seam, b_seam, res_seam = _mix_rgba(nt, (-160, 120), 'MULTIPLY')
    fac_seam.default_value = 0.65
    nt.links.new(res_m1, a_seam)
    nt.links.new(ramp_seam.outputs["Color"], b_seam)

    # Subtle ambient occlusion darkening under chair casters & wall baseboards
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-160, 320)
    ao.inputs["Distance"].default_value = 0.42
    nt.links.new(res_seam, ao.inputs["Color"])

    _, fac_ao, a_ao, b_ao, res_ao = _mix_rgba(nt, (50, 200), 'MULTIPLY')
    fac_ao.default_value = 0.25
    nt.links.new(res_seam, a_ao)
    nt.links.new(ao.outputs["AO"], b_ao)
    nt.links.new(res_ao, bsdf.inputs["Base Color"])

    # Satin waxed vinyl floor roughness (reflects lights & chair undersides subtly)
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.location = (-100, -100)
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.75
    mr_r.inputs["To Min"].default_value = 0.16
    mr_r.inputs["To Max"].default_value = 0.30
    nt.links.new(noise_big.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.52
    bsdf.inputs["Coat Weight"].default_value = 0.28
    bsdf.inputs["Coat Roughness"].default_value = 0.14

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (40, -280)
    bump.inputs["Strength"].default_value = 0.03
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise_big.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["floor"] = mat

    # ------------------------------------------------------------------
    # 2. WALLS: Warm cream-ivory painted plaster (richer contrast against whiteboards!)
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Wall_Cream")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-950, 0)
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.location = (-680, 160)
    n1.inputs["Scale"].default_value = 2.4
    n1.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    n_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_fine.location = (-680, -120)
    n_fine.inputs["Scale"].default_value = 140.0
    n_fine.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_fine.inputs["Vector"])

    ramp_w = nt.nodes.new("ShaderNodeValToRGB")
    ramp_w.location = (-400, 160)
    ramp_w.color_ramp.elements[0].position = 0.25
    ramp_w.color_ramp.elements[0].color = (0.58, 0.535, 0.44, 1.0)
    ramp_w.color_ramp.elements[1].position = 0.78
    ramp_w.color_ramp.elements[1].color = (0.64, 0.595, 0.495, 1.0)
    nt.links.new(n1.outputs["Fac"], ramp_w.inputs["Fac"])

    ao_w = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_w.location = (-160, 280)
    ao_w.inputs["Distance"].default_value = 0.55
    _, f_aow, a_aow, b_aow, res_aow = _mix_rgba(nt, (40, 180), 'MULTIPLY')
    f_aow.default_value = 0.22
    nt.links.new(ramp_w.outputs["Color"], a_aow)
    nt.links.new(ao_w.outputs["AO"], b_aow)
    nt.links.new(res_aow, bsdf.inputs["Base Color"])

    mr_wr = nt.nodes.new("ShaderNodeMapRange")
    mr_wr.location = (-200, -40)
    mr_wr.inputs["From Min"].default_value = 0.2
    mr_wr.inputs["From Max"].default_value = 0.8
    mr_wr.inputs["To Min"].default_value = 0.62
    mr_wr.inputs["To Max"].default_value = 0.76
    nt.links.new(n1.outputs["Fac"], mr_wr.inputs["Value"])
    nt.links.new(mr_wr.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.34

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-20, -220)
    bump.inputs["Strength"].default_value = 0.045
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n_fine.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["wall"] = mat

    # Adjacent corridor wall (darker sage-grey for realistic depth behind green windows)
    mat, nt, bsdf = _new_principled("Mat_Wall_Corridor")
    bsdf.inputs["Base Color"].default_value = (0.28, 0.34, 0.30, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    mats["wall_corridor"] = mat

    # Adjacent right classroom wall (behind frosted glass partition)
    mat, nt, bsdf = _new_principled("Mat_Wall_AdjRoom")
    bsdf.inputs["Base Color"].default_value = (0.38, 0.41, 0.39, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.74
    mats["wall_adj_room"] = mat

    # ------------------------------------------------------------------
    # 3. BASEBOARD / SKIRTING: Deep espresso charcoal-brown
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Baseboard_Dark")
    bsdf.inputs["Base Color"].default_value = (0.020, 0.015, 0.012, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.42
    mats["baseboard"] = mat

    # ------------------------------------------------------------------
    # 4. CEILING TILES & T-BAR GRID (Slightly deeper grey-white so troffers pop!)
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Ceiling_Tile")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, 0)
    vor_pin = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_pin.location = (-650, -100)
    vor_pin.inputs["Scale"].default_value = 240.0
    nt.links.new(tc.outputs["Object"], vor_pin.inputs["Vector"])

    ramp_c = nt.nodes.new("ShaderNodeValToRGB")
    ramp_c.location = (-360, 100)
    ramp_c.color_ramp.elements[0].position = 0.12
    ramp_c.color_ramp.elements[0].color = (0.48, 0.475, 0.46, 1.0)
    ramp_c.color_ramp.elements[1].position = 0.35
    ramp_c.color_ramp.elements[1].color = (0.68, 0.675, 0.66, 1.0)
    nt.links.new(vor_pin.outputs["Distance"], ramp_c.inputs["Fac"])
    nt.links.new(ramp_c.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.90
    bsdf.inputs["Specular IOR Level"].default_value = 0.18

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-60, -180)
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(vor_pin.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["ceiling_tile"] = mat

    mat, nt, bsdf = _new_principled("Mat_Ceiling_TBar")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.62, 0.60, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.12
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["ceiling_tbar"] = mat

    # ------------------------------------------------------------------
    # 5. FLUORESCENT TROFFERS (Principled BSDF Emission + Crisp Parabolic Louvers)
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Light_Fluorescent_Emissive")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.98, 0.94, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.97, 0.92, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 14.0
    mats["light_emissive"] = mat

    mat, nt, bsdf = _new_principled("Mat_Light_Corridor_Emissive")
    bsdf.inputs["Base Color"].default_value = (0.85, 0.98, 0.92, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.3
    bsdf.inputs["Emission Color"].default_value = (0.76, 0.98, 0.88, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 4.5
    mats["light_corridor_emissive"] = mat

    # Satin-specular metallic aluminum louvers so individual cells read crisply!
    mat, nt, bsdf = _new_principled("Mat_Parabolic_Aluminum")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.64, 0.66, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.24
    mats["parabolic_aluminum"] = mat

    mat, nt, bsdf = _new_principled("Mat_HVAC_White")
    bsdf.inputs["Base Color"].default_value = (0.66, 0.66, 0.64, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.12
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["hvac_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_HVAC_Dark_Interior")
    bsdf.inputs["Base Color"].default_value = (0.025, 0.025, 0.028, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    mats["hvac_dark"] = mat

    # ------------------------------------------------------------------
    # 6. GLASS: Single-Plane Thin-Wall Principled BSDF (Zero Double-Refraction Noise!)
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Glass_Frosted_Stripes")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1150, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-930, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Finer horizontal stripes matching Reference Photo 2 (~35 stripes across 1.7m height)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-720, 200)
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.wave_profile = 'SAW'
    wave.inputs["Scale"].default_value = 6.8
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    ramp_stripe = nt.nodes.new("ShaderNodeValToRGB")
    ramp_stripe.location = (-480, 220)
    ramp_stripe.color_ramp.interpolation = 'CONSTANT'
    ramp_stripe.color_ramp.elements[0].position = 0.0
    ramp_stripe.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)   # clear thin line
    ramp_stripe.color_ramp.elements[1].position = 0.28
    ramp_stripe.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)   # frosted milky band
    nt.links.new(wave.outputs["Fac"], ramp_stripe.inputs["Fac"])

    gt_bot = nt.nodes.new("ShaderNodeMath")
    gt_bot.operation = 'GREATER_THAN'
    gt_bot.location = (-700, -60)
    gt_bot.inputs[1].default_value = 0.30
    nt.links.new(sep.outputs["Z"], gt_bot.inputs[0])

    lt_top = nt.nodes.new("ShaderNodeMath")
    lt_top.operation = 'LESS_THAN'
    lt_top.location = (-700, -220)
    lt_top.inputs[1].default_value = 2.02
    nt.links.new(sep.outputs["Z"], lt_top.inputs[0])

    band_mask = nt.nodes.new("ShaderNodeMath")
    band_mask.operation = 'MULTIPLY'
    band_mask.location = (-480, -120)
    nt.links.new(gt_bot.outputs["Value"], band_mask.inputs[0])
    nt.links.new(lt_top.outputs["Value"], band_mask.inputs[1])

    frost_fac = nt.nodes.new("ShaderNodeMath")
    frost_fac.operation = 'MULTIPLY'
    frost_fac.location = (-230, 80)
    nt.links.new(ramp_stripe.outputs["Color"], frost_fac.inputs[0])
    nt.links.new(band_mask.outputs["Value"], frost_fac.inputs[1])

    # Architectural sage-green tempered glass tint vs milky pale green frosted film
    _, f_col, a_col, b_col, res_col = _mix_rgba(nt, (0, 220))
    a_col.default_value = (0.58, 0.72, 0.68, 1.0)
    b_col.default_value = (0.62, 0.71, 0.67, 1.0)
    nt.links.new(frost_fac.outputs["Value"], f_col)
    nt.links.new(res_col, bsdf.inputs["Base Color"])

    # Roughness: 0.02 clear, 0.34 frosted
    _, f_r, a_r, b_r, res_r = _mix_float(nt, (0, 40))
    a_r.default_value = 0.02
    b_r.default_value = 0.34
    nt.links.new(frost_fac.outputs["Value"], f_r)
    nt.links.new(res_r, bsdf.inputs["Roughness"])

    # Transmission: 0.90 clear, 0.56 frosted
    _, f_tr, a_tr, b_tr, res_tr = _mix_float(nt, (0, -120))
    a_tr.default_value = 0.90
    b_tr.default_value = 0.56
    nt.links.new(frost_fac.outputs["Value"], f_tr)
    nt.links.new(res_tr, bsdf.inputs["Transmission Weight"])

    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Thin Wall"].default_value = True
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.03
    mats["glass_frosted"] = mat

    # Crystal-clear dark-emerald-tinted interior corridor windows (Photos 3, 4, 5!)
    mat, nt, bsdf = _new_principled("Mat_Glass_Green_Window")
    bsdf.inputs["Base Color"].default_value = (0.42, 0.64, 0.56, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.015
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.94
    bsdf.inputs["Thin Wall"].default_value = True
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    mats["glass_window"] = mat

    # Clear glass (door vision panel)
    mat, nt, bsdf = _new_principled("Mat_Glass_Clear")
    bsdf.inputs["Base Color"].default_value = (0.84, 0.92, 0.90, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.015
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.95
    bsdf.inputs["Thin Wall"].default_value = True
    mats["glass_clear"] = mat

    mat, nt, bsdf = _new_principled("Mat_Glass_Silicone")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.20, 0.18, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Transmission Weight"].default_value = 0.25
    mats["glass_silicone"] = mat

    # ------------------------------------------------------------------
    # 7. DOORS: Deep Espresso Dark Wood & Satin Stainless Hardware
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Door_DarkWood")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-850, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-650, 0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 16.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    nw = nt.nodes.new("ShaderNodeTexNoise")
    nw.location = (-440, 80)
    nw.inputs["Scale"].default_value = 6.0
    nw.inputs["Detail"].default_value = 8.0
    nt.links.new(mp.outputs["Vector"], nw.inputs["Vector"])

    ramp_d = nt.nodes.new("ShaderNodeValToRGB")
    ramp_d.location = (-200, 100)
    ramp_d.color_ramp.elements[0].position = 0.25
    ramp_d.color_ramp.elements[0].color = (0.025, 0.015, 0.012, 1.0)
    ramp_d.color_ramp.elements[1].position = 0.78
    ramp_d.color_ramp.elements[1].color = (0.048, 0.030, 0.023, 1.0)
    nt.links.new(nw.outputs["Fac"], ramp_d.inputs["Fac"])
    nt.links.new(ramp_d.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.36
    bsdf.inputs["Coat Weight"].default_value = 0.14
    bsdf.inputs["Coat Roughness"].default_value = 0.24
    mats["door_wood"] = mat

    mat, nt, bsdf = _new_principled("Mat_Metal_Stainless")
    bsdf.inputs["Base Color"].default_value = (0.72, 0.73, 0.75, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Roughness"].default_value = 0.22
    mats["stainless"] = mat

    mat, nt, bsdf = _new_principled("Mat_Aluminum_Brushed")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.65, 0.67, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.86
    bsdf.inputs["Roughness"].default_value = 0.30
    mats["aluminum"] = mat

    mat, nt, bsdf = _new_principled("Mat_Window_Frame_Dark")
    bsdf.inputs["Base Color"].default_value = (0.045, 0.052, 0.050, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.65
    bsdf.inputs["Roughness"].default_value = 0.34
    mats["window_frame"] = mat

    # ------------------------------------------------------------------
    # 8. HERO CHAIR MATERIALS: Rich Royal Blue, Deep Charcoal Tablet, Matte Black Steel
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Chair_Blue_Plastic")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-750, 0)
    np_tex = nt.nodes.new("ShaderNodeTexNoise")
    np_tex.location = (-500, -100)
    np_tex.inputs["Scale"].default_value = 340.0
    np_tex.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], np_tex.inputs["Vector"])

    # Deep rich royal cobalt blue matching all 5 reference photos under AgX!
    bsdf.inputs["Base Color"].default_value = (0.018, 0.088, 0.46, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.32
    bsdf.inputs["Specular IOR Level"].default_value = 0.48
    bsdf.inputs["Coat Weight"].default_value = 0.18
    bsdf.inputs["Coat Roughness"].default_value = 0.20
    bsdf.inputs["Subsurface Weight"].default_value = 0.02
    bsdf.inputs["Subsurface Scale"].default_value = 0.004

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-120, -140)
    bump.inputs["Strength"].default_value = 0.018
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(np_tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["chair_blue"] = mat

    # The 1 dark-grey chair in the back row (Photo 4/5 detail)
    mat, nt, bsdf = _new_principled("Mat_Chair_Grey_Plastic")
    bsdf.inputs["Base Color"].default_value = (0.085, 0.088, 0.095, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.36
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    bsdf.inputs["Coat Weight"].default_value = 0.12
    bsdf.inputs["Coat Roughness"].default_value = 0.24
    mats["chair_grey"] = mat

    # Matte black powder-coated steel legs & casters
    mat, nt, bsdf = _new_principled("Mat_Chair_Black_Metal")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.016, 0.018, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Roughness"].default_value = 0.36
    mats["chair_metal"] = mat

    # Deep charcoal-black satin-matte folding tablet arm (NO longer washed-out grey!)
    mat, nt, bsdf = _new_principled("Mat_Chair_Tablet_Black")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-750, 0)
    ntab = nt.nodes.new("ShaderNodeTexNoise")
    ntab.location = (-500, -100)
    ntab.inputs["Scale"].default_value = 280.0
    ntab.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ntab.inputs["Vector"])

    bsdf.inputs["Base Color"].default_value = (0.014, 0.015, 0.017, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.36
    bsdf.inputs["Specular IOR Level"].default_value = 0.30
    bsdf.inputs["Coat Weight"].default_value = 0.04
    bsdf.inputs["Coat Roughness"].default_value = 0.28

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-120, -140)
    bump.inputs["Strength"].default_value = 0.022
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(ntab.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["chair_tablet"] = mat

    # QR Code sticker on tablet armrest
    mat, nt, bsdf = _new_principled("Mat_QR_Sticker")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.location = (-250, 120)
    tex_node.image = textures["qr_sticker"]
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Coat Weight"].default_value = 0.22
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    mats["qr_sticker"] = mat

    # ------------------------------------------------------------------
    # 9. WHITEBOARDS, MARKERS, ERASERS, PROJECTION SCREEN
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Whiteboard_Porcelain")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-650, 0)
    nw = nt.nodes.new("ShaderNodeTexNoise")
    nw.location = (-420, -80)
    nw.inputs["Scale"].default_value = 4.5
    nw.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], nw.inputs["Vector"])

    bsdf.inputs["Base Color"].default_value = (0.84, 0.855, 0.855, 1.0)
    mr_wb = nt.nodes.new("ShaderNodeMapRange")
    mr_wb.location = (-140, -80)
    mr_wb.inputs["From Min"].default_value = 0.2
    mr_wb.inputs["From Max"].default_value = 0.8
    mr_wb.inputs["To Min"].default_value = 0.06
    mr_wb.inputs["To Max"].default_value = 0.12
    nt.links.new(nw.outputs["Fac"], mr_wb.inputs["Value"])
    nt.links.new(mr_wb.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Coat Weight"].default_value = 0.72
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    mats["whiteboard"] = mat

    mat, nt, bsdf = _new_principled("Mat_Screen_Canvas")
    bsdf.inputs["Base Color"].default_value = (0.82, 0.825, 0.825, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Sheen Weight"].default_value = 0.14
    mats["screen_canvas"] = mat

    mat, nt, bsdf = _new_principled("Mat_Screen_BlackFrame")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.015, 0.018, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["screen_black"] = mat

    mat, nt, bsdf = _new_principled("Mat_Eraser_Blue")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.09, 0.40, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["eraser_blue"] = mat

    for cname, rgb in [
        ("marker_black", (0.025, 0.025, 0.028, 1.0)),
        ("marker_blue", (0.025, 0.12, 0.52, 1.0)),
        ("marker_red", (0.58, 0.04, 0.04, 1.0)),
        ("marker_green", (0.04, 0.34, 0.10, 1.0)),
    ]:
        mat, nt, bsdf = _new_principled(f"Mat_{cname}")
        bsdf.inputs["Base Color"].default_value = rgb
        bsdf.inputs["Roughness"].default_value = 0.28
        mats[cname] = mat

    # ------------------------------------------------------------------
    # 10. FURNITURE, PODIUM, PROJECTOR, TRASH BIN, WALL FIXTURES
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Laminate_LightGrey")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.62, 0.60, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Specular IOR Level"].default_value = 0.44
    mats["laminate_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_Podium_Modesty")
    bsdf.inputs["Base Color"].default_value = (0.34, 0.35, 0.36, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.48
    mats["podium_modesty"] = mat

    mat, nt, bsdf = _new_principled("Mat_Plastic_White_Gloss")
    bsdf.inputs["Base Color"].default_value = (0.80, 0.80, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Coat Weight"].default_value = 0.20
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    mats["plastic_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_Projector_White")
    bsdf.inputs["Base Color"].default_value = (0.74, 0.74, 0.73, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.30
    mats["projector_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_Projector_Lens")
    bsdf.inputs["Base Color"].default_value = (0.03, 0.05, 0.10, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["IOR"].default_value = 1.6
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.01
    bsdf.inputs["Thin Film Thickness"].default_value = 380.0
    bsdf.inputs["Thin Film IOR"].default_value = 1.38
    mats["projector_lens"] = mat

    mat, nt, bsdf = _new_principled("Mat_Monitor_Screen")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.016, 0.020, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["Coat Weight"].default_value = 0.5
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    mats["monitor_screen"] = mat

    mat, nt, bsdf = _new_principled("Mat_OfficeChair_Fabric")
    bsdf.inputs["Base Color"].default_value = (0.032, 0.028, 0.032, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Sheen Weight"].default_value = 0.42
    bsdf.inputs["Sheen Roughness"].default_value = 0.6
    mats["office_fabric"] = mat

    mat, nt, bsdf = _new_principled("Mat_TrashBin_Grey")
    bsdf.inputs["Base Color"].default_value = (0.20, 0.21, 0.22, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.44
    mats["trash_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_TrashBag_Black")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.16
    mats["trash_bag"] = mat

    mat, nt, bsdf = _new_principled("Mat_Alarm_Red")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.025, 0.025, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22
    mats["alarm_red"] = mat

    mat, nt, bsdf = _new_principled("Mat_Speaker_Beige")
    bsdf.inputs["Base Color"].default_value = (0.50, 0.48, 0.43, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.48
    mats["speaker_beige"] = mat

    for key, mat_name in [
        ("notice_security", "Mat_Notice_Security"),
        ("notice_front", "Mat_Notice_Front"),
        ("notice_door", "Mat_Notice_Door"),
    ]:
        mat, nt, bsdf = _new_principled(mat_name)
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.location = (-250, 100)
        tex_node.image = textures[key]
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.48
        mats[key] = mat

    return mats


def verify_all_principled_bsdf():
    """Verify every material in the .blend uses Principled BSDF and no other BSDF/shader nodes."""
    issues = []
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            issues.append(f"{mat.name}: use_nodes is False")
            continue
        has_principled = False
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                has_principled = True
            elif node.type in {
                'BSDF_DIFFUSE', 'BSDF_GLOSSY', 'BSDF_GLASS', 'BSDF_REFRACTION',
                'BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT', 'EMISSION', 'MIX_SHADER',
                'ADD_SHADER', 'BSDF_SHEEN', 'BSDF_TOON', 'BSDF_ANISOTROPIC',
                'SUBSURFACE_SCATTERING', 'HOLDOUT', 'BACKGROUND'
            }:
                issues.append(f"{mat.name}: disallowed shader node {node.type}")
        if not has_principled:
            issues.append(f"{mat.name}: missing Principled BSDF")
    return issues
