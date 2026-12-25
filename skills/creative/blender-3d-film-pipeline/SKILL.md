---
name: blender-3d-film-pipeline
description: 代码驱动的 3D 创作与动画工程通用方法论（涵盖 Blender MCP、无头 Blender Cycles/EEVEE、Three.js/WebGL 实时 3D 与混合管线）。适用于任意 3D 建模、角色/道具/产品/场景 Lookdev、叙事短片与程序化特效动画、参考图/参考片复刻迁移、交互式 3D 网页以及长时长离线批渲与音画同步交付。当用户要求做 3D 建模、建 3D 场景/特效/短片、Blender/Three.js 创作、参考资产重建或 3D 渲染质检时使用。
---

# 代码驱动 3D 创作与动画工程通用方法论

本技能不是某个具体作品的复刻模板，而是一套面向 **Coding Agent 做全品类 3D 创作（建模、Lookdev、绑定动画、程序化特效、短片成片、交互 3D、参考复刻）** 的通用操作系统。

核心思想有三条：
1. **审美不猜测，先对齐方向**：视觉风格、造型比例、材质触感、影调节奏与算力预算高度主观；存在不确定性时，**尽早用具象选项问用户**。
2. **先探测环境与选型路线，再写第一行代码**：不同任务匹配不同运行时（Blender MCP 视口 vs 无头 Blender vs Three.js/WebGL vs 混合管线），开工前用 10 秒探针摸清可用工具、API 版本与硬件上限。
3. **分阶段短闭环 + 授人以渔**：不追求“一条 Prompt 一次直出终片”，而是按 **Tier 1 骨架 → Tier 2 Lookdev → Tier 3 时序运动 → Tier 4 终态交付** 逐层收敛，每层先眼见为实（看图/抽帧）再放大算力；所有参数按原理与权衡推导，而非死背数值。

---

## 1. 适用范围：同一套框架覆盖所有 3D 创作品类

无论是哪类 3D 任务，均可按“目标形态 + 阶段深度”映射到本技能：

| 3D 任务品类 | 典型交付物 | 推荐技术路线 | 必经阶段 |
|---|---|---|---|
| **角色 / 道具 / 产品 / 概念资产建模** | `.blend` / `.glb` + 多视角转面图 + 白模线框图 + 关键姿态图 | Blender MCP（精细交互）或 无头 Blender + Cycles | Tier 1 → Tier 2（+ 骨骼姿态） |
| **棚拍海报 / 建筑室内外静帧渲染** | 高分辨率静帧图 + 完整场景工程 | Blender MCP 或 无头 Blender（Cycles 优先） | Tier 1 → Tier 2（细化构图/光比/大气） |
| **原创 3D 叙事短片 / 概念预告 / VFX 实验** | 同步音频 MP4（720p/1080p, 30–60fps）+ 源码 + 审片图 | 无头 Blender（EEVEE/Cycles）或 混合管线 | Tier 1 → Tier 2 → Tier 3 → Tier 4 |
| **参考图 / 参考片 / 参考包复刻与跨栈迁移** | 对齐参考的重建资产或成片 + 左参考/右重建审核对照 | 先做视觉/数据不变量提取，再选 Blender 或 Three.js | Tier 0（对齐与探测）→ Tier 1 → Tier 2 → Tier 3 → Tier 4 |
| **交互式 3D 网页 / 产品拆解展示器 / WebGL Demo** | 可离线/本地运行的 3D 页面（HTML/JS/GLB） | Three.js / R3F + Blender 导出 GLB（混合） | Tier 1 → Tier 2 → Tier 3（交互与视觉质检） |
| **多轮迭代 / 局部返工已有 3D 工程** | 局部重渲段、材质升级、灯光重打或穿模修复补丁 | 优先复用现有脚本/MCP，仅重渲受影响帧或区域 | 按需直入对应 Tier + 对比复核 |

---

## 2. 启动协议：两步对齐再开工

### 第一步：前置澄清主观审美与约束（尽早问，不猜）
检查以下 **5 类高杠杆决策**，未明确时在 1–2 个精炼回合内通过 `question` 工具给出具象对比选项（详见 `references/01-discovery-aesthetic-and-routing.md`）：
1. **目标与交付形态**：只要静帧/模型，还是要带动画/音轨的视频，还是可交互网页？是否有参赛/开源等合规或复用禁令？
2. **风格与视觉锚点**：造型比例、材质触感（如清漆陶瓷 / 手作拉丝金属 / 织物 / 玻璃光学 / 极简）、色板与情绪氛围；若有参考图/片，先提炼不变量。
3. **体量与节奏**：时长、帧率（30 vs 60 fps）、叙事结构（单镜头奇观 vs 多段落起承转合）。
4. **硬件与算力预算**：本机 GPU/显存、Cycles 极致静帧 vs EEVEE/WebGL 高吞吐。
5. **音频与外部资源**：是否需要配乐/拟音（程序化合成、外部素材或用户自备），是否允许使用外部模型/贴图/HDRI。

### 第二步：10 秒运行时与环境探测
动手前先执行一次轻量探测，不要假设环境与 API（详见 `references/05-runtime-engines-and-troubleshooting.md`）：
- 检查可用 MCP（如 `blender-mcp`、`chrome-devtools`）；
- 检查本地二进制与版本（Blender 版本与 Cycles GPU / EEVEE 后端、Node/Three.js、Python `numpy`/`PIL`、`ffmpeg`/`ffprobe`、显卡型号与显存）；
- 明确单卡显存上限与磁盘可用空间，再确定分辨率、引擎与并发策略。

---

## 3. 通用四阶段短闭环推进流（The 4-Tier Loop）

```text
[Step 0: 审美对齐 & 环境探测]
        │
        ▼
[Tier 1 · 空间与灰模骨架]  ──► 验收：剪影/比例/构图合理；若含外部相机数据，投影误差 < 1px
        │                       （低成本，迅速修正方向性错误）
        ▼
[Tier 2 · 定妆 Lookdev]   ──► 验收：多视角转面/关键定妆帧/白模线框；亲自 read_image 排查后可交用户拍板
        │                       （锁死造型比例、材质分层、布光氛围与色彩管理）
        ▼
[Tier 3 · 时序运动与特效]  ──► 验收：3-5s 动作灰模或全片低清连续预览；抽帧核查极值姿态无穿模、节奏自然
        │                       （全部运动用固定种子 + 纯帧函数，确保可任意跳帧）
        ▼
[Tier 4 · 终态母带与交付]  ──► 验收：高清渲染/封装；随机跳帧确定性验证；ffprobe/浏览器实测；
                                直接从最终交付物解码抽帧终审；交付诚实 STATUS.md + SOURCES.md
```

> **止损原则**：Tier 2（定妆静帧）确认前**绝不启动长时长高采样批量渲染**；任何阶段用 `read_image` 发现穿模、比例失调或影调发灰，立刻在当层修补，不带着已知缺陷往下一层推进。

---

## 4. 分层能力手册索引（按需查阅 `references/`）

按当前任务阶段，用 `read` 加载对应手册深入执行，保持上下文干净高效：

| 当前所处阶段 / 核心问题 | 专题手册 | 你将在中学到的可迁移能力 |
|---|---|---|
| **需求澄清、审美翻译与技术路线选型** | [01-discovery-aesthetic-and-routing.md](references/01-discovery-aesthetic-and-routing.md) | 前置提问清单、主观审美→四轴参数翻译词典、Blender MCP/无头 Blender/Three.js/混合路线选型表、参考图不变量提取法 |
| **几何构造、空间数学与外部资产处理** | [02-geometry-assets-and-topology.md](references/02-geometry-assets-and-topology.md) | 跨引擎 `det(M)` 与四元数探测法、`<1px` 回投门禁、全四边面/Lathe/Loft/实例化选型、去积木感四层构造、GLB/FBX/HDRI 体检 |
| **材质着色、布光美学与镜头语言** | [03-shading-lighting-and-camera-craft.md](references/03-shading-lighting-and-camera-craft.md) | Lookdev 四柱模型、多题材布光与粗糙度阶梯、AgX/Neutral 色彩纪律、焦段与构图、视觉“塑料感/死黑/过曝”诊断表 |
| **骨骼绑定、运动规律与确定性特效** | [04-motion-rigging-and-deterministic-fx.md](references/04-motion-rigging-and-deterministic-fx.md) | 刚体 vs 柔性蒙皮选型、枢轴与防穿模检查、通用动画法则（缓动/错峰/预备缓冲/有机谐波）、纯帧号无状态粒子架构 |
| **运行时探测、引擎排障与性能优化** | [05-runtime-engines-and-troubleshooting.md](references/05-runtime-engines-and-troubleshooting.md) | 10 秒环境探针、Blender 5.x 迁移与 EEVEE/Cycles 权衡排障、Three.js/WebGL 色彩与截图质检、Blender MCP 视口交互法 |
| **批渲调度、音画同步、自动化质检与交付** | [06-batching-audio-qa-and-delivery.md](references/06-batching-audio-qa-and-delivery.md) | 三层解耦管线、采样级音画切片、FFmpeg `+faststart` 与 Web/GLB 导出规范、五关验收断言与诚实双文档模板 |

---

## 5. 全品类 3D 工程五条通用底线

1. **先对齐再动手**：对主观审美与风格分岔点，用具体选项尽早向用户确认，绝不暗自猜测。
2. **合规与素材透明**：严禁将参考视频/参考帧像素混入成片或作为贴图；外部模型、贴图、HDRI 与音轨必须在 `SOURCES.md` 如实注明来源与授权。
3. **确定性优先**：批量渲染与程序化特效一律采用固定种子 + 纯帧号/时间函数驱动，交付前用独立进程随机跳帧实证可复现性。
4. **先眼见为实，再宣称完成**：每个核心关卡必须亲自用 `read_image`（或浏览器截图）核查画面；长片/成片必须从最终交付物直接解码抽帧并跑 `ffprobe`（或无头运行校验），绝不拿中间帧或记忆替代实测。
5. **诚实暴露局限**：在 `STATUS.md` 如实记录所有近似处理（如离屏预烘焙贴图、关闭光追/运动模糊、采样率分段、退出阶段告警排查结论），让用户掌握真实边界。
