"""Render fixed review cameras and export the same assembly for local review."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from uuid import uuid4

import bpy
from mathutils import Vector

RIG = "orthographic-v1"
PREVIEW_NAME = "assembly.glb"
CAMERAS = {
    "front": ((0, -3, 0.5), (0, 0, 0.5), 1.23),
    "left": ((3, 0, 0.5), (0, 0, 0.5), 1.23),
    "back": ((0, 3, 0.5), (0, 0, 0.5), 1.23),
    "right": ((-3, 0, 0.5), (0, 0, 0.5), 1.23),
    "seam": ((1.1, -2.5, 1.04), (0, 0, 0.82), 0.40),
}
DIRECTIONS = {name: tuple(a - b for a, b in zip(position, target))
              for name, (position, target, _) in CAMERAS.items() if name != "seam"}
DIRECTIONS["oblique"] = (1.1, -2.5, 0.32)
RENDERABLE = {"MESH", "CURVE", "CURVES", "SURFACE", "META", "FONT", "POINTCLOUD", "VOLUME", "GREASEPENCIL"}


def aim(obj, position, target):
    obj.location = position
    obj.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()


def select_character(scene, collection_name, object_names):
    if collection_name:
        collection = bpy.data.collections.get(collection_name)
        if collection is None:
            raise ValueError(f"找不到角色集合 {collection_name}。")
        requested = set(collection.all_objects)
    elif object_names:
        missing = set(object_names).difference(scene.objects.keys())
        if missing:
            raise ValueError("当前场景找不到角色对象 " + "、".join(sorted(missing)))
        requested = {scene.objects[name] for name in object_names}
    else:
        requested = set(scene.objects)
    visible = [obj for obj in scene.objects if obj in requested and obj.type in RENDERABLE
               and not obj.hide_render and obj.visible_get()]
    keep = set(visible)
    for obj in scene.objects:
        if obj.type in RENDERABLE and obj not in keep:
            obj.hide_render = True
    return visible


def bounds(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for model in objects:
        if model.type == "MESH":
            evaluated = model.evaluated_get(depsgraph)
            points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
    if not points:
        raise ValueError("工程中未找到可见的网格对象。")
    return tuple(min(p[i] for p in points) for i in range(3)), tuple(max(p[i] for p in points) for i in range(3))


def fit_frame(low, high, height, origin):
    measured = high[2] - low[2]
    if not math.isfinite(measured) or measured <= 0:
        raise ValueError("选定角色没有可测量的高度。")
    # Keep the established framing for normalized projects.
    centered = all(abs(a + b) / 2 <= 0.12 for a, b in zip(low[:2], high[:2]))
    legacy = centered and abs(low[2]) <= 0.12 and 0.70 <= high[2] <= 1.17
    scale = height or (1.0 if legacy else measured)
    center = origin or ((0, 0, 0) if legacy else ((low[0]+high[0])/2, (low[1]+high[1])/2, low[2]))
    return scale, tuple(center)


def scaled_point(point, scale, origin):
    return tuple(x * scale + c for x, c in zip(point, origin))


def capture_settings(cameras, neck, objects, size, images):
    names = sorted(obj.name for obj in objects)
    result = {}
    for name, path in images.items():
        if name == "seam" and neck:
            panels = list(neck["views"].values())
            scope = [names, neck["hidden_objects"], neck["hidden_materials"], neck["wire_objects"]]
        else:
            panels, scope = [cameras[name]], [names]
        result[name] = {"panels": panels, "tile_size": size,
                        "scope_sha256": hashlib.sha256(json.dumps(scope, ensure_ascii=False,
                            separators=(",", ":")).encode()).hexdigest(), "image_sha256": digest(Path(path))}
    return result


def export_assembly(path, objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    window = bpy.context.window
    source_scene, source_layer = window.scene, window.view_layer
    scene = bpy.data.scenes.new("Workbench Assembly Preview")
    prepared, originals, copies, meshes, recorded = [], [], [], [], []
    try:
        for obj in objects:
            if obj.type != "MESH":
                continue
            evaluated = obj.evaluated_get(depsgraph)
            mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
            meshes.append(mesh)
            world = evaluated.matrix_world.copy()
            mesh.transform(world)
            if world.is_negative:
                mesh.flip_normals()
            mesh.update()
            mesh.calc_loop_triangles()
            if not mesh.loop_triangles:
                continue
            prepared.append((obj, mesh))
        if not prepared:
            raise ValueError("角色范围内没有可导出的三角网格。")
        for obj, mesh in prepared:
            name = obj.name
            recorded.append({"name": name, "triangles": len(mesh.loop_triangles),
                             "bounds_blender": [[op(v.co[i] for v in mesh.vertices) for i in range(3)]
                                                for op in (min, max)]})
            originals.append((obj, name))
            obj.name = "_workbench_" + uuid4().hex
            copy = bpy.data.objects.new(name, mesh)
            copies.append(copy)
            scene.collection.objects.link(copy)
        window.scene = scene
        done = bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_active_scene=True,
                                         export_yup=True, export_cameras=False, export_lights=False,
                                         export_skins=False, export_morph=False, export_animations=False)
        if done != {"FINISHED"} or not path.is_file():
            raise ValueError("Blender 没有写出可用的整身 GLB。")
        return recorded
    finally:
        window.scene = source_scene
        window.view_layer = source_layer
        for copy in copies:
            bpy.data.objects.remove(copy, do_unlink=True)
        for obj, name in originals:
            obj.name = name
        for mesh in meshes:
            bpy.data.meshes.remove(mesh)
        bpy.data.scenes.remove(scene)


def setup(scene, size, scale=1.0, origin=(0, 0, 0)):
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    for layer in scene.view_layers:
        layer.use = layer == bpy.context.view_layer
    for marker in scene.timeline_markers:
        marker.camera = None
    gray = bpy.data.materials.new("Workbench Review Clay")
    gray.diffuse_color = (0.58, 0.57, 0.64, 1)
    gray.use_nodes = True
    gray.node_tree.nodes.clear()
    diffuse = gray.node_tree.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs[0].default_value = gray.diffuse_color
    output = gray.node_tree.nodes.new("ShaderNodeOutputMaterial")
    gray.node_tree.links.new(diffuse.outputs[0], output.inputs[0])
    bpy.context.view_layer.material_override = gray
    scene.world = bpy.data.worlds.new("Workbench Review World")
    scene.world.use_nodes = True
    world = scene.world.node_tree
    world.nodes.clear()
    background = world.nodes.new("ShaderNodeBackground")
    background.inputs[0].default_value = (0.18, 0.19, 0.25, 1)
    background.inputs[1].default_value = 0.70
    output = world.nodes.new("ShaderNodeOutputWorld")
    world.links.new(background.outputs[0], output.inputs[0])
    for index, (position, power, light_size) in enumerate((
        ((-2.0, -1.8, 2.6), 105, 2.1),
        ((1.8, -1.25, 1.35), 65, 2.0),
        ((1.5, 2.2, 2.3), 145, 2.2),
    )):
        light = bpy.data.lights.new(f"Workbench Review Light {index}", "AREA")
        light.energy, light.size = power * scale**2, light_size * scale
        obj = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(obj)
        aim(obj, scaled_point(position, scale, origin), scaled_point((0, 0, 0.5), scale, origin))
    camera_data = bpy.data.cameras.new("Workbench Review Camera")
    camera_data.type = "ORTHO"
    camera_data.clip_start, camera_data.clip_end = min(0.01, scale / 100), max(100, scale * 10)
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    # Blender can write stamp fields into PNG metadata even with the visual stamp off.
    for prop in scene.render.bl_rna.properties:
        if prop.identifier.startswith("use_stamp") and prop.type == "BOOLEAN":
            setattr(scene.render, prop.identifier, False)
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.film_transparent = True
    scene.render.use_border = False
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    return camera, camera_data


def render_view(scene, camera, lens, view, path):
    position, target, scale = view
    aim(camera, position, target)
    lens.ortho_scale = scale
    scene.render.filepath = str(path)
    result = bpy.ops.render.render(write_still=True)
    if result != {"FINISHED"} or not path.is_file():
        raise RuntimeError(f"Blender 未写出 {path.name}。")


def detail_view(direction, focus, scale):
    return tuple(Vector(focus) + Vector(DIRECTIONS[direction])), tuple(focus), scale


def contact_sheet(rows, path):
    """Place same-size renders in a grid, in reading order."""
    import numpy as np

    first = bpy.data.images.load(str(rows[0][0]), check_existing=False)
    width, height = first.size
    bpy.data.images.remove(first)
    gap = 6
    sheet_width = max(map(len, rows)) * (width + gap) - gap
    sheet_height = len(rows) * (height + gap) - gap
    canvas = np.ones((sheet_height, sheet_width, 4), dtype=np.float32)
    for row_index, row in enumerate(rows):
        bottom = sheet_height - height - row_index * (height + gap)
        for column, source in enumerate(row):
            source_image = bpy.data.images.load(str(source), check_existing=False)
            try:
                pixels = np.empty((height, width, 4), dtype=np.float32)
                source_image.pixels.foreach_get(pixels.ravel())
                left = column * (width + gap)
                canvas[bottom:bottom + height, left:left + width] = pixels
            finally:
                bpy.data.images.remove(source_image)
    sheet = bpy.data.images.new("Workbench Evidence", width=sheet_width, height=sheet_height, alpha=True)
    try:
        sheet.pixels.foreach_set(canvas.ravel())
        sheet.filepath_raw = str(path)
        sheet.file_format = "PNG"
        sheet.save()
    finally:
        bpy.data.images.remove(sheet)


def material_mask(obj, materials, *, keep):
    """Hide material-selected faces for evidence without rewriting the source mesh."""
    group = bpy.data.node_groups.new("Workbench Review Mask", "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        group.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    inlet = group.nodes.new("NodeGroupInput")
    outlet = group.nodes.new("NodeGroupOutput")
    delete = group.nodes.new("GeometryNodeDeleteGeometry")
    delete.domain = "FACE"
    selection = None
    for material in materials:
        node = group.nodes.new("GeometryNodeMaterialSelection")
        node.inputs["Material"].default_value = material
        if selection is None:
            selection = node.outputs["Selection"]
        else:
            join = group.nodes.new("FunctionNodeBooleanMath")
            join.operation = "OR"
            group.links.new(selection, join.inputs[0])
            group.links.new(node.outputs["Selection"], join.inputs[1])
            selection = join.outputs[0]
    if keep:
        invert = group.nodes.new("FunctionNodeBooleanMath")
        invert.operation = "NOT"
        group.links.new(selection, invert.inputs[0])
        selection = invert.outputs[0]
    group.links.new(selection, delete.inputs["Selection"])
    group.links.new(inlet.outputs["Geometry"], delete.inputs["Geometry"])
    group.links.new(delete.outputs["Geometry"], outlet.inputs["Geometry"])
    modifier = obj.modifiers.new(group.name, "NODES")
    modifier.node_group = group
    return modifier


def matching_materials(objects, names):
    found = {material.name: material for obj in objects for material in obj.data.materials
             if material and material.name in names}
    if set(names).difference(found):
        raise ValueError("找不到选定网格的材质 " + "、".join(sorted(set(names).difference(found))))
    return set(found.values())


def render_neck(scene, camera, lens, objects, args, out):
    layer = bpy.context.view_layer
    gray = layer.material_override
    hidden = set(args.hide_for_neck)
    mesh_scope = [obj for obj in objects if obj.type == "MESH" and obj.name not in hidden]
    wire_names = set(args.neck_wire) or {obj.name for obj in mesh_scope}
    if hidden.difference(obj.name for obj in objects) or not wire_names or wire_names.difference(obj.name for obj in mesh_scope):
        raise ValueError("头颈隐藏对象与描线网格须在当前角色范围内，且至少保留一个网格用于线框。")

    materials = matching_materials(mesh_scope, args.hide_material_for_neck)
    front = detail_view("front", args.neck_focus, args.neck_scale)
    side = detail_view(args.neck_side, args.neck_focus, args.neck_scale)
    paths = [out / f"neck-{key}.png" for key in ("front", "side", "wire")]
    wire = bpy.data.materials.new("Workbench Review Edges")
    wire.diffuse_color = (0.045, 0.040, 0.053, 1)
    copies, masks = [], []
    try:
        for obj in objects:
            obj.hide_render = obj.name in hidden
        for obj in mesh_scope:
            selected = [material for material in obj.data.materials if material in materials]
            if selected:
                masks.append((obj, material_mask(obj, selected, keep=False)))
        render_view(scene, camera, lens, front, paths[0])
        render_view(scene, camera, lens, side, paths[1])
        layer.material_override = None
        depsgraph = bpy.context.evaluated_depsgraph_get()
        for obj in mesh_scope:
            if obj.name not in wire_names:
                continue
            evaluated = obj.evaluated_get(depsgraph)
            data = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
            world = evaluated.matrix_world
            data.transform(world)
            if world.is_negative:
                data.flip_normals()
            copy = bpy.data.objects.new("Workbench Review Mesh", data)
            copies.append(copy)
            copy.data.materials.clear()
            copy.data.materials.append(gray)
            copy.data.materials.append(wire)
            for face in copy.data.polygons:
                face.material_index = 0
            edges = copy.modifiers.new("Workbench Review Edges", "WIREFRAME")
            edges.thickness = args.neck_scale / 390
            edges.offset = 1
            edges.use_even_offset = False
            edges.use_replace = False
            edges.use_boundary = True
            edges.material_offset = 1
        for obj in objects:
            obj.hide_render = True
        for copy in copies:
            scene.collection.objects.link(copy)
        render_view(scene, camera, lens, side, paths[2])
    finally:
        for copy in copies:
            data = copy.data
            bpy.data.objects.remove(copy, do_unlink=True)
            bpy.data.meshes.remove(data)
        for obj, modifier in masks:
            group = modifier.node_group
            obj.modifiers.remove(modifier)
            bpy.data.node_groups.remove(group)
        for obj in objects:
            obj.hide_render = False
        layer.material_override = gray
    contact_sheet([paths], out / "seam.png")
    return {"views": {str(path): view for path, view in zip(paths, (front, side, side))},
            "hidden_objects": sorted(hidden), "hidden_materials": sorted(args.hide_material_for_neck),
            "wire_objects": sorted(wire_names)}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description="从 Blender 试装工程渲染固定机位图，并为回传导出整身预览")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", type=int, default=640)
    parser.add_argument("--task", type=Path, help="当前出模任务 JSON，生成整身 GLB 和 fit.json")
    parser.add_argument("--notes", help="本次试装对比例及接缝的实际观察")
    parser.add_argument("--reference-height", type=float, help="整身取景所用的参考身高，单位与工程相同")
    parser.add_argument("--reference-origin", type=float, nargs=3, metavar=("X", "Y", "Z"), help="锁定整身取景的脚底中心")
    parser.add_argument("--neck-focus", type=float, nargs=3, metavar=("X", "Y", "Z"), help="头颈接边的世界坐标，将正面、侧面和侧面布线合成头颈图")
    parser.add_argument("--neck-scale", type=float, default=0.32, help="头颈近景的正交宽度")
    parser.add_argument("--neck-side", choices=("left", "right"), default="right")
    parser.add_argument("--hide-for-neck", action="append", default=[], help="只在头颈近景隐藏的对象，可以多次指定")
    parser.add_argument("--hide-material-for-neck", action="append", default=[], help="同一网格上只在头颈近景隐藏的材质，可以多次指定")
    parser.add_argument("--neck-wire", action="append", default=[], help="在头颈布线图展示的网格，可以多次指定")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--collection", help="参与渲染的角色集合名称")
    scope.add_argument("--object", action="append", help="参与渲染的角色对象名称，可多次指定")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not 256 <= args.size <= 2048:
        parser.error("--size 必须在 256 至 2048 之间")
    if ((args.reference_height is not None and (not math.isfinite(args.reference_height) or args.reference_height <= 0))
            or (args.reference_origin and not all(map(math.isfinite, args.reference_origin)))):
        parser.error("整身参考高度须为有限正数，取景原点须为有限坐标。")
    if args.task and not args.notes:
        parser.error("生成可回传清单时请同时填写 --notes")
    if args.neck_focus and (not all(map(math.isfinite, (*args.neck_focus, args.neck_scale))) or args.neck_scale <= 0):
        parser.error("头颈取景须使用有限的坐标与大于 0 的宽度")
    if (args.hide_for_neck or args.hide_material_for_neck or args.neck_wire) and not args.neck_focus:
        parser.error("使用头颈近景参数时请提供 --neck-focus")
    task = json.loads(args.task.read_text(encoding="utf-8")) if args.task else None
    if task is not None and (task.get("kind") != "mesh" or task.get("rig") != RIG or
                            {part["id"] for part in task["parts"]} != set(task["meshes"])):
        parser.error("任务须为已登记全部所需网格的当前出模任务")
    if not bpy.data.filepath:
        parser.error("请先打开保存的 Blender 试装工程")
    blend = Path(bpy.data.filepath).resolve()
    scene = bpy.context.scene
    try:
        objects = select_character(scene, args.collection, args.object)
        if task is not None and not (args.collection or args.object) and len(objects) > 1:
            raise ValueError("场景有多个可见对象。请用 --collection 或多个 --object 指明整身角色范围。")
        low, high = bounds(objects)
        height, origin = fit_frame(low, high, args.reference_height, args.reference_origin)
    except ValueError as problem:
        parser.error(str(problem))
    print(f"试装世界 Z 轴范围 {low[2]:.4f} 至 {high[2]:.4f}，取景参考身高 {height:.4f}")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    output_names = [*(f"{name}.png" for name in CAMERAS), "views.json", "fit.json", PREVIEW_NAME]
    if args.neck_focus:
        output_names += ["neck-front.png", "neck-side.png", "neck-wire.png"]
    if any((out / filename).exists() for filename in output_names):
        parser.error("请使用新的输出目录，保留旧版复看文件")
    preview = out / PREVIEW_NAME
    if task is not None:
        try:
            preview_objects = export_assembly(preview, objects)
        except (ValueError, RuntimeError) as problem:
            parser.error(f"整身预览导出失败。{problem}")
    camera, lens = setup(scene, args.size, height, origin)
    views = {name: str(out / f"{name}.png") for name in CAMERAS}
    cameras = {key: (scaled_point(pos, height, origin), scaled_point(target, height, origin), width * height)
               for key, (pos, target, width) in CAMERAS.items()}
    neck = None
    if args.neck_focus:
        del cameras["seam"]
        try:
            neck = render_neck(scene, camera, lens, objects, args, out)
        except ValueError as problem:
            parser.error(str(problem))
    for name, view in cameras.items():
        render_view(scene, camera, lens, view, Path(views[name]))
    captures = capture_settings(cameras, neck, objects, args.size, views)
    receipt = {"rig": RIG, "blend": str(blend), "blend_sha256": digest(blend), "views": views, "captures": captures,
               "view_sha256": {name: record["image_sha256"] for name, record in captures.items()},
               "reference_height": height, "reference_origin": origin, "cameras": cameras,
               "z_range": [low[2], high[2]], "rendered_objects": [obj.name for obj in objects]}
    if neck:
        receipt["neck"] = neck
    if task is not None:
        receipt.update(preview_model=str(preview), preview_sha256=digest(preview), preview_objects=preview_objects)
        fit = {"rig": RIG, "blend": str(blend), "views": views, "captures": captures, "notes": args.notes, "preview_model": str(preview),
               "meshes": {name: asset["id"] for name, asset in task["meshes"].items()}}
        (out / "fit.json").write_text(json.dumps(fit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "views.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
