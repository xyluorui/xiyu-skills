# `creative/` — 视觉、3D、影视、音频与技术图解创作

面向多模态与技术可视化创作的通用技能分类。

## 规划收录方向

- 3D 建模、装配与 Blender / WebGL 渲染管线与质检
- AI 影视导演、分镜脚本、视觉风格控制与生成提示词设计
- 音频创作、配乐与旁白设计
- 架构图、UML、流程图等精确矢量技术图解生成

## 已收录技能

| Skill | 能力与交付物 | 目录 |
| :--- | :--- | :--- |
| `3d-modeling` | 检查比例、曲面、装配、布局和模块复用，提供 CSV 模板与 Blender 检查脚本。 | [`3d-modeling/`](3d-modeling/) |
| `3d-character` | 支持参考审核、身体、头脸、发型、衣装与形变修复，以及 GLB/VRM 回导和按需宿主验证。 | [`3d-character/`](3d-character/) |
| `blender-procedural-modeling` | 提供四类资产范式、五道质量门禁、八维视觉评分卡、Blender 棚拍与拼图脚本。 | [`blender-procedural-modeling/`](blender-procedural-modeling/) |
| `3d-creation` | 独立支持 Three.js / GSAP / Shader 网页和 Blender MCP 视口创作，分别用浏览器截图与实际渲染迭代。 | [`3d-creation/`](3d-creation/) |
| `blender-3d-film-pipeline` | 从定妆、时序到批渲和终审，支持无头 Blender、WebGL 与混合管线。 | [`blender-3d-film-pipeline/`](blender-3d-film-pipeline/) |
| `hyper3d-asset-workflow` | 规划低模、原生拓扑、PBR、骨架编辑和 FBX 动作重定向，核验实际导出件。 | [`hyper3d-asset-workflow/`](hyper3d-asset-workflow/) |

## 3D 路由决策表

用户显式指定 Skill 时优先使用它，仍需遵守工具和交付约束。未指定时按主要验收目标选一个主 Skill。仅咨询概念时无需启动制作流程。若“做个 3D 效果”无法区分模型、网页和视频，先问最终要交付什么。

| 需求示例 | 主 Skill | 选择依据 |
| :--- | :--- | :--- |
| 制作双连杆台灯，交付可编辑模型并检查转轴间隙。 | `3d-modeling` | 设计或验收资产本身，允许使用脚本辅助。 |
| 修复角色袖口穿插，验证抬臂后再导出 VRM。 | `3d-character` | 验收角色部位、绑定形变或宿主表现。 |
| 用纯 `bpy` 生成参数化台灯，交付可复跑源码和棚拍线框。 | `blender-procedural-modeling` | 生成方式或标准化棚拍质检本身是要求。 |
| 做一页滚动拆解台灯的官网，或通过 MCP 在当前视口从零搭建台灯。 | `3d-creation` | 验收网页交互或当前会话内的搭建过程。 |
| 用台灯做一张商业海报，或交付一段 15 秒广告。 | `blender-3d-film-pipeline` | 验收最终画面或时序，资产检视图仍归建模。 |
| 对照 Rodin 导出的台灯 OBJ 与 GLB，核查面数和贴图。 | `hyper3d-asset-workflow` | 有明确的平台要求或平台产物来源。 |

混合任务由主 Skill 负责最终验收。例如先建模再做官网，由网页流程验收真实资产的加载与交互。角色出镜的短片由影视流程验收最终视频。若同时要求角色制作和纯代码生成，重在形变验收时选 `3d-character`，重在源码复现和棚拍评分时选 `blender-procedural-modeling`。

需要专项处理时可以交接资产、约束和检查记录。每个目录都可单独复制使用，无需安装其他 Skill 或读取本表。

### 运行环境与 Blender MCP 缺失处理

| 任务约束 | 处理方式 |
| :--- | :--- |
| 指定 Blender MCP 或当前会话 | 核实连接和目标场景。无法访问时暂停实时操作，说明受阻范围，不用另建文件代替。 |
| 允许离线交付 | 检查本地 Blender，可用时后台执行并回读产物。仅有远程会话时，核实其能执行、保存和取回所需文件。 |
| 无可用 Blender | 继续独立的方案、参考审核或脚本草拟。区分未执行脚本、未生成文件和未验证画面。 |
| 网页、Hyper3D 或混合任务 | 浏览器和平台入口分别检查。继续可执行部分，注明占位资产与待联调项，遵守平台授权和费用边界。 |
