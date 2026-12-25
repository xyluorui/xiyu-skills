"""Use in an isolated Blender batch process. Evaluated mesh evidence, not a topology verdict."""
import argparse
import json
import math
from pathlib import Path
import sys
from collections import Counter

import bpy
from mathutils import Vector


def main():
    if not bpy.app.background:
        raise RuntimeError("Use a new --background process. Never run inside an editing session.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--glb", type=Path)
    p.add_argument("--frame", type=int)
    p.add_argument("--only", action="append", default=[], metavar="MESH",
                   help="inspect only this named mesh object, repeat to include others")
    p.add_argument("--fps", type=int)
    p.add_argument("--views", action="store_true")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--turn", type=int, default=0)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not 64 <= args.size <= 4096 or not 0 <= args.turn <= 360:
        p.error("size 64..4096, turn 0..360")
    if args.glb:
        if not args.glb.is_file() or args.glb.suffix.lower() != ".glb":
            p.error("pass a local .glb file")
        bpy.ops.wm.read_factory_settings(use_empty=True)
    elif not bpy.data.filepath:
        p.error("open a trusted .blend in this process or supply --glb")
    s = bpy.context.scene
    if args.fps:
        if args.fps <= 0:
            p.error("positive fps required")
        s.render.fps = args.fps
        s.render.fps_base = 1
    if args.glb:
        if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(args.glb.resolve())):
            raise RuntimeError("glTF import failed")
    if args.frame is not None:
        s.frame_set(args.frame)
    bpy.context.view_layer.update()
    g = bpy.context.evaluated_depsgraph_get()
    objs = []
    lo, hi = [math.inf]*3, [-math.inf]*3
    selected = set(args.only)
    for source in s.objects:
        if selected and source.name not in selected:
            continue
        if source.type != "MESH" or source.hide_render or not source.visible_get():
            continue
        ob = source.evaluated_get(g)
        mesh = ob.to_mesh()
        try:
            if not mesh or not mesh.vertices or not mesh.polygons:
                continue
            mesh.calc_loop_triangles()
            mat = ob.matrix_world
            bounds = [mat @ Vector(c) for c in ob.bound_box]
            lower = [min(c[i] for c in bounds) for i in range(3)]
            upper = [max(c[i] for c in bounds) for i in range(3)]
            lo = [min(a,b) for a,b in zip(lo,lower)]
            hi = [max(a,b) for a,b in zip(hi,upper)]
            edges = Counter(loop.edge_index for loop in mesh.loops)
            deg = sum(t.area == 0 for t in mesh.loop_triangles)
            empty = sum(poly.material_index >= len(ob.material_slots) or
                        ob.material_slots[poly.material_index].material is None
                        for poly in mesh.polygons)
            det = mat.to_3x3().determinant()
            objs.append(dict(name=source.name, vertices=len(mesh.vertices), faces=len(mesh.polygons),
                            triangles=len(mesh.loop_triangles), zero_area_local=deg,
                            boundary_edges=sum(n==1 for n in edges.values()),
                            multi_face_edges=sum(n>2 for n in edges.values()),
                            loose_edges=len(mesh.edges)-len(edges), unassigned_faces=empty,
                            transform_determinant=det, world_bounds=[lower,upper]))
        finally:
            ob.to_mesh_clear()
    missing = selected - {item["name"] for item in objs}
    if missing:
        p.error("not a visible nonempty mesh object: " + ", ".join(sorted(missing)))
    if not objs:
        raise RuntimeError("no visible mesh faces")
    report = dict(blender=bpy.app.version_string, frame=s.frame_current, fps=s.render.fps/s.render.fps_base,
                  unit_scale=s.unit_settings.scale_length, axes="Blender Z-up",
                  bounds=[lo,hi], meshes=objs, triangles=sum(o["triangles"] for o in objs),
                  scope="visible mesh objects in active view layer, evaluated frame, no instance expansion")
    if selected:
        report["only"] = sorted(selected)
        report["scope"] += ", named subset"
    d = args.directory.resolve()
    d.mkdir(parents=True, exist_ok=False)
    (d/"geometry.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False),
                                  encoding="utf-8")
    print("GEOMETRY", len(objs), report["triangles"])
    if not (args.views or args.turn):
        return
    for obj in s.objects:
        if obj.type != "MESH" or not obj.visible_get() or (selected and obj.name not in selected):
            obj.hide_render=True
    center = (Vector(hi)+Vector(lo))*.5
    span = (Vector(hi)-Vector(lo)).length
    if span < .00001:
        raise ValueError("rescale tiny or degenerate model")
    cam = bpy.data.cameras.new("QC_Camera")
    camera = bpy.data.objects.new("QC_Camera", cam)
    s.collection.objects.link(camera)
    for m in list(s.timeline_markers):
        s.timeline_markers.remove(m)
    s.camera=camera
    cam.type="ORTHO"
    cam.ortho_scale=span*1.07
    cam.clip_start=span*.001
    cam.clip_end=span*10
    s.render.engine="BLENDER_WORKBENCH"
    s.render.use_compositing=False
    s.render.use_sequencer=False
    s.render.use_border=False
    s.render.use_multiview=False
    s.render.film_transparent=True
    s.render.resolution_x=s.render.resolution_y=args.size
    s.render.pixel_aspect_x=s.render.pixel_aspect_y=1
    s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGBA"
    sh=s.display.shading
    sh.color_type="SINGLE"
    sh.single_color=(.62,.62,.62)
    sh.light="STUDIO"
    sh.show_cavity=True
    sh.show_object_outline=False

    def view(name, direction):
        camera.location=center+Vector(direction).normalized()*span*2.5
        camera.rotation_euler=(center-camera.location).to_track_quat("-Z","Y").to_euler()
        s.render.filepath=str(d/(name+".png"))
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(name)
    if args.views:
        for name,v in [("minus_y",(0,-1,0)),("plus_y",(0,1,0)),("plus_x",(1,0,0)),
                       ("minus_x",(-1,0,0)),("top",(0,0,1)),("bottom",(0,0,-1)),
                       ("three_quarter",(1,-1,.42))]:
            view(name,v)
        sh.light="FLAT"
        sh.show_cavity=False
        sh.single_color=(.005,.005,.005)
        view("silhouette",(1,-1,.42))
        sh.light="STUDIO"
        sh.show_cavity=True
        sh.single_color=(.62,.62,.62)
    for i in range(args.turn):
        a=i*math.tau/args.turn
        view(f"turn_{i:04d}",(math.sin(a),-math.cos(a),.23))


if __name__ == "__main__":
    main()
