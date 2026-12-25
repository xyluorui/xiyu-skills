"""Project the textile into the model's existing UVs without modifying its mesh."""
import math
import numpy as np
from . import palette


def coordinates(obj, ids):
    return np.asarray([tuple(obj.matrix_world @ obj.data.vertices[int(i)].co) for i in ids],dtype=np.float64)


def active_uv(mesh):
    # The VRM add-on exports the first UV set for its standard MToon slots.
    if not mesh.uv_layers:
        raise ValueError(f"{mesh.name} 没有 UV 展开")
    return mesh.uv_layers[0]


def knee_height(obj, side):
    rig=obj.find_armature()
    if rig and getattr(rig.data,"vrm_addon_extension",None):
        bones=rig.data.vrm_addon_extension.vrm1.humanoid.human_bones
        bone=getattr(bones,("left" if side=="L" else "right")+"_lower_leg")
        b=rig.data.bones.get(bone.node.bone_name)
        if b:return float((rig.matrix_world@b.head_local).z)
    return None


def cylinder(xyz,knee,angle):
    z=xyz[:,2];low,high=z.min(),z.max();span=high-low
    if span<=1e-6:raise ValueError("袜面高度为零，无法定位袜口与小腿")
    center=[];levels=[]
    for i in range(6):
        part=xyz[(z>=low+span*i/6)&(z<=low+span*(i+1)/6)]
        if len(part)>=4:
            levels.append(float(np.median(part[:,2])))
            center.append((part[:,:2].min(0)+part[:,:2].max(0))/2)
    if not levels:
        center=[(xyz[:,:2].min(0)+xyz[:,:2].max(0))/2];levels=[low]
    center=np.asarray(center)
    dx=xyz[:,0]-np.interp(z,levels,center[:,0]);dy=xyz[:,1]-np.interp(z,levels,center[:,1])
    u=((np.arctan2(dy,dx)-math.pi/2-math.radians(angle))/(2*math.pi))%1
    v=(z-low)/span
    if knee is not None and low+.02*span<knee<high-.02*span:
        dye_v=np.interp(z,[low,knee,high],[.011,.600,.966])
    elif knee is not None and knee>=high:
        dye_v=.035+.39*v  # A short ankle sock does not contain a kneecap.
    else:
        dye_v=.011+.955*v
    circum=2*math.pi*np.median(np.hypot(dx,dy))
    return np.column_stack((u,dye_v,v)),float(span),float(circum)


def frame(points,uv):
    det=np.linalg.det(uv[1:]-uv[0])
    if abs(det)<1e-11:return None
    directions=np.linalg.solve(uv[1:]-uv[0],points[1:]-points[0])
    tangent=directions[0];norm=np.linalg.norm(tangent)
    if norm<1e-9:return None
    tangent=tangent/norm
    bitangent=directions[1]-tangent*np.dot(directions[1],tangent)
    norm=np.linalg.norm(bitangent)
    if norm<1e-9:return None
    return np.stack((tangent,bitangent/norm),axis=1)


def pad(images,mask,pixels):
    # Extend island borders so bilinear filtering and smaller mips do not
    # sample an unrelated color. Wrap padding matches our REPEAT sampler.
    for _ in range(pixels):
        old=mask.copy()
        for axis,step in ((0,1),(0,-1),(1,1),(1,-1)):
            use=np.roll(old,step,axis)&~mask
            if not use.any():continue
            for im in images:im[use]=np.roll(im,step,axis)[use]
            mask[use]=True


def bake(obj, face_ids, recipe, color_maps):
    side,color,denier=recipe["side"],recipe["color"],recipe["denier"]
    n=recipe["resolution"];m=obj.data;uv_layer=active_uv(m)
    faces=set(map(int,face_ids))
    ids=sorted({v for i in faces for v in m.polygons[i].vertices})
    lookup={v:i for i,v in enumerate(ids)}
    xyz=coordinates(obj,ids)
    knee=recipe.get("knee_z")
    if knee is None:knee=knee_height(obj,side)
    coords,span,circum=cylinder(xyz,knee,recipe["front_angle"])
    scene_scale=recipe["meters_per_unit"]
    repeats=np.array([max(1,round(16*circum*scene_scale/.34)),max(.5,64*span*scene_scale/.46)])
    mips=palette.normal_mips()
    baked = {}
    for key, image in color_maps.items():
        target = np.empty((n,n,3), np.uint8)
        target[:] = image[image.shape[0]//2, image.shape[1]//2]
        baked[key] = target
    normal=np.empty((n,n,3), np.uint8);normal[:]=[128,128,255]
    used=np.zeros((n,n),bool);source=np.zeros((n,n,2),np.float32)
    m.calc_loop_triangles();twice=0;conflicts=0;invalid=0
    for tri in m.loop_triangles:
        if tri.polygon_index not in faces:continue
        q=np.array([lookup[v] for v in tri.vertices]);body=xyz[q];native=np.array([uv_layer.data[j].uv[:] for j in tri.loops])
        chart=coords[q].copy();chart[:,0]=chart[0,0]+((chart[:,0]-chart[0,0]+.5)%1-.5)
        if not np.all(np.isfinite(native)):raise ValueError("袜面包含无效 UV 坐标")
        dst_frame=frame(body,native)
        if dst_frame is None:invalid+=1;continue
        weave=chart[:,[0,2]];src_frame=frame(body,weave)
        rotation=np.eye(2) if src_frame is None else src_frame.T@dst_frame
        norm_uv=weave*repeats
        inv=np.linalg.inv(native[1:]-native[0])
        grad=inv@(norm_uv[1:]-norm_uv[0])
        foot=max(1.,np.max(np.linalg.norm(grad*np.array([256,64]),axis=1))/n)
        lod=min(len(mips)-1,math.log2(foot));base=int(lod);frac=lod-base
        tile_min=np.floor(native.min(0)).astype(int);tile_max=np.ceil(native.max(0)).astype(int)
        if np.prod(np.maximum(1,tile_max-tile_min))>9:
            raise ValueError("该袜片跨越多个 UV 图块，请使用普通单图 UV 进行烘焙")
        for tx in range(tile_min[0],tile_max[0]):
            for ty in range(tile_min[1],tile_max[1]):
                uv=native-[tx,ty]
                lo=np.maximum(0,np.floor(n*uv.min(0)).astype(int));hi=np.minimum(n,np.ceil(n*uv.max(0)).astype(int))
                if np.any(hi<=lo):continue
                yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
                p=np.stack(((xx+.5)/n-uv[0,0],(yy+.5)/n-uv[0,1]),axis=-1)@inv
                inside=(p[:,:,0]>=-1e-8)&(p[:,:,1]>=-1e-8)&(p.sum(axis=2)<=1+1e-8)
                if not inside.any():continue
                y,x=yy[inside],xx[inside];w=p[inside]
                c=chart[0]+w@(chart[1:]-chart[0])
                seen=used[y,x]
                if seen.any():
                    delta=np.abs(c[seen,:2]-source[y[seen],x[seen]])
                    delta[:,0]=np.abs((delta[:,0]+.5)%1-.5)
                    conflicts+=int(np.any(delta>.045,axis=1).sum())
                    twice+=int(seen.sum())
                source[y,x]=c[:,:2];used[y,x]=True
                for key, image in color_maps.items():
                    paint=palette.bilinear(image,c[:,0],c[:,1])
                    baked[key][y,x]=np.rint(paint).astype(np.uint8)
                fu,fv=(c[:,[0,2]]*repeats).T
                vec=palette.bilinear(mips[base],fu,fv)
                if frac>0:vec=(1-frac)*vec+frac*palette.bilinear(mips[base+1],fu,fv)
                vec[:,:2]=vec[:,:2]@rotation
                vec/=np.maximum(1e-8,np.linalg.norm(vec,axis=1,keepdims=True))
                normal[y,x]=np.rint(127.5+127.5*np.clip(vec,-1,1)).astype(np.uint8)
    covered=int(used.sum())
    if not covered:raise ValueError("指定面的 UV 没有可烘焙的面积")
    if conflicts>max(12,int(covered*.002)):
        raise ValueError(f"{obj.name} 的同侧袜面有不兼容的重叠 UV（{conflicts} 次采样）。请先展开该袜片或指定已标定的筒形 UV。")
    pad((*baked.values(),normal),used,max(3,round(n/256)))
    label=f"Hosiery {side} {color} {denier}D"
    images = {key: palette.packed_image(label if key == "base" else f"{label} {key}",
                                        palette.encode(image)) for key, image in baked.items()}
    nm=palette.packed_image("Hosiery "+side+" fitted knit",palette.encode(normal),True)
    return images,nm,{"uv_set":uv_layer.name,"resolution":n,"covered_pixels":covered,
                  "overlapping_samples":twice,"conflicting_samples":conflicts,"degenerate_triangles":invalid,
                  "height_range":np.round([xyz[:,2].min(),xyz[:,2].max()],5).tolist(),"knee_z":knee}
