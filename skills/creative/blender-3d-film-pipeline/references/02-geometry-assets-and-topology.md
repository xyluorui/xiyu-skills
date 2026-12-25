# 02 · 空间数学、几何构造与外部资产处理

> 定位：覆盖全品类 3D 创作的空间基础能力——跨引擎坐标与相机对齐、程序化几何拓扑选型、零预制模型“去积木感”构造法，以及外部 `.glb`/`.fbx`/`.obj` 资产的标准化体检。

---

## 一、跨引擎空间数学与相机对齐原理（授人以渔）

当你在 Three.js / glTF / Unity / OpenCV / 外部数据表与 Blender 之间迁移相机、角色或动画轨迹时，绝不要靠记忆猜轴向，而是掌握**手性不变性**与**实证回投法**：

### 1.1 为什么 `det(M)` 决定了一切？
把源坐标 $\mathbf{p}$ 映射到 Blender 坐标 $\mathbf{p}' = M \mathbf{p}$：
- **保手性正交旋转（`det(M) = +1`）**：如 Blender 原生 glTF 约定 $P(x, y, z) = (x, -z, y)$。优点是不改变手性、不反转面绕序、旋转方向不变号。
- **轴置换反射（`det(M) = -1`）**：如 $S(x, y, z) = (x, z, y)$（数值不改符号，便于对照表格）。**但只要 `det = -1`，必须同步补偿三件事**：
  1. 源右手系绕某轴转 $+\theta$ 映射后对应 Blender 同号轴转 $-\theta$（漏负号导致朝向反 180°）；
  2. 源系局部 $4\times 4$ 矩阵 $M_{\text{src}}$ 映射为 $S_4 M_{\text{src}} S_4$；
  3. 手算构建多边形时务必重算外法线（`recalc_face_normals`）。

### 1.2 15 行通用投影回投门禁
任何带相机参数的项目，先用 3–5 个关键锚点在 3 个不同景别帧上做针孔模型回投，只有误差稳定 **`< 1.0 px`（理想 `< 0.01 px`）** 才能进入后续制作：

```python
import numpy as np
from mathutils import Quaternion

def project_blender_point(cam_pos, quat_wxyz, lens_mm, sensor_w_mm, world_pt, width=1280, height=720):
    q = Quaternion(quat_wxyz).normalized()
    R_c2w = np.array(q.to_matrix(), dtype=np.float64)
    p_cam = R_c2w.T @ (np.asarray(world_pt, dtype=np.float64) - np.asarray(cam_pos, dtype=np.float64))
    depth = -p_cam[2]
    if depth <= 1e-6:
        return None
    fx = (lens_mm / sensor_w_mm) * width
    u = width * 0.5 + fx * (p_cam[0] / depth)
    v = height * 0.5 - fx * (p_cam[1] / depth)
    return (u, v)

def diagnose_projection_error(cam_pos, quat_wxyz, lens_mm, world_pt, target_uv, width=1280, height=720):
    uv = project_blender_point(cam_pos, quat_wxyz, lens_mm, 36.0, world_pt, width, height)
    assert uv is not None, "点位于相机后方"
    return float(np.hypot(uv[0] - target_uv[0], uv[1] - target_uv[1]))
```

> **必查项**：Blender 四元数顺序为 `(w, x, y, z)`，而多数 JS/CSV 导出为 `(x, y, z, w)`；横屏项目显式锁定 `cam.sensor_fit = 'HORIZONTAL'` 与 `sensor_width = 36.0`。

---

## 二、程序化几何构造决策树（按形体选最稳手法）

从零写代码建任意 3D 物体时，不要硬用原始球体和圆柱去拼，应按几何特征选择最干净的程序化手法：

| 几何形态特征 | 推荐构造方法 | 典型对象 | 关键质量要点 |
|---|---|---|---|
| **轴对称器物** | **旋转放样（Lathe / Spin）** + `Bevel` + `Subdivision` | 瓶罐、玻璃罩、耳罩、轮毂、奖杯、底座、顶钮 | **防极点捏皱**：倒角处用余弦加密采样；极点端面尽量做平盖倒角或全四边面顶盖，避免极细三角扇在特写下出现黑洞/凹点 |
| **流线有机壳 / 角色头罩** | **全四边面极角循环（All-Quad Loop）** + 统一解析曲面 | 角色头壳、头盔、流线机身、曲面风挡、贴合眼片 | 严禁依赖布尔挖洞（会生细长三角面导致细分起皱）；相邻嵌套件（如眼片与面罩）共享同一解析曲面方程并按法线外偏固定距离 |
| **机械件 / 折面 / 薄片结构** | **截面放样（Loft）** + `Solidify` + `Bevel` + `Weighted Normal` | 机械爪、武器、折纸、建筑构件、手持道具 | 薄壳（玻璃壁、纸片、外壳）必须给 `Solidify` 真实厚度（否则折射与双面阴影穿帮）；硬表面加 `Weighted Normal` 保持大面平整 |
| **建筑群 / 森林 / 机械阵列** | **模块化原型 + 实例化（Instancing）/ Geometry Nodes** | 城市街区、科幻廊道、森林植被、齿轮阵 | 把 10–20 个风格统一的基础模块按固定种子做位置/旋转/尺度随机化，用极少代码实现宏大场景，切忌手工硬编码上百个孤立物体 |
| **有机生物 / 复杂地形** | **多尺度噪声置换 + Voxel Remesh / 细分雕塑**（Blender MCP 下可结合雕刻修改器） | 山体、岩石、苔藓、有机角色躯干 | 先大块面定型，再用多尺度 Noise 叠加细部置换，避免从一开始堆高密噪点毁掉剪影 |

---

## 三、去积木感的四层造型构造法（Zero-to-One 核心心法）

为什么很多代码建出来的 3D 资产一眼看上去像“儿童积木”或“生硬拼接”？因为只做了第一层。任何高水准纯代码建模都必须走完四层：

1. **第一层 · 大剪影与主比例（Primary Massing）**
   - 先在正/侧视图确认 2D 剪影有辨识度与视觉重心（例如头身比、底座高宽比、轮廓起伏节奏）。
2. **第二层 · 结构装配与接缝（Secondary Structure & Panel Seams）**
   - **核心铁律：真实工业品和成熟角色几乎没有“两片几何体硬切相交”的交界！**
   - 凡是体块交界处，必须补出结构语言之一：内翻唇边（Recessed Lip）、深色胶圈垫片（Gasket）、阶梯倒角（Stepped Bevel）、卡槽或可见铰链销。**没有倒角就没有真实高光！**
3. **第三层 · 材质物理对比阶梯（Tertiary Material Contrast）**
   - 相邻表面至少拉开 **3 档不同的光响应**：例如「高光清漆/陶瓷（`Coat` + 极微弱橘皮凹凸）」 vs 「通透折射玻璃/切工光学件」 vs 「哑光软胶/织物（`Sheen`）/ 拉丝金属」。具体调整原则见手册 `03`。
4. **第四层 · 微细节与表面层次（Quaternary Micro-Detail）**
   - 滚花、螺钉、刻度点、微编织凹凸、极细微表面颗粒——只在前三层完全立住之后才加。

---

## 四、外部 3D 资产（`.glb` / `.fbx` / `.obj` / 贴图）导入体检清单

当项目允许引入外部模型、材质包或 HDRI 时，导入后立刻做 5 项体检，防止后期动画与导出返工：

1. **烘焙变换探测**：打印 `obj.matrix_world`、`obj.location` 与 `bound_box`。若物体初始位置或姿态已烘焙进顶点，记录 `base_coords` 或在动画驱动前扣除初始偏移，严禁叠加两套位移。
2. **尺度与轴向归一化**：Blender 默认 `1 unit = 1 meter`，但部分外部模型按厘米导出（大了 100 倍），先统一归一化到真实米制尺度再设相机近/远裁面（`clip_start` / `clip_end`），否则易产生 Z-fighting 深度闪烁。
3. **枢轴归位（Pivot Placement）**：角色关节枢轴必须落在球窝中心，门/盖板枢轴落在铰链轴上，道具枢轴落在握点或底面中心。
4. **法线与 UV 完整性**：检查是否存在反向法线黑面、重叠 UV 或缺失贴图路径；导出 `.glb` 给 Web/Three.js 时，确保所有贴图已打包（`pack()`）且压缩为 Web 友好的 PNG/WebP。
5. **资产命名与授权记录**：整理清晰的 Collection 层级与语义化对象名（避免 `Cube.042` 或 `Mesh_77`），并将每个外部模型/贴图/HDRI 的来源与授权写入 `SOURCES.md`。
