# Skill 收录与维护规范

本仓库（`xiyu-skills`）用于长期沉淀通用、可移植、可公开分享的 Agent Skills。

---

## 1. 目录结构与命名

```text
skills/<category>/<skill-name>/
├── SKILL.md          # 必需：核心执行说明与 YAML frontmatter
├── README.md         # 可选：面向人类的背景、示例与安装说明
├── references/       # 可选：按需加载的领域参考、案例、检查表
├── scripts/          # 可选：零硬编码路径的辅助脚本
└── assets/           # 可选：模板、样例数据或静态资源
```

命名约定：

- 分类目录 `<category>` 与技能目录 `<skill-name>` 统一使用小写英文 `kebab-case`（例如 `vocab-reframe`）。
- `<skill-name>` 必须与 `SKILL.md` frontmatter 中的 `name` 字段**完全一致**。
- 同名 `SKILL.md` 仅放该技能目录根路径下，确保复制到目标 Agent 的 `skills/` 目录后即可直接识别。

---

## 2. 分类体系

当前一级分类位于 `skills/` 下：

| 分类目录 | 覆盖范围 | 典型内容 |
| :--- | :--- | :--- |
| `skills/prompting/` | 需求校准、提示词工程、AI 协作 | 需求重写与词汇校准、Prompt 优化、规格翻译 |
| `skills/engineering/` | 软件研发、架构与工程效率 | 代码审查、架构评估、测试策略、调试排障、API 设计 |
| `skills/creative/` | 视觉、3D、影视、音频与图解 | 3D 建模与 Lookdev、导演分镜、音频创作、SVG 技术图 |
| `skills/workflow/` | 自动化工作流、整理与效率 | 文档整理、复盘模板、信息提炼、个人工作流编排 |

新增一级分类的条件：

1. 现有 4 类均明显不匹配，且预计会沉淀 2 个及以上同类技能时，可在 `skills/` 下新增同级分类目录，并补充该目录的 `README.md` 与主 `README.md` 索引。

---

## 3. `SKILL.md` 编写要求

`SKILL.md` 顶部必须包含标准 YAML frontmatter：

```markdown
---
name: skill-name-in-kebab-case
description: >-
  一句话讲清技能做什么，以及明确的触发时机与不适用边界。
---
```

编写原则：

1. **聚焦执行指令**：写清步骤、硬边界、输出格式与自检规则；大段背景说明与案例拆入 `references/` 按需加载，避免撑爆上下文。
2. **明确的禁用边界**：写清“什么时候不要用”，防止 Agent 过度触发。
3. **路径相对化**：引用同目录内的参考文件或脚本时使用相对路径，不写死本机绝对路径。
4. **自包含可移植**：纯 Markdown 优先；如含脚本，尽量零外部依赖、跨平台可运行，且不强制联网。

---

## 4. 入库前必过检查清单

由于本仓库为公开仓库，每次提交前必须逐项核对：

- [ ] **隐私与脱敏红线**：不包含任何公司/组织内部域名、内部系统代号、私有数据库/业务名、个人私有路径（如特定本机用户目录）、Token、密钥或未公开的内部文档链接。
- [ ] **结构完整**：`skills/<category>/<skill-name>/SKILL.md` 存在，且 `name` 与目录名一致，frontmatter YAML 可正常解析。
- [ ] **索引同步**：已更新仓库根 `README.md` 与对应 `skills/<category>/README.md` 中的技能列表。
- [ ] **实测通过**：在至少一次真实任务中触发运行过该 Skill，回读确认输出符合规范、无静默错误。
