"""Prepare both recipes before changing material assignments on the character."""
import hashlib
import json
import math
import re
import bpy
import numpy as np
from . import look,palette,surface


PROFILE_KEY="hosiery_profile_v1"
VERSION=1
# Invalidate only angled materials when their generated nodes/textures change.
ANGLE_VERSION=2


def layer_value(settings, color, key):
    value = settings.get(key, 0.0)
    if value == "auto":
        return palette.LAYER_DEFAULTS[color][key]
    if type(value) not in (float, int) or not 0 <= value <= 1:
        raise ValueError("分区层次和侧向覆盖可填 0 至 1 的数值或 auto")
    return round(float(value), 4)


def skin_rgb(value):
    if isinstance(value,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",value):
        return tuple(bytes.fromhex(value[1:]))
    if isinstance(value,(list,tuple)) and len(value)==3 and all(type(x) is int and 0<=x<=255 for x in value):
        return tuple(value)
    raise ValueError("肤色请填写 #RRGGBB 或三个 0–255 的 sRGB 整数")


def source_name(mat):
    return mat.get("hosiery_original",mat.name) if mat else None


def match_faces(obj,slot,scope="slot",center=0.,explicit=None):
    mats=[s.material for s in obj.material_slots]
    if type(slot) is int and 0<=slot<len(mats) and mats[slot]:
        matches={slot}
    elif isinstance(slot,str):
        wanted=slot
        matches={i for i,m in enumerate(mats) if m and (m.name==wanted or source_name(m)==wanted)}
    else:raise ValueError(f"{obj.name} 缺少有效的袜面材质槽")
    ids=[p.index for p in obj.data.polygons if p.material_index in matches]
    if explicit is not None:
        sel=set(explicit)
        if not sel or not sel.issubset(ids):raise ValueError(f"{obj.name} 指定的面不全在目标材质槽内")
        ids=sorted(sel)
    elif scope=="selected":
        ids=[i for i in ids if obj.data.polygons[i].select]
    elif scope in ("positive_x","negative_x"):
        sign=1 if scope=="positive_x" else -1
        separated=[]
        world=obj.matrix_world
        for i in ids:
            poly=obj.data.polygons[i]
            xs=[((world@obj.data.vertices[v].co).x-center)*sign for v in poly.vertices]
            if min(xs)<-1e-5 and max(xs)>1e-5:
                raise ValueError(f"{obj.name} 的目标材质存在跨越分界面的面，请直接选择袜面")
            if sum(xs)>0:separated.append(i)
        ids=separated
    elif scope!="slot":raise ValueError("未知的袜面选择方式 "+str(scope))
    if not ids:raise ValueError(f"{obj.name} 的 {slot} 没有符合条件的袜面")
    current=mats[obj.data.polygons[ids[0]].material_index]
    return ids,current


def source_color(obj,face_ids):
    """Median of actual base texture texels at the selected native face centers."""
    mesh=obj.data
    if not face_ids:raise ValueError("未选中可采样的皮肤面")
    chosen=face_ids[::max(1,len(face_ids)//256)]
    groups={}
    for idx in chosen:
        p=mesh.polygons[idx];m=obj.material_slots[p.material_index].material
        if m:groups.setdefault(m,[]).append(p)
    out=[]
    for mat,polys in groups.items():
        ext=getattr(mat,"vrm_addon_extension",None)
        im=None;factor=np.asarray(mat.diffuse_color[:3]);offset=np.zeros(2);scale=np.ones(2)
        if ext and ext.mtoon1.enabled:
            mr=ext.mtoon1.pbr_metallic_roughness
            factor=np.asarray(mr.base_color_factor[:3]);tex=mr.base_color_texture
            im=tex.index.source
            tr=tex.extensions.khr_texture_transform
            scale=np.array(tr.scale[:]);offset=np.array([tr.offset[0],1-scale[1]-tr.offset[1]])
        elif mat.node_tree:
            shader=next((n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED"),None)
            if shader:
                plug=shader.inputs["Base Color"];factor=np.asarray(plug.default_value[:3])
                if plug.links:
                    node=plug.links[0].from_node
                    if node.type!="TEX_IMAGE":raise ValueError("此皮肤使用组合节点，请在色盘中指定取样的肤色")
                    im=node.image;factor=np.ones(3)
        if not im:
            out.extend([factor]*len(polys));continue
        uv=surface.active_uv(mesh);w,h=im.size[:]
        if w<=0 or h<=0:raise ValueError(f"皮肤贴图未加载：{im.name}")
        pixels=np.empty(w*h*4,np.float32);im.pixels.foreach_get(pixels);pixels=pixels.reshape(h,w,4)
        space=im.colorspace_settings.name
        encoded_byte=not im.is_float and space=='sRGB'
        if not im.is_float and not encoded_byte and not im.colorspace_settings.is_data and 'linear' not in space.lower():
            raise ValueError(f"皮肤图使用 {space} 色彩空间，请转换为 sRGB 或指定已经取样的肤色")
        for p in polys:
            q=np.mean([uv.data[i].uv[:] for i in p.loop_indices],axis=0)*scale+offset
            x,y=np.floor((q%1.)*[w,h]).astype(int)
            value=pixels[y%h,x%w,:3]
            # Byte ImBuf exposes normalized encoded texels. Float ImBuf is
            # already scene-linear. Apply the MToon multiplier in linear light.
            if encoded_byte:value=palette.linear(value*255.)
            out.append(value*factor)
    if not out:raise ValueError("没有读到肤色")
    return tuple(map(int,palette.srgb(np.median(out,axis=0))))


def sample(spec):
    obj=bpy.context.scene.objects.get(spec["object"])
    if not obj or obj.type!="MESH":raise ValueError("找不到取肤色的网格")
    ids,_=match_faces(obj,spec["slot"],spec.get("scope","slot"),spec.get("center_x",0.),spec.get("faces"))
    for axis,key in enumerate(("x_range","y_range","z_range")):
        if key in spec:
            lo,hi=spec[key]
            ids=[i for i in ids if lo<=(obj.matrix_world@obj.data.polygons[i].center)[axis]<=hi]
    return source_color(obj,ids)


def prepare(side,settings):
    r=dict(settings)
    obj=bpy.context.scene.objects.get(r.get("object",""))
    if not obj or obj.type!="MESH":raise ValueError(f"{side} 找不到场景中的袜面网格")
    if obj.mode=="EDIT":obj.update_from_editmode()
    if obj.library or obj.data.library:raise ValueError(f"{obj.name} 使用链接数据，请先制作可编辑副本")
    ids,origin=match_faces(obj,r.get("slot",0),r.get("scope","slot"),r.get("center_x",0.),r.get("faces"))
    color=r.get("color")
    if color not in palette.EXPONENT:
        raise ValueError("纱色可选 black 或 white")
    if type(r.get("denier")) is not int or r["denier"] not in palette.DENIERS:
        raise ValueError("厚薄可选 10D 至 150D 的整十档位，如 10、40、150")
    if r.get("finish") not in palette.SHEENS:raise ValueError("请选择 matte、soft 或 oil 光泽")
    mapping=r.get("mapping","fit")
    if mapping not in ("strip","fit"):raise ValueError("mapping 可选 strip 或 fit")
    if not getattr(origin,"vrm_addon_extension",None):raise ValueError("当前 Blender 需要启用 VRM Add-on 的 MToon 1.0 支持")
    skin=sample(r["sample"]) if "sample" in r else skin_rgb(r.get("skin"))
    res=r.get("resolution",1024)
    if type(res) is not int or res not in (512,1024,2048,4096):raise ValueError("烘焙尺寸可选 512、1024、2048、4096")
    r.update(side=side,skin=skin,mapping=mapping,resolution=res,
             zone_detail=layer_value(r,color,"zone_detail"),grazing_cover=layer_value(r,color,"grazing_cover"),
             meters_per_unit=float(bpy.context.scene.unit_settings.scale_length or 1.0),front_angle=float(r.get("front_angle",0.)))
    if not math.isfinite(r["front_angle"]) or ("knee_z" in r and r["knee_z"] is not None and not math.isfinite(r["knee_z"])):
        raise ValueError("袜面方向和膝高需要是有限数值")
    surface.active_uv(obj.data)
    return obj,ids,origin,r


def attach(slot,image):
    slot.index.source=image
    if image:
        slot.index.sampler.mag_filter="LINEAR"
        slot.index.sampler.min_filter="LINEAR_MIPMAP_LINEAR"
        slot.index.sampler.wrap_s='REPEAT';slot.index.sampler.wrap_t='REPEAT'


def finish_material(origin,r,images,normal,peak,uv_name):
    color,denier,finish=r["color"],r["denier"],r["finish"]
    src=source_name(origin)
    base = images["base"]
    signature = (VERSION,src,r["side"],color,denier,finish,base["hosiery_data"],normal["hosiery_data"])
    if peak is not None:
        signature += (ANGLE_VERSION, r["grazing_cover"], uv_name, images["front"]["hosiery_data"], images["rim"]["hosiery_data"])
    key=hashlib.sha256(repr(signature).encode()).hexdigest()
    old=next((m for m in bpy.data.materials if m.get("hosiery_recipe")==key),None)
    if old:return old
    original=bpy.data.materials.get(src) or origin
    mat=original.copy() if original.vrm_addon_extension.mtoon1.enabled else bpy.data.materials.new("Hosiery")
    mat.name=f"Hosiery {r['side']} {color} {denier}D {finish}"
    mat["hosiery_recipe"]=key;mat["hosiery_original"]=src
    mr=mat.vrm_addon_extension.mtoon1
    mr.enabled=True
    look.clear_native(mat)
    mr.alpha_mode="OPAQUE"
    pbr=mr.pbr_metallic_roughness;mt=mr.extensions.vrmc_materials_mtoon
    pbr.base_color_factor=(1,1,1,1)
    tr=pbr.base_color_texture.extensions.khr_texture_transform
    tr.scale=(1.,1.);tr.offset=(0.,0.)
    attach(pbr.base_color_texture,base);attach(mt.shade_multiply_texture,base);attach(mr.normal_texture,normal)
    texture,strength,lighting=palette.SHEENS[finish]
    attach(mt.matcap_texture,palette.asset_image(texture) if texture else None)
    mt.matcap_factor=strength;mt.rim_lighting_mix_factor=lighting
    mt.parametric_rim_color_factor=(0.,0.,0.);mt.rim_multiply_texture.index.source=None
    mt.shading_shift_texture.index.source=None;mt.uv_animation_mask_texture.index.source=None
    mt.uv_animation_scroll_x_speed_factor=0;mt.uv_animation_scroll_y_speed_factor=0;mt.uv_animation_rotation_speed_factor=0
    mt.outline_width_mode='none'
    mr.emissive_factor=(0,0,0);mr.emissive_texture.index.source=None
    black=color=="black"
    mr.normal_texture.scale=.145 if black else .20
    mt.shade_color_factor=(.68,.67,.72) if black else (.80,.81,.87)
    mt.shading_toony_factor=.43 if black else .52;mt.shading_shift_factor=-.06
    if peak is not None:
        matcap = look.configure_mtoon(mr,r,peak)
        attach(mt.matcap_texture,matcap)
        attach(mt.rim_multiply_texture,images["rim"])
        look.configure_native(mat,r,images["front"],normal,uv_name)
    return mat


def material_images(obj, ids, recipe):
    color, denier, skin = recipe["color"], recipe["denier"], recipe["skin"]
    detail, coverage = recipe["zone_detail"], recipe["grazing_cover"]
    peak = None
    if coverage:
        maps, peak = look.view_maps(color, denier, skin, detail, coverage)
    elif recipe["mapping"] == "fit":
        maps = {"base": palette.swatch(color, denier, skin, detail)}

    if recipe["mapping"] == "fit":
        images, normal, info = surface.bake(obj, ids, recipe, maps)
    else:
        if coverage:
            label = f"Hosiery {color} {denier}D"
            images = {key: palette.packed_image(f"{label} {key}", palette.encode(image))
                      for key, image in maps.items()}
            normal = palette.asset_image("knit-normal.png")
        else:
            base, normal = palette.canonical_images(color, denier, skin, detail)
            images = {"base": base}
        info = {"uv_set": surface.active_uv(obj.data).name, "resolution": images["base"].size[0]}
    return images, normal, peak, info


def snapshot(obj):
    mesh=obj.data
    p=np.empty(len(mesh.polygons),np.int32);mesh.polygons.foreach_get("material_index",p)
    return mesh,p,[(slot.link,slot.material) for slot in obj.material_slots]


def restore(obj,snap):
    mesh,idx,slots=snap
    if obj.data!=mesh:
        copy=obj.data;obj.data=mesh
        if not copy.users:bpy.data.meshes.remove(copy)
    else:
        while len(mesh.materials)>len(slots):mesh.materials.pop(index=len(mesh.materials)-1)
        mesh.polygons.foreach_set("material_index",idx)
    for s,(link,mat) in zip(obj.material_slots,slots):
        s.link=link;s.material=mat


def apply(profile):
    sides=profile.get("sides",{})
    if not sides or not set(sides).issubset({"R","L"}):raise ValueError("sides 应指定 R、L 中至少一侧")
    old_profile=bpy.context.scene.get(PROFILE_KEY)
    saved=json.loads(old_profile) if old_profile else {"sides":{}}
    prepared=[]
    for side,cfg in sides.items():
        if not isinstance(cfg,dict):raise ValueError("每侧袜面配置应为对象")
        if not {"object","slot","scope","faces"}.intersection(cfg):
            previous=saved["sides"].get(side)
            if not previous:raise ValueError(f"{side} 尚未绑定袜面，请先指定网格、材质槽、肤色和初始穿搭")
            cfg={**previous,**cfg}
        prepared.append(prepare(side,cfg))
    if len(prepared)==2 and prepared[0][0]==prepared[1][0] and set(prepared[0][1]).intersection(prepared[1][1]):
        raise ValueError("左右袜面重叠，请选择不同的面或按左右半边绑定")
    oldm=set(bpy.data.materials);oldi=set(bpy.data.images);objects={plan[0] for plan in prepared}
    if any(o.mode!='OBJECT' for o in objects):raise ValueError("应用前请退出编辑模式。可先在面选择模式用面板绑定选区。")
    snaps={o:snapshot(o) for o in objects};ready=[];started=False
    old_meta={}
    try:
        for obj,ids,origin,r in prepared:
            images,normal,peak,info = material_images(obj,ids,r)
            mat=finish_material(origin,r,images,normal,peak,info["uv_set"])
            ready.append((obj,ids,r,mat,info))
        report={}
        started=True
        for obj in objects:
            if obj.data.users>1:obj.data=obj.data.copy()
        for obj,ids,r,mat,info in ready:
            mesh=obj.data
            current={mesh.polygons[i].material_index for i in ids}
            target=next((i for i,s in enumerate(obj.material_slots) if s.material==mat),None)
            if target is None and len(current)==1:
                i=next(iter(current))
                if sum(p.material_index==i for p in mesh.polygons)==len(ids):target=i
            if target is None:
                mesh.materials.append(mat);target=len(mesh.materials)-1
            obj.material_slots[target].material=mat
            for idx in ids:mesh.polygons[idx].material_index=target
            mesh.update()
            keep={k:r[k] for k in ("object","color","denier","finish","skin","mapping","front_angle","resolution",
                                  "zone_detail","grazing_cover")}
            if r.get("knee_z") is not None:keep["knee_z"]=r["knee_z"]
            keep.update(slot=mat.name,scope="slot")
            saved["sides"][r["side"]]=keep
            report[r["side"]]={**keep,"material_index":target,"faces":len(ids),"bake":info}
        if profile.get("character_name"):
            saved["character_name"]=str(profile["character_name"])
        if saved.get("character_name"):
            for rig in {obj.find_armature() for obj in objects}:
                if not rig or not getattr(rig.data,"vrm_addon_extension",None):continue
                meta=rig.data.vrm_addon_extension.vrm1.meta
                old_meta[rig]=meta.vrm_name
                labels=[]
                for side in ("R","L"):
                    item=saved["sides"].get(side)
                    if not item:continue
                    ob=bpy.context.scene.objects.get(item["object"])
                    if ob and ob.find_armature()==rig:
                        labels.append(("右" if side=="R" else "左")+("黑" if item["color"]=="black" else "白")+str(item["denier"])+"D")
                meta.vrm_name=saved["character_name"]+" · "+" / ".join(labels)
        bpy.context.scene[PROFILE_KEY]=json.dumps(saved,ensure_ascii=False)
        return report
    except Exception:
        if started:
            for obj,snap in snaps.items():restore(obj,snap)
            for rig,title in old_meta.items():rig.data.vrm_addon_extension.vrm1.meta.vrm_name=title
            if old_profile is None:bpy.context.scene.pop(PROFILE_KEY,None)
            else:bpy.context.scene[PROFILE_KEY]=old_profile
        raise
    finally:
        removable=set(bpy.data.materials)-oldm
        removable.update(mat for snap in snaps.values() for _,mat in snap[2] if mat and mat.get("hosiery_recipe"))
        for m in removable:
            if not m.users:bpy.data.materials.remove(m)
        for im in list(bpy.data.images):
            if not im.users and (im not in oldi or im.get("hosiery_data")):bpy.data.images.remove(im)
