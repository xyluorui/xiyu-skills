"""Read-only Blender inspection of a saved .blend or GLB. See references/model-checks.md."""
import argparse
import hashlib
import json
import math
import sys
from array import array
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from pathlib import Path

import numpy as np
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model_features import framing, interface, projection, surface_reports, surface_sources, uv_report


def check(condition, message):
    if not condition:
        raise ValueError(message)


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def names(objects, patterns):
    check(isinstance(patterns, list) and patterns, "请给出非空的网格名称模式列表")
    result = set()
    for pattern in patterns:
        check(isinstance(pattern, str) and pattern, "网格名称模式必须是字符串")
        found = {key for key in objects if fnmatchcase(key, pattern)}
        check(found, f"未找到网格 {pattern}，请先不带 spec 读取实际清单")
        result.update(found)
    return sorted(result)


def bounds(coords):
    return [list(map(min, zip(*coords))), list(map(max, zip(*coords)))]


def fingerprint(mesh, matrix):
    """Exact evaluated arrays, before any diagnostic welding; indexing changes matter."""
    def digest(*buffers):
        value = hashlib.sha256()
        for block in buffers:
            value.update(block)
        return value.hexdigest()

    def read(seq, attr, width, kind="f"):
        data = array(kind, [0])*(len(seq)*width)
        if data:
            seq.foreach_get(attr, data)
        return data.tobytes()

    return {
        "transform": digest(array("f", (v for row in matrix for v in row))),
        "position": digest(read(mesh.vertices, "co", 3)),
        "connectivity": digest(read(mesh.polygons, "loop_start", 1, "i"),
                               read(mesh.loops, "vertex_index", 1, "i"),
                               read(mesh.edges, "vertices", 2, "i")),
        "uv": {layer.name:digest(read(layer.data, "uv", 2)) for layer in mesh.uv_layers},
        "material_slots": [m.name if m else None for m in mesh.materials],
        "face_material": digest(read(mesh.polygons, "material_index", 1, "i")),
    }


def inspect_mesh(obj, depsgraph, weld, uv_limit):
    """Retain the real topology, use a disposable copy for seam/triangle diagnostics."""
    evaluated = obj.evaluated_get(depsgraph)
    me = evaluated.data
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        bm.transform(evaluated.matrix_world)
        check(bm.faces and all(math.isfinite(x) for v in bm.verts for x in v.co),
              f"{obj.name} 缺少有效的面或有非有限坐标")
        raw = dict(vertices=len(bm.verts), faces=len(bm.faces),
                   quads=sum(len(f.verts) == 4 for f in bm.faces),
                   triangles=len(me.loop_triangles), uv=bool(me.uv_layers),
                   raw_boundary=sum(e.is_boundary for e in bm.edges))
        raw["used_material_indices"] = sorted({p.material_index for p in me.polygons})
        raw["uv_data"] = uv_report(me,uv_limit)
        raw["fingerprint"] = fingerprint(me, evaluated.matrix_world)
        if weld:
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld)
        check(bm.faces, f"{obj.name} 在诊断合点后没有剩余面，请调低 weld")
        bm.verts.index_update()
        points = [tuple(v.co) for v in bm.verts]
        low, high = bounds(points)
        closed = all(e.is_manifold for e in bm.edges)
        issues = dict(boundary=sum(e.is_boundary for e in bm.edges),
                      other_nonmanifold=sum(not (e.is_boundary or e.is_manifold) for e in bm.edges),
                      inconsistent=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                      negative=int(closed and bm.calc_volume(signed=True) < 0),
                      zero_area=sum(f.calc_area() == 0 for f in bm.faces),
                      loose=sum(not v.link_faces for v in bm.verts))
        raw.update(bounds=[low, high], merged=raw['vertices']-len(points),
                   removed_faces=raw['faces']-len(bm.faces))
        triangles = [tuple(v.vert.index for v in t) for t in bm.calc_loop_triangles()]
        tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
        samples = []
        count = 0
        for i, j in tree.overlap(tree):
            if i < j and set(triangles[i]).isdisjoint(triangles[j]):
                count += 1
                if len(samples) < 5:
                    samples.append(bounds([points[k] for k in triangles[i]+triangles[j]]))
        issues["self_pairs"] = count
        raw.update(issues=issues, sample_pair_bounds=samples)
        return raw, (points, triangles)
    finally:
        bm.free()


def cross_section(data, spec):
    """Z slice through one part. Report each component, never sum unrelated perimeters."""
    check(set(spec) == {"object", "z"} and finite(spec["z"]), "截面需要 object 和有限 z")
    key, z = spec["object"], spec["z"]
    check(key in data, f"截面对象不存在 {key}")
    p, tris = data[key]
    # Key by mesh edge rather than rounded coordinates. Exact vertex hits use one vertex key.
    nodes, graph = {}, defaultdict(set)
    for tri in tris:
        cuts = set()
        for i, j in zip(tri, tri[1:]+tri[:1]):
            a, b = p[i], p[j]
            if (a[2] > z) == (b[2] > z):
                continue
            k = (i, i) if a[2] == z else (j, j) if b[2] == z else tuple(sorted((i, j)))
            f = (z-a[2])/(b[2]-a[2])
            nodes[k] = (a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1]))
            cuts.add(k)
        if len(cuts) == 2:
            a, b = sorted(cuts)
            graph[a].add(b)
            graph[b].add(a)
    check(graph, f"{key} 在 Z={z} 没有有效截线，请换到穿过体积的高度")
    loops = []
    while graph:
        pending = [next(iter(graph))]
        seen = set()
        closed, length = True, 0.
        while pending:
            k = pending.pop()
            if k in seen:
                continue
            seen.add(k)
            neighbours = graph.pop(k)
            pending.extend(neighbours - seen)
            closed &= len(neighbours) == 2
            length += sum(math.dist(nodes[k], nodes[b]) for b in neighbours if k < b)
        lo, hi = bounds([nodes[k] for k in seen])
        loops.append(dict(closed=closed, xy=[lo, hi], width=hi[0]-lo[0],
                          depth=hi[1]-lo[1], perimeter=length if closed else None))
    return dict(object=key, z=z, components=sorted(loops, key=lambda r:r["xy"][0]))


def contacts(data, pair):
    check(isinstance(pair, list) and len(pair)==2 and all(k in data for k in pair)
          and pair[0]!=pair[1], f"请指定两个不同的现有网格 {pair}")
    (p, a), (q, b) = (data[k] for k in pair)
    hits = BVHTree.FromPolygons(p, a, all_triangles=True).overlap(
        BVHTree.FromPolygons(q, b, all_triangles=True))
    samples = [bounds([p[k] for k in a[i]] + [q[k] for k in b[j]]) for i,j in hits[:5]]
    return dict(objects=pair, triangle_pairs=len(hits), sample_pair_bounds=samples)


def ray_scene(data, keys):
    xyz, faces, ids = [], [], []
    for k in keys:
        points, tris = data[k]
        base = len(xyz)
        xyz.extend(points)
        faces.extend((a+base, b+base, c+base) for a, b, c in tris)
        ids.extend([k]*len(tris))
    return BVHTree.FromPolygons(xyz, faces, all_triangles=True), ids


def visibility(data, rules):
    """Use the same orthographic window with and without the designated occluders."""
    if not rules:
        return []
    full = ray_scene(data, data)
    results = []
    for row in rules:
        check(set(row) <= {"target", "occluders", "expect", "center", "grid", "step", "yaw", "pitch"},
              "视角检查配置有未知字段")
        target = names(data, row["target"])
        hide = set(names(data, row["occluders"])) if row.get("occluders") else set()
        check(not hide.intersection(target), "目标和遮挡组不能重叠")
        expect = row["expect"]
        check(expect in ("visible", "hidden"), "expect 只接受 visible 或 hidden")
        check(expect != 'hidden' or hide, "遮挡检查请指定 occluders 作对照")
        check(len(row["center"]) == 3 and all(map(finite, row["center"])), "需要世界坐标中心")
        center = Vector(row["center"])
        grid, step = row["grid"], row["step"]
        check(finite(step) and step>0 and (grid=="fit" or
              (isinstance(grid,list) and len(grid)==2 and all(type(k)==int and k>0 for k in grid))),
              "取样行列数和间隔必须为正，也可指定 grid 为 fit")
        yaw, pitch = row["yaw"], row.get("pitch", [0])
        for values in [yaw, pitch]:
            check(isinstance(values, list) and values and all(map(finite, values))
                  and len(set(values)) == len(values), "角度列表需非空、有限且不重复")
        bare = ray_scene(data, [k for k in data if k not in hide]) if hide else None
        distance = max((Vector(pt)-center).length for points, _ in data.values() for pt in points)
        target_set=set(target)
        target_points=np.concatenate([np.asarray(data[k][0],dtype=np.float64) for k in target]).T.copy()
        extents={(az,el):projection(target_points,center,az,el) for el in pitch for az in yaw}
        radius=[max(abs(box[k]) for box in extents.values() for k in axis)
                for axis in ((0,2),(1,3))]
        suggested=[2*math.ceil(r/step)+3 for r in radius]
        nx,ny=suggested if grid=="fit" else grid
        shots = []
        for el in pitch:
            for az in yaw:
                a, b = map(math.radians, (az, el))
                direction = Vector((math.sin(a)*math.cos(b), -math.cos(a)*math.cos(b), math.sin(b)))
                right = Vector((math.cos(a), math.sin(a), 0))
                up = direction.cross(right)
                start = center + direction*(2*distance+step)
                hits, revealed, blockers = Counter(), Counter(), Counter()
                hit_example=None
                for i in range(nx):
                    origin = start + right*((i-(nx-1)*.5)*step)
                    for j in range(ny):
                        p = origin+up*((j-(ny-1)*.5)*step)
                        pos, _, idx, _ = full[0].ray_cast(p, -direction)
                        name = full[1][idx] if idx is not None else None
                        if name in target_set:
                            hits[name] += 1
                            if hit_example is None:
                                hit_example=dict(object=name,column=i,row=j,world=list(pos))
                        if bare and name in hide:
                            idx = bare[0].ray_cast(p, -direction)[2]
                            if idx is not None and bare[1][idx] in target_set:
                                revealed[bare[1][idx]] += 1
                                blockers[name]+=1
                count = sum(hits.values())
                control = count+sum(revealed.values())
                if expect == "hidden" and not control:
                    status = "unresolved"
                else:
                    status = "match" if (count > 0) == (expect == "visible") else "review"
                left,bottom,right_edge,top=extents[az,el]
                inside=max(-left,right_edge)<=(nx-1)*step/2 and max(-bottom,top)<=(ny-1)*step/2
                full_status="unresolved" if not inside and not count else status
                shots.append(dict(yaw=az, pitch=el, hits=count, by_object=hits,
                                  target_in_window=bool(inside), first_blockers=blockers,
                                  full_window_status=full_status, first_hit=hit_example,
                                  without_occluders=control if bare else None, status=status))
        results.append(dict(rule=row, targets=target, occluders=sorted(hide), rays_per_view=nx*ny,
                            grid=[nx,ny], suggested_grid=suggested,
                            partial_windows=sum(not s["target_in_window"] for s in shots),
                            full_window_counts=Counter(s["full_window_status"] for s in shots),
                            counts=Counter(s["status"] for s in shots), views=shots))
    return results


def load_scene(path):
    check(path.suffix.lower() in {".blend", ".glb"}, "支持 .blend 或 .glb")
    native = path.suffix.lower() == ".blend"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if native:
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    else:
        bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    objects = {o.name:o for o in bpy.context.view_layer.objects
               if o.type == "MESH" and not o.hide_render and o.visible_get()}
    check(objects, "当前视图层没有可见网格")
    return objects,dg


def inspect(path, spec, basis=None):
    native=path.suffix.lower()==".blend"
    surfaces=spec.get('surfaces',[])
    if basis:
        check(surfaces and basis.suffix.lower()=='.blend','--basis 要配合 surfaces 和对应 .blend 使用')
        prior,pdg=load_scene(basis.resolve())
        sources=surface_sources(prior,pdg,surfaces,True)
        del prior,pdg
    objects,dg=load_scene(path)
    if not basis:
        sources=surface_sources(objects,dg,surfaces,native)
    uv_limit=spec.get('uv_area_limit',0.)
    check(finite(uv_limit) and uv_limit>=0,'uv_area_limit 应为非负有限面积')
    weld = spec.get("weld", 0 if native else 1e-7)
    check(finite(weld) and weld >= 0, "weld 必须非负")
    rows, data, totals = {}, {}, Counter()
    control=Counter()
    uv_totals=Counter()
    for k in sorted(objects):
        rows[k], data[k] = inspect_mesh(objects[k], dg, weld, uv_limit)
        info=rows[k]['uv_data']
        if not info['layers']:
            uv_totals['unmapped_triangles']+=rows[k]['triangles']
        for layer in info['layers'].values():
            uv_totals.update({key:layer[key] for key in ('triangles','nonfinite_corners','nonfinite_triangles',
                                                       'outside_unit_corners','small_triangles')})
        if native:
            me=objects[k].data
            base=dict(vertices=len(me.vertices),faces=len(me.polygons),
                      quads=sum(len(f.vertices)==4 for f in me.polygons),triangles=len(me.loop_triangles))
            rows[k]['control']=base
            control.update(base)
        for field in ("vertices", "faces", "quads", "triangles", "uv", "merged", "removed_faces"):
            totals[field] += rows[k][field]
        totals.update(rows[k]["issues"])
    return dict(file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                weld=weld, objects=len(rows), totals=totals, parts=rows,
                uv_area_limit=uv_limit, uv_all_layers=uv_totals, control_totals=control if native else None,
                interfaces=[interface(data,r) for r in spec.get('interfaces',[])],
                surfaces=surface_reports(objects,dg,surfaces,sources,basis is None),
                basis_sha256=hashlib.sha256(basis.read_bytes()).hexdigest() if basis else None,
                framing=[framing(data,r,names) for r in spec.get('framing',[])],
                contacts=[contacts(data, pair) for pair in spec.get("pairs", [])],
                sections=[cross_section(data, r) for r in spec.get("sections", [])],
                visibility=visibility(data, spec.get("visibility", [])))


def compare(a,b):
    before, after = a['parts'], b['parts']
    changes = {}
    for k in sorted(before.keys() & after.keys()):
        x, y = before[k], after[k]
        counts = {f:[v, y['issues'][f]] for f,v in x['issues'].items() if v != y['issues'][f]}
        fields = [field for field,value in x["fingerprint"].items()
                  if value != y["fingerprint"][field]]
        if counts or fields or x['sample_pair_bounds'] != y['sample_pair_bounds']:
            changes[k] = dict(counts=counts, changed_fields=fields,
                              used_material_indices=[x['used_material_indices'],y['used_material_indices']],
                              old_bounds=x['sample_pair_bounds'],
                              new_bounds=y['sample_pair_bounds'])
    return dict(added=sorted(after.keys()-before.keys()), removed=sorted(before.keys()-after.keys()),
                changes=changes)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--before", type=Path)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--basis", type=Path, help="Native mesh with the current outer-surface selection")
    ap.add_argument("--before-basis", type=Path, help="Matching native mesh for --before")
    args = ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    spec = json.loads(args.spec.read_text(encoding="utf-8")) if args.spec else {}
    sections=("sections","visibility","pairs","interfaces","surfaces","framing")
    check(isinstance(spec,dict) and set(spec) <= {"weld","uv_area_limit",*sections}, "未知检查项")
    check(args.before or not args.before_basis,"--before-basis 需要 --before")
    check(not args.out.exists(), "请另选新报告路径")
    for key in sections:
        if key in spec:
            check(isinstance(spec[key],list) and spec[key], f"{key} 必须是非空列表")
    result = dict(blender=bpy.app.version_string, current=inspect(args.model.resolve(), spec, args.basis))
    if args.before:
        result["before"] = inspect(args.before.resolve(), spec, args.before_basis)
        result["comparison"] = compare(result['before'], result['current'])
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
    print("已记录", args.out, dict(result["current"]["totals"]))
    for r in result["current"]["visibility"]:
        print(r["rule"]["expect"], dict(r["counts"]), "partial", r["partial_windows"],
              "full-window", dict(r["full_window_counts"]))


if __name__ == "__main__":
    main()
