# 项目记录与阶段报告

## 记录与交接

需要跨阶段交接时，在执行计划中记录当前阶段、选定资产、已确认选择、检查结果与待办。[启动记录模板](../assets/templates/startup-record.md)提供可选字段。每件保留实际输入、提示词或生成参数、父版本、装配变换及检查证据。

文件以项目相对路径记录，摘要与详细日志归档。区分已生成、用户选用、保存回读和实际宿主观察。限定写入目录时，先在允许目录保存阶段状态与待合并主计划摘要。

交接给出采用文件、已修复区域、工具环境和下一步，使接续者能定位实际资产。数值检查注明单位、范围和阈值来源。

材质与绑定并行时，共用一个已保存的基准版本和稳定部件编号。材质侧列出图集、UV 与逐面材质变更，绑定侧列出骨骼、权重、约束及局部网格修改。合并前核对拓扑和 UV 对应，遇到改过的面先建立对应关系，再迁移材质。合并后复看材质并重放双方约定的姿势。

## 展示与脱敏

按约定的参与程度展示本轮目标、采用理由、必要对照图、检查结论和下一步。参考、生成候选、实际网格与宿主画面在图注中标明来源。

<a id="privacy"></a>

公开材料集中展示角色与相关操作。处理账号、无关会话、项目名称和个人信息，公开记录只保留教学所需字段，原始路径、内部ID和详细日志保存在本地私有归档。检查输入媒体及HTML内嵌副本均已脱敏。

## HTML报告工具

```bash
python3 "$SKILL_DIR/scripts/build_report.py" "$REPORT_JSON" --output "$REPORT_HTML"
```

`SKILL_DIR` 为技能目录。媒体路径相对输入 JSON 解析。默认生成内嵌媒体的独立 HTML，适合单文件分享；需要按相对路径读取外部图片或视频时使用 `--media relative`。

`view_convention` 可记录工程视图方向，部件组的 `orthographic_scale` 可记录同组正交取景尺度。最小输入示例如下，请自行提供与 JSON 同目录的 `front.png` 或替换为已有图片的相对路径：

```json
{
  "title": "局部修订",
  "sections": [{
    "title": "结果",
    "figures": [{"path": "front.png", "caption": "保存后的正面", "source": "实际网格渲染"}]
  }]
}
```

| 可选内容 | 节内输入 |
|---|---|
| 说明与目录 | `text`为说明，`id`生成阶段跳转 |
| 多视图或状态组 | `view_sets`包含`caption`、`source`、`images`，图片含`path`和`caption`，`columns`支持2或3 |
| 前后对照 | `comparisons`含`before`、`after`、`caption`、`source`，`layout`支持`slider`或`side-by-side` |
| 视频 | `videos`每项含`path`、`caption`和`source` |
| 表格 | `tables`每项含`caption`、`columns`和逐行`rows` |

顶层可添加`checks`检查表，每项含`item`、`status`、`evidence`，以及字符串列表`next_steps`。滑动对照采用相同机位和可比较条件，其他情况用并排展示。对外分享时回读实际附件或访问入口。
