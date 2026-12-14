# academic-ppt-template Skill

把「现有材料/论文 + 目标模板」变成**真正套用模板、可编辑、可渲染复核、可批量一致**的学术
汇报。聚焦五个方向：模板套用（母版/版式/占位符真实继承）、版式约束（防溢出 + 可解释字号
间距阶梯）、字体颜色（中英搭配 + 主题色 + 对比度）、图表适配（等比缩放 + 图号对齐）、
批量一致性（整册统一 + 校验），并支持把已有 deck 迁移到新模板（retemplate）。

## 目录

```
SKILL.md                         技能主文档
README.md                        本文件
SUBMISSION.md                    提交说明（好任务/好作品/好效果）
GITHUB_URL.txt                   作品公开链接
scripts/pptx_lib.py              纯标准库 OOXML 读写 + 图片尺寸/等比适配 + 主题字体颜色
scripts/build_pptx.py            slideplan.json + 模板 -> deck.pptx（占位符继承 + 图等比）
scripts/retemplate.py            已有 deck -> 目标模板（整册迁移，真实继承）   ★本题核心
scripts/check_consistency.py     批量一致性校验（母版/标题几何/字号层级/页脚页码） ★本题核心
scripts/check_layout.py          溢出估算 + 字号阶梯（可解释模型）             ★本题核心
scripts/edit_deck.py             局部编辑（只改指定页/备注）
scripts/diff_deck.py             逐页 diff
scripts/version.py               版本快照/列表/回退
scripts/pdf_extract.py           论文 PDF -> 页面锚定文本摘要
scripts/validate_pptx.py         deck 结构自检
scripts/render.py                deck -> PDF/PNG（soffice 优先）
scripts/check_result_contract.py result.json 与 output_contract 核对
scripts/run_all.py               编排 start/extract/inspect-template/build/retemplate/consistency/layout-check/edit/diff/version/render/finalize
references/template-adapt-rules.md  模板套用/版式约束/字体颜色/图表适配/批量一致性/导出渲染 ★本题核心
references/font-color-rules.md     字号阶梯/中英搭配/主题色/对比度/字体回退
references/narrative-mapping.md    论文主线提取与页结构设计
references/evidence-rules.md       证据定位与图表插入（引用原图 vs 重绘）
references/speaker-notes.md        讲解备注写法
references/edit-rules.md           局部编辑与换受众/换语言
references/version-rules.md        版本迭代/逐页 diff/回退
references/slide-plan-schema.md    slideplan.json 契约
references/result-contract.md      result.json 字段与状态语义
references/ppt-checklist.md        交付前核对清单
assets/demo/                       合成最小示例（明确标注虚构）
```

## 依赖与版本

- Python 3.10+（仅标准库：`zipfile`、`xml.etree.ElementTree`、`json`、`os`、`re`、`difflib`、
  `math`、`subprocess`）。
- **不依赖** python-pptx、pip、LibreOffice。沙箱无 python-pptx/pip 时仍能生成/迁移/校验 deck；
  渲染预览由平台 `office-renderer` 兜底。
- 图片尺寸由 PNG/JPEG/GIF 文件头解析（`get_image_size`），无需图像库。

## 适用条件与范围

- 输入：目标模板 PPTX（或已有起始 deck + 目标模板）、论文 PDF（或已抽取文本）、`case.json`
  （含 `case_id`、`output_contract`、可选 `audience/time/max_slides`）。
- 输出：可编辑 `deck.pptx`（占位符继承 + 备注 + 图等比适配）、渲染预览、`evidence_map.json`、
  `slideplan.json`/`retemplate-plan.json`、`consistency.json`、`layout-check.json`、
  `deck-diff.json`（有编辑时）、版本记录、`paper_digest.md`、`result.json`。
- 只负责「材料/论文如何套进模板、可编辑、可渲染、可复核、批量一致」；不负责论文精读结论
  生成、科研绘图算法、学术写作润色、PPT 软件开发。

## 完整调用步骤

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start --root /input --work /app/work --out /app/output
python3 "$SKILL_DIR/scripts/run_all.py" extract --root /input --work /app/work
python3 "$SKILL_DIR/scripts/run_all.py" inspect-template --root /input --work /app/work
# 分支A（论文+模板）：模型写 work/slideplan.json
python3 "$SKILL_DIR/scripts/run_all.py" build --root /input --work /app/work --out /app/output
# 分支B（已有 deck+目标模板）：整册迁移
python3 "$SKILL_DIR/scripts/run_all.py" retemplate --root /input --work /app/work --out /app/output --source /input/start.pptx
# 校验
python3 "$SKILL_DIR/scripts/run_all.py" consistency --out /app/output
python3 "$SKILL_DIR/scripts/run_all.py" layout-check --out /app/output
python3 "$SKILL_DIR/scripts/run_all.py" render --out /app/output
python3 "$SKILL_DIR/scripts/validate_pptx.py" /app/output/deck.pptx
python3 "$SKILL_DIR/scripts/check_result_contract.py" --case /input/case.json --result /app/output/result.json --check-files
```

## 关键设计（为什么这样做）

1. **真实模板继承（不换皮）**：`pptx_lib.py` 复制模板 zip 逐字节保留母版/版式/主题，占位符只写
   `<p:ph type/idx>` 继承几何与主题字号/配色；`retemplate.py` 整册迁移到目标模板而非只改封面。
2. **可解释版式约束**：`check_layout.py` 用「有效宽度(em)=CJK 字数+0.55×拉丁/数字字数」模型估算
   溢出并给字号阶梯；图按容器等比缩放（`fit_box` 用图片真实像素算缩放比），不拉伸不糊图。
3. **批量一致性校验**：`check_consistency.py` 查单一母版、同版式标题几何一致、显式字号层级、
   页脚/页码占位符；配合 `validate_pptx.py` 结构自检 + 渲染预览。
4. **字体颜色规则**：继承主题 `major/minor` 字体与 `dk1/accent1..6` 主题色，中英分列 latin/ea
   字体，不写死缺失字体，导出字体替换记录到 `uncertainty`。
5. **可复核可回退**：逐页 diff、版本 changelog、页级证据映射、源文件/导出件/偏差记录齐备。

## 限制与失败处理

见 `SKILL.md` 异常处理表：模板缺版式/占位符、文本框溢出、图片拉伸、字体缺失、图表源文件
失效、起始 deck 部分页旧模板、导出失败等各有明确处置，写入 `result.json` 状态与不确定性。

## 最小调用示例

`assets/demo/` 是合成输入（虚构论文 + 示例 case/slideplan/editplan），标明为示例：

```bash
python3 scripts/pdf_extract.py --text-file assets/demo/paper.txt --out-dir /tmp/demo
python3 scripts/build_pptx.py --template /path/to/template.pptx \
    --plan assets/demo/slideplan.example.json --out /tmp/demo/demo.pptx
python3 scripts/check_consistency.py --deck /tmp/demo/demo.pptx
python3 scripts/check_layout.py --deck /tmp/demo/demo.pptx
python3 scripts/retemplate.py --source /tmp/demo/demo.pptx \
    --template /path/to/target.pptx --out /tmp/demo/retemplated.pptx
```
