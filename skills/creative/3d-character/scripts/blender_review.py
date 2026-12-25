"""Capture local modeling evidence from a saved Blend or the actual exported VRM 1.0."""
import argparse
import hashlib
import json
import math
import sys
from array import array
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_views import (
    DIRECTIONS, contact_sheet, detail_view, digest, matching_materials, material_mask, render_view, select_character, setup,
)


def save_json(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def output_folder(args):
    path = args.out.resolve()
    path.mkdir(parents=True, exist_ok=True)
    if any(path.iterdir()):
        raise ValueError("请为本次复核使用空的输出目录。")
    return path


def saved_blend():
    if not bpy.data.filepath:
        raise ValueError("请从已保存的 Blender 工程运行此命令。")
    return Path(bpy.data.filepath).resolve()


def surface(args, out):
    blend = saved_blend()
    scene = bpy.context.scene
    objects = select_character(scene, args.collection, args.object)
    isolated = set(args.isolate)
    mesh_scope = [obj for obj in objects if obj.type == "MESH" and obj.name in isolated]
    if isolated.difference(obj.name for obj in mesh_scope):
        raise ValueError("单件复看对象须是选定角色范围内的可见网格。")
    materials = matching_materials(mesh_scope, args.isolate_material)
    reference = args.reference.resolve()
    if not reference.is_file():
        raise ValueError("找不到用于此角度的实际分件参考图。")

    camera, lens = setup(scene, args.size)
    bpy.context.view_layer.material_override = None
    view = detail_view(args.direction, args.focus, args.scale)
    assembled, single = out / "assembled.png", out / "isolated.png"
    render_view(scene, camera, lens, view, assembled)
    for obj in objects:
        if obj.name not in isolated:
            obj.hide_render = True
        elif materials:
            selected = [material for material in obj.data.materials if material in materials]
            if selected:
                material_mask(obj, selected, keep=True)
            else:
                obj.hide_render = True
    render_view(scene, camera, lens, view, single)
    entry = {"part": args.part, "view": args.label or args.direction, "reference": str(reference),
             "isolated": str(single), "assembled": str(assembled)}
    save_json(out / "comparisons.json", [entry])
    save_json(out / "surface-review.json", {"blend": str(blend), "blend_sha256": digest(blend),
              "view": view, "objects": sorted(isolated), "materials": sorted(args.isolate_material),
              "reference_sha256": digest(reference),
              "evidence": entry})


def mesh_hashes(obj):
    mesh = obj.data

    def values(collection, field, code, width):
        buffer = array(code, [0]) * (len(collection) * width)
        collection.foreach_get(field, buffer)
        return buffer.tobytes()

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    topology = hashlib.sha256()
    for collection, field, width in ((mesh.edges, "vertices", 2), (mesh.loops, "vertex_index", 1),
                                     (mesh.polygons, "loop_total", 1)):
        topology.update(len(collection).to_bytes(8, "little"))
        topology.update(values(collection, field, "i", width))
    return {"positions": sha(values(mesh.vertices, "co", "f", 3)), "topology": topology.hexdigest(),
            "matrix_world": [list(row) for row in obj.matrix_world],
            "uv": [{"name": layer.name, "active_render": layer.active_render,
                    "values": sha(values(layer.uv, "vector", "f", 2))} for layer in mesh.uv_layers],
            "active_uv": mesh.uv_layers.active.name if mesh.uv_layers.active else None}


def selected_meshes(args):
    scene = bpy.context.scene
    candidates = scene.objects
    if args.collection:
        collection = bpy.data.collections.get(args.collection)
        candidates = () if collection is None else collection.all_objects
    return {obj.name: mesh_hashes(obj) for obj in candidates
            if obj.type == "MESH" and obj.name in scene.objects and (not args.object or obj.name in args.object)}


def compare_mesh(args, out):
    candidate_path, baseline_path = saved_blend(), args.baseline.resolve()
    if not baseline_path.is_file() or candidate_path == baseline_path:
        raise ValueError("请分别指定现用工程和复查基准工程。")
    candidate = selected_meshes(args)
    opened = bpy.ops.wm.open_mainfile(filepath=str(baseline_path), load_ui=False, use_scripts=False)
    if opened != {"FINISHED"} or saved_blend() != baseline_path:
        raise ValueError("Blender 未能打开指定的基准工程。")
    baseline = selected_meshes(args)
    if not (baseline or candidate):
        raise ValueError("两个工程都没有选中的网格。")
    added = sorted(candidate.keys() - baseline.keys())
    removed = sorted(baseline.keys() - candidate.keys())
    changed = {name: [key for key, value in baseline[name].items() if value != candidate[name][key]]
               for name in sorted(candidate.keys() & baseline.keys()) if candidate[name] != baseline[name]}
    missing = sorted(set(args.object or []) - candidate.keys() - baseline.keys())
    ok = not (added or removed or changed or missing)
    save_json(out / "mesh-comparison.json", {
        "ok": ok, "candidate": str(candidate_path), "candidate_sha256": digest(candidate_path),
        "baseline": str(baseline_path), "baseline_sha256": digest(baseline_path),
        "added": added, "removed": removed, "changed": changed, "missing_from_both": missing,
        "compared_meshes": sorted(candidate.keys() & baseline.keys()),
    })
    if not ok:
        raise ValueError("选定网格或 UV 有差异。请查看 mesh-comparison.json。")


def region_values(data):
    if data is None:
        return None
    if (not isinstance(data, list) or len(data) != 2 or any(not isinstance(point, list) or len(point) != 3
                                                          for point in data)):
        raise ValueError("bounds 使用 [最小坐标, 最大坐标]，每个坐标包含三个数。")
    if not all(math.isfinite(value) for point in data for value in point) or any(a >= b for a, b in zip(*data)):
        raise ValueError("bounds 各轴须为有限值，且最小值小于最大值。")
    return data


def face_midline(rig):
    bones = rig.data.vrm_addon_extension.vrm1.humanoid.human_bones

    def location(slot):
        bone = rig.data.bones.get(getattr(bones, slot).node.bone_name)
        return rig.matrix_world @ bone.head_local if bone else None

    for pair in ("eye", "upper_arm", "upper_leg"):
        left, right = location("left_" + pair), location("right_" + pair)
        if left is None or right is None or (left - right).length < 1e-6:
            continue
        center = (left + right) / 2 if pair == "eye" else location("head")
        if center is not None:
            return center, (left - right).normalized(), (left - right).length * 0.01, pair
    return None


def bound_shapes(scene, expression, region, areas, midline):
    shapes, records = [], []
    if expression is None:
        return shapes, records
    for bind in expression.morph_target_binds:
        name = bind.node.mesh_object_name
        obj = scene.objects.get(name)
        keys = obj.data.shape_keys if obj and obj.type == "MESH" else None
        key = keys.key_blocks.get(bind.index) if keys else None
        moved = outside = 0
        sides = {"left": 0, "right": 0}
        within = dict.fromkeys(areas, 0)
        minimum, maximum = [math.inf] * 3, [-math.inf] * 3
        if key and math.isfinite(bind.weight) and bind.weight > 0:
            shapes.append((key, bind.weight))
            for base, point in zip(key.relative_key.data, key.data):
                start = obj.matrix_world @ base.co
                end = obj.matrix_world @ base.co.lerp(point.co, bind.weight)
                if (end - start).length <= 1e-6:
                    continue
                moved += 1
                if midline:
                    center, direction, margin, _ = midline
                    lateral = (start - center).dot(direction)
                    if abs(lateral) > margin:
                        sides["left" if lateral > 0 else "right"] += 1
                for area, (low, high) in areas.items():
                    if all(a <= v <= b for a, v, b in zip(low, start, high)):
                        within[area] += 1
                for index, (a, b) in enumerate(zip(start, end)):
                    minimum[index] = min(minimum[index], a, b)
                    maximum[index] = max(maximum[index], a, b)
                if region and any(min(a, b) < lo or max(a, b) > hi
                                  for a, b, lo, hi in zip(start, end, *region)):
                    outside += 1
        records.append({"object": name, "shape_key": bind.index, "weight": bind.weight,
                        "moving_vertices": moved, "outside_bounds": outside, "regions": within,
                        "sides": sides if midline else None,
                        "motion_bounds": [minimum, maximum] if moved else None})
    return shapes, records


def expressions(args, out):
    model = args.vrm.resolve()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if not model.is_file() or not isinstance(spec, dict) or not spec:
        raise ValueError("请指定实际 VRM 和至少一项表情的复看设置。")
    if bpy.data.filepath:
        raise ValueError("请在新的 Blender 后台进程运行 expressions，直接回导指定 VRM。")
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    if bpy.ops.import_scene.vrm(filepath=str(model)) != {"FINISHED"}:
        raise ValueError("Blender 未成功回导指定 VRM。")
    scene = bpy.context.scene
    rigs = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    if len(rigs) != 1 or rigs[0].data.vrm_addon_extension.spec_version != "1.0":
        raise ValueError("此复看脚本适用于回导后含一套人形骨架的 VRM 1.0。")
    available = rigs[0].data.vrm_addon_extension.vrm1.expressions.all_name_to_expression_dict()
    midline = face_midline(rigs[0])
    keys = [key for obj in scene.objects if obj.type == "MESH" and obj.data.shape_keys
            for key in obj.data.shape_keys.key_blocks if key != obj.data.shape_keys.reference_key]
    camera, lens = setup(scene, args.size)
    bpy.context.view_layer.material_override = None
    bpy.context.view_layer.update()
    rows, report = [], {}
    for name, item in spec.items():
        levels = item.get("levels", [0, 0.5, 1])
        views = item.get("views", ["front"])
        region = region_values(item.get("bounds"))
        areas = item.get("required_regions", {})
        bilateral = item.get("bilateral", name == "blink")
        if not isinstance(areas, dict) or any(not label or not box for label, box in areas.items()) or type(bilateral) is not bool:
            raise ValueError(f"{name} 的 required_regions 应按部位填写坐标框，bilateral 应为布尔值。")
        areas = {label: region_values(box) for label, box in areas.items()}
        if (not levels or any(not 0 <= value <= 1 for value in levels)
                or not views or any(view not in DIRECTIONS for view in views)):
            raise ValueError(f"{name} 的等级须在 0 到 1 内，机位须为支持的方向。")
        expression = available.get(name)
        shapes, records = bound_shapes(scene, expression, region, areas, midline if bilateral else None)
        problems = []
        if not records:
            problems.append("没有可检查的形态绑定。")
        for record in records:
            if not record["moving_vertices"]:
                problems.append(f"{record['object']} / {record['shape_key']} 没有可测位移。")
            if record["outside_bounds"]:
                problems.append(f"{record['object']} / {record['shape_key']} 有顶点移出约定范围。")
        totals = {label: sum(r["regions"][label] for r in records) for label in areas}
        for label, count in totals.items():
            if not count:
                problems.append(f"{label} 范围内没有顶点移动。")
        sides = None
        if bilateral:
            if midline is None:
                problems.append("无法确定左右中线。请用实际眼区指定 required_regions 并关闭 bilateral。")
            else:
                sides = {side: sum(r["sides"][side] for r in records) for side in ("left", "right")}
                if not all(sides.values()):
                    problems.append("双侧表情缺少一侧的实际位移。")
        ok = not problems
        checks = {"ok": ok, "binary": bool(expression and expression.is_binary), "bindings": records,
                  "expected_bounds": region, "bounds_checked": region is not None,
                  "required_regions": areas, "moving_in_regions": totals, "bilateral_requested": bilateral,
                  "midline_source": midline[3] if bilateral and midline else None, "moving_by_side": sides,
                  "problems": problems, "frames": []}
        report[name] = checks
        if not shapes:
            continue
        for direction in views:
            row = []
            view = detail_view(direction, args.focus, args.scale)
            for index, level in enumerate(levels, 1):
                for key in keys:
                    key.value = 0
                value = float(level >= 0.5) if expression.is_binary else level
                for key, weight in shapes:
                    key.value += weight * value
                bpy.context.view_layer.update()
                path = out / f"expression-{len(rows) + 1:02d}-{index:02d}.png"
                render_view(scene, camera, lens, view, path)
                row.append(path)
                checks["frames"].append({"view": direction, "level": level, "image": str(path), "row": len(rows) + 1})
            rows.append(row)
    if rows:
        contact_sheet(rows, out / "expressions.png")
    ok = all(row["ok"] for row in report.values())
    save_json(out / "expression-review.json", {"ok": ok, "vrm": str(model), "vrm_sha256": digest(model),
              "camera_focus": args.focus, "camera_scale": args.scale, "expressions": report})
    if not ok:
        raise ValueError("表情绑定、位移或部位检查存在差异。请查看 expression-review.json。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    surface_parser = commands.add_parser("surface", help="拍摄同机位单件贴图和回装对照")
    compare_parser = commands.add_parser("compare-mesh", help="比较两份工程的网格、世界变换与 UV")
    expression_parser = commands.add_parser("expressions", help="回导 VRM 1.0，检查表情形态并渲染分档")
    for command, handler in ((surface_parser, surface), (compare_parser, compare_mesh), (expression_parser, expressions)):
        command.set_defaults(handler=handler)
        command.add_argument("--out", type=Path, required=True)
    for command in (surface_parser, compare_parser):
        scope = command.add_mutually_exclusive_group()
        scope.add_argument("--collection")
        scope.add_argument("--object", action="append")
    for command in (surface_parser, expression_parser):
        command.add_argument("--focus", type=float, nargs=3, required=True, metavar=("X", "Y", "Z"))
        command.add_argument("--scale", type=float, required=True, help="正交视图宽度，使用 Blender 单位")
        command.add_argument("--size", type=int, default=512)
    surface_parser.add_argument("--isolate", action="append", required=True, help="单件复看的网格对象，可以多次指定")
    surface_parser.add_argument("--isolate-material", action="append", default=[], help="单件图只显示的材质，可以多次指定")
    surface_parser.add_argument("--part", required=True, help="用于登记的部位名称")
    surface_parser.add_argument("--label", help="用于登记的机位名称")
    surface_parser.add_argument("--direction", choices=DIRECTIONS, default="front")
    surface_parser.add_argument("--reference", type=Path, required=True)
    compare_parser.add_argument("--baseline", type=Path, required=True)
    expression_parser.add_argument("--vrm", type=Path, required=True)
    expression_parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if hasattr(args, "focus") and (not all(map(math.isfinite, (*args.focus, args.scale)))
                                  or args.scale <= 0 or not 256 <= args.size <= 2048):
        parser.error("请使用有限的取景坐标、正数宽度和 256 至 2048 像素的尺寸。")
    args.handler(args, output_folder(args))


if __name__ == "__main__":
    main()
