"""Optional HairMesh 1.1.1 adapter for individual closed locks. The replay route imports no add-on."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import tomllib

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode=True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from strand_loft import create_guide, profiles, require, section_point, end_changes

FORMAT = 'hairmesh-grid-1'
VERSION = '1.1.1'


def encode(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def code(key):
    # IDs are Blender object labels. Never use user-provided labels as filesystem paths.
    require(isinstance(key,str) and key.strip() and len(key.encode())<=48 and '\0' not in key,
            '每束需要非空且唯一的 id，最长 48 字节')
    return digest(key.encode())[:20]


def extension(folder):
    require(folder is not None,'创建或编辑工程时请用 --addon 指定已安装并信任的 HairMesh 目录')
    folder=folder.resolve()
    meta=tomllib.loads((folder/'blender_manifest.toml').read_text(encoding='utf-8'))
    require(folder.name=='hairmesh' and meta.get('id')=='hairmesh' and meta.get('version')==VERSION,
            '该转换器仅验证过 HairMesh 1.1.1，请核对目录与版本。离线回放无需插件')
    sys.path.insert(0,str(folder.parent))
    from hairmesh.core import convert,edit,hairmesh_io,rows,scene,walls,vec3
    for lib in (convert,edit,hairmesh_io,rows,scene,walls,vec3):
        require(folder in Path(lib.__file__).resolve().parents,'导入的 HairMesh 与指定安装目录不同')
    return argparse.Namespace(convert=convert,edit=edit,io=hairmesh_io,rows=rows,scene=scene,
                              walls=walls,V3=vec3.V3)


def project(lib,row,steps,sides,spacing,path):
    guide=create_guide(row,bpy.context.scene.collection)
    rail,frames,scales=profiles(guide,steps)
    model=lib.edit.new_project()
    model.settings.step=spacing
    model.settings.proxy=False
    group=lib.edit.addItem(model,'group',None,{'name':row['id']})
    lines=[]
    for i,degrees in enumerate((-90,-143,-192,-236,-270,-360)):
        line=lib.edit.makeCurve(model,group.id)
        line.name=f"{row['id']}.rail{i}"
        line.round=.6
        line.fair=.035
        x,y=section_point(math.radians(degrees),guide["section"])
        for j in range(0,len(rail),steps):
            center,w,h,_=rail[j]
            up,across=frames[j]
            p=center+scales[j]*(x*w*across+y*h*up)
            line.anchors.append(lib.edit.newAnchor(model,lib.V3(p.x,p.z,-p.y)))
        lines.append(line)
    panels,_=lib.walls.createSurfaces(model,lines,True,exact=True)
    require(len(panels)==6,'控制边未正确成环')
    for i,wall in enumerate(panels):
        wall.p['segs']=sides//6+int(i<sides%6)
        wall.p['bulge']=(.075,.037,.04,.085,.137,.143)[i]
    lib.io.write_project(str(path),model)
    data=guide.data
    bpy.data.objects.remove(guide,do_unlink=True)
    bpy.data.curves.remove(data)
    return min(scales)


def convert(lib,path,key):
    doc=json.loads(path.read_text(encoding='utf-8'))
    groups=[item for item in doc['items'] if item.get('type')=='group' and item.get('id') in doc['roots']]
    require(len(groups)==1 and groups[0].get('name')==key and len(doc['roots'])==1,
            '目标与工程中的发束组不一致，请保留单个根组及原名称')
    require(not any(item.get('type') not in ('group','curve','surface') or item.get('sym')
                    or not item.get('visible',True) for item in doc['items']),
            '仅支持一束显式、无镜像、无隐藏项的控制边与表面')

    model=lib.io.read_project(str(path))
    lib.scene.settle(model)
    surfaces=[v for v in model.items.values() if v.type=='surface']
    require(len(surfaces)>=3 and all(getattr(w,'visible',True) for w in surfaces),
            '每个工程需要一束完整、可见、围成环的发片')
    grid=lib.convert.lockGrid(model,surfaces,lib.rows.buildRowTables(model).T)
    require(grid and grid.M>=3 and grid.R>=2,'请分别保存每束，检查两缘连接和截面行数')
    return [[[p.x,-p.z,p.y] for p in grid.pos[j*grid.M:(j+1)*grid.M]] for j in range(grid.R)]


def make_lock(key,rows,color):
    require(isinstance(rows,list) and len(rows)>=2 and len(rows[0])>=3, key+' 缺少发束截面')
    m=len(rows[0])
    require(all(len(r)==m and all(len(p)==3 and all(math.isfinite(v) for v in p) for p in r)
                for r in rows),key+' 截面列数不一致或含无效坐标')
    centers=[sum(map(Vector,row),Vector())/m for row in rows]
    arc=[0.]
    for a,b in zip(centers,centers[1:]):
        require((a-b).length>1e-9,key+' 相邻截面重合')
        arc.append(arc[-1]+(a-b).length)
    faces,uv=[],[]
    for i in range(1,len(rows)):
        for j in range(m):
            corners=((i-1,j),(i,j),(i,j+1),(i-1,j+1))
            faces.append(tuple(k*m+n%m for k,n in corners))
            uv.append([(n/m,.78*arc[k]/arc[-1]) for k,n in corners])
    for i,end in enumerate((0,len(rows)-1)):
        indices=list(range(m))
        if i:
            indices.reverse()
        faces.append(tuple(end*m+j for j in indices))
        uv.append([(.25+.5*i+.09*math.cos(j*math.tau/m),.89+.09*math.sin(j*math.tau/m)) for j in indices])
    me=bpy.data.meshes.new('Lock.'+key)
    me.from_pydata([p for row in rows for p in row],[],faces)
    me.update()
    layer=me.uv_layers.new(name='RootToTip')
    for f,coords in zip(me.polygons,uv):
        f.use_smooth=f.index<len(faces)-2
        for idx,pair in zip(f.loop_indices,coords):
            layer.data[idx].uv=pair
    bm=bmesh.new()
    try:
        bm.from_mesh(me)
        require(all(e.is_manifold and e.is_contiguous for e in bm.edges),key+' 发束未封合')
        volume=bm.calc_volume(signed=True)
    finally:
        bm.free()
    require(abs(volume)>0,key+' 发束没有体积')
    if volume<0:
        me.flip_normals()
    me.update()
    tris=[tuple(t.vertices) for t in me.loop_triangles]
    require(all(t.area>0 for t in me.loop_triangles),key+' 含零面积三角面')
    tree=BVHTree.FromPolygons([v.co for v in me.vertices],tris,all_triangles=True)
    hits=sum(a<b and set(tris[a]).isdisjoint(tris[b]) for a,b in tree.overlap(tree))
    require(not hits,f'{key} 有 {hits} 对自交候选，检查弯内宽厚、扭转和控制边')
    ob=bpy.data.objects.new('Lock.'+key,me)
    bpy.context.scene.collection.objects.link(ob)
    require(ob.name=='Lock.'+key,'对象名被截断或重名')
    mat=bpy.data.materials.new('Fibre.'+key)
    require(isinstance(color,str) and len(color)==6,'color 应为六位 sRGB')
    mat.diffuse_color=tuple(x/3294.6 if x<11 else ((x/255+.055)/1.055)**2.4 for x in bytes.fromhex(color))+(1.,)
    me.materials.append(mat)
    return ob


def run(args,out):
    base=args.source
    edits=dict(args.edit)
    require(len(edits)==len(args.edit) and (base or not edits),'--edit 与 --source 配套，每个 id 只能修改一次')
    if base:
        manifest=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
        require(manifest.get('format')==FORMAT and manifest.get('hairmesh')==VERSION,
                '请使用本工具产生的完整目录')
        items=manifest['locks']
        require(set(edits)<={item['id'] for item in items},'未找到指定发束')
    else:
        spec=json.loads(args.spec.read_text(encoding='utf-8'))
        require(set(spec)<={'steps','sides','locks'},'发束配置有未知项')
        steps,sides=spec.get('steps',5),spec.get('sides',20)
        require(type(steps)==int and steps>=1 and type(sides)==int and sides>=6,
                'steps 至少 1，sides 至少 6')
        items=spec['locks']
    require(isinstance(items,list) and items and len({code(r['id']) for r in items})==len(items),
            '需要多束互不重名的发束或单束试样')
    lib=extension(args.addon) if not base or edits else None
    report=[]
    for row in items:
        key=row['id']
        token=code(key)
        source=token+'.hairmesh'
        cache=token+'.json'
        path=out/source
        color=row.get('color','b6a99f')
        scale=None
        if not base:
            scale=project(lib,row,steps,sides,args.spacing,path)
        else:
            original=base/source
            contents=original.read_bytes()
            require(digest(contents)==row['source_sha256'],
                    key+' 的控制源有变化。请保留原包，用 --edit 传入另存的修订件')
            packed=(base/cache).read_bytes()
            require(digest(packed)==row['grid_sha256'],key+' 截面摘要不符')
            doc=json.loads(packed)
            require(doc['id']==key and doc['source_sha256']==row['source_sha256'],key+' 截面与工程不配对')
            if key in edits:
                contents=Path(edits[key]).read_bytes()
            path.write_bytes(contents)
        if not base or key in edits:
            coords=convert(lib,path,key)
            packed=encode(dict(id=key,source_sha256=digest(path.read_bytes()),rows=coords))
        else:
            coords=doc['rows']
        obj=make_lock(key,coords,color)
        obj['hairmesh_source']=source
        (out/cache).write_bytes(packed)
        record=dict(id=key,object=obj.name,source=source,source_sha256=digest(path.read_bytes()),
                    grid=cache,grid_sha256=digest(packed),color=color,rows=len(coords),
                    columns=len(coords[0]),mode='convert' if not base or key in edits else 'cache')
        if scale is not None:
            record['initial_min_profile_scale']=scale
        if base:
            record['end_changes']=end_changes(doc['rows'],coords)
        report.append(record)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'locks.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(out/'locks.glb'),export_format='GLB',export_animations=False)
    (out/'manifest.json').write_text(json.dumps(dict(format=FORMAT,hairmesh=VERSION,locks=report),
        ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--spec',type=Path)
    mode.add_argument('--source',type=Path)
    parser.add_argument('--edit',nargs=2,action='append',default=[],metavar=('ID','COPY.hairmesh'))
    parser.add_argument('--addon',type=Path,help='Trusted installed HairMesh 1.1.1 directory')
    parser.add_argument('--spacing',type=float,default=.015,help='Initial HairMesh step in model units')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    require(math.isfinite(args.spacing) and args.spacing>0,'spacing 必须大于零')
    dst=args.out.resolve()
    require(not dst.exists(),'请给出尚不存在的输出目录')
    dst.parent.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix='.study-') as tmp:
        run(args,Path(tmp))
        require(not dst.exists(),'输出目录已经存在')
        Path(tmp).rename(dst)
    print('已保存',dst)


if __name__=='__main__':
    main()
