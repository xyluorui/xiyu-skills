# xiyu-skills · 曦宇的个人 Agent Skills 库

> 收集与沉淀可复用的通用 Agent Skills（兼容 Claude Code、Codex、Cursor、OpenCode 及其他遵循 `SKILL.md` 规范的 Agent 工具）。
>
> A curated, open-source collection of portable Agent Skills — pure Markdown, zero external runtime dependencies, organized by domain.

---

## 目录结构

```text
xiyu-skills/
├── skills/
│   ├── prompting/       # 需求校准、提示词工程与 AI 协作
│   ├── engineering/     # 软件研发、架构设计、代码质量与调试
│   ├── creative/        # 视觉、3D、影视、音频与技术图解创作
│   └── workflow/        # 自动化工作流、知识整理与个人效率
├── CONTRIBUTING.md      # 技能编写、分类与脱敏规范
├── LICENSE              # MIT License
└── README.md            # 总览与安装指南
```

---

## 技能索引

### 1. `skills/prompting/` — 需求校准、提示词工程与 AI 协作

| Skill | 简介 | 文档 |
| :--- | :--- | :--- |
| `vocab-reframe` | 通用专业词汇扩容与需求校准器：把模糊大白话与陌生领域盲区转化为高杠杆行业术语、取舍边界、外行可验信号与可直接粘贴的专业需求规格（轻量点穴 / 系统建图双档）。 | [查看说明](skills/prompting/vocab-reframe/README.md) · [SKILL.md](skills/prompting/vocab-reframe/SKILL.md) |

### 2. `skills/engineering/` — 软件研发、架构设计与工程提效

> 预留分类，后续收录通用研发、代码质量、架构评审与调试类技能。[分类说明](skills/engineering/README.md)

### 3. `skills/creative/` — 视觉、3D、影视、音频与技术图解创作

| Skill | 简介 | 文档 |
| :--- | :--- | :--- |
| `blender-3d-film-pipeline` | 代码驱动 3D 创作与动画工程通用方法论：涵盖主观审美前置澄清、多技术栈路线选型、四阶段短闭环、确定性批渲与音画质检。 | [SKILL.md](skills/creative/blender-3d-film-pipeline/SKILL.md) |
| `blender-procedural-modeling` | 纯代码 3D 资产建模与棚拍 Lookdev 标准化质量保障 SOP：四类资产范式、五道质量门禁、八维视觉评分卡与棚拍/拼图脚手架。 | [SKILL.md](skills/creative/blender-procedural-modeling/SKILL.md) |
| `3d-creation` | 3D 创作双工作流：Blender MCP 从零建模场景与特效，以及基于 Three.js / GSAP / Shader 的 3D 叙事艺术网站。 | [SKILL.md](skills/creative/3d-creation/SKILL.md) |
| `3d-modeling` | 从零设计、制作、修复或评估三维资产与环境：覆盖人物、动物、机械产品、道具、建筑、城市与室内布景，含灰模检查脚本与 CSV 模板。 | [查看说明](skills/creative/3d-modeling/README.md) · [SKILL.md](skills/creative/3d-modeling/SKILL.md) |
| `3d-character` | 3D 角色制作与精修工作流：Blender 身体/头脸/头发/衣装/材质、骨骼表情物理绑定、GLB/VRM 导出与宿主验证。 | [查看说明](skills/creative/3d-character/README.md) · [SKILL.md](skills/creative/3d-character/SKILL.md) |
| `hyper3d-asset-workflow` | Hyper3D（Rodin / PolyGen）3D 资产工作流：参考图规范、Low-Poly 原生拓扑与法线烘焙、骨架编辑、FBX 动作重定向与导出验收。 | [SKILL.md](skills/creative/hyper3d-asset-workflow/SKILL.md) |

### 4. `skills/workflow/` — 自动化工作流、知识整理与个人效率

> 预留分类，后续收录通用自动化流程、文档整理与个人效率工具类技能。[分类说明](skills/workflow/README.md)

---

## 快速安装

所有 Skill 均为自包含目录（根目录含 `SKILL.md`，可选 `references/`、`scripts/`、`assets/`），无需构建，直接复制或软链接到目标 Agent 的 Skills 目录即可生效。

### 方式一：克隆仓库后按需复制（推荐）

```bash
git clone https://github.com/xyluorui/xiyu-skills.git
cd xiyu-skills

# 示例：安装 vocab-reframe 到 Claude Code 全局技能目录（macOS / Linux）
mkdir -p ~/.claude/skills
cp -r skills/prompting/vocab-reframe ~/.claude/skills/vocab-reframe

# 或安装到通用 Agent 目录（Codex / Cursor / OpenCode 等）
mkdir -p ~/.agents/skills
cp -r skills/prompting/vocab-reframe ~/.agents/skills/vocab-reframe

# 或仅安装到当前项目（Claude Code 项目级）
mkdir -p <项目根目录>/.claude/skills
cp -r skills/prompting/vocab-reframe <项目根目录>/.claude/skills/vocab-reframe
```

Windows PowerShell 示例：

```powershell
git clone https://github.com/xyluorui/xiyu-skills.git
cd xiyu-skills

# 安装到 Claude Code 个人全局目录
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse -Force "skills\prompting\vocab-reframe" "$env:USERPROFILE\.claude\skills\vocab-reframe"
```

### 方式二：稀疏检出（只拉取单个 Skill）

```bash
git clone --filter=blob:none --sparse https://github.com/xyluorui/xiyu-skills.git
cd xiyu-skills
git sparse-checkout set skills/prompting/vocab-reframe
```

### 方式三：Web 端上传

支持自定义 Skills 的网页端（如 Claude.ai），可将对应技能目录（保持 `SKILL.md` 在根目录）压缩为 `.zip` 直接上传。

---

## 维护与收录规范

本仓库定位为**通用、公开、脱敏**的个人 Agent Skill 集合：

- **只收通用能力**：不绑定特定公司内部系统、内网域名、私有知识库或个人绝对路径。
- **一技能一目录**：路径统一为 `skills/<category>/<skill-name>/`，目录名与 `SKILL.md` 中的 `name` 字段严格一致。
- **先验证再入库**：每个 Skill 收录或更新前均需实际触发并核对产出。

新增或更新技能请遵循 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## License

[MIT](LICENSE)
