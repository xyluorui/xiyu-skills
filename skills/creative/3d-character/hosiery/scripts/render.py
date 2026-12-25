"""Native MToon swatch views with one rig pose, camera scale and light setup."""
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import blf
import imbuf
from hosiery_materials import core,surface


def capture(report,directory,denier):
    scene=bpy.context.scene
    groups={}
    for side,row in report.items():
        obj=scene.objects[row['object']]
        rig=obj.find_armature()
        if rig:rig.data.pose_position='REST'
        faces=([obj.data.polygons[i] for i in row['face_ids']] if 'face_ids' in row else
               [p for p in obj.data.polygons if p.material_index==row['material_index']])
        ids=sorted({v for p in faces for v in p.vertices})
        groups[side]=surface.coordinates(obj,ids)
    bpy.context.view_layer.update()
    for layer in scene.view_layers:layer.use=layer==bpy.context.view_layer
    for ob in scene.objects:
        if ob.type=='LIGHT':ob.hide_render=True
    scene.render.engine='CYCLES'
    uses_angle = any(side.get("grazing_cover") for side in report.values())
    scene.cycles.device='CPU'
    scene.cycles.samples=32 if uses_angle else 12
    scene.cycles.use_denoising=uses_angle
    scene.render.use_persistent_data=True;scene.render.film_transparent=False
    scene.render.resolution_x=320;scene.render.resolution_y=440;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
    world=bpy.data.worlds.new('Hosiery review world');world.use_nodes=True;scene.world=world
    nodes=world.node_tree.nodes;bg=next((n for n in nodes if n.type=='BACKGROUND'),None) or nodes.new('ShaderNodeBackground')
    wo=next((n for n in nodes if n.type=='OUTPUT_WORLD'),None) or nodes.new('ShaderNodeOutputWorld')
    world.node_tree.links.new(bg.outputs[0],wo.inputs['Surface']);bg.inputs[0].default_value=(.64,.61,.64,1);bg.inputs[1].default_value=.75
    sun=bpy.data.lights.new('Hosiery soft key','SUN');sun.energy=2.3;sun.angle=math.radians(20)
    light=bpy.data.objects.new('Hosiery soft key',sun);scene.collection.objects.link(light)
    light.rotation_euler=Vector((.44,.83,-.52)).to_track_quat('-Z','Y').to_euler()
    camera=bpy.data.objects.new('Hosiery review',bpy.data.cameras.new('Hosiery review'));scene.collection.objects.link(camera)
    scene.camera=camera;camera.data.type='ORTHO';camera.data.clip_start=.001
    scale=max(max(np.ptp(a[:,2]),np.ptp(a[:,0])*440/320) for a in groups.values())*1.22
    camera.data.ortho_scale=scale
    for side,a in groups.items():
        center=Vector((a.min(0)+a.max(0))*.5);yaw=math.radians(report[side].get('front_angle',0))
        toward=Vector((math.sin(yaw+.015),-math.cos(yaw+.015),.025)).normalized()
        camera.location=center+toward*max(scale*3,1.0)
        camera.rotation_euler=(-toward).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(Path(directory)/f'{side}-{denier}.png')
        bpy.context.view_layer.update()
        px=[320*world_to_camera_view(scene,camera,Vector(point)).x for point in a]
        bound=max(abs(min(px)-160),abs(max(px)-160))
        report[side]['view_half_width']=min(160,max(80,math.ceil(bound*1.5)))
        bpy.ops.render.render(write_still=True)


def sheet(report,directory,deniers=(60,40,20)):
    from hosiery_materials import palette
    sides=sorted(report,key=lambda k:(report[k]['color']!='black',k))
    half=max(report[k].get('view_half_width',160) for k in sides)
    cell=2*half+12
    columns=min(5,len(deniers))
    blocks=[deniers[i:i+columns] for i in range(0,len(deniers),columns)]
    block_height=68+454*len(sides)
    height=block_height*len(blocks)
    background=[248,246,247]
    canvas=np.full((height,124+columns*cell,3),background,np.uint8)
    labels=[]
    html=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>服装材质 · 针织覆盖度对照</title><style>body{font:16px system-ui;background:#f8f6f7}table{margin-bottom:2em}'
          'th,td{padding:5px}img{display:block;width:clamp(120px,16vw,320px)}</style>']
    for block,values in enumerate(blocks):
        top=block*block_height
        html.append('<table><thead><tr><th>纱色</th>')
        for col,d in enumerate(values):
            labels.append((112+col*cell+half,top+24,str(d)+'D',25,True))
            html.append(f'<th>{d}D</th>')
        html.append('</tr></thead><tbody>')
        for row,k in enumerate(sides):
            y=top+56+454*row
            color='深色' if report[k]['color']=='black' else '浅色'
            side='角色'+('右腿' if k=='R' else '左腿')
            finish={'oil':'亮光','soft':'柔光','matte':'哑光'}[report[k]['finish']]
            labels.extend([(16,y+173,color,25,False),(16,y+215,side,16,False),(16,y+242,finish,16,False)])
            html.append(f'<tr><th>{side} · {color} · {finish}</th>')
            for col,d in enumerate(values):
                name=f'{k}-{d}.png'
                im=bpy.data.images.load(str(directory/name),check_existing=False)
                try:
                    im.colorspace_settings.name='Non-Color'
                    pix=np.empty(320*440*4,np.float32);im.pixels.foreach_get(pix)
                    rgb=np.rint(pix.reshape(440,320,4)[::-1,160-half:160+half,:3]*255).astype(np.uint8)
                finally:bpy.data.images.remove(im)
                x=112+cell*col
                canvas[y:y+440,x:x+2*half]=rgb
                html.append(f'<td><a href="{name}"><img src="{name}" alt="{side} {color} {d}D"></a></td>')
            html.append('</tr>')
        html.append('</tbody></table>')
    output=directory/'comparison.png'
    output.write_bytes(palette.encode(canvas[::-1]))
    buf=imbuf.load(str(output))
    fontdir=Path(bpy.utils.system_resource('DATAFILES',path='fonts') or '.')
    fontfile=next(iter(sorted(fontdir.glob('*CJK*'))),None)
    fid=blf.load(str(fontfile)) if fontfile else 0
    with blf.bind_imbuf(fid,buf):
        for x,y,text,size,centered in labels:
            blf.size(fid,size);blf.color(fid,.15,.11,.14,1)
            w,h=blf.dimensions(fid,text)
            blf.position(fid,x-w/2 if centered else x,height-y-h/2,0)
            blf.draw_buffer(fid,text)
    imbuf.write(buf,filepath=str(output))
    if fontfile:blf.unload(str(fontfile))
    (directory/'comparison.html').write_text(''.join(html),encoding='utf-8')


