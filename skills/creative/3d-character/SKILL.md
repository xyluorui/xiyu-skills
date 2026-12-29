---
name: 3d-character
description: >-
  当交付完整角色、局部修形或角色审核时，处理体型、头脸、发型、衣装、权重、表情、物理及 GLB/VRM 验证，不用于仅切换已有角色、操控动作或通用几何拼装。
---

# 3D 角色制作与精修工作流

## 适用范围与运行环境

- 当验收重点是角色形象、部位接合、穿着变形、表情或宿主表现时使用。可独立完成全流程，也可只做角色参考、局部修形或只读审核。只检查通用体块比例、快速拼装几何、切换已有角色或操控桌面动作时不自动选用。
- 按用户目标交付角色参考、可编辑 Blender 工程、GLB 或 VRM。可接收其他流程提供的参考与资产，交回文件及检查记录。仅在用户明确要求实机验证或完整多阶段交付时进入阶段八。
- 本地 Blender 建模和导出不依赖 Blender MCP。按阶段核实建模工具、导出插件和目标宿主。若指定的 Blender MCP 或实时会话不可用，暂停会话内操作，继续可独立完成的参考审核或离线检查。分别记录文件检查、实际回导与宿主实测结果，未执行的项目标为待核验。

新项目先确定交付范围。已有工程从当前文件和目标开始。随包材料按用途分为三类：

- **按部位深入**：[身体塑形](references/body-guide.md)、[头脸与表情](references/head-guide.md)、[发束与挑染](references/hair-guide.md)、[服装制作与修形](references/garment/index.md)、[裤袜与针织材质](hosiery/index.md)。
- **局部排错与复核**：[本地建模与检查工具](references/model-checks.md)、[头身接口与衣片检查](references/fit-inspection.md)、[机械关节局部对照](references/mechanical-case.md)、[发束控制与重放](references/hair-controls.md)。
- **流程与交付**：[启动记录模板](assets/templates/startup-record.md)、[VRM 与宿主验证](references/vrm-and-hosts.md)、[依赖与许可索引](references/notices.md)。

<a id="tasks"></a>
## 任务索引

先读目标与已有确认，按本轮需要打开下表。外部程序和服务按[依赖清单](references/dependencies.md)按需准备。只诊断时对原件只读，按约定输出证据后停止，不擅自改写工程记录。制作中用同一方法复查时，回到已授权的阶段。候选、获审和实测分开记录，案例中的个人选择、数值和授权不继承。

| 用户目标 | 先读 | 深入检查 |
|---|---|---|
| 按图比对、还原度、版本差异 | [参考图与视频只读审核](references/reference-audit.md) | [机位、遮挡和取景](references/model-checks.md) |
| 角色设定、四视图、拆件 | [参考与部件规划](references/design-and-parts.md) | [网格路线和 Tripo](references/mesh-texture-assembly.md#mesh-tools) |
| 身体、比例、手足 | [身体制作](references/body-guide.md) | [截面与关节拓扑](references/body-shape.md) |
| 脸型、眼睛、虹膜与眉睫 | [头脸与眼部](references/head-guide.md) | [曲面与层次](references/head-modeling.md)、[眼区遮挡](references/model-checks.md#visibility) |
| 刘海、发束、发流与挑染 | [发型制作](references/hair-guide.md) | [细节](references/hair.md)、[控制源和回放](references/hair-controls.md) |
| 衣片、袖褶、鞋甲、穿插 | [服装制作与修形](references/garment/index.md) | [接口和外层](references/fit-inspection.md) |
| 服装材质、织纹、厚薄与光泽 | [面料与表面细节](references/garment/surface.md) | [贴图接缝与材质排查](references/mesh-texture-assembly.md#surface-diagnosis) |
| 绑定、表情、物理与交付 | [脸部与表情](references/face-and-expressions.md) | [VRM、宿主和录屏](references/vrm-and-hosts.md) |

## 启动与接续

复用、上传或公开交付素材前核对来源与适用许可，参见[依赖与许可索引](references/notices.md)。

- 读取用户目标、项目计划、已选文件和已有确认，判断当前阶段。文字、单张或多张图片、模型及圈选反馈均可在制作中接入，标明新输入影响的部位与选择。
- 动手前先列出本轮执行步骤、交付物和核验方式。多阶段或跨会话任务可在当前工作目录建立 `PLAN.md` 维护进度、证据和下一步。
- Agent 可按[依赖清单](references/dependencies.md)在授权内按需安装缺项。按当前阶段核实生图、网格生成、Blender、VRM 导出、宿主操作和录屏的实际可用性，记录程序与插件版本、制作执行环境及工程目录。环境接续见[VRM 与宿主验证](references/vrm-and-hosts.md)。沿用现有授权，明确工具缺口影响的阶段并继续独立工作。
- 原始输入按原字节归档，候选与修订记录父版本和采用状态。可用[启动记录模板](assets/templates/startup-record.md)起草计划。仅有导出 VRM 时，修前先按[局部修订对照](references/vrm-and-hosts.md#vrm-baseline)留存原貌与相关动作。

## 阶段一　讨论需求与形象定稿

从实际输入讨论风格、比例、保留特征、允许调整、表情与活动需求、目标宿主及交付范围。用候选图或模型预览展示定稿信息，取得用户确认，接续已有明确选择。

默认输出无未授权品牌标识的内容，去除无关品牌 Logo、商标图形和品牌字样。仅在用户明确要求并具备授权时保留或添加指定标识。参考图、几何与贴图中的标识处理见[参考与部件规划](references/design-and-parts.md#brand-marks)。

分别记录用户希望看到多少过程、哪些节点需要等待确认。部件规划默认展示确认一次，用户已有自动推进或只看结果的偏好时沿用。

## 阶段二　生成并微调整身四视图

依据定稿准备正、背、左、右视图，默认 T-pose。统一比例、姿势、服饰、配色与附件侧别，微调生成差异，补绘隐藏区域并注明新增设计。已有模型可先提取真实多视图。

展示选定四图与重要修订，检查细节见[参考与部件规划](references/design-and-parts.md)。

## 阶段三　部件规划

依据整身参考、已有资产和活动接口，选择整身生成后原位拆件、独立分件或整身加局部重建。说明选择理由、第一份灰模要核对的比例或接口，按阶段一约定展示和确认。选路条件见[部件与接口](references/design-and-parts.md#mesh-scope)。

脸和发型需要保持原造型时，可准备一个共用头部候选，选定后在 Blender 原位拆分。换发型或换衣装时，优先沿用已验收的[头脸与表情部件](references/face-and-expressions.md#reusable-face)，并复查新部件的接合与遮挡。

## 阶段四　部件四视图

为独立生成或重建的部件准备正、背、左、右四图，保持相对整身的尺度与接口。整身出模后原位拆出的部件，按实际疑点补接缝、轴位或隐藏面参考。记录实际采用的图与版本。

## 阶段五　网格生成与灰模试装

根据已有资产、部件复杂度、工具能力、硬件与费用偏好，选择网格复用、云端生成、自部署生成或 Blender 建模，允许按部件组合。候选路线与实际输入要求见[网格工具选择](references/mesh-texture-assembly.md#mesh-tools)。

Tripo 是可选的云端出模路线。用户选择这条路线时，按[Tripo 出模与回传](references/mesh-texture-assembly.md#tripo)核对参考、预演和费用，取得本批上传与预算授权后再提交。复用已有网格或在本机 Blender 建模也可接续试装和交付。

新建模型先确定参考、坐标与尺度。复用已有模型时核实允许改动的部位和必须保持的接口。按[任务索引](#tasks)选择部位方法。

用[本地检查工具](references/model-checks.md)复核工程和回导件。修形前保存基线，检查轮廓、布线、遮挡与自交。优先处理影响比例和活动的偏差，每次修后用相同条件复查。按约定的轮次和预算推进。

以实际使用距离挑一个最容易走样的部位先做样板。脸与发型先看无发眼周，再装回刘海看神态。头身先试[接口点位与领缘](references/fit-inspection.md#interfaces)，衣装看外层和固定端。转动时还要看斜后和俯仰，批量拍图前可[预检整圈取景](references/model-checks.md#framing)。将同角度画面并排，指出哪些地方更接近参考、哪些变差，按本轮目标取舍。

在贴图精修前用同尺度灰模核对已选路线的整身轮廓、比例和关键接口。独立件装回后仍有比例或接合问题时，按已定目标调整路线。检查法线、碎片、重叠、缺口和变形区。有推杆、套筒等机构时，先在[灰模试装](references/mesh-texture-assembly.md#gray-fit)中验证可用行程。

出模候选按[参考一致性审查](references/reference-audit.md)从对应方位比对获审分件参考，再用线框检查发束、眼口和颈口是否方便拆分与变形。

人形角色在灰模阶段按用途试转头、抬臂、坐下等[接缝与关节姿势](references/mesh-texture-assembly.md#gray-fit-poses)，确认活动时的覆盖和余量。

头颈比例或接缝返修时，从最近获审工程定位允许修改的范围，固定机位同尺度复看正侧、遮挡关闭后的颈口和局部布线。

细节见[网格与装配](references/mesh-texture-assembly.md)，头发或眼周任务再读[头发](references/hair.md)或[脸部](references/face-and-expressions.md)。做角色衣片、裙褶与袖型，或定位衣物随动作穿插时，按[服装制作与修形](references/garment/index.md)处理。

## 阶段六　UV、逐件贴图与整体装配

为局部编辑提供清晰 UV 区域和遮罩，按清晰度分配图集。先做代表性样板，再扩展并回装检查接缝、漏色、明暗和整体比例。从保存工程重新输出，替换部件时接续形态键、权重、骨链和已有修复。

局部替换时，分开检查[UV 面积、几何与材质差异](references/model-checks.md#replay)。需交付重建脚本时，用干净目录实际回放，核对资源和分件，记录没有扩展时能复现的部分。未要求可重建时沿用原生编辑方式。

按[服装材质](references/garment/surface.md)分别处理底布、针织物、皮革和金属附件。先在整套穿着状态下看层次和配色，再按需要放大检查接缝、织纹方向和高光连续性。保持机位与光照一致，回导后在实际使用距离复看。

遇到发糊、黑边、折线或缺角时，按[同机位外观诊断](references/mesh-texture-assembly.md#surface-diagnosis)定位原因后再改。用四视图制作贴图时，按[多视图投影与回烘](references/mesh-texture-assembly.md#texture-projection)核对每张图能给哪些实际表面供色。脸部贴图错位时检查[眼周锚点](references/mesh-texture-assembly.md#eye-texture-review)。发型重贴先检查[发流与图集接缝](references/hair.md)。仅修改贴图时，核实网格未变。

## 阶段七　骨架、权重、表情、物理与 VRM

按目标规格完成骨骼映射、权重、适用表情、附件物理及材质，逐关节试姿势。依据角色结构与设定确定表情范围，具有相应面部能力时首轮默认眨眼、开心（微笑）、张嘴三组。适用判断、采样与修订见[脸部与表情](references/face-and-expressions.md)。没有约定表情时，记录不适用并附结构证据与理由。

正式导出前，先回导试导出的实际 VRM，检查形态表情的变形部位和分档实渲，把绑定异常和接缝、覆色等外观问题分别定位到原工程。

从获审工程正式导出后，独立加载实际 VRM，检查结构、变形、材质与物理。跨骨骼的机械连接要在交付件上[复演关键动作](references/vrm-and-hosts.md#mechanical-motion)。执行细节及静态检查器命令见[VRM 与宿主验证](references/vrm-and-hosts.md)。

## 阶段八　宿主实测、录屏与交付

在约定宿主中核对实际加载的 VRM，观察本轮涉及的场景，如载入、待机、行走、转身、停止、复位及相关附件和表情。记录观察结果，已获修订授权时修复并回归。录屏覆盖约定场景并复看，区分实际宿主与离线演示的来源。

完整八阶段交付选定的 `.blend`、实际采用的 `.vrm`、录屏和报告，保存相对路径说明与待核验项。

## 报告与交接

按用户偏好展示本轮输入、采用文件、选择理由、必要对照图、检查结果和下一步。公开素材落实[脱敏要求](references/reports-and-handoff.md#privacy)，报告工具命令与输入格式也见该文档。跨会话或换源时，交接已确认选择、已修复区域、实际工程与待办，回归受影响的接边和动作。
