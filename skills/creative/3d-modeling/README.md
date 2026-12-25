# 3D Modeling · 三维建模与装配

一个面向 Codex 的中文 Skill。用灰模验证比例与装配，用实际机位检查场景，最后把导出文件放进空工程复查。

| 机械道具 | 城市布局 | 室内布景 |
|:---:|:---:|:---:|
| ![台灯关节与灯罩](references/examples/lamp-plus_y.png) | ![楼群与通道](references/examples/buildings-top.png) | ![桌面的工作区](references/examples/table-top.png) |

这些灰模来自三维动画短片《逃离渲染》。仓库提供制作方法、七张参考图、两份 CSV 模板和一个 Blender 检查脚本。原片工程、模型与音乐未随仓库提供。

## 安装

在 macOS 或 Linux 上将仓库克隆至 Codex 的个人技能目录。已有同名目录时请先检查本地版本，保留自己的修改。

```sh
git clone https://github.com/xyluorui/3d-modeling.git "${CODEX_HOME:-$HOME/.codex}/skills/3d-modeling"
```

在新会话中输入 `$3d-modeling` 并描述交付目标。也可以从 [SKILL.md](SKILL.md) 直接阅读。使用建模方法无需另装其他 Skill。运行网格检查需要 Blender，已在 4.5.18 LTS 上测试。

## 试一个任务

> $3d-modeling 做一盏双连杆工作灯，交付可编辑的 Blender 文件。请先用灰模展示灯头最高、最低和折回时的状态，检查双杆、转轴和灯罩的间隙，再制作材质。

> $3d-modeling 搭建一段雨夜高架铁路。先给出楼群和轨道的俯视布局，再从列车经过的机位检查哪些建筑挡住了车头。

## 按问题查阅

| 任务 | 参考与模板 |
|---|---|
| 角色比例、曲面、拓扑和材质 | [建模基础](references/modeling.md) |
| 产品、道具与机械连接 | [台灯、键盘、文具与列车](references/objects.md) · [装配表](assets/templates/assembly.csv) |
| 建筑模块、城市与室内布局 | [环境建模](references/environments.md) · [场景表](assets/templates/environment.csv) |
| 多视角灰模、剪影和转台 | [工具说明](references/tools.md) · [Blender 脚本](scripts/blender_review.py) |

## 独立检查已有模型

在仓库根目录执行，替换为可信的本地 GLB 文件和一个尚未创建的输出目录。确保 `blender` 可从命令行启动。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 2 \
  -P scripts/blender_review.py -- qc/first --glb model.glb --views --size 640
```

打开 `qc/first/geometry.json` 查看对象名、包围盒和网格统计，再对照八张灰模与剪影图。大型场景可以换一个输出目录，加上 `--only` 和对象名隔离局部。开放边、负缩放等需要结合用途判断。单帧统计无法证明机构能完成整个行程或全程没有碰撞。
