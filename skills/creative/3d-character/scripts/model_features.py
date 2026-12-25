"""Geometry checks shared by model_probe.py. All lengths use Blender world units."""
from collections import Counter, defaultdict
import math

import numpy as np
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def mesh_arrays(me, matrix):
    points = [tuple(matrix @ v.co) for v in me.vertices]
    triangles = [tuple(t.vertices) for t in me.loop_triangles]
    return points, triangles


def uv_report(me, threshold):
    """Measure triangle corners before any diagnostic welding. Keep layers separate."""
    stats = {}
    if not me.uv_layers:
        return dict(active=None, render=None, layers=stats)
    idx = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("loops", idx)
    for layer in me.uv_layers:
        coords = np.empty(len(me.loops) * 2, dtype=np.float32)
        layer.data.foreach_get("uv", coords)
        uv = coords.reshape(-1, 2).astype(np.float64)
        valid = np.isfinite(uv).all(axis=1)
        outside = valid & ((uv < 0) | (uv > 1)).any(axis=1)
        tri_ok = valid[idx].reshape(-1, 3).all(axis=1)
        t = uv[idx].reshape(-1, 3, 2)[tri_ok]
        x, y = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        area = np.abs(x[:, 0]*y[:, 1] - x[:, 1]*y[:, 0]) * .5
        bad = np.flatnonzero(tri_ok)[area <= threshold]
        stats[layer.name] = dict(triangles=len(tri_ok), nonfinite_corners=int((~valid).sum()),
            nonfinite_triangles=int((~tri_ok).sum()), outside_unit_corners=int(outside.sum()),
            small_triangles=len(bad), minimum_area=float(area.min()) if len(area) else None,
            sample_triangles=bad[:5].tolist())
    return dict(active=me.uv_layers.active.name if me.uv_layers.active else None,
                render=next((l.name for l in me.uv_layers if l.active_render), None),
                layers=stats)


def rim(mesh, side, axis, epsilon):
    """Use edges of side triangles at a planar end, excluding cap diagonals/centres."""
    pts, faces = mesh
    val = (min if side == 'min' else max)(p[axis] for p in pts)
    on = {i for i, p in enumerate(pts) if abs(p[axis]-val) <= epsilon}
    edges = Counter()
    for tri in faces:
        hit = tuple(sorted(on.intersection(tri)))
        if len(hit) == 2:
            edges[hit] += 1
    graph = defaultdict(set)
    for i, j in edges:
        graph[i].add(j)
        graph[j].add(i)
    pending = [next(iter(graph))] if graph else []
    seen = set()
    while pending:
        i = pending.pop()
        if i not in seen:
            seen.add(i)
            pending.extend(graph[i] - seen)
    closed = (len(graph) >= 3 and len(seen) == len(graph)
              and all(v == 1 for v in edges.values()) and all(len(x) == 2 for x in graph.values()))
    return dict(plane=val, count=len(graph), single_loop=closed), graph


def interface(data, rule):
    require(isinstance(rule, dict) and set(rule) <= {'a','b','axis','tolerance','plane_tolerance'},
            '接口只接受 a、b、axis、tolerance 和 plane_tolerance')
    ends = [rule.get(k) for k in ('a','b')]
    require(all(isinstance(r,list) and len(r)==2 and isinstance(r[0],str) and r[0] in data
                and r[1] in ('min','max') for r in ends) and ends[0][0] != ends[1][0],
            '接口 a、b 分别指定两个不同的对象与 min 或 max 端')
    axis = rule.get('axis', 'Z')
    tol = rule.get('tolerance', 1e-5)
    epsilon = rule.get('plane_tolerance', 1e-6)
    require(axis in ('X','Y','Z') and number(tol) and tol>0 and number(epsilon) and epsilon>=0,
            '接口需要 X、Y 或 Z 轴、正配对容差与非负取环容差')
    ((a,_),(b,_)) = ends
    (ra,ga),(rb,gb) = [rim(data[k], end, 'XYZ'.index(axis), epsilon) for k,end in ends]
    record = dict(rule=rule, axis=axis, tolerance=tol, plane_tolerance=epsilon, a=ra, b=rb,
                  plane_gap_b_minus_a=rb['plane']-ra['plane'], status='unresolved')
    if not (ra['single_loop'] and rb['single_loop']):
        return dict(record, reason='one_closed_loop_required')
    pa,pb = data[a][0],data[b][0]

    def nearest(p,g,q,h):
        tree = KDTree(len(h))
        for j in h:
            tree.insert(q[j],j)
        tree.balance()
        links = {}
        max_dist, ambiguous, missing = 0., 0, 0
        for i in g:
            max_dist = max(max_dist, tree.find(p[i])[2])
            hits = tree.find_range(p[i],tol)
            if len(hits)==1:
                links[i]=hits[0][1]
            elif hits:
                ambiguous+=1
            else:
                missing+=1
        return links,max_dist,ambiguous,missing

    ab,x,u,m=nearest(pa,ga,pb,gb)
    ba,y,v,n=nearest(pb,gb,pa,ga)
    paired={i:j for i,j in ab.items() if ba.get(j)==i}
    complete=len(paired)==len(ga)==len(gb)
    order=all({paired[k] for k in ga[i]}==gb[j] for i,j in paired.items()) if complete else None
    status='match' if order else 'review'
    if (u or v) and not (m or n) and len(ga)==len(gb):
        status='unresolved'
    return dict(record, pairs=len(paired), max_nearest_distance=max(x,y),
                missing=[m,n], ambiguous=[u,v], cycle_preserved=order, status=status)


def projection(points, center, yaw, pitch):
    """+Z up, front seen from -Y. Same axes as the ray window."""
    a,b = math.radians(yaw),math.radians(pitch)
    x,y,z = points
    r = x*math.cos(a)+y*math.sin(a)
    u = (z*math.cos(b)+math.sin(b)*(y*math.cos(a)-x*math.sin(a)))
    dx = center[0]*math.cos(a)+center[1]*math.sin(a)
    dy = center[2]*math.cos(b)+math.sin(b)*(center[1]*math.cos(a)-center[0]*math.sin(a))
    return [float(r.min()-dx),float(u.min()-dy),float(r.max()-dx),float(u.max()-dy)]


def framing(data, rule, select):
    """Check the whole orthographic turn without rendering or changing a camera."""
    require(isinstance(rule,dict) and set(rule)<={'objects','center','height','resolution','margin_px',
            'yaw','frames','pitch'} and ('yaw' in rule) != ('frames' in rule),
            '取景需要 yaw 列表或 frames 圈内帧数，二选一')
    focus=rule.get('center')
    span=rule.get('height')
    size=rule.get('resolution')
    pitch=rule.get('pitch',0)
    pad=rule.get('margin_px',0)
    require(isinstance(size,list) and len(size)==2 and all(type(i)==int and i>0 for i in size)
            and isinstance(focus,list) and len(focus)==3 and all(map(number,focus))
            and number(span) and span>0 and number(pitch) and number(pad) and pad>=0,
            '取景需三维中心、正的竖向视野和像素分辨率，俯仰和边距应有效')
    if 'frames' in rule:
        count=rule['frames']
        require(type(count)==int and count>0,'frames 必须为正整数')
        yaw=[-360*i/count for i in range(count)]
    else:
        yaw=rule['yaw']
        require(isinstance(yaw,list) and yaw and all(map(number,yaw)), 'yaw 需要有效角度列表')
    keys=select(data,rule['objects']) if 'objects' in rule else sorted(data)
    pts=np.concatenate([np.asarray(data[k][0],dtype=np.float64) for k in keys]).T.copy()
    w,h=size
    scale=h/span
    frames=[]
    for i,angle in enumerate(yaw):
        left,bot,right,top=projection(pts,focus,angle,pitch)
        edges=[w*.5+left*scale,w*.5-right*scale,h*.5+bot*scale,h*.5-top*scale]
        frames.append(dict(index=i,yaw=angle,edges_px=edges,minimum_px=min(edges)))
    minima=list(map(min,zip(*(item['edges_px'] for item in frames))))
    width=math.ceil(max(w,w+2*(pad-min(minima[:2]))))
    height=math.ceil(max(h,h+2*(pad-min(minima[2:]))))
    return dict(rule=rule, objects=len(keys), frames=frames, edge_order=['left','right','bottom','top'],
                minima_px=minima, outside=[f['index'] for f in frames if f['minimum_px']<0],
                below_margin=[f['index'] for f in frames if f['minimum_px']<pad],
                padded_resolution=[width,height], padded_height=height/scale)


def surface_sources(objects, depsgraph, rules, native):
    """Freeze the selected outer patches before another file replaces the scene."""
    sources=[]
    for rule in rules:
        require(isinstance(rule,dict) and set(rule)<={'object','skin','outer','tolerance'}
                and isinstance(rule.get('object'),str) and rule['object'] in objects
                and isinstance(rule.get('skin'),str) and rule['object']!=rule['skin'],
                '外层检查需要衣片 object、皮肤 skin 和明确的 outer 选择器')
        name,outer=rule['object'],rule.get('outer')
        require(isinstance(outer,dict) and len(outer)==1
                and next(iter(outer)) in ('vertex_range','group','material'),
                'outer 只选 vertex_range、group 或 material 中的一项')
        tol=rule.get('tolerance',1.e-6)
        require(number(tol) and tol>0,'映射容差必须为正数')
        obj=objects[name]
        evaluated=obj.evaluated_get(depsgraph)
        me=evaluated.data
        polygons=[tuple(f.vertices) for f in me.polygons]
        if 'material' in outer:
            mat=outer['material']
            slots={i for i,m in enumerate(evaluated.material_slots) if m.material and m.material.name==mat}
            require(slots,f'{name} 没有指定的外表面材质 {mat}')
            labels=['outside' if p.material_index in slots else 'other' for p in me.polygons]
        else:
            require(native,f'{name} 的顶点选择需要原生工程，请指定 --basis')
            if 'vertex_range' in outer:
                interval=outer['vertex_range']
                require(isinstance(interval,list) and len(interval)==2 and all(type(i)==int for i in interval)
                        and 0<=interval[0]<interval[1]<=len(me.vertices),f'{name} 的顶点区间应为 [起点,终点)，从 0 开始')
                require(not any(m.show_viewport for m in obj.modifiers),
                        f'{name} 有启用的修改器，请改用外表面材质或显式顶点组')
                marked=set(range(*interval))
            else:
                key=outer['group']
                require(isinstance(key,str) and key in obj.vertex_groups,f'{name} 缺少指定外层顶点组 {key}')
                idx=obj.vertex_groups[key].index
                marked={v.index for v in me.vertices if any(g.group==idx and g.weight>.5 for g in v.groups)}
            labels=['outside' if marked.issuperset(ids) else 'other' if marked.isdisjoint(ids)
                    else 'mixed' for ids in polygons]
        require('outside' in labels,f'{name} 未选中完整外表面')
        sources.append(dict(points=[tuple(evaluated.matrix_world@v.co) for v in me.vertices],
                            polygons=polygons, labels=labels, tolerance=tol))
    return sources


def surface_layers(src,points,tris,name,original_faces=None):
    """Never assume the exported vertex or triangle order matches the authoring order."""
    if original_faces is not None:
        return [src['labels'][i] for i in original_faces]
    kd=KDTree(len(src['points']))
    for i,co in enumerate(src['points']):
        kd.insert(co,i)
    kd.balance()
    mapped=[]
    for p in points:
        near=kd.find_range(p,src['tolerance'])
        require(len(near)==1,f'{name} 有 {len(near)} 个源点候选，复核版本、坐标、拆点和容差')
        mapped.append(near[0][1])
    members=defaultdict(set)
    for i,poly in enumerate(src['polygons']):
        for k in poly:
            members[k].add(i)
    layers,used=[],Counter()
    edges=defaultdict(Counter)
    for a,b,c in tris:
        i,j,k=mapped[a],mapped[b],mapped[c]
        parent=members[i] & members[j] & members[k]
        require(len({i,j,k})==3 and len(parent)==1,f'{name} 的三角面无法唯一映射回源面')
        f=parent.pop()
        layers.append(src['labels'][f])
        used[f]+=1
        for x,y in ((i,j),(j,k),(k,i)):
            edges[f][min(x,y),max(x,y)]+=1
    require(all(used[i]==len(poly)-2 for i,poly in enumerate(src['polygons'])),
            f'{name} 的三角面未完整覆盖源衣片，请检查缺件或修改器')
    # A duplicated triangle can compensate for a missing one numerically. Require the
    # actual boundary once and each interior diagonal twice, allowing retriangulation.
    for f,poly in enumerate(src['polygons']):
        remaining=edges[f]
        for x,y in zip(poly,poly[1:]+poly[:1]):
            require(remaining.pop((min(x,y),max(x,y)),0)==1,
                    f'{name} 源面 {f} 的外沿有缺失或重复，请复核导出件')
        require(len(remaining)==len(poly)-3 and all(n==2 for n in remaining.values()),
                f'{name} 源面 {f} 的内部三角边未成对')
    return layers


def surface_reports(objects, depsgraph, rules, sources, local):
    result=[]
    skins={}
    for rule,src in zip(rules,sources):
        obj,skin=rule['object'],rule['skin']
        require(obj in objects and skin in objects,f'找不到 {obj} 或 {skin}，先查当前视图层的可见对象')
        if skin not in skins:
            other=objects[skin].evaluated_get(depsgraph)
            skins[skin]=BVHTree.FromPolygons(*mesh_arrays(other.data,other.matrix_world),all_triangles=True)
        tree=skins[skin]
        ev=objects[obj].evaluated_get(depsgraph)
        points,triangles=mesh_arrays(ev.data,ev.matrix_world)
        local_faces=[t.polygon_index for t in ev.data.loop_triangles] if local else None
        layers=surface_layers(src,points,triangles,obj,local_faces)
        garment=BVHTree.FromPolygons(points,triangles,all_triangles=True)
        pairs=garment.overlap(tree)
        hits=Counter(layers[i] for i,j in pairs)
        outside=sorted({i for i,j in pairs if layers[i]=='outside'})
        selected={i for tri,label in zip(triangles,layers) if label=='outside' for i in tri}
        distances=[]
        for i in sorted(selected):
            q,n,face,d=tree.find_nearest(points[i])
            require(face is not None, f'{skin} 缺少可用皮肤表面')
            sign=1 if sum((a-b)*c for a,b,c in zip(points[i],q,n))>=0 else -1
            distances.append((d*sign,i))
        near,idx=min(distances)
        result.append(dict(rule=rule, mapped_from_basis=not local,layer_triangles=Counter(layers),
                           outer_triangles=layers.count('outside'),all_pairs=len(pairs),
                           outer_pairs=hits['outside'],mixed_pairs=hits['mixed'],other_pairs=hits['other'],
                           outer_triangles_hit=len(outside), sample_hits=[
                               dict(triangle=t,world=[points[i] for i in triangles[t]]) for t in outside[:4]],
                           min_oriented_sample=near, closest_sample_world=points[idx],
                           negative_samples=sum(d < -src['tolerance'] for d,i in distances)))
    return result
