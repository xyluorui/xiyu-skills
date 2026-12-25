# Blender 5.x 环境探针、API 适配与工程纪律

在正式编写任何建模/渲染代码前，先完成环境探测与脚本架构分层，避免写到一半因版本 API 变更、Python 依赖冲突或长耗时超时而返工。

---

## 1. 写码前 3 秒环境探针

在 Windows PowerShell（或任意终端）运行一次探针，一次性确认目标 Blender 版本、可用渲染引擎与算力设备、着色器输入插槽以及合成器 API：

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-expr "import bpy; s=bpy.context.scene; m=bpy.data.materials.new('t'); m.use_nodes=True; bsdf=m.node_tree.nodes.get('Principled BSDF'); print('BSDF:', [i.name for i in bsdf.inputs]); s.render.engine='CYCLES'; print('DEVICES:', [(d.name, d.type) for d in bpy.context.preferences.addons['cycles'].preferences.devices]); print('COMP:', hasattr(s, 'compositing_node_group'))"
```

### Blender 5.3 关键 API 变更速查
- **合成器已从旧版 `scene.node_tree` 迁移至节点组**：
  - 创建 `CompositorNodeTree` 节点组，通过 `ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")` 声明输出端口，绑定至 `scene.compositing_node_group = ng`，输出节点改用 `NodeGroupOutput`。
  - 泛光节点 `CompositorNodeGlare` 移除了旧属性 `glare.glare_type`，改为输入插槽驱动：`glare.inputs["Type"].default_value = 'Fog Glow'`（以及 `'Quality'`、`'Threshold'`、`'Strength'`、`'Size'`）。
- **色彩管理**：`scene.view_settings.view_transform = 'AgX'`、`look = 'AgX - Medium High Contrast'`、`scene.view_settings.exposure = -0.15`（直接驱动 view_settings，不要使用 `CompositorNodeExposure`）。
- **Cycles CPU 降噪**：核显/无独显环境下启用 `scene.cycles.device = 'CPU'`、`use_denoising = True`、`denoiser = 'OPENIMAGEDENOISE'`、`use_adaptive_sampling = True`、`adaptive_threshold = 0.018`。
- **平滑着色与法线**：Blender 5.x 建议直接遍历 `mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))` 并调用 `mesh.update()`，兼顾速度与跨版本稳定性。

---

## 2. 无头环境解耦与防超时纪律

1. **非 Blender 依赖必须解耦在 `import bpy` 之前**：
   - Blender 内置 Python 默认不含 Pillow（拼图）等第三方库，系统独立 `python` 环境通常含 Pillow 但不含 `bpy`/`mathutils`。
   - 务必将拼图或纯图像工具放在独立脚本（如 [assemble_sheet.py](../scripts/assemble_sheet.py)）或 `--sheet-only` 早退分支中，确保在 `import bpy` 之前退出。
2. **模块化 CLI 开关设计**：
   - 主脚本至少支持：
     - `--build-only`：只建模并保存 `.blend` 与 `.glb`（秒级验证建模与导出零警告）；
     - `--preview`：低分辨率（如 `0.55x`）+ 低采样（`24–32 spp`）快跑全套 10 张检视图；
     - `--render <turnaround|clay|poses|all>`：分组渲染，避免单批 10 张高清总耗时触发终端超时；
     - `--samples <N>`：高清母带阶段按需调整采样数。
3. **场景重渲染避坑指南**：
   - 若直接从已保存 `.blend` 补渲局部帧，**切勿重新调用会覆盖 `bpy.data.materials` 同名材质的构造器**，否则会把已绑定到物体的材质清空成纯白；应直接引用现有材质数据块。
   - 全分辨率阶段发现局部穿帮时，优先做**定点单帧补渲**，不必整批重跑。

---

## 3. glTF (`.glb`) 零警告导出守则

- 所有蒙皮网格（如柔性围巾尾带）必须同时满足：
  1. 存在 `ARMATURE` 修改器且绑定 `arm_obj`；
  2. `tail_obj.parent = arm_obj`、`tail_obj.parent_type = 'OBJECT'`。
- 仅选中角色与核心道具集合（`use_selection=True`），并在导出前临时将根骨骼归零，排除影棚背景、灯光与相机。
- 导出后检查控制台日志，确保无 `Armature must be the parent of skinned mesh` 等警告。
