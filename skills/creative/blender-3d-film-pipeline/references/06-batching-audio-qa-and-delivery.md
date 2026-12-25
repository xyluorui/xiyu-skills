# 06 · 批渲调度、音画同步封装、自动化质检与诚实交付

> 定位：把“单次能跑通”升级为**可断点续渲、局部返工、音画样本级对齐、自动化质检、可独立迁移交付**的工程级成品。

---

## 一、通用工程目录与模块分层（跨项目复用模板）

无论最终产出是单个 `.glb`、一组棚拍图、一段 3D 短片还是交互网页，都建议用清晰的 5 目录结构组织独立工程（避免脚本和临时图堆成一团）：

```text
project_workspace/
├── src/                  # 核心源码：场景构建 / 动画驱动 / CLI 渲染 / 音频 / 拼图与质检
├── scripts/              # 可复跑入口脚本（如 run.ps1 或 run.sh）
├── renders/  (或 outputs/) # 最终交付物（MP4 / .blend / .glb / 高清静帧）
├── frames/               # 渲染源帧序列（按需保留以便局部重渲；体积过大时说明清理策略）
├── comparisons/          # 独立审核目录（严禁进入最终成片！）
│   └── verification/     # 自动化断言 JSON、日志与抽帧终审图
├── STATUS.md             # 运行环境、可复跑命令、实测数据与诚实局限披露
└── SOURCES.md            # 资产来源、独立编写清单、渲染溯源与合规说明
```

### 离线批渲 CLI 必备参数规范
所有支持批量产出的渲染脚本（无论是 Blender 还是 Three.js 无头截屏）都应遵循统一接口：
- `--frames`：逗号分隔精确跳帧列表（用于单帧排障与确定性测试）
- `--start` / `--end` / `--step`：半开区间 `[start, end)` 连续渲染
- `--res`：目标分辨率（如 `640x360` 预览、`1280x720` 母带）
- `--samples`：采样数（按引擎与档位覆盖）
- `--seed`：全局确定性随机种子
- `--skip-existing`：跳过已渲染非空 PNG（实现单卡安全断点续渲）
- `--out-dir`：输出目录隔离（避免覆盖旧版本）

> **局部返工的威力**：把场景构建与逐帧驱动解耦后，哪怕修改了第 4 阶段的材质或某 20 帧的穿模，也只需运行 `--start 1200 --end 1220 --skip-existing`，几秒到十几秒即可精准打补丁！

---

## 二、声画同步的数学与混音原则

### 2.1 零误差采样对齐
对任意帧率 `fps`（如 `60` 或 `30`）与标准视频采样率 `sr = 48000`：
- 每帧采样数 `spf = sr / fps`（`60 fps -> 800 采样/帧`；`30 fps -> 1600 采样/帧`）；
- 半开帧区间 `[start, end)` 精确对应音频切片 `[start * spf, end * spf)`，音视频时长差在数学上恒为 `0`；
- 画面第 `k` 帧发生的卡点事件（碰撞、机械解锁、爆发、切镜），对应采样偏移严格为 `k * spf`。

### 2.2 声音设计三层结构与质检
无论程序化合成（`numpy`）还是使用外部音轨/AI 音乐生成模型：
1. **三层频段分工**：低频氛围铺底（Drone/Pad）+ 中高频帧级卡点拟音（Foley/Impulse）+ 高频亮点泛音（Shimmer/Chime），并给左右运动施加等功率声像（`cos/sin`）。
2. **动态安全**：整轨做软限幅（如 `np.tanh`）防数字削波，头尾加平滑升余弦淡入淡出，避免结尾爆音。
3. **必做实测**：封装前用 `read_audio` 亲自试听一遍，确认音画情绪匹配、无刺耳高频或杂音。

---

## 三、成品导出与跨端封装规范

### 3.1 成片视频封装（FFmpeg 工业模板）
```powershell
# PowerShell 下务必用数组传参，避免带空格路径或复杂管道转义崩溃
$ffmpegArgs = @(
    "-y",
    "-framerate", "60", "-start_number", "0",
    "-i", "frames_master\%04d.png",
    "-i", "audio\master_48k.wav",
    "-c:v", "libx264", "-preset", "slow", "-crf", "16",
    "-pix_fmt", "yuv420p",
    "-r", "60",
    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
    "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
    "-movflags", "+faststart",
    "-shortest",
    "outputs\MASTER_1280x720_60fps.mp4"
)
& ffmpeg @ffmpegArgs
```
- **三大必带参数**：`-pix_fmt yuv420p`（全平台硬解兼容）、BT.709 色彩标签（防播放器发灰偏绿）、`-movflags +faststart`（确保 `moov` 前置支持秒开与拖动）。

### 3.2 3D 资产跨软件导出（`.glb` / `.gltf`）自检清单
导出给 Web / Three.js / 游戏引擎或他人编辑时：
- 贴图打包进文件（或使用相对路径附在同级 `textures/`）；
- 导出时勾选 `+Y Up`（glTF 规范），开启 Apply Modifiers（若无需在目标端修改器）；
- 导出后用独立命令（如 Blender 重新空场景导入该 `.glb` 或用 Three.js GLTFLoader 加载）验证零报错、尺寸正常、材质未丢失。

---

## 四、自动化数值断言（让验收有客观证据）

在最终宣称“完成”之前，按交付类型跑对应的自动化断言，并把结果落盘到 `verification/`：

### 4.1 随机跳帧确定性校验（所有批量渲染项目必跑）
挑全片粒子/形变最复杂的 1 帧，用独立新进程重渲，与连续序列逐像素比对：
```python
import numpy as np
from PIL import Image

def verify_seek_determinism(ref_png: str, jump_png: str, max_tol: int = 1):
    a = np.asarray(Image.open(ref_png).convert("RGB"), dtype=np.int16)
    b = np.asarray(Image.open(jump_png).convert("RGB"), dtype=np.int16)
    assert a.shape == b.shape, f"分辨率不一致: {a.shape} vs {b.shape}"
    diff = np.abs(a - b)
    res = {
        "max_abs_diff": int(diff.max()),
        "mean_abs_diff": float(diff.mean()),
        "exact_match_pct": float((diff.max(axis=-1) == 0).mean() * 100.0),
    }
    res["passed"] = (res["max_abs_diff"] <= max_tol) and (res["mean_abs_diff"] < 1e-4)
    return res
```

### 4.2 全片黑帧扫描与 `ffprobe` / `+faststart` 断言
- **黑帧扫描**：遍历全部渲染源帧计算 RGB 亮度均值，确认除显式设计的淡黑片尾外，意外黑帧（`mean < 5.0`）为 **`0`**。
- **`ffprobe` 核验**：读取最终交付 MP4，验证 `width/height`、`r_frame_rate == avg_frame_rate`、`nb_frames`、视频/音频时长差 `< 1 帧`、`yuv420p`、`bt709`、`48000 Hz` 立体声。
- **`+faststart` 核验**：读 MP4 文件前几个 Box 偏移量，断言 `offset('moov') < offset('mdat')`。

### 4.3 直接从最终交付物解码终审图
用 `ffmpeg select=eq(n\,f1)+eq(n\,f2)+...` **直接从最终交付的 `.mp4` 解码抽取**关键帧与转场边界帧，拼成终审图并用 `read_image` 亲自查看，彻底杜绝“源帧正常但封装出错”的盲区。

---

## 五、诚实双文档交付规范（`STATUS.md` & `SOURCES.md`）

交付给用户的工程必须附带两份清晰、不夸大、不隐瞒的文档：

1. **`STATUS.md`（运行与验收档案）**：
   - 实测环境：操作系统、CPU/GPU 型号与显存、Blender/Node/Python/FFmpeg 精确版本；
   - 完整可复跑命令：经实际运行验证的命令（含种子、分辨率、采样率与参数）；
   - 实测结果汇总：`ffprobe` / 确定性校验 / 黑帧扫描的真实输出数字与验收图路径；
   - **诚实披露近似项与已知局限**：如实写明离屏预烘焙贴图、是否关闭光追/运动模糊、采样率分段、或退出阶段驱动告警的核查结论。
2. **`SOURCES.md`（资产与合规清单）**：
   - 只读复用项（外部模型、贴图、HDRI、逐帧数据、音轨）及来源与授权说明，明确声明零参考视频像素混入成片；
   - 独立编写代码与程序化生成几何/材质/音轨清单；
   - 完整渲染溯源（引擎、种子、采样配置与运行平台）。
