# 交付前核对清单

`finalize` 只做机械检查（deck 结构、契约字段），科学质量由本清单逐项自查。每项 pass
才标 `success`；有未过项要么修复，要么降级 status 并在 `uncertainty`/`verification` 记录。

## A. 主线正确

- [ ] 页序按「问题 → 做法 → 证据 → 结论」成立，不是按论文章节顺序搬运。
- [ ] 每页只有一个 `claim`，全页内容支撑它。
- [ ] 主结论与论文自身贡献一致；支撑细节进备注而非占页。
- [ ] 页数 ≤ case 的 `max_slides`（无则 ≤ 12）。

## B. 正确性 / 保真

- [ ] 页面每个数字、单位、方法名、结论方向与 `paper_digest` 逐字一致。
- [ ] 图表编号用论文原始编号，正文引用与实际编号对齐。
- [ ] 图注与图上标注一致；示意图标注「示意」、他人结果标注「引自」，未冒充。
- [ ] 无改写事实；不确定处列入 `human_confirm`。

## C. 证据可回溯

- [ ] 每页 `evidence` 至少一条，`ref` + `locator` 可回论文；`insertion` 标注图来源。
- [ ] `evidence_map.json` 覆盖每页，`verbatim` 从摘要复制。
- [ ] 页面「来源行」与 `evidence_map` 一致。

## D. 模板与版面

- [ ] 标题/正文用版式占位符，几何字号继承模板。
- [ ] 未覆盖母版/主题/配色；页脚/页码/日期由版式自动继承。
- [ ] 无溢出：单行 ≤ 12 汉字/10 词，一页 ≤ 6 条，标题 ≤ 8 词。
- [ ] textbox 只用于占位符放不下的内容。

## E. 备注

- [ ] 每页有 `speaker_notes`，且不是页面文字的重复。
- [ ] 备注含过渡、强调点、条件/限制、备问指向。

## F. 渲染与可编辑性

- [ ] `validate_pptx.py` 通过（zip/rels/content-types/sldIdLst 结构有效）。
- [ ] 有 `deck.pdf` 或 `previews/*.png` 预览；无则已用 office-renderer 补渲染。
- [ ] 换机/换字体不崩版：未指定特殊字体，或已记录降级。

## G. 编辑与版本（有编辑时）

- [ ] 每次编辑输出新文件、未覆盖上一版；`version.py save` 已快照关键版本。
- [ ] `deck-diff.json` 逐页记录了 `added/removed`，与 `change_records` 一致。
- [ ] changelog 写清每轮「改了什么、为什么改」；交付版明确是 `deck.pptx`。
- [ ] 回退可用：`version.py list` 能看到历史，`rollback` 能恢复到目标版本。

## I. 模板与格式适配（本题核心）

- [ ] 目标模板被真实套用：单一母版；占位符继承几何与主题字号/配色（未手写字号字体覆盖主题）。
- [ ] 整册（非封面前三页）都套新模板：`retemplate` 后 `check_consistency.py` 无「混用母版」。
- [ ] 版式约束：`check_layout.py` 无溢出（或已按字号阶梯处理）；无字号压到不可读（≥10pt，正文 ≥14pt）。
- [ ] 图表适配：图等比缩放（`fit: contain` 默认）未拉伸；图号与正文引用对齐；糊图只放引用。
- [ ] 字体颜色：继承主题 latin/ea 字体与主题色；中英混排不回退崩版；导出字体替换已记录。
- [ ] 批量一致性：页脚（ftr）/页码（sldNum）/标题位置/留白/字号层级整册统一。
- [ ] 导出渲染：`validate_pptx.py` 通过；PDF/PNG 预览与 pptx 一致；图片丢失/备注错位已记录。

## H. 契约与诚实

- [ ] `result.json` 保留原 `output_contract` 全部字段 + `case_id`。
- [ ] `check_result_contract.py` 通过；缺失字段在 `contract_coverage.missing` 说明。
- [ ] `sources`/`change_records`/`uncertainty`/`verification` 填真实值。
- [ ] 未编造任何数字、版本、日志、哈希、运行结果或已完成的检查。

## 降级顺序（时间不够时）

先保 **deck.pptx + 证据 map + 契约字段**，再补渲染预览，再补逐条溯源与版本/diff 记录。
任何情况不留空字段不说明。
