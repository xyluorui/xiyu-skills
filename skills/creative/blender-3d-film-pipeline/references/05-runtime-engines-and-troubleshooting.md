# 05 · 运行时探测、多引擎工程排障与性能优化

> 定位：先教你如何**在 10 秒内摸清当前机器与工具链的真实能力**，再分引擎沉淀 **Blender（5.x / EEVEE / Cycles）**、**Three.js / WebGL 实时 3D** 与 **Blender MCP 交互协作** 三大路线的核心排障与性能优化心法。

---

## 一、开工前 10 秒环境与硬件探针（绝不盲猜）

不要假设 Blender 是 4.2 还是 5.3，也不要假设机器有独显或装了 Playwright。在写第一行工程代码前，先跑一次只读环境探测：

```powershell
# 1) 探测关键二进制路径与版本
$cmds = @("blender", "python", "node", "ffmpeg", "ffprobe")
foreach ($c in $cmds) {
    $found = Get-Command $c -ErrorAction SilentlyContinue
    Write-Output ("{0}: {1}" -f $c, $(if ($found) { $found.Source } else { "NOT_IN_PATH" }))
}

# 2) 若已找到 blender，一键探测版本号、可用渲染引擎与 GPU 后端
if (Get-Command blender -ErrorAction SilentlyContinue) {
    blender --background --factory-startup --python-expr "import bpy; print('BLENDER:', bpy.app.version_string, 'ENGINES:', [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items])"
}

# 3) 探测 Python 科学计算/图像库
if (Get-Command python -ErrorAction SilentlyContinue) {
    python -c "import sys, numpy, PIL; print('PY:', sys.version.split()[0], 'numpy:', numpy.__version__, 'PIL:', PIL.__version__)"
}
```

> 同时检查当前会话连接的 MCP（例如 `blender-mcp` 是否在线、`chrome-devtools` / Playwright 是否可用于 WebGL 截图质检），再决定走“视口交互”还是“无头脚本”。

---

## 二、Blender 工程手册（Blender 5.x + EEVEE / Cycles）

### 2.1 如何科学选引擎与分配算力？
- **看帧数**：静帧/少量主视觉 → **Cycles**（64–128 spp + OpenImageDenoise，反射与次表面散射上限最高）；数百至数千帧长片 → **EEVEE**（720p 12–16 spp 可达 ~0.4s/帧）。
- **看硬件**：独立 NVIDIA/AMD GPU 可直接跑高采样 GPU 后端；集成/共享显存 GPU（如 Intel Arc 核显）务必控制 **单进程串行**、分镜级控 `shadow_pool_size`、精简光线反弹，避免并发爆显存。
- **双引擎分工策略**：静帧 Lookdev 用 Cycles 定天花板，动画母带切 EEVEE 前先做同机位单帧对照，提前排查屏幕空间光追在透明材质上的伪影。

### 2.2 Blender 5.x 无头脚本关键适配（避免踩旧 API）
1. **合成器架构**：Blender 5.3 已移除旧版 `scene.node_tree` 与 `CompositorNodeMixRGB`，泛光应使用 `scene.compositing_node_group` + `CompositorNodeGlare`（`Type="Bloom"` 或 `"Fog Glow"`），阈值务必 `> 1.0`。
2. **全局曝光与淡黑**：直接驱动 `scene.view_settings.exposure`（配合 `'AgX'` 或 `'Khronos PBR Neutral'`），**不要使用 `CompositorNodeExposure`**（跨帧/跨阶段切换易引发输出异常）。
3. **旧属性防御性兼容**：跨小版本（4.x ↔ 5.x）时，对已弃用属性（如部分灯光阴影参数、`shadow_pool_size` 枚举值）统一做 `hasattr` / `try-except` 保护。
4. **无头脚本务必传 `--factory-startup`**：避免加载用户本地残留插件污染渲染结果或破坏确定性。

### 2.3 EEVEE 常见画质与性能排障表

| 症状 | 底层原因 | 解决方式 |
|---|---|---|
| `Shadow buffer full` 报错 / 阴影闪烁 | 阴影显存池不足，或大量无关物体消耗阴影图块 | 1) 玻璃罩、背景墙、极光、光墙等显式设 `visible_shadow = False`；<br>2) 按场景复杂度动态设 `shadow_pool_size`（简单/局部 `"512"`，大场景 `"1536"`） |
| 透明玻璃罩/屏幕光追出现白球伪影与高频噪点 | 低采样屏幕空间光追（`use_raytracing=True`）+ 大半径点光源在透明体内散射 | 1) 动画中低采样场景可关闭 `use_raytracing`，改用 Fresnel `Transparent + Glossy` 混合材质（边缘高光锐利、正面零噪点）；<br>2) 点光源 `shadow_soft_size` 保持克制（`< 0.4`）或改用 `Area` 灯 |
| 透明发光丝带满屏噪点 | 默认 `DITHERED` 透明模式靠随机抖动实现透明 | 材质渲染模式改为 `BLENDED` + 关闭 `visible_shadow`，立刻丝滑无颗粒 |
| 微距景深边缘锯齿且拖慢渲染 | 默认景深采样不足 | 仅在浅景深特写段按需开启 `scene.eevee.use_bokeh_jittered = True`，其余镜头关闭 |
| 退出阶段偶发驱动报错 | Windows 核显/显卡驱动在 `Blender quit` 释放显存时的收尾日志 | 不要盲目返工：对对应帧区间跑全帧亮度扫描 + 直接从成品 MP4 解码抽帧目检，仅当画面真异常时才调大 `shadow_pool_size` 重渲 |

---

## 三、Blender MCP 实时视口协作技巧

当 `blender-mcp` 已连接且任务需要精细造型、场景布局或交互式调光时：
1. **先用只读工具摸底**：调用 `get_blendfile_summary_datablocks`、`get_objects_summary`、`get_screenshot_of_area_as_image` 掌握当前场景状态与对象层级，避免覆盖用户已有工作。
2. **“脚本批量构建 + 视口实时看图”交替推进**：
   - 复杂几何体、材质节点图、阵列布局用 `execute_blender_code` 执行模块化 Python 函数，比鼠标点选精准 100 倍；
   - 每次修改完立即调用 `render_thumbnail_to_path` 或 `get_screenshot_of_area_as_image` 看图，直接发现比例、穿模与构图问题；
   - 定稿后一定要**同步保存可复跑的 `.py` 脚本和 `.blend` / `.glb` 文件**，不要只留在内存视口里。

---

## 四、Three.js / WebGL 实时 3D 工程核心避坑

当任务属于交互式 3D 网页、产品展示器或轻量 WebGL 动画时，重点抓好以下 5 项：

1. **色彩管理与色调映射必须显式设置**：
   ```js
   renderer.outputColorSpace = THREE.SRGBColorSpace;
   renderer.toneMapping = THREE.ACESFilmicToneMapping;
   renderer.toneMappingExposure = 1.0;
   ```
   漏设 `SRGBColorSpace` 会导致全画面发灰偏白；同时注意所有颜色材质/贴图（颜色贴图用 `SRGBColorSpace`，法线/粗糙度贴图用 `NoColorSpace`）严格区分。
2. **零贴图也能显高级：程序化环境反射（`PMREMGenerator` + `RoomEnvironment`）**
   - PBR 金属与高光玻璃在没有环境贴图（IBL）时会变成死黑一团！哪怕没有外部 HDRI，用 Three.js 内置 `RoomEnvironment` 经 `PMREMGenerator` 烘焙成 `scene.environment`，金属与清漆质感瞬间高级十倍。
3. **来自 Blender 的 `.glb` 导入三查**：
   - 轴向已由 glTF 自动转换，但仍需核对**真实尺度**（米/厘米）与**阴影标志**（遍历 `traverse` 给需要投射/接收阴影的网格开启 `castShadow` / `receiveShadow`）。
4. **性能与确定性截屏**：
   - 限制 `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))`，防止高分屏 4K 爆显存；
   - 若用 Playwright / `chrome-devtools` 做自动化视觉质检，把动画时间绑定到显式暴露的 `window.__setFrame(t)` 确定性函数（而不是靠墙钟 `requestAnimationFrame` 碰运气），截屏 100% 稳定不丢帧。
5. **浏览器控制台零报错门禁**：交付前检查 Chrome DevTools 控制台，确认无 WebGL Shader 编译错误、无 404 纹理加载失败、无跨域（CORS）阻断。
