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

#### 3D 技能索引与路由速查

优先尊重用户指定的 Skill。未指定时按最终交付物选主 Skill，涉及多项要求时参见 [3D 路由决策表](skills/creative/README.md#3d-路由决策表)。每个技能都可单独使用。

| 主要验收目标 | 首选 Skill | 文档 |
| :--- | :--- | :--- |
| 普通资产或环境的方案、模型、修复与灰模评估 | `3d-modeling` | [查看说明](skills/creative/3d-modeling/README.md) · [SKILL.md](skills/creative/3d-modeling/SKILL.md) |
| 角色整体或局部修形、服装、表情、绑定与 VRM 验收 | `3d-character` | [查看说明](skills/creative/3d-character/README.md) · [SKILL.md](skills/creative/3d-character/SKILL.md) |
| 纯代码可复现生成，或程序化棚拍与线框质检 | `blender-procedural-modeling` | [SKILL.md](skills/creative/blender-procedural-modeling/SKILL.md) |
| 交互式 3D 网页，或明确要求 Blender MCP 实时搭建 | `3d-creation` | [SKILL.md](skills/creative/3d-creation/SKILL.md) |
| 最终静帧、动画镜头、批渲、音画同步或跨引擎对齐 | `blender-3d-film-pipeline` | [SKILL.md](skills/creative/blender-3d-film-pipeline/SKILL.md) |
| Hyper3D、Rodin、PolyGen 任务及其产物核查 | `hyper3d-asset-workflow` | [SKILL.md](skills/creative/hyper3d-asset-workflow/SKILL.md) |

缺少 Blender MCP 时，只暂停依赖它的操作。允许离线交付时可用本地 Blender，网页和平台任务按各自环境继续。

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
