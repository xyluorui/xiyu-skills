"""Build an isolated sheet of tapered locks, or retessellate a selected guide in its saved study."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TAG = "strand_lock_v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def create_guide(row, group):
    values = row["stations"]
    key = row["id"]
    require(isinstance(key, str) and key.strip() and len(key.encode()) <= 48,
            "发束编号需要非空，最长 48 字节")
    require(len(values) >= 2, key+" 至少需要根梢两站")
    require(set(row) <= {"id", "stations", "normal", "color", "section"}, key+" 有未知参数")
    require(row.get("section","oval") in ("oval","leaf"),key+" 的 section 需为 oval 或 leaf")
    data = bpy.data.curves.new("Path."+key, "CURVE")
    data.dimensions = "3D"
    path = data.splines.new("POLY")
    path.points.add(len(values)-1)
    ratios = []
    for pt, spec in zip(path.points, values):
        require(len(spec)==6 and all(math.isfinite(x) for x in spec)
                and min(spec[3:5])>0, key+" 需给出 [x,y,z,半宽,半厚,扭角度数]，半径应为正")
        pt.co = (*spec[:3], 1)
        pt.radius = spec[3]
        pt.tilt = math.radians(spec[5])
        ratios.append(spec[4]/spec[3])
    ob = bpy.data.objects.new("Guide."+key, data)
    group.objects.link(ob)
    ob[TAG] = key
    ob["depth_ratios"] = ratios
    ob["section"]=row.get("section","oval")
    ob["initial_normal"] = row.get("normal", [0,-1,0])
    ob["color_srgb"] = row.get("color", "b6a99f")
    ob.show_in_front = True
    ob.hide_render = True
    return ob


def sample(points, count):
    # A smooth center path, monotonic profile between stations, explicit unwrapped twist.
    p = [2*points[0]-points[1], *points, 2*points[-1]-points[-2]]
    for i in range(len(points)-1):
        a,b,c,d = p[i:i+4]
        dist = (c.xyz-b.xyz).length
        require(dist>1e-9, "相邻控制点重合，请分开根梢和折点")
        u = (c.xyz-a.xyz).normalized()*dist
        v = (d.xyz-b.xyz).normalized()*dist
        for j in range(count):
            t = j/count
            w = t*t*(3-2*t)
            pos = b.xyz.lerp(c.xyz, w)+t*(1-t)*((1-t)*u-t*v)
            yield (pos, *[b[k]*(1-w)+c[k]*w for k in (3,4,5)])
    yield (points[-1].xyz, *points[-1][3:])


def profiles(guide, steps):
    points = guide.data.splines[0].points
    ratios = guide["depth_ratios"]
    require(len(ratios)==len(points)>=2, "控制点数改变，请同步更新原始站点再生成")
    stations = [Vector((*p.co[:3], p.radius, p.radius*q, p.tilt)) for p,q in zip(points,ratios)]
    require(all(min(p[3:5])>0 and all(map(math.isfinite,p)) for p in stations),
            "半宽与半厚应为正，所有控制值应有限")
    rail = list(sample(stations,steps))
    normal = Vector(guide["initial_normal"])
    require(len(normal)==3 and all(map(math.isfinite,normal)), "根部朝向需为三维方向")
    scales = [1.]*len(rail)
    frames = []
    last = None
    for i,(point,w,h,angle) in enumerate(rail):
        prev = rail[max(0,i-1)][0]
        nxt = rail[min(len(rail)-1,i+1)][0]
        axis = (nxt-prev).normalized()
        require(axis.length>0 and (last is None or last.dot(axis)>-.995),
                "发束出现折返尖点，请补过渡站")
        if last is not None:
            normal = last.rotation_difference(axis) @ normal
        normal = normal-axis*normal.dot(axis)
        require(normal.length>1e-6, "根部法向与发流平行，请另选朝向")
        normal.normalize()
        last = axis
        up = Matrix.Rotation(angle,3,axis) @ normal
        across = axis.cross(up)
        frames.append((up,across))
        if 0<i<len(rail)-1:
            bend = (point-prev).normalized()-(nxt-point).normalized()
            if bend.length>1e-5:
                radius = (nxt-prev).length/(2*bend.length)
                bend.normalize()
                extent = math.hypot(across.dot(bend)*w,up.dot(bend)*h)
                factor = .88*radius/max(1e-10,extent)
                for j in range(max(i-3,0),min(i+4,len(rail))):
                    scales[j] = min(scales[j], factor+.16*abs(i-j))
    return rail,frames,scales


def section_point(a, section):
    # An asymmetric front ridge, thin edges and a flatter underside.
    x,y = math.sin(a),-math.cos(a)
    if section=="leaf":
        y *= (1-.176*x-.24*x*x) if y>0 else .69*(1-.18*x*x)
    return x,y


def geometry(guide, sides, steps):
    rail,frames,scales=profiles(guide,steps)
    section=guide.get("section","oval")
    require(section in ("oval","leaf"),"未知截面类型")
    verts, faces, uv = [], [], []
    lengths = [0.]
    for a,b in zip(rail,rail[1:]):
        lengths.append(lengths[-1]+(b[0]-a[0]).length)
    for i,(point,w,h,angle) in enumerate(rail):
        up,across = frames[i]
        for j in range(sides):
            a = math.tau*j/sides
            x,y=section_point(a,section)
            verts.append(point+scales[i]*(x*w*across+y*h*up))
        if i:
            for j in range(sides):
                k=(j+1)%sides
                qu=((i-1,j),(i,j),(i,k),(i-1,k))
                faces.append(tuple(t*sides+q for t,q in qu))
                uv.append([(q/sides,.78*lengths[t]/lengths[-1])
                           for t,q in ((i-1,j),(i,j),(i,j+1),(i-1,j+1))])
    for end,i in enumerate([0,len(rail)-1]):
        indices = list(range(sides))
        if end:
            indices.reverse()
        faces.append(tuple(i*sides+j for j in indices))
        uv.append([(.25+.5*end+.09*math.cos(j*math.tau/sides),
                    .89+.09*math.sin(j*math.tau/sides)) for j in indices])
    # Determine winding by checking the first side, keep cap UV corners in step.
    a,b,c = (verts[k] for k in faces[0][:3])
    if (b-a).cross(c-a).dot(a-rail[0][0])<0:
        faces = [face[::-1] for face in faces]
        uv = [coords[::-1] for coords in uv]
    tris = [(face[0],face[k],face[k+1]) for face in faces for k in range(1,len(face)-1)]
    tree = BVHTree.FromPolygons(verts,tris,all_triangles=True)
    collisions = sum(a<b and set(tris[a]).isdisjoint(tris[b]) for a,b in tree.overlap(tree))
    require(not collisions, f"{guide.name} 有 {collisions} 对自交候选，请放缓弯折、减小宽厚或扭转")
    mesh = bpy.data.meshes.new("Lock."+guide[TAG])
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    layer = mesh.uv_layers.new(name="RootToTip")
    for face,coords in zip(mesh.polygons,uv):
        face.use_smooth = face.index<len(faces)-2
        for idx,pair in zip(face.loop_indices,coords):
            layer.data[idx].uv=pair
    tightest=min(range(len(scales)),key=scales.__getitem__)
    return mesh, dict(min_profile_scale=min(scales),
                      narrowest_station=tightest/steps if min(scales)<1 else None,
                      section=section, arc_length=lengths[-1])


def end_changes(before, after):
    """Compare like-numbered corners, only with unchanged transverse sampling."""
    def delta(x,y):
        if len(x)!=len(y):
            return dict(comparable=False, counts=[len(x),len(y)])
        # Record the values actually stored by Blender (single precision).
        changes=[math.dist(Vector(a),Vector(b)) for a,b in zip(x,y)]
        return dict(comparable=True, points=len(x), moved=sum(t>0 for t in changes),
                    maximum=max(changes))
    return dict(root=delta(before[0],after[0]),tip=delta(before[-1],after[-1]))


def signature(me):
    values = ([tuple(v.co) for v in me.vertices], [tuple(f.vertices) for f in me.polygons],
              [[tuple(t.uv) for t in layer.data] for layer in me.uv_layers])
    return hashlib.sha256(repr(values).encode()).hexdigest()


def update(guide, group, sides, steps, existing):
    key = guide[TAG]
    if existing:
        require(existing.get("generated")==signature(existing.data) and not existing.modifiers
                and existing.data.shape_keys is None and not existing.vertex_groups
                and not existing.data.color_attributes and existing.data.users==1
                and len(existing.data.materials)==1 and not existing.data.has_custom_normals,
                key+" 已手改或已绑定，请保留手改件并单独试作新束")
        require(existing.matrix_world == guide.matrix_world, "请在编辑模式调整控制点，保持对象变换一致")
    me,stats = geometry(guide,sides,steps)
    if existing:
        old = existing.data
        def ends(data):
            return [[data.vertices[i].co.copy() for i in face.vertices]
                    for face in (data.polygons[-2],data.polygons[-1])]
        stats['end_changes']=end_changes(ends(old),ends(me))
        original_name = old.name
        for m in old.materials:
            me.materials.append(m)
        existing.data = me
        bpy.data.meshes.remove(old)
        me.name = original_name
        ob = existing
    else:
        ob = bpy.data.objects.new("Lock."+key, me)
        group.objects.link(ob)
        ob[TAG] = key
        mat = bpy.data.materials.new("Fibre."+key)
        color = bytes.fromhex(guide["color_srgb"])
        require(len(color)==3, "color 需要六位 sRGB 色值")
        mat.diffuse_color = tuple((v/3294.6 if v<11 else ((v/255+.055)/1.055)**2.4) for v in color)+(1.,)
        me.materials.append(mat)
    ob["generated"] = signature(me)
    return dict(name=key, vertices=len(me.vertices), **stats)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--spec",type=Path)
    mode.add_argument("--source",type=Path)
    parser.add_argument("--only",action="append",default=[])
    parser.add_argument("--out",required=True,type=Path)
    opt=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    folder=opt.out.resolve()
    require(not folder.exists() or (folder.is_dir() and not any(folder.iterdir())), "请用新的空目录")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if opt.source:
        bpy.ops.wm.open_mainfile(filepath=str(opt.source.resolve()), load_ui=False, use_scripts=False)
    scene=bpy.context.scene
    if opt.spec:
        require(not opt.only, "仅 --source 支持 --only")
        doc=json.loads(opt.spec.read_text(encoding="utf-8"))
        require(set(doc)<={"sides","steps","locks"} and doc.get("locks"), "配置需要 locks")
        scene[TAG]=True
        scene["steps"]=doc.get("steps",5)
        scene["sides"]=doc.get("sides",20)
        group=bpy.data.collections.new("Hair control paths")
        scene.collection.children.link(group)
        for row in doc["locks"]:
            create_guide(row,group)
        group.hide_viewport=True
        group.hide_render=True
    require(scene.get(TAG), "只接受本工具生成的独立发束工程")
    steps,sides=scene["steps"],scene["sides"]
    require(type(steps)==int and steps>=1 and type(sides)==int and sides>=6, "steps 至少 1，sides 至少 6")
    guides,locks={},{}
    for ob in scene.objects:
        if TAG not in ob:
            continue
        store=guides if ob.type=="CURVE" else locks
        require(ob[TAG] not in store, "发束 id 重复")
        store[ob[TAG]]=ob
    require(guides and (not opt.source or guides.keys()==locks.keys()), "发束和控制线未配对")
    ids=sorted(set(opt.only) or guides.keys())
    require(set(ids)<=guides.keys(), "未找到指定发束")
    report=[update(guides[key],scene.collection,sides,steps,locks.get(key)) for key in ids]
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for ob in scene.objects:
        if ob.type=='MESH' and TAG in ob:
            require(ob.visible_get(), f"请先显示输出发束 {ob.name}")
            ob.select_set(True)
    folder.mkdir(exist_ok=True,parents=True)
    bpy.context.preferences.filepaths.file_preview_type="NONE"
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"locks.blend"))
    bpy.ops.export_scene.gltf(filepath=str(folder/"locks.glb"), export_format='GLB',
                              use_selection=True, export_animations=False)
    (folder/"locks.json").write_text(json.dumps(dict(updated=report, total=len(guides)),
                                               ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=="__main__":
    main()
