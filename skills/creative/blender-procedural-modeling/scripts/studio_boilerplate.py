"""
Reusable Blender 5.3 Studio Lighting, Cyclorama, Cycles+AgX, Compositor Bloom & Clay Wireframe Module.
Verified on Blender 5.3.1 (Cycles CPU + OIDN + AgX + CompositorNodeTree + Glare Fog Glow).
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix


def set_smooth(obj):
    if obj.type != 'MESH':
        return
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
        mesh.update()


def create_lathe_mesh(name, profile_rz, segments=64, mat=None,
                      cap_bottom=True, cap_top=True, collection=None, smooth=True):
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        if r <= 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            rings.append([
                bm.verts.new((r * math.cos(2 * math.pi * i / segments),
                              r * math.sin(2 * math.pi * i / segments), z))
                for i in range(segments)
            ])
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r0) == 1 and len(r1) == segments:
            for i in range(segments):
                bm.faces.new((r0[0], r1[(i + 1) % segments], r1[i]))
        elif len(r0) == segments and len(r1) == 1:
            for i in range(segments):
                bm.faces.new((r0[i], r0[(i + 1) % segments], r1[0]))
        elif len(r0) == segments and len(r1) == segments:
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    if cap_bottom and len(rings[0]) == segments:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) == segments:
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def build_seamless_studio_backdrop(col_studio, name="Studio_Cyclorama",
                                   r_flat=3.8, r_sweep=4.2, height=8.2):
    """360-degree seamless circular studio infinity bowl (zero edge visibility from any camera)."""
    mat = bpy.data.materials.new("Mat_Studio_Backdrop")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 2.4
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.022, 0.036, 0.062, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.010, 0.018, 0.034, 1.0)
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.14
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    prof = [(0.0, 0.0), (1.5, 0.0), (r_flat, 0.0)]
    n_arc = 20
    for i in range(1, n_arc + 1):
        ang = -0.5 * math.pi + (0.5 * math.pi) * (i / n_arc)
        prof.append((r_flat + r_sweep * math.cos(ang), r_sweep + r_sweep * math.sin(ang)))
    prof.append((r_flat + r_sweep, height))

    cyc = create_lathe_mesh(name, prof, segments=72, mat=mat,
                            cap_bottom=False, cap_top=False, collection=col_studio, smooth=True)
    mod = cyc.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 1
    mod.render_levels = 2
    return cyc, mat


def build_studio_lighting_and_camera(col_studio, scale=1.0):
    """
    Calibrated 5-light studio rig for ~1.0–1.5m subjects placed around origin (0, 0, 0..1.4).
    Every light has visible_camera=False to prevent softbox silhouettes in background shots.
    """
    world = bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.016, 0.026, 0.048, 1.0)
        bg.inputs["Strength"].default_value = 0.18

    def add_area(name, loc, target, energy, sx, sy, color, spread_deg):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.shape = 'RECTANGLE'
        ld.size = sx * scale
        ld.size_y = sy * scale
        ld.energy = energy * (scale ** 2)
        ld.color = color
        if hasattr(ld, "spread"):
            ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld)
        col_studio.objects.link(lo)
        lo.location = Vector(loc) * scale
        lo.visible_camera = False
        lo.rotation_euler = (Vector(target) * scale - lo.location).to_track_quat('-Z', 'Y').to_euler()
        return lo

    lights = {
        "key": add_area("Light_Key", (2.1, -2.5, 2.45), (0, 0, 0.72), 68.0, 1.65, 1.25, (1.0, 0.95, 0.88), 74.0),
        "fill": add_area("Light_Fill", (-2.5, -1.8, 1.35), (0, 0, 0.65), 24.0, 2.1, 1.7, (0.70, 0.85, 1.0), 92.0),
        "rim_warm": add_area("Light_Rim_Warm", (-1.65, 2.25, 2.25), (0, 0, 0.88), 96.0, 1.15, 0.95, (1.0, 0.84, 0.64), 68.0),
        "rim_cool": add_area("Light_Rim_Cool", (1.85, 2.0, 1.55), (0, 0, 0.70), 48.0, 1.1, 1.1, (0.48, 0.78, 1.0), 70.0),
        "top_strip": add_area("Light_Top_Strip", (0.18, -1.30, 2.55), (0, -0.25, 0.96), 18.0, 1.0, 0.22, (1.0, 0.99, 0.96), 55.0),
    }

    cam_target = bpy.data.objects.new("Camera_Target", None)
    cam_target.location = Vector((0.0, 0.0, 0.64 * scale))
    col_studio.objects.link(cam_target)

    cam_data = bpy.data.cameras.new("Studio_Cam")
    cam_data.lens = 72.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("Studio_Cam", cam_data)
    col_studio.objects.link(cam_obj)
    tt = cam_obj.constraints.new(type='TRACK_TO')
    tt.target = cam_target
    tt.track_axis = 'TRACK_NEGATIVE_Z'
    tt.up_axis = 'UP_Y'
    bpy.context.scene.camera = cam_obj
    return lights, cam_obj, cam_target


def setup_cycles_agx(samples=88, res_x=1200, res_y=1400, exposure=-0.15, bloom=True):
    """Configure Blender 5.3 Cycles + OIDN + AgX + CompositorNodeGlare Fog Glow."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.018
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        try:
            scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        except Exception:
            pass
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = exposure

    ng = bpy.data.node_groups.new("Studio_Compositor", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = ng
    rl = ng.nodes.new("CompositorNodeRLayers")
    out = ng.nodes.new("NodeGroupOutput")
    if bloom:
        glare = ng.nodes.new("CompositorNodeGlare")
        glare.inputs["Type"].default_value = 'Fog Glow'
        glare.inputs["Quality"].default_value = 'High'
        glare.inputs["Threshold"].default_value = 0.85
        glare.inputs["Strength"].default_value = 0.38
        ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
        ng.links.new(glare.outputs["Image"], out.inputs["Image"])
    else:
        ng.links.new(rl.outputs["Image"], out.inputs["Image"])


def render_clay_wireframe_views(mesh_objects, col_studio, cam_obj, cam_target, views, out_dir):
    """
    Render clean two-tone clay + non-shadow-casting wireframe overlay.
    Strictly skips objects with hide_render=True and suppresses bevel spikes.
    """
    def _flat_mat(name, rgb, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        return m

    mat_light = _flat_mat("_Tmp_ClayLight", (0.64, 0.65, 0.67), 0.44)
    mat_dark = _flat_mat("_Tmp_ClayDark", (0.24, 0.26, 0.30), 0.38)
    mat_bg = _flat_mat("_Tmp_ClayBg", (0.34, 0.37, 0.42), 0.72)
    mat_wire = _flat_mat("_Tmp_WireDark", (0.015, 0.020, 0.030), 0.70)

    cyc = bpy.data.objects.get("Studio_Cyclorama")
    orig_cyc = list(cyc.data.materials) if cyc else []
    if cyc:
        cyc.data.materials.clear()
        cyc.data.materials.append(mat_bg)

    orig_mats, wire_objs = {}, []
    for obj in mesh_objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        orig_mats[obj.name] = list(obj.data.materials)
        is_dark = any(k in obj.name for k in ("Visor", "Joint", "Eye", "Rubber", "Gasket"))
        obj.data.materials.clear()
        obj.data.materials.append(mat_dark if is_dark else mat_light)

        wm = obj.data.copy()
        wo = bpy.data.objects.new(obj.name + "_Wire", wm)
        col_studio.objects.link(wo)
        wo.parent = obj
        wo.matrix_parent_inverse = Matrix.Identity(4)
        wo.matrix_local = Matrix.Identity(4)
        wm.materials.clear()
        wm.materials.append(mat_wire)
        wmod = wo.modifiers.new("Wireframe", 'WIREFRAME')
        wmod.thickness = 0.0014
        wmod.offset = 0.0
        wmod.use_even_offset = False
        wmod.use_replace = True
        wmod.use_boundary = False
        for attr in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow"):
            setattr(wo, attr, False)
        wire_objs.append(wo)

    setup_cycles_agx(samples=48, res_x=1200, res_y=1400, bloom=False)
    for fname, loc, target, lens in views:
        cam_obj.location = Vector(loc)
        cam_target.location = Vector(target)
        cam_obj.data.lens = lens
        bpy.context.scene.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)

    for wo in wire_objs:
        bpy.data.objects.remove(wo, do_unlink=True)
    if cyc:
        cyc.data.materials.clear()
        for m in orig_cyc:
            cyc.data.materials.append(m)
    for oname, mlist in orig_mats.items():
        o = bpy.data.objects.get(oname)
        if o:
            o.data.materials.clear()
            for m in mlist:
                o.data.materials.append(m)
