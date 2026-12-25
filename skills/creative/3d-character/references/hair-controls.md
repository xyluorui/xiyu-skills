# 发束控制源、单束修改与重建

先找影响眼神、大轮廓或转侧留白的一主一辅两束。把根、宽处、弯折、收尖的站点与所在头部放在同一尺度。直接雕改已有网格时保留原有形态、权重和材质。下列入口生成独立试样，不会接管现成角色或其他生成器的工程。

| 想调整的部位 | 控制方式 | 改动后看什么 |
|---|---|---|
| 顺滑宽束、内卷、梢端宽厚和扭转 | [原生曲线与截面扫掠](model-checks.md#locks) | 弯内折叠、局部细腰、根部是否漂移 |
| 发片两侧边、偏脊、前后两个面的宽厚需独立控制 | 有可信本地扩展时可用下方 HairMesh 多控制边 | 正面分叉、侧面间隙、背面绑点与内侧体积 |
| 只改高光、分缕、颜色 | 在当前获准表面沿弧长处理，保留已审几何与 UV | 底色和受光对照、发根漏色、相邻亮带 |

原生曲线和扩展工具都能读取[站点格式示例](../assets/templates/strand-study.json)。可逐束加 `"section":"leaf"`，把截面正面的脊偏向一侧，背面收扁。默认 `oval` 保持椭圆。站点的宽厚为半径，扭转角按根至梢连续填写。先验证一处回转，必要时加过渡站或减薄内侧。截面与发流的初始方向见[发束试样](model-checks.md#locks)。

## 可选 HairMesh 路线

[hairmesh_locks.py](../scripts/hairmesh_locks.py) 在 Blender 5.3 后台调用已安装的 HairMesh 1.1.1。只在创建和转换修改件时加载显式指定的可信扩展目录，包内不分发扩展。其他版本或没有扩展时可继续走原生曲线扫掠。根据[本地运行说明](model-checks.md)设置 `BLENDER` 和 `SKILL_DIR`。以下每个输出目录都是新目录。

```sh
HM="/实际已安装的扩展目录/hairmesh"
TOOL="$SKILL_DIR/scripts/hairmesh_locks.py"
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$TOOL" -- --spec "$SKILL_DIR/assets/templates/strand-study.json" --addon "$HM" --out locks-a
```

每束生成一个独立根组，六条控制边围成一圈。导入扩展的坐标为 Blender 的 `(x,z,-y)`，回读截面时逆变换。初始宽厚、扭转和弯折限制来自站点，`steps` 用于试算走势，`sides` 分配到各边。按模型尺度设置 `--spacing` 控制扩展初始采样步长。六条边是这个生成器的起点，手工发束按设计选边数。

`manifest.json` 把每个 id 映到独立的 `.hairmesh`、截面缓存与最终网格。执行上面的生成命令后，可在输出目录中查看 `locks.blend` 和 `locks.glb`。若只需回放相同形状，保留完整目录并省略扩展路径：

```sh
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$TOOL" -- --source locks-a --out locks-replay
```

从清单找到目标工程，复制后再编辑。例如保留 `outer` 这个根组名，移动相邻几条边的梢端，另存 `outer-edited.hairmesh`。本入口仅处理单束闭合的显式表面，镜像、隐藏件、整头多束项目或外带参考板要在工作副本中先分离成所需试样。

```sh
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$TOOL" -- --source locks-a --edit outer outer-edited.hairmesh \
  --addon "$HM" --out locks-b
python3 "$SKILL_DIR/scripts/glb_compare.py" locks-a/locks.glb locks-b/locks.glb --out edited.json
```

- 仅转换 `--edit` 指定的控制源，其他束从原缓存恢复。控制源、缓存和记录的摘要需相符。源已改而缓存未更新时，从完好的上版读取，使用 `--edit` 传入另存件。离线回放不重算已编辑的控制边。
- 单束试改后查目标件、相邻束、控制源和根区。原生工具的 `locks.json` 及多边控制工具的 `manifest.json` 在重建时记录 `end_changes`。即使只动梢端，重新采样也可能让根部微移。核对首尾截面同序点的位移、梢端方向和指定锚点。点数不同不作逐点判断，点序改变时要重新建立对应。见[解读 GLB 差异](model-checks.md#replay)。弧长变了会改变 UV 或细分行数。比较 `locks-a` 与 `locks-replay` 时应另查无编辑回放的结果。
- 这些试样从控制源重新生成，成品网格上的手修、附加材质、权重和形态键不会自动带回。保留手修副本，在合装前检查[带发遮挡和相邻发流](hair.md)。选择性重转和离线复现分别验证。
