# 本地建模工具

在 Blender 5.3 的后台新进程运行，使用 Blender 自带的 Python。路径按实际安装与工作目录替换。普通静态网格可直接使用。检查器不给整体通过结论，不会写回工程，也不替代工作台的登记和人审。未要求建模时只做只读检查。

按问题选择 [截面](#sections)、[遮挡](#visibility)、[整圈取景](#framing)、[原生发束](#locks)、[HairMesh](hair-controls.md)、[接口与衣装外层](fit-inspection.md)或[重放差异](#replay)。

## 分件诊断

下列模型文件名、对象名、坐标和机位均为示例。运行前先读取当前工程的对象名。模型可用保存后的 `.blend` 或 `.glb`，报告用尚不存在的文件名。对照时优先用相同格式、比例、显示状态与姿势。只查一版时省略 `--before first.glb`。

```sh
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
SKILL_DIR="/实际安装路径/3d-character"
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/model_probe.py" -- candidate.glb \
  --before first.glb --out audit.json
```

[model_probe.py](../scripts/model_probe.py) 读取当前视图层可见、可渲染网格的求值表面，包括视口修改器与当前帧变形，保存世界坐标包围盒、网格清单和文件摘要。原生工程另记 `control_totals` 与各件 `control` 的未应用修改器计数。控制网格的面环另在编辑模式核对。实例、程序化几何、曲线需要先在副本转成可见独立网格。对象隐藏状态不同将改变结果。

- `current.parts` 按名称列出每件的面数、三角化数、UV 是否存在和合点前边界。UV 存在只代表有坐标层。[各层面积和拆点另查](#replay)。对薄片看开边用途，对实体查开口、方向和负体积。负体积按对象整体计算，不判定内部每个壳的朝向。
- `issues.self_pairs` 按同一件内、不共顶点的三角面对筛选相交候选。查看 `sample_pair_bounds` 给出的前几处世界坐标范围，再在原件查折回、封口或重叠。单件筛查不覆盖跨对象、共点、共边、所有共面重叠或连续碰撞。修订后查 `comparison` 中新增、消失的名称、同名件计数与样本位置，不能只比较总数。重命名后手动核对映射。
- 默认在检查副本内对 GLB 单件按 1e−7 个 Blender 世界单位合并拆点，工程默认不合点。若 `removed_faces` 非零、两层极薄或原有分离缝很近，补跑配置 `{"weld":0}`，比对原始边界和退化面，避免误合。原件不变。
- `comparison.changes` 中的 `changed_fields` 按合点前的求值数组精确比较对象变换、局部坐标、面和边连接、各层 UV、材质槽名和面材质索引。改一束时核对变动名单，再看哪些是随动装饰。点序或浮点尾数变化也会被记录。细分行数变化会让 `face_material` 的数组长度变化，应同时比对槽名与 `used_material_indices`，不能单凭数组不同认定换了材质。形态键、权重、节点和贴图内容另验。
- 查指定两件可加 `{"pairs":[["Lock.outer","Lock.return"]]}`，按准确对象名返回 `contacts` 的三角面对及局部范围。双束示例根区有搭接。相交可能是设计连接，完全包在内部却不碰表面的情形也可能为零。对照单显与装回的近景再判断。
- 需要截面、接口、分层、取景或遮挡时追加 `--spec checks.json`。下列配置可合并到同一 JSON。配置中的名称、尺度和窗口仅为示例。退出码 0 仅代表写出了结果，逐项读取报告。

<a id="sections"></a>
## 同高度量测

```json
{"sections":[{"object":"Torso","z":1.08},{"object":"Torso","z":0.92}]}
```

用精确对象名和世界 Z。+Z 向上、−Y 正面时 X 为宽度，Y 为深度，单位随场景。逐条截线列出 XY 边界、宽度和深度，仅闭合线计算围度。平面与顶点重合时保留上侧交线，避开顶底面和沿整片平面的高度。开边、分叉或多环时先按位置识别，不拿最大一圈代替目标。斜肢关节需将测量副本按局部轴对齐，记录变换。

<a id="visibility"></a>
## 可见与遮挡分开查

下面假设设计要求刘海遮住左眼、右眼虹膜可见，仅演示配置写法。若角色两眼都应可见，分别设置 `visible` 并按实际机位重设窗口。未随包提供名为 `Eye.L.*` 或 `Fringe.*` 的练习工程。

```json
{
  "visibility": [
    {"target":["Eye.L.*"], "occluders":["Fringe.*"], "expect":"hidden",
     "center":[0.135,-0.34,0.4], "grid":[121,85], "step":0.002,
     "yaw":[-90,-45,0,45,90], "pitch":[-20,0,20]},
    {"target":["Eye.R.iris"], "expect":"visible",
     "center":[-0.135,-0.34,0.4], "grid":[121,85], "step":0.002,
     "yaw":[-90,0]}
  ]
}
```

1. `target` 和 `occluders` 按区分大小写的对象名通配，每个模式都要有匹配。先看 `targets` 和 `occluders` 实际清单。不要把腮红、无关贴花或另一侧眼睛计入。睫毛要不要遮住按参考决定。合并成一个对象的眼睛、皮肤和头发，可在诊断副本中按真实材质或面组选区原位拆开。贴在脸上的眼纹要用材质实渲检查。
2. 取目标包围盒中心或已标定的局部中心作 `center`，用 `grid` 两轴采样数及 `step` 世界间距覆盖整个部件和周边。正交机位从 −Y 看向中心为 0°，正角向 +X，正俯仰表示相机在上方。轮廓不确定先用宽窗，再在异常位置加密。只在参考应露出的角度要求可见，其他姿势按需求另测。
3. `hits` 是每窗首先碰到目标的射线数，`without_occluders` 是同窗忽略指定遮挡件后的目标数。隐藏要求在两次均为零时标为 `unresolved`，检查远侧自遮挡、窗口与命名。指定遮挡件移开后可见、装回后零命中才是该遮挡的支持证据。`review` 表示命中与预期冲突，`match` 仅表示采样符合。即使要求可见时命中一条，也要比可见面积、眼神和同角度渲染。工具把网格当作不透明双面表面，不识别透明裁切、灯光和贴图。

**检查窗口是否足够。** 只量局部时按配置保留 `counts`。要判断完整目标，先选对部件。虹膜、眼白、睫毛和眉毛需要时分别检查，避免宽泛通配符混进无需遮住的部分。`target_in_window` 检查所有目标顶点是否都在取样中心围成的矩形内。窗口截断且零命中时，`full_window_counts` 将该角度列为 `unresolved`，不可用局部零命中说明整眼不可见。

- 可把 `grid` 写成 `"fit"`，脚本固定中心和步距，按目标在所列角度的最大投影范围选择同一个奇数行列窗口。先粗后细，窗口过大先检查中心、单位和对象归属。跨版本比较，先从两份 `suggested_grid` 逐轴取大值，再用明确的共同数字窗口复测。
- `first_hit` 标出第一条命中目标的射线及位置，`first_blockers` 只统计忽略遮挡组后确实看到目标的射线在原场景最先碰到的对象。多层叠发时，第一层不一定是唯一的阻挡。先缩小到可疑发束再复查。若出现极小露点，回到材质实渲查识别度，勿把射线计数当像素占比。

<a id="framing"></a>
## 整圈取景

```json
{"framing":[{"center":[0,0,1.2],"height":2.8,"resolution":[1200,1080],
             "pitch":4,"frames":120,"margin_px":10}]}
```

用实际世界中心、**竖向**视野、像素宽高和俯仰角。正交相机绕 Z 从正面向负角度匀速一圈，帧号从零开始，不重复首帧。固定视图改用 `"yaw":[0,-35,90,145,180]` 替换 `frames`。只量指定部件时可加 `"objects":["Hair.*","Ribbon.*"]`，整身审阅还需查整个模型。

`outside` 给出投影越出画面的帧，`below_margin` 包含尚在画内但余量不足的帧。每帧边距依次为左、右、下、上。依 `padded_resolution` 与 `padded_height` 同时设置宽高和竖向视野，可保持每单位像素数。以较长边为相机尺度时，用竖向视野乘以 max(1, 像素宽 / 像素高)。保持新旧版同尺度和相同旋转中心，不能为每一帧单独缩放。预检适用于静态正交、方形像素、无偏移的网格；透视、动作、描边、毛发特效、抗锯齿等仍要看真实成片边界。旧版和修订版均用实际交付文件回导，检查补帧和最终编码。

<a id="locks"></a>
## 可编辑发束试样

使用 [strand_loft.py](../scripts/strand_loft.py) 和[双束示例](../assets/templates/strand-study.json)做独立发束试样。将示例另存到工作目录，命名为 `locks.json`。可以原样运行练习。用于自己的模型时再按头部位置、朝向和尺寸修改站点。使用新目录，不覆盖已有输出。

```sh
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/strand_loft.py" -- --spec locks.json --out locks-01
```

打开 `locks-01/locks.blend`，在大纲视图启用 Hair control paths 并选中 Guide.outer。在编辑模式移动原控制点，用 Alt+S 调宽厚、Ctrl+T 调扭转。保留点数和对象变换，在工作目录另存为 `edited.blend`。然后执行第二条命令。

```sh
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/strand_loft.py" -- --source edited.blend --only outer --out locks-02
```

可选[偏脊截面和 HairMesh 控制边](hair-controls.md)，两条路线都接受站点输入。每束用独立 `id` 和根到梢的 `stations`。一行依次为世界 x、y、z、半宽、半厚、扭转度数。半径为正，末端留微小截面。`normal` 是根部可见面的近似外向方向，要和根部切线错开；`color` 为六位 sRGB。`sides` 是截面分段，`steps` 是相邻站点间细分。脚本沿路径平行移动截面方向，弯折过紧时局部限宽。查看 `locks.json` 的 `min_profile_scale` 和限制最强的站点位置 `narrowest_station`（从 0 开始，小数表示站间），明显小于 1 时先调回弯半径和宽厚，再看是否出现细腰。导出后再跑分件诊断，自动限宽无法保证束间关系。

两个输出目录各含 `locks.blend`、`locks.glb` 和生成记录 `locks.json`。这里的输出记录与工作目录中的站点输入用途不同。可重复指定 `--only`，省略即重建所有束。这是离线重建。只有本工具产生的独立试样支持此入口，其他工程用其原生成器或直接编辑。

每束生成独立纵向 UV，根梢沿 V 递增，各束未合并排图。对选中束会重建网格；已有手修、细分、材质分区、权重或形态键时先保留原件，另试新束。未选中的网格保留。合装前对同编号束核对根梢与镜头，复查带发头脸。

<a id="replay"></a>
## UV 与静态重放

`uv_data` 按每层 UV 的合点前三角面角点检查，列出非有限坐标、单位方格外的角点数、面积最小值、面积不大于 `uv_area_limit` 的三角面数与例子。面积阈值默认为 0，单位是 UV 坐标面积。多层时 `uv_all_layers` 会重复计算同一几何面，缺 UV 的三角面单列。越界可能是平铺或 UDIM 设计，零面积也要结合实际材质判断。没有检查 UV 岛重叠、边距和烘焙质量。

```sh
python3 "$SKILL_DIR/scripts/glb_compare.py" approved.glb rebuilt.glb --out replay.json
```

[glb_compare.py](../scripts/glb_compare.py) 用 Python 3 标准库对比两个独立、具名、未压缩、内嵌资源的静态三角面 GLB。报告写到新文件。不要用它评定蒙皮、动画、形态键、外部贴图、稀疏访问器或不支持的扩展。程序成功退出只代表完成了比较。

1. `same_bytes` 查整个文件。`same_corner_streams` 按索引展开每个面的角点，按节点比较位置、法线、UV、顶点色等属性和图元材质编号。顶点编号可以变，面序、绕序、属性表示和微小浮点差仍会反映为差异。
2. `same_static_inputs` 还要求节点图、材质、采样器、纹理与内嵌图像摘要一致。它不衡量所有渲染器的视觉相似度，也不检查原生编辑器数据。看 `added`、`removed`、`local_position_changes`、`uv_only`、`changed`、`same_node_graph` 和 `changed_resources` 定位差异。同名件全部未动时仍可能是父节点或材质变化。
3. 局部修形先列允许跟随的缝线或饰件。无关件 UV 大幅变化时先查自动重排。需要保留 UV 的区域按原件和角点对应锁住，或记录可复现的布局。保存缓存时一并记录来源、点与面顺序、拆缝和图集的适用条件。修改后按新几何重新核对。控制源、材质或拓扑不匹配时，保留差异，避免以旧缓存盖过新修改。
4. 承诺可重建时，从解压目录实际执行，分别验证原生工程、导出件、资源和脚本。改一束的对照与完全不改的重放是两个试验。保存制作版本、线程设置、依赖和取景。对比图或转台注明实际源文件与镜头，分开记录造型取舍、几何问题和未验范围。
