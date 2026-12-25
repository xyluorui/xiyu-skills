"""Inspect hosiery, apply a recipe, or compare selected deniers under fixed lighting."""
import argparse
import copy
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import uuid

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'blender_addon'))
sys.path.insert(0,str(ROOT/'scripts'))
import hosiery_materials as addon
from hosiery_materials import core,palette,surface
import render as hosiery_render


def arguments():
    parser=argparse.ArgumentParser()
    cmd=parser.add_subparsers(dest='command',required=True)
    p=cmd.add_parser('inspect');p.add_argument('--output',required=True,type=Path)
    for name in ('apply','compare'):
        p=cmd.add_parser(name);p.add_argument('--profile',required=True,type=Path)
        p.add_argument('--output',required=True,type=Path)
        if name=='apply':p.add_argument('--vrm',type=Path);p.add_argument('--report',type=Path)
        else:
            p.add_argument('--vrm',action='store_true')
            p.add_argument('--all-blends',action='store_true')
            selection = p.add_mutually_exclusive_group()
            selection.add_argument('--deniers', type=int, choices=palette.DENIERS, nargs='+',
                                   metavar='D', default=(60, 40, 20),
                                   help='按给定顺序对比 10 至 150 间的整十档位')
            selection.add_argument('--all-deniers', dest='deniers', action='store_const',
                                   const=palette.DENIERS, help='逐档比较 10D 至 150D')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.command == 'compare' and len(set(args.deniers)) != len(args.deniers):
        parser.error('对照的 D 数重复，请为每一列选择不同的档位')
    return args


def write_info(path,doc):
    path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def inventory():
    rows=[]
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH':continue
        for si,slot in enumerate(obj.material_slots):
            if not slot.material:continue
            faces=[p for p in obj.data.polygons if p.material_index==si]
            if not faces:continue
            ids=sorted({v for p in faces for v in p.vertices})
            xyz=surface.coordinates(obj,ids)
            ext=getattr(slot.material,'vrm_addon_extension',None)
            rows.append({'object':obj.name,'slot':si,'material':slot.name,'faces':len(faces),
                         'world_min':np.round(xyz.min(0),5).tolist(),'world_max':np.round(xyz.max(0),5).tolist(),
                         'uv':[u.name for u in obj.data.uv_layers],'mtoon':bool(ext and ext.mtoon1.enabled)})
    return {'source':bpy.data.filepath,'materials':rows}


def save_blend(path):
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_file_compression=True
    status=bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True)
    if status!={'FINISHED'}:raise RuntimeError("Blender 工程保存失败")


def export_vrm(path,report):
    scene=bpy.context.scene
    rigs={scene.objects[r['object']].find_armature() for r in report.values()}
    if len(rigs)!=1 or None in rigs:raise ValueError("VRM 导出需要左右目标属于同一个人形骨架")
    rig=rigs.pop()
    # Run the add-on exporter in rest pose; material authoring and the saved
    # editable file retain the user's current pose and expression controls.
    rig.data.pose_position='REST';bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    layer=bpy.context.view_layer
    exportable={o for o in layer.objects if o.type=='MESH' and o.find_armature()==rig
                and not o.hide_render and o.visible_get(view_layer=layer)}
    if any(scene.objects[r['object']] not in exportable for r in report.values()):
        raise ValueError("当前视图层的导出范围中缺少目标袜面，请打开完整角色的可见视图层")
    if rig.name not in layer.objects:raise ValueError("当前视图层找不到目标骨架")
    rig.hide_set(False);rig.select_set(True)
    for obj in exportable:obj.select_set(True)
    bpy.context.view_layer.objects.active=rig
    res=bpy.ops.export_scene.vrm(filepath=str(path),armature_object_name=rig.name,export_only_selections=True,
                                export_invisibles=False,use_addon_preferences=False)
    if res!={'FINISHED'} or not path.is_file():raise RuntimeError("VRM 导出失败")


def single(args):
    profile=json.loads(args.profile.read_text())
    files=[p.resolve() for p in (args.output,args.vrm,args.report) if p]
    if len(files)!=len(set(files)) or any(p.exists() for p in files):raise ValueError("请为输出提供互不重复的新文件路径")
    if args.output.suffix.lower()!='.blend' or (args.vrm and args.vrm.suffix.lower()!='.vrm'):
        raise ValueError("工程和模型的扩展名应为 .blend 和 .vrm")
    tmp=[];committed=[]
    try:
        for path in files:
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp.append(path.with_name('.hosiery-'+uuid.uuid4().hex+path.suffix))
        report=core.apply(profile);addon.load_controls(bpy.context.scene)
        save_blend(tmp[0])
        if args.vrm:export_vrm(tmp[1],report)
        if args.report:write_info(tmp[-1],report)
        for new,path in zip(tmp,files):
            os.link(new,path);committed.append(path)
    except Exception:
        for path in committed:path.unlink()
        raise
    finally:
        for path in tmp:path.unlink(missing_ok=True)
    print('HOSIERY',json.dumps(report,ensure_ascii=False))


def compare(args,source):
    output=args.output.resolve()
    if output.exists():raise ValueError("比较结果目录已存在，请使用新的目录名")
    output.parent.mkdir(parents=True,exist_ok=True)
    profile=json.loads(args.profile.read_text())
    reports={}
    directory=Path(tempfile.mkdtemp(prefix='.hosiery-',dir=output.parent))
    try:
        for denier in args.deniers:
            bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
            r=copy.deepcopy(profile)
            for side in r['sides'].values():side['denier']=denier
            report=core.apply(r);addon.load_controls(bpy.context.scene)
            if denier==args.deniers[0] or args.all_blends:save_blend(directory/f'{denier}D.blend')
            if args.vrm:export_vrm(directory/f'{denier}D.vrm',report)
            hosiery_render.capture(report,directory,denier)
            reports[str(denier)]=report
        hosiery_render.sheet(reports[str(args.deniers[0])], directory, args.deniers)
        write_info(directory/'comparison.json',{'source':str(source),'deniers':args.deniers,'variants':reports,'renderer':'Blender Cycles','pose':'rest'})
        os.rename(directory,output)
    finally:
        if directory.exists():shutil.rmtree(directory)
    print('HOSIERY COMPARISON',output)


if __name__=='__main__':
    args=arguments()
    source=Path(bpy.data.filepath)
    if not source.is_file():raise ValueError("请先打开来源 .blend 工程")
    if not hasattr(bpy.types.Scene,'hosiery_r'):addon.register()
    if args.command=='inspect':
        if args.output.exists():raise ValueError("清单输出已存在")
        args.output.parent.mkdir(parents=True,exist_ok=True);write_info(args.output,inventory())
    elif args.command=='apply':single(args)
    else:compare(args,source)
