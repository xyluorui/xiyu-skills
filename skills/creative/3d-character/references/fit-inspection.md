# 接口和衣装贴合

先确认成品是同圈接合、衣领包住颈段、独立饰件压住衣片，还是有意留空。精确重合只适用于指定要相接的那一圈。先看[运行方法](model-checks.md)，在已装到同一坐标和姿势的副本上检查。下列 JSON 是配置模板。按当前网格替换对象名、轴向、材质、选区和容差，将需要的规则放在同一个 JSON 对象中，保存为 `patches.json`。命令里的 current 和 first 分别代表待查与基准模型，需自行提供。

<a id="interfaces"></a>
## 领内、颈底与其他平面接环

两件共用一条基准环时，从同一组空间采样构造对应边界，分别向衣内和颈上方过渡。需要独立闭合件时各自留端盖。计划焊接时才处理内部盖面、接边与法线。若已存在整圈匹配但前方仍有横线，改查前领高度、内衬露色、法线或材质分界。锁住获审接口，斜上看领窝，低角度看下巴，背面看后颈与发梢。

```json
{
  "interfaces": [
    {"a":["Collar.seat","max"], "b":["Neck.socket","min"],
     "axis":"Z", "plane_tolerance":0.000001, "tolerance":0.00001}
  ]
}
```

- 分别取两个对象在指定世界轴上的最高或最低端。取环容差用于识别端面上的点。只从侧面三角形取端边，忽略盖面中心和扇形对角线。每侧均需得到一个闭环才继续。斜切口、双层管口、未封闭的边链、分叉或带有更高装饰的对象，改用实际选环或隔离副本。
- `plane_gap_b_minus_a` 为 B 平面坐标减 A。接着看点数、双向唯一配对 `pairs`、最大双向最近点距离和相邻顺序。允许环起点或走向相反。候选过多时先检查容差和拆点，不能放大容差把两个不同的轮廓强配在一起。
- `match` 说明两个采样环在容差内一一对应且邻接一致。`review` 请查尺寸、偏移或环序，`unresolved` 表示无法确定唯一闭环或配对。共面端盖的三角面相交数可为零。环对齐不代表已经焊接、接缝不可见或转头时不会裂开。

<a id="surfaces"></a>
## 发带、鞋面或衣片的外层

先定可见外表面，再向里面加厚、桥接侧壁、沿最终表面放缝线和扣件。直带遇到弯曲肢体时，连同带端、扣舌及邻近饰线用同一局部坐标变换。对照受影响的手腕、脚跟、腋下和弯折处。单件内部打折用 `issues.self_pairs`，两个整体的接触用 `pairs`，指定外层碰到皮肤用 `surfaces`。

**选择外层**时，优先使用仅赋给外侧的材质，或外侧专用顶点组。生成器若明确保存了顶点起止位置，也可以指定从零开始、含起点不含终点的区间。不能根据总点数猜测哪一半朝外。每条规则只选一种方法。

```json
{
  "surfaces": [
    {"object":"Sleeve.L","skin":"Arm.L","outer":{"group":"Outside"}},
    {"object":"Shoe.L","skin":"Foot.L","outer":{"material":"Upper fabric"}},
    {"object":"Strap.L","skin":"Calf.L","outer":{"vertex_range":[0,128]},"tolerance":0.000001}
  ]
}
```

使用当前文件内实际存在的对象名。仅查一个部位时只保留一条规则。顶点组要求权重大于 0.5，整个多边形的所有顶点均选中才归到外层，部分选中为混合面。材质法按面材质匹配，其余统一算其他面。先单显选区，防止把共享外沿的侧壁、未选缝边或误用同材质的内衬算错。

```sh
"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/model_probe.py" -- current.blend --spec patches.json --out source-fit.json

"$BLENDER" -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/model_probe.py" -- current.glb --basis current.blend \
  --before first.glb --before-basis first.blend --spec patches.json --out exported-fit.json
```

直接读 GLB 可按保留下来的材质选择。按顶点组或区间查 GLB 时，用 `--basis` 给出同一版的原生工程。脚本按世界位置把拆出的角点映回源点，逐三角面核对所属源面、覆盖数和边界，允许同一多边形内的对角线改变。多解、缺点、同名件被切分、视口和导出修改器不同都要先复核对应关系。索引区间不用于已启用修改器的网格。只测一版时省略两项 before 参数。两版选择器或命名不一致时，各跑一个配置，再按真实部位配对。

**如何处理结果**

1. 列出 `outer_triangles` 和 `outer_pairs`，用 `sample_hits` 中的世界坐标定位。后者是三角面对数，查看受影响的外层三角面数用 `outer_triangles_hit`。混合面、其他面分开列出。
2. `negative_samples` 和 `min_oriented_sample` 来自外层顶点相对最近皮肤三角面的法线方向。全埋在体内可能没有交线，遇到负值先查实渲、皮肤封闭性和法线。凹面、开口与两层面很近时，这个符号不能判定真实内外。
3. 穿出集中在固定端时，优先调末段截面宽度、路径和贴合方向，再放回跟随缝线。查脚后斜视、低机位、整身比例和相邻皮肤。内衬或缝边搭接要按用途判断。按本次实际选件、姿势和采样范围交代结果。
