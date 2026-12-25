bl_info = {
    "name": "服装材质 · 裤袜 / Knit Legwear", "author": "VRM Model Project", "version": (1,2,1),
    "blender": (4,2,0), "location": "3D View > Sidebar > 服装材质", "category": "Material",
    "description": "Fit black or white MToon hosiery and independently set coverage and sheen",
}

import json
import bpy
from bpy.props import BoolProperty,EnumProperty,FloatProperty,FloatVectorProperty,IntProperty,PointerProperty,StringProperty
from bpy.app.handlers import persistent
from . import core,palette


# Blender stores enum numbers in .blend files, including unapplied panel edits.
_V1_DENIER_IDS = {60: 0, 40: 1, 20: 2}
_DENIER_ITEMS = [
    (str(d), f"{d}D", "", 'NONE', _V1_DENIER_IDS.get(d, d))
    for d in palette.DENIERS
]


def apply_color_defaults(settings, _context):
    for key, value in palette.LAYER_DEFAULTS[settings.color].items():
        setattr(settings, key, value)


class HosierySide(bpy.types.PropertyGroup):
    obj: PointerProperty(name="袜面网格",type=bpy.types.Object,poll=lambda self,obj:obj.type=="MESH")
    slot: IntProperty(name="材质槽",min=0,default=0)
    scope: EnumProperty(name="面范围",items=[("slot","整个材质槽",""),("positive_x","世界 X 正半边",""),
        ("negative_x","世界 X 负半边",""),("selected","已绑定的面选区","")])
    faces: StringProperty(options={'HIDDEN'})
    center_x: FloatProperty(name="左右分界 X",default=0.)
    color: EnumProperty(name="纱色",items=[("black","深色",""),("white","浅色","")],
                        update=apply_color_defaults)
    denier: EnumProperty(name="视觉厚薄", description="10D 至 150D，每档 10D",
                        items=_DENIER_ITEMS, default="40")
    finish: EnumProperty(name="光泽",items=[("oil","亮光",""),("soft","柔光",""),("matte","哑光","")])
    zone_detail: FloatProperty(name="分区层次", description="调整袜口、膝头、膝窝和靴口的织物覆盖度差异",
                               min=0, max=1, subtype='FACTOR', default=palette.LAYER_DEFAULTS["black"]["zone_detail"])
    grazing_cover: FloatProperty(name="侧向覆盖", description="斜侧观察时，轮廓颜色向纱色过渡的强度",
                                  min=0, max=1, subtype='FACTOR', default=palette.LAYER_DEFAULTS["black"]["grazing_cover"])
    skin: FloatVectorProperty(name="基础肤色",subtype="COLOR",size=3,min=0,max=1,default=tuple(palette.linear(palette.SKINS['black'])))
    mapping: EnumProperty(name="贴图适配",items=[("fit","按现有 UV 烘焙","适配新角色的袜面与原有 UV"),
        ("strip","已标定筒形 UV","U 环绕一周，正面 U=0.5，V 由靴口向袜口递增")])
    resolution: EnumProperty(name="烘焙尺寸",items=[(str(i),str(i),"") for i in (512,1024,2048,4096)],default='1024')
    front_angle: FloatProperty(name="正面偏转（度）",default=0.,min=-360,max=360)


def props(scene,side):
    return getattr(scene,'hosiery_'+side.lower())


def load_controls(scene):
    raw=scene.get(core.PROFILE_KEY)
    if not raw:return
    for side,r in json.loads(raw).get("sides",{}).items():
        s=props(scene,side);obj=scene.objects.get(r["object"])
        if not obj:continue
        s.obj=obj;s.slot=next((i for i,m in enumerate(obj.material_slots) if m.name==r['slot']),s.slot)
        s.scope="slot";s.faces="";s.color=r['color'];s.denier=str(r['denier']);s.finish=r['finish']
        for key in palette.LAYER_DEFAULTS[r["color"]]:
            setattr(s, key, r.get(key, 0.0))
        s.skin=tuple(palette.linear(r['skin']));s.mapping=r['mapping'];s.front_angle=r.get('front_angle',0.)
        s.resolution=str(r.get('resolution',1024))


@persistent
def on_load(_):
    for scene in bpy.data.scenes:load_controls(scene)

def after_enable():
    on_load(None)


class HOSIERY_OT_step_denier(bpy.types.Operator):
    bl_idname = "hosiery.step_denier"
    bl_label = "调节裤袜厚薄"
    bl_description = "将这条腿的厚薄调一档，每档 10D"
    bl_options = {'UNDO'}
    side: EnumProperty(items=[("R", "角色右腿", ""), ("L", "角色左腿", "")])
    increase: BoolProperty()

    def execute(self, context):
        settings = props(context.scene, self.side)
        step = palette.DENIER_STEP if self.increase else -palette.DENIER_STEP
        target = int(settings.denier) + step
        if target not in palette.DENIERS:
            return {'CANCELLED'}
        settings.denier = str(target)
        return {'FINISHED'}


class HOSIERY_OT_bind(bpy.types.Operator):
    bl_idname="hosiery.bind";bl_label="绑定活动袜面";bl_options={'UNDO'}
    side: StringProperty()
    def execute(self,context):
        obj=context.active_object
        if not obj or obj.type!='MESH' or not obj.active_material:
            self.report({'ERROR'},"请选中袜面网格并激活对应材质槽");return {'CANCELLED'}
        ids=None
        if obj.mode=='EDIT':
            obj.update_from_editmode()
            ids=[p.index for p in obj.data.polygons if p.select]
            if not ids or any(obj.data.polygons[i].material_index!=obj.active_material_index for i in ids):
                self.report({'ERROR'},"请在同一个袜面材质槽内选面");return {'CANCELLED'}
        s=props(context.scene,self.side);s.obj=obj;s.slot=obj.active_material_index
        s.scope='selected' if ids is not None else 'slot';s.faces=json.dumps(ids) if ids is not None else ''
        self.report({'INFO'},f"已绑定 {obj.name} 的 {len(ids) if ids else '当前材质槽'}");return {'FINISHED'}


class HOSIERY_OT_skin(bpy.types.Operator):
    bl_idname="hosiery.sample_skin";bl_label="选面取色";bl_options={'UNDO'}
    side: StringProperty()
    def execute(self,context):
        obj=context.active_object
        try:
            if not obj or obj.type!='MESH' or obj.mode!='EDIT':raise ValueError("请在编辑模式选中用于取样的皮肤网格面")
            obj.update_from_editmode()
            value=core.source_color(obj,[p.index for p in obj.data.polygons if p.select])
            props(context.scene,self.side).skin=tuple(palette.linear(value))
            self.report({'INFO'},"已取样 #" + bytes(value).hex().upper());return {'FINISHED'}
        except (ValueError,KeyError,RuntimeError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}


class HOSIERY_OT_apply(bpy.types.Operator):
    bl_idname="hosiery.apply";bl_label="应用裤袜材质";bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        data={}
        try:
            for side in ('R','L'):
                s=props(context.scene,side)
                if not s.obj:continue
                r=dict(object=s.obj.name,slot=s.slot,scope=s.scope,color=s.color,denier=int(s.denier),finish=s.finish,
                       skin=list(map(int,palette.srgb(s.skin[:]))),mapping=s.mapping,center_x=s.center_x,
                       front_angle=s.front_angle,resolution=int(s.resolution),
                       zone_detail=s.zone_detail,grazing_cover=s.grazing_cover)
                if s.scope=='selected':
                    if not s.faces:raise ValueError("请先绑定所选袜面")
                    r['faces']=json.loads(s.faces)
                saved=json.loads(context.scene.get(core.PROFILE_KEY,'{}')).get('sides',{}).get(side,{})
                if saved.get('object')==r['object'] and 'knee_z' in saved:r['knee_z']=saved['knee_z']
                data[side]=r
            result=core.apply({'sides':data});load_controls(context.scene)
            self.report({'INFO'},"已应用 "+"、".join(f"{x['color']} {x['denier']}D" for x in result.values()))
            return {'FINISHED'}
        except (ValueError,KeyError,RuntimeError,OSError) as e:
            self.report({'ERROR'},str(e));return {'CANCELLED'}


class HOSIERY_PT_panel(bpy.types.Panel):
    bl_label="裤袜材质";bl_idname="HOSIERY_PT_material";bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='服装材质'
    def draw(self,context):
        layout=self.layout
        for side,label in [('R','角色右腿'),('L','角色左腿')]:
            s=props(context.scene,side)
            box=layout.box();row=box.row();row.label(text=label)
            row.operator("hosiery.bind",text="绑定活动袜面").side=side
            box.prop(s,'obj')
            if not s.obj:continue
            row=box.row(align=True);row.prop(s,'slot');row.prop(s,'scope',text='')
            if s.scope in ('positive_x','negative_x'):box.prop(s,'center_x')
            row=box.row(align=True);row.prop(s,'color',text='');row.prop(s,'finish',text='')
            row=box.row(align=True)
            minus=row.row(align=True)
            minus.enabled=int(s.denier)>palette.DENIERS[0]
            thinner=minus.operator("hosiery.step_denier",text="",icon='REMOVE')
            thinner.side=side
            thinner.increase=False
            row.prop(s,'denier',text="厚薄")
            plus=row.row(align=True)
            plus.enabled=int(s.denier)<palette.DENIERS[-1]
            thicker=plus.operator("hosiery.step_denier",text="",icon='ADD')
            thicker.side=side
            thicker.increase=True
            box.prop(s,"zone_detail",slider=True)
            box.prop(s,"grazing_cover",slider=True)
            row=box.row(align=True);row.prop(s,'skin',text='基础肤色');row.operator("hosiery.sample_skin",text='选面取色').side=side
            box.prop(s,'mapping')
            if s.mapping=='fit':
                row=box.row(align=True);row.prop(s,'resolution',text='尺寸');row.prop(s,'front_angle',text='朝向')
        layout.operator('hosiery.apply',icon='MATERIAL')


classes=(HosierySide,HOSIERY_OT_step_denier,HOSIERY_OT_bind,HOSIERY_OT_skin,HOSIERY_OT_apply,HOSIERY_PT_panel)
def register():
    for cls in classes:bpy.utils.register_class(cls)
    for side in ('r','l'):setattr(bpy.types.Scene,'hosiery_'+side,PointerProperty(type=HosierySide))
    bpy.app.handlers.load_post.append(on_load)
    if hasattr(bpy.data,'scenes'):
        on_load(None)
    else:
        # Standard add-on activation runs under Blender's restricted data
        # context. Populate the already-open scene once activation finishes.
        bpy.app.timers.register(after_enable,first_interval=.1)


def unregister():
    if on_load in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(on_load)
    if bpy.app.timers.is_registered(after_enable):bpy.app.timers.unregister(after_enable)
    for side in ('r','l'):delattr(bpy.types.Scene,'hosiery_'+side)
    for cls in reversed(classes):bpy.utils.unregister_class(cls)
