# 服装材质 · 裤袜面板与批处理

工具依赖 Blender 的 NumPy 和 VRM Add-on 的 MToon 1.0 支持。本地实测版本为 Blender 5.3。脚本直接运行随 Skill 提供的实现，手动操作用随包的 `hosiery_materials` 面板。以下命令中的 `BLENDER` 是可执行文件，`SKILL_DIR` 是本包的 `3d-character` 绝对目录，输出使用新路径。

命令中的 `source.blend` 和 `legs.json` 需要自行准备。下方的 Legwear、Socks、Body 和 Skin 都是示例名称。先运行 `inspect`，按清单修改配置，再选择 `apply` 或 `compare`。示例命令中的 `--vrm` 仅用于需要导出且具备有效人形绑定的工程。

如果拿到的是 `.vrm`，先用 Blender 的 VRM 导入器打开角色，另存为 `.blend`。批处理直接加载随包模块。仅需交互面板时，在工作目录把 [面板源码](../blender_addon/hosiery_materials/__init__.py) 所在的整个 hosiery_materials 文件夹（含 assets，保留顶层目录）压成 ZIP，从 Blender 偏好设置安装并启用。打开角色，在 3D 视图按 **N → 服装材质 → 裤袜材质**。每条腿可直接选档或用 **− / +** 调节厚薄。切换纱色时会载入分区层次和侧向覆盖的初始值，随后可分别微调。退出编辑模式后点击“应用裤袜材质”。面板会处理所有已指定网格的侧别。只更新一侧时可使用下方单侧批处理配置。

```sh
"$BLENDER" -b -Y source.blend --python-exit-code 1 --python "$SKILL_DIR/hosiery/scripts/run.py" -- inspect --output inventory.json
"$BLENDER" -b -Y source.blend --python-exit-code 1 --python "$SKILL_DIR/hosiery/scripts/run.py" -- apply --profile legs.json --output candidate.blend --vrm candidate.vrm --report applied.json
"$BLENDER" -b -Y source.blend --python-exit-code 1 --python "$SKILL_DIR/hosiery/scripts/run.py" -- compare --deniers 10 40 90 150 --profile legs.json --output comparison --vrm
```

`apply` 可以单独指定一侧。对已绑定工程，`{"sides":{"L":{"denier":110}}}` 会沿用左腿已有设置，只改厚薄。`denier` 填 10 至 150 之间的整十整数。在顶层给出 `character_name` 可以让导出的模型名称带上左右腿档位。

`compare --deniers` 按给定顺序拍摄所选档位，`--all-deniers` 从 10D 拍到 150D。省略这两个选项时默认使用 60D、40D、20D。对照使用骨架静置姿势，只用于比较材质。输出包括 `comparison.png`、可点开单图的 `comparison.html`、记录每档参数的 `comparison.json` 和首个档位的已绑定工程。加 `--all-blends` 保存每档工程，加 `--vrm` 导出每档 VRM。

```json
{
  "sides": {
    "R": {
      "object": "Legwear", "slot": "Socks", "scope": "negative_x",
      "color": "black", "denier": 60, "finish": "soft", "mapping": "fit",
      "skin": "#E5AAA4", "zone_detail": "auto", "grazing_cover": "auto"
    },
    "L": {
      "object": "Legwear", "slot": "Socks", "scope": "positive_x",
      "color": "black", "denier": 60, "finish": "soft", "mapping": "fit",
      "zone_detail": "auto", "grazing_cover": "auto",
      "sample": {"object": "Body", "slot": "Skin", "z_range": [0.74, 0.76], "x_range": [0.02, 0.14]}
    }
  }
}
```

面板的“深色”和“浅色”对应配置值 `black` 和 `white`。已有工程继续使用原字段和枚举值。请将适配后的配置保存为 `legs.json`。首次绑定时按实际工程提供完整信息。仅当配置不含 `object`、`slot`、`scope`、`faces` 时，脚本才会复用该侧已保存的绑定。网格和材质名使用当前文件的清单，材质槽也接受从 0 开始的编号。`skin` 填 sRGB 取样值，或用 `sample` 指向皮肤材质，在世界坐标的指定范围内取面中心的贴图颜色中位数。示例中的肤色和测量范围需按角色填写。面板可通过“选面取色”读取选中皮肤网格的基础色。

| 设置 | 适用情形 |
| --- | --- |
| `scope: slot` | 该实例的整个材质槽都属于目标袜面。共享材质会按实际面域隔离 |
| `positive_x`、`negative_x` | 同槽内两只袜位于世界 X 的两侧。可用 `center_x` 调整中线 |
| `faces: [0, 7, 12]` | 显式指定原网格上的面编号，须属于选定的槽。在面板中可进入编辑模式选面并绑定，退出编辑模式后应用 |
| `mapping: fit` | 从静止表面与人形膝骨拟合纱线朝向，烘到原第一套 UV。可用 `knee_z` 指定世界膝高，`front_angle` 调整正面相对 Blender −Y 的角度，`resolution` 可设 512、1024、2048 或 4096。普通单图 UV 可跨环绕接缝。同一侧不同部位占用相同 UV 且需要不同着色时，需先处理对应袜片的 UV |
| `mapping: strip` | 已有筒形校准坐标。U 绕腿一圈，正面在 0.5，V 自下向上，膝盖约在 0.60，靴口约 0.01，袜口约 0.96。该模式直接使用 2K 底色和 4K 织纹法线 |
| `zone_detail` | 分区层次，0 至 1。控制袜口、膝部、小腿和靴口之间的织物覆盖度变化。用 `auto` 取深色 0.76、浅色 0.52 |
| `grazing_cover` | 侧向覆盖，0 至 1。轮廓越斜越接近选定纱色。用 `auto` 取深色 0.70、浅色 0.46 |

深浅两色各有按肤色混合校准的厚薄曲线。`matte`、`soft`、`oil` 分别选择哑光、柔光和亮光。比较 D 数时，纱纹、反光图和强度保持同一设定。专用材质只分配给目标面，后续调节从参考色样重新计算。编辑前的来源工程可用于恢复原穿搭。

## 厚薄标定与旧工程兼容

工具从固定的两张 60D 参考底图还原每个位置的肤色混合比例，在**线性光**里只改变这个比例，再混入当前角色的肤色。膝头、袜口的差别和细纱随图保留。深浅两色各用对应的 60D 底图作视觉基准。降低档位时，基础色在混合结果中的占比增加。两种颜色独立校准，glTF 材质沿用 `OPAQUE`，覆盖度由颜色混合表现，不依赖透明排序，光泽和织纹沿用本侧选择。

20D、40D、60D 是原来调好的三个视觉锚点。两色各自对光学厚度系数分段线性插值，10D 使用对应 20D 系数的一半，70D 至 150D 延续该颜色从 40D 到 60D 的斜率。系数越高，底图中透出的肤色比例越低。档位按这套角色材质的外观标定。

旧项目缺少 `zone_detail` 或 `grazing_cover` 时，缺失项沿用 0，单侧更新会读回已有设置。要在原绑定上启用两层，可使用 `{"sides":{"R":{"zone_detail":"auto","grazing_cover":"auto"}}}`。控制为 0 时回到该项基础效果。两组纱色用相同的部位和视角规则，按纱色使用各自的覆盖度曲线和强度。

Blender 用着色器按观看角度混合肤色与纱色。VRM 把部位色差写入底色与阴影贴图，用 MToon 视角补光近似角度变化。排查回导差异时，用同一姿势和灯光比较启用和关闭分区层次两份 VRM。

如果换了角色，先看取肤色位置和 UV 适配。如果只改一条腿的 D 数，直接复用工程中保存的绑定。对照时在同侧、同一光线下观察膝头和小腿。

初次校准时先固定同一侧的基础肤色与照明，再依次检查覆盖度、纱线方向和屈膝后的高光。随包底图与织纹法线由项目生成。

## 回导外观

固定同一侧，分别对照高光带连续性和膝头至踝部渐变。记录插件与导出版本，保留原工程，重新应用会按当前算法重算。

<a id="comparison"></a>
## 同条件对照

固定同一侧、灯光、机位、姿态和导出版本。先检查完整穿搭的正面与斜侧。需要排查接缝或分区时再对照局部。只改一个变量再回读同一侧，两侧纱色不同时不要把两条腿的差异直接归因于 D 数。

| 看到的问题 | 优先对照 |
|---|---|
| 换了角色，同档偏灰或偏红 | 查邻近皮肤的取色范围、色彩空间和选面，先保持 D 数与光泽不变 |
| 膝窝与小腿层次颠倒 | 对照部位遮罩、膝高、纱线方向和 UV 复用区。已有绑定时比较中性与同一屈膝姿势 |
| 只有斜侧过黑或过白 | 固定分区层次，只调侧向覆盖。区分 Blender 受光与回导 MToon 补光 |
| 近看织纹有断口、远看出现条纹 | 查纵向纹理朝向、法线强度、接缝与缩小采样。单独开关织纹后再调整光泽 |

把档位当作该角色的视觉控制。屈膝成片只说明那个角度的外观，不能据此认定材质按布料受力自动重算。沿用已认可的旧版时先保存当前外观和版本。
