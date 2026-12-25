# Blender 网格与转台检查

以下示例中 SK 指 3d-modeling 的安装目录。在该目录运行时设 SK="$PWD"。

## 检查几何和多视图

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 2 -P "$SK/scripts/blender_review.py" -- qc/robot_A --glb model.glb --fps 60 --frame 31 --views --size 512 --turn 36
blender -b --factory-startup --disable-autoexec scene.blend --python-exit-code 2 -P "$SK/scripts/blender_review.py" -- qc/scene_B --frame 132
```

用新批处理进程处理可信的本地文件。第二种读取当前场景和当前视图层，已有输出目录会被拒绝。相机、着色、标记仅在临时内存改变，不保存场景。先检查 geometry.json。若设备无图形后端，去掉 --views 与 --turn，仅取数值。Blender 4.5.18 测过。GLB 指定帧率要在导入之前设置，脚本已处理。动画选择器仍以导入器默认动作为准。多个动作需要逐个启用、烘焙、另存可信场景再测。--frame 是 Blender 原始帧号。示例 C7 的角色动作从 0 开始，独立片尾工程从 1 开始。

- 默认按变形后可见 MESH 对象统计，world_bounds 是旋转后的包围盒各角的外包围，可能偏松。单位使用 Blender 场景坐标。负行列式提示镜像，接近零提示塌缩。对比预期尺寸时先统一导入倍率。实例、曲线、体积、几何节点未实现的实例和材质置换需另测。每个对象包含局部零面积三角数、单面邻边、多面邻边、游离边、无材质面。没有检测出这些问题不能证明封闭、法线正确、没有自交或装配合理。
- 按设计解释开放边。双面纸张、衣摆和导出后按材质切开的接缝可合法开放。若必须封闭，先在副本按拓扑来源焊接边界，再检查自交、体积符号及装配腔，保持原硬边和 UV。几何统计工具只报告，不擅改。
- --views 生成 ±X、±Y、顶底、四分之三和同角度剪影。按物体自己的前向指定正面。--turn N 另输出 N 个等角度灰模 PNG，固定斜俯角、模型静止。所有画面用相同正交范围。排除大地、隐藏道具和无关远景，否则主件可能过小。若要转台 MP4，在有 FFmpeg 的环境中可执行下例。透明图先按背景色合成，浅色模型别配纯白。

```sh
ffmpeg -n -framerate 12 -i qc/robot_A/turn_%04d.png -f lavfi -i color=c=0x253046:s=512x512:r=12 -filter_complex "[1:v][0:v]overlay=shortest=1,format=yuv420p" -c:v libx264 -crf 16 qc/turn.mp4
```

## 环境遮挡时单独检查局部

第一次不传 --only，读取 geometry.json 中 meshes 的 name。第二次用新目录，可重复传入 --only 精确选择多个网格对象。它同时限定统计和灰模取景。名称拼错、空网格或不可见对象会报错。示例对象名来自《逃离渲染》的原工程，换项目时按导入后的名字填写。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 2 -P "$SK/scripts/blender_review.py" -- qc/desk --glb study.glb --only desk --only lamp --only monitor --views --size 640
```

只读入选对象的网格统计，灰模渲染时排除其余网格。脚本仍会加载完整文件。它不拆合并网格，也不按集合、材质或节点层级递归选择。几何节点实例、集合实例等要在副本上另行处理。取景会按入选物体重新适配，跨两次运行不可直接以画面占比量尺寸。检查局部后恢复全场与原机位，复查遮挡、接触、反射与投影。
