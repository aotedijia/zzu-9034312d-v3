# SUBMISSION — Experimental Apparatus & Technical Roadmap Skill (`experimental-apparatus-technical-route`)

## 1. 好任务（Problem & Motivation）

科研人员在实验方案、论文方法章节、基金申请和项目答辩中，需要精确绘制实验装置图、带编号工艺流程图、多流向物料/能量/信号图以及分阶段技术路线图。基础 Agent 在此场景下存在五类高频失效：
- 部件名称、数量、工况参数或接口连接凭空臆造，与输入材料对不上；
- 物料流、能量流、信号流、回流与废料出口混用同一种箭头，或出现反向流、断头箭头和错位步骤编号；
- 面对多源混合测试案例（例如含真实生物论文或原始数据表）时强行套用僵硬模板，缺乏空间区室与纯矢量数据图表协同能力；
- 仅交付不可编辑的栅格截图（或在 SVG 中内嵌位图热力图），审稿人修改单个标注或步号需整张重画；
- 缺乏灰度打印对比度、字体嵌入、物理尺寸（mm）与多格式导出核验。

## 2. 好作品（Skill Architecture, Usage & Applicability）

本作品交付一个纯 UTF-8 文本、零二进制的 Harbor 兼容 Agent Skill（入口 [SKILL.md](SKILL.md)，脚本位于 `scripts/`，规范与图元预设位于 `references/`），通过「实体—接口—步骤—流向」结构化中间表示驱动生成、保源编辑与 13 项出版级导出审计：
1. **源材料实证抽取**（`env_and_input_probe.py`、`source_extractor.py`）：解析真实 PDF（文本/表格/OCR 回退/逐页预览）、CSV/TSV/XLSX/JSON 数据表与存量 SVG DOM。
2. **双域可编辑矢量编译**（`validate_apparatus.py`、`render_apparatus.py`）：非阻塞式语义与防断头箭头校验 + 7 层可编辑 SVG 1.1 编译器，同时原生支持工程装置 P&ID 图元（夹套反应釜、储罐、泵、阀、换热盘管、填料柱、传感器、里程碑、编号徽章、数量徽章、局部放大 `insets`）与生物空间区室图元（`extracellular`/`membrane`/`cytoplasm`/`nucleus` 堆叠区室及受体/蛋白/激酶/基因/细胞图元），自动发现 CJK 字体并嵌入 `<metadata>` 溯源映射（`provenance_map.json`）。
3. **保源原地 SVG 编辑**（`edit_apparatus_svg.py`）：14 种原子 DOM 编辑（改字、改步号、改流向、翻转极性、增删节点与连线、同步图例等），完整保留未改动图层、ID 与外部命名空间并输出 `change_log.json`。
4. **10 类纯矢量数据绑定绘图 & 无损多面板合成**（`render_data_chart.py`、`compose_multipanel.py`）：支持 `bar`/`grouped_bar`/`stacked_bar`/`line`/`scatter`/`box`/`violin`/纯矢量矩形 `heatmap`/`volcano`/`dotplot`（零位图 `<image>`、双向 `set_gid` ↔ 数据行 `data_mapping.json`），以及多子图无损矢量合图。
5. **13 项出版级 + 灰度打印导出审计**（`export_and_audit.py`、`build_result_json.py`）：多后端导出 PDF/PNG/TIFF/EPS，校验矢量纯净度、字号/线宽下限、物理尺寸（mm）、PNG 视觉非空与 **ITU-R BT.601 灰度打印对比度 (`grayscale_contrast_sanity`)**，输出 SHA256 核验的 `result.json`。

- **适用条件**：实验装置搭建图、编号工艺流程图、多通道物料/能量/信号流图、分阶段技术路线图、生物空间机制区室图、存量 SVG 保源编辑及原始数据表纯矢量出图。
- **能力边界**：不替代实验方案本身的科学性评审，不编造输入材料缺失的工况参数或管路连接（缺省项一律标为 `unconfirmed [?]` 并记录于 `uncertainties`）。

## 3. 好效果（Verification & Comparative Evidence）

- **公平对照原则**：正式 3 案例 × 3 次重复的 Baseline Agent vs. Skill Agent 评分由 Harbor 评测平台统一运行生成，本提交不包含预制答案或编造基准分数。
- **v2 针对性增益**：相比早期版本，本版补齐了生物空间区室模式（适配真实生物原文献案例）、将软语义告警改为非阻塞提示（消除 Harness 重试预算浪费）、将图表引擎升级为 10 类纯矢量无位图双向溯源渲染器，并加入第 13 项灰度打印对比度审计。
- **本地全链路自测**：`tests/run_self_test.py` 在临时沙箱验证工程 P&ID 装置图（含步号徽章、数量徽章、多流向与局部放大 `insets`）、生物空间区室图、纯矢量热力图（0 位图 `<image>`）、保源 SVG 编辑、多面板合图、导出检查及 CLI 参数一致性。合图按最终 PDF 测量字号，低于预设时保留警告。
