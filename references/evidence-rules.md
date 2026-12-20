# 证据定位、图表插入与保真规则

评分判「结果正确性」「图表插入」与「可核验性」：页面数字、图表、图注、引用编号与论文
原文/数据表一致，无编造或按印象取整，图表明确区分「可重绘」与「只能引用原图」。

## 1. 证据类型与定位格式

| type | 含义 | locator 示例 |
|---|---|---|
| `figure` | 论文图 | `Fig. 3 / p.7` |
| `table` | 论文表 | `Table 2 / p.8` |
| `equation` | 公式 | `Eq. (4) / §3.2` |
| `section` | 章节/段落结论 | `§4.2 / p.10` |
| `data` | 数值/单位 | `p.9, "92.3% ± 1.1"` |

`ref` 用论文**原始编号**；`locator` 写章节 + 页码（以 `paper_digest.json` 的 page 为准）。

## 2. 图表插入：引用原图 vs 重绘

| 情形 | 处置 | 页面标注 |
|---|---|---|
| 论文原图可抽取（位图/矢量） | 直接插入原图（`kind:"image"`） | `Fig. N（原图）` |
| 数据表可取得数值 | 可用脚本重绘简单图（如折线/柱），但**重绘不是本 Skill 职责**，仅在数据明确且授权时做 | `Fig. N（重绘自 Table M 数据）` |
| 示意图/流程图 | 只能引用原图或说明，不冒充实验数据 | `示意，非实验数据` |
| 他人结果/引用文献图 | 不得当本文结果；注明「引自 [作者]」 | `引自 [作者]` |
| 无法提取/OCR 失败 | 页面只放引用，`evidence_map` 标 `unverified` | `见原文 Fig. N` |

- 插入图用 `slideplan.json` 的 `image` 项：`path` 指向 `/app/work/figures/` 下抽取的
  图，`alt` 写图号；图宽高按原图比例，不裁切。
- **优先使用 `extract` 已抽出的原图**：`pdf_extract.py` 会在 `/app/work/figures/` 生成
  `pageN_imgM.{png,jpg}`，并在 `paper_digest.json` 每页的 `images` 字段记录文件名；把对应页
  的图号（如 `Fig. 3`）与该页的 `images` 匹配后插入。抽到图而不插、或插入与图号不符的图，
  都是丢分点（图表引用/图表适配/图表插入三项都考）。
- 抽出的图可能含 logo/装饰图（<1.5KB 已过滤，但仍有残留），按图号与上下文核对后再用。
- **不生成占位图、不凭空画曲线**；没有真实图就只放文字引用。

## 3. 数字与单位保真

- 数字逐字搬运：`92.3%` 不写 `92%`；`± 1.1` 保留；单位保留原样（`kJ·mol⁻¹` 不改成 `kJ/mol`）。
- 方向性结论保真：`A 优于 B` 不反向；显著性（p 值/置信区间）照抄。
- 图注与图上标注对齐：页面引用的数字必须出现在对应图的坐标/图例/表内；对不上就标
  `human_confirm`。

## 4. 页级证据映射（evidence_map.json）

每页至少一条，`verbatim` 从 `paper_digest` 复制：

```json
{
  "slide_no": 3,
  "claim": "本方法在高噪声下仍保持高准确率",
  "sources": [
    {"ref": "Fig. 4", "type": "figure", "locator": "§4.2 / p.9",
     "verbatim": "… 20% noise: 92.3% …", "confidence": "exact",
     "insertion": "cited_original"}
  ]
}
```

`confidence`：`exact / paraphrased / inferred / unverified`；
`insertion`：`cited_original / redrawn_from_data / text_only`。

## 5. 无法核验时的处置

- 论文缺图、图片为位图无法取数、公式为图片 OCR 失败、PDF 加密 → 写 `uncertainty`，
  `status` 降级，不装作完成。
- 论文没有的内容 → 不写成结论，列入 `human_confirm`。
- 材料与领域标签冲突 → 以实际文件为准并记录。
