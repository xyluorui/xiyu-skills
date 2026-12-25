# 3D 角色制作 / 3D Character Workflow

用 `3d-character` 独立制作三维角色，支持参考图审核、局部修形与 VRM/GLB 导出验证。制作与导出均可在本地 Blender 离线完成，实机宿主验证按需选择目标应用。外部软件、依赖与许可说明见[依赖与许可索引](references/notices.md)。

本技能以纯 Markdown 方法论为主，配套零外部服务依赖的 Blender 与 Python 辅助检查脚本（`scripts/`），可直接复制到任意遵循 `SKILL.md` 规范的 Agent 技能目录（如 `~/.claude/skills/`、`~/.codex/skills/` 或 `<项目>/.claude/skills/`）使用。

## 本地角色建模与审核

从[身体定形](references/body-shape.md)、[头脸塑形](references/head-modeling.md)、[发束制作](references/hair.md)或[服装制作](references/garment/index.md)开始。使用随包的[本地建模与检查工具](references/model-checks.md)可在 Blender 后台做局部试样、截面测量、眼区遮挡对照及静态 GLB 重放核对。需要发束多控制边时可查阅[HairMesh 与原生发束](references/hair-controls.md)，需要接口与衣片检查时查阅[头身接口与衣片外层检查](references/fit-inspection.md)，需要裤袜与针织材质流程时查阅[裤袜与针织适配](hosiery/index.md)。

所有身体、头脸、头发、衣装、服装材质和参考图审核均从同一个[任务索引](SKILL.md#tasks)进入。Agent 可按[任务依赖](references/dependencies.md)检查本地环境并按需准备缺项：

- [角色制作流程入口](SKILL.md)
- [启动记录模板](assets/templates/startup-record.md)
- [依赖与示例许可索引](references/notices.md)
