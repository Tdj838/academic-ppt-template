---
name: academic-ppt-template
description: >-
  围绕“学术 PPT 模板与格式适配”完成从现有材料/论文 + 目标模板到成稿的全链路：识别目标模板
  的母版/版式/占位符并真实套用（占位符继承几何与主题字体/配色），在版心内防溢出并给出可解释
  的字号间距阶梯，图表按容器等比缩放并统一图号与引用，整册批量一致性校验（页脚/页码/标题
  位置/字号层级）与导出渲染复核，支持把已有 deck 迁移到新模板（retemplate）、局部编辑、
  逐页 diff 与版本回退，输出可编辑演示、渲染预览与 result.json（含 sources/change_records/
  uncertainty/verification）。触发：学术PPT模板、模板套用、格式适配、排版、版式约束、字体
  颜色、图表适配、批量一致性、把PPT迁到新模板、retemplate、母版版式继承、溢出检测、导出
  渲染、deck formatting、layout adaptation。不触发：纯数据分析/清洗、纯写作润色、无论文输入
  的图片生成、PPT 软件本身开发。
---

# 学术 PPT 模板与格式适配

把「现有材料 + 目标模板」变成**真正套用模板、可编辑、可渲染复核、可批量一致**的成稿。换
配色不等于迁移模板：母版、版式、占位符继承关系要真实发生；页内内容与源论文/图表要对得上；
整册版式与导出结果要能被他人按记录复跑并逐页核对。

先完整阅读本文件，再按需读 `references/` 下 `template-adapt-rules.md`（核心）、
`font-color-rules.md`、`narrative-mapping.md`、`evidence-rules.md`、`speaker-notes.md`、
`edit-rules.md`、`version-rules.md`、`slide-plan-schema.md`、`result-contract.md`、
`ppt-checklist.md`。

## 目标与纪律（先读，再动手）

1. **逐条读输入与输出契约。** 读 `/input/case.json`、`/input/task.md`、`environment/resources.yaml`
   以及实际论文 PDF、目标模板/起始 deck。提取 `case_id`、`output_contract`、`audience/time/
   max_slides`、论文路径、模板路径。实际文件是唯一事实依据。
2. **尽早落盘。** 原输入只读；工作放 `/app/work`，产物放 `/app/output`。先 `run_all.py start`
   写 `result.json` 骨架（partial），之后增量更新。
3. **脚本做机械事，判断留给模型。** 脚本负责模板解析、论文抽取、deck 生成/迁移/编辑/diff/
   版本/一致性校验/渲染/契约检查；模型负责主线、页级主张、证据映射、备注、编辑指令、契约回填。
4. **真实套用模板，不换皮。** 占位符只写 `<p:ph type/idx>` 继承几何与主题字号/配色；复制模板
   zip 逐字节保留母版/版式/主题；迁移整册而非只改封面。
5. **版式约束可解释。** 防溢出用可解释的字号间距阶梯，不把字号压到不可读；图按容器等比缩放。
6. **批量一致 + 导出复核。** 整册统一页脚/页码/标题位置/字号层级；`validate_pptx.py` 结构校验 +
   渲染 PDF/PNG + `check_consistency.py` + `check_layout.py` 四重复核。
7. **保真与诚实。** 数字、单位、方法名、图号逐字保真；异常分别说明，不编造。

## 写 slideplan 前的铁律（决定分数，务必逐条做到）

1. **页序固定**：cover → background/gap → objective → method → results(可多页) →
   limitations → conclusion/thanks；不超过 `max_slides`。
2. **一页一个 claim**：`claim` 是本页唯一主结论，本页所有要点都支撑它。
3. **结果页是核心**：把论文**主要数值结果**（准确率/误差/对比/显著性）放进去并逐字保真：
   `92.3% ± 1.1` 不能写 `92%`；结论方向不反向。
4. **每页挂 evidence**：`evidence` 至少一条，`ref` 用论文原图号/表号，`locator` 写 `§+页码`，
   `caption` 写原文关键句。
5. **图要插**：`extract` 抽出的 `work/figures/pageN_imgM.*` 按图号匹配后放进 `image` 项
   （`alt` 写 `Fig. N`），等比适配不拉伸；对不上号就只引用不插图，**绝不张冠李戴**。
6. **备注不重复正文**：写「过渡 + 强调 + 限制 + 备问指向」。
7. 写完立即 `run_all.py check-plan` 自查，缺 claim/evidence/备注就补，再 build。

完整 JSON 示例见 `references/slide-plan-schema.md`；证据/图规则见 `references/evidence-rules.md`。

## 快速流程（900 秒 / 64 次模型请求）

> `SKILL_DIR` 为本技能目录（平台通常为 `/skills/weekly-skill`）。命令用绝对路径、`python3`；
> 脚本**只用 Python 标准库**，不依赖 python-pptx/pip。

```bash
SKILL_DIR=/skills/weekly-skill
python3 "$SKILL_DIR/scripts/run_all.py" start --root /input --work /app/work --out /app/output
```

| 步 | 动作 | 命令/位置 |
|---|---|---|
| 2 | 抽取论文文本 + 图：`run_all.py extract`（自动把嵌入位图抽到 `/app/work/figures/`，并在 `paper_digest.json` 每页 `images` 记录文件名）；无 Python PDF 库用 `pdf-text-tool`，扫描/公式图片用 `pdf-render-tool`+`ocr-tool` | 见下 |
| 3 | 解析目标模板（版式/占位符/主题字体颜色）：`run_all.py inspect-template` → `work/template.json` | 见下 |
| 4 | **分支**：case 给「论文+模板」→ 读摘要+模板，按 `narrative-mapping.md` 写 `slideplan.json`，`run_all.py build`；case 给「已有 deck+目标模板」→ `run_all.py retemplate` 迁移整册 | 见下 |
| 5 | 校验：`run_all.py consistency` + `run_all.py layout-check`；有溢出/不一致则改 slideplan 或 edit | 见下 |
| 6 | 按需编辑：写 `editplan.json` → `run_all.py edit` → `run_all.py diff` → `version.py save` | `edit-rules.md` |
| 7 | **渲染预览（必做，不可跳过）**：`run_all.py render` 产出 `previews/deck.pdf` 与每页 PNG；报 `needs_office_renderer` 时**必须调用环境的 office-renderer 工具**（见 `environment/resources.yaml`）把 deck 转 PDF、再转每页 PNG 放到 `/app/output/previews/`；无预览则 `status` 必须降级并在 `uncertainty` 说明 | 见下 |
| 8 | `run_all.py check-plan` 查 slideplan 完整性（claim/evidence/备注/页数），缺则补；`finalize` 会自动组装 result.json（含逐页记录+模板继承） | 见下 |
| 9 | `run_all.py finalize`（自动 check-plan + assemble + 结构校验 + 契约检查）；按 `ppt-checklist.md` 自查 | 见下 |

**时间不够时降级顺序**：先保 `deck.pptx + evidence_map.json + 契约字段`，再补渲染预览，再补
一致性/溢出/diff/版本记录。任何情况不留空字段而不说明。

## 输入识别与边界

1. **材料**：`case.json` 字段名不固定。`start` 直接遍历 `/input` 找 `.pdf`（论文）、`.pptx/.potx`
   （目标模板或起始 deck）、`case.json`、`task.md`。区分「论文+模板（生成）」与「已有 deck+模板
   （迁移）」，以 case 与材料为准；找不到材料则 `status=unable`。
2. **输出契约**：`output_contract` 可能是 dict、list 或 `{"fields": [...]}`（见
   `result-contract.md`）。契约字段先按别名回填，未覆盖进 `contract_answers`，仍缺进
   `contract_coverage.missing`。
3. **边界**：只负责「材料/论文如何套进模板、可编辑、可渲染、可复核、批量一致」；不负责论文
   精读结论生成、科研绘图算法、学术写作润色、PPT 软件开发。

## 工程与工具链（脚本命令）

```bash
# 解析目标模板（版式 + 占位符 + 主题字体/颜色）
python3 /skills/weekly-skill/scripts/run_all.py inspect-template --root /input --work /app/work

# 生成（论文+模板）：slideplan.json -> deck.pptx（占位符继承 + 图等比适配）
python3 /skills/weekly-skill/scripts/build_pptx.py \
    --template /input/template.pptx --plan /app/work/slideplan.json \
    --out /app/output/deck.pptx --images-dir /app/work/figures

# 迁移（已有 deck + 目标模板）：整册内容迁到新模板，真实继承
python3 /skills/weekly-skill/scripts/retemplate.py \
    --source /input/start.pptx --template /input/template.pptx \
    --out /app/output/deck.pptx --images-dir /app/work/figures \
    --plan /app/work/retemplate-plan.json

# 批量一致性 + 溢出估算
python3 /skills/weekly-skill/scripts/check_consistency.py --deck /app/output/deck.pptx --out /app/output/consistency.json
python3 /skills/weekly-skill/scripts/check_layout.py --deck /app/output/deck.pptx --out /app/output/layout-check.json

# 局部编辑 / 逐页 diff / 版本回退（沿用 edit/diff/version）
python3 /skills/weekly-skill/scripts/edit_deck.py --deck /app/output/deck.pptx --plan /app/work/editplan.json --out /app/output/deck-edited.pptx
python3 /skills/weekly-skill/scripts/diff_deck.py --before /app/output/deck.pptx --after /app/output/deck-edited.pptx --out /app/output/deck-diff.json
python3 /skills/weekly-skill/scripts/version.py save --deck /app/output/deck.pptx --work /app/work --label "v2"
python3 /skills/weekly-skill/scripts/version.py rollback --to 1 --work /app/work --out /app/output/deck.pptx

# 渲染 + 结构 + 契约
python3 /skills/weekly-skill/scripts/render.py --deck /app/output/deck.pptx --out-dir /app/output/previews
python3 /skills/weekly-skill/scripts/validate_pptx.py /app/output/deck.pptx
python3 /skills/weekly-skill/scripts/check_result_contract.py --case /input/case.json --result /app/output/result.json --check-files
```

脚本职责与边界：

- `pptx_lib.py`：纯标准库 OOXML。复制模板 zip 保留母版/版式/主题；占位符只写 `<p:ph type/idx>`
  继承几何字号；`get_image_size`（PNG/JPEG/GIF 头解析）+ `fit_box` 等比缩放；`inspect_theme`
  取主题字体/颜色；提供 `read_deck/write_deck/set_shape_lines/find_replace_slide`。
- `retemplate.py`：抽源 deck 的 title/subTitle/正文(层级)/备注/图片 → 按角色映射目标版式 → 重建。
- `check_consistency.py`：单一母版、同版式标题几何一致、显式字号层级、页脚/页码占位符。
- `check_layout.py`：可解释的溢出估算 + 字号阶梯（启发式，最终以渲染 PDF/PNG 为准）。
- `edit_deck.py`/`diff_deck.py`/`version.py`：局部编辑/逐页 diff/版本回退。
- `validate_pptx.py`/`check_result_contract.py`：结构自检与契约核对，不证明科学质量。

脚本不能替代科学判断：必须读 `paper_digest.md` 与 `template.json` 核对主张是否被证据支持、
图号是否对得上、数字是否逐字一致；渲染后逐页核对 pptx 与 PDF/PNG 一致。

## 运行时工具（按需调用）

- `pdf-text-tool`/`pdf-render-tool`/`ocr-tool`：无文本层/扫描件/公式图片兜底。
- `office-renderer`：无 soffice 时渲染 PDF/PNG。
- `font-discovery`：字体缺失查可用字体降级。
- `browser-automation`：在线打开核对渲染。
- `latex-compiler`：公式重排（仅当需要且授权）。

## 讲解备注与证据映射

- 备注写「过渡 + 强调 + 条件/限制 + 备问指向」，不重复页面文字（`speaker-notes.md`）。
- 每页 `evidence` 至少一条，`ref` 用原始编号，`insertion` 标 `cited_original / redrawn_from_data
  / text_only`（`evidence-rules.md`）。

## 验证与最终交付

`finalize`（或单独 `run_all.py assemble`）会以 `slideplan.json`/`retemplate-plan.json`、
`evidence_map.json` 与真实校验结果为源，自动组装完整 `result.json`：自动回填契约字段、从
slideplan 的 `evidence` 派生 `evidence_map` 与 `sources`、写入真实 `verification`
（validate/consistency/layout-check/diff 的退出码与结果）与 `run_meta`、把 `status` 设为可核验
的真实状态。因此**务必把每页证据写在 slideplan 的 `evidence` 数组里**（`ref/locator/type/
caption`），模型只需复核并在 `finalize` 后补充 `human_confirm`/`uncertainty` 等科学判断；不要
依赖手写整个 result.json。

1. **模板核验**：单一母版；占位符真实继承（未手写字号字体覆盖主题）；整册（非封面）都套新模板；
   `result.json` 的 `template_inheritance`（母版/版式/主题字体配色）与 `page_records`（逐页
   版式、占位符、图、备注、偏差）可查、可复核。
2. **版式核验**：`check_layout.py` 无溢出（或已按阶梯处理）；无字号压到不可读。
3. **图表核验**：图等比缩放未拉伸；图号与正文引用对齐；矢量/位图混排已处理。
4. **一致性核验**：`check_consistency.py` 无 deviations；页脚/页码/标题位置/字号层级统一。
5. **渲染核验**：`validate_pptx.py` 通过；**必须**有真实 PDF/PNG 预览（`previews/deck.pdf` +
   每页 PNG）且与 pptx 一致；换机/换字体不崩版。
6. **契约核验**：`check_result_contract.py` 通过；缺失字段在 `contract_coverage.missing`。
7. 只有全部核验后才标 `success`；不得编造数字、版本、日志、哈希、运行结果或已完成的检查。

## 异常处理（Failure modes）

| 症状 | 动作 |
|---|---|
| 论文 PDF 找不到 | `status=unable`，写明缺什么 |
| PDF 无文本层/加密/扫描件 | `pdf-text-tool`/`pdf-render-tool`/`ocr-tool`；仍失败 `failed` |
| 模板缺版式/占位符 | 换版式或用 textbox 补并记录；不重造母版 |
| 文本框溢出 | `check_layout.py` 给字号阶梯或删行；不缩小到不可读硬塞 |
| 图片拉伸/裁切 | 用 `fit: contain/cover` 等比缩放；糊图只放引用 |
| 字体缺失回退崩版 | `font-discovery` 找可用字体；不写死特殊字体 |
| 图表源文件失效 | 页面只放引用，`evidence_map` 标 `unverified` |
| 起始 deck 部分页仍是旧模板 | `retemplate.py` 整册迁移 + `check_consistency.py` 校验 |
| 编辑越界/占位符不存在 | `edit_deck.py` 报错；核对 `template.json` 后重试 |
| 编辑后结构异常/渲染崩版 | `version.py rollback` 回退上一版再修 |
| 无 soffice/office-renderer | `success_with_warnings`/`partial`，deck 仍交付但预览缺失 |
| 页数超限 | 删减支撑细节进备注，不缩小字号 |
| 时间/预算不足 | 保留 partial 产物，写清卡点与下一步 |
| 契约字段缺失 | 在 `contract_answers`/`contract_coverage.missing` 说明 |

连续两次同一策略失败后停止重复，改读原始文件/日志或请求人工方向。

## 最小示意调用

`assets/demo/` 是合成输入（虚构论文、示例 case/slideplan/editplan），不是正式案例答案。

```bash
python3 /skills/weekly-skill/scripts/pdf_extract.py --text-file /skills/weekly-skill/assets/demo/paper.txt --out-dir /tmp/demo
python3 /skills/weekly-skill/scripts/build_pptx.py --template /path/to/template.pptx --plan /skills/weekly-skill/assets/demo/slideplan.example.json --out /tmp/demo/demo.pptx
python3 /skills/weekly-skill/scripts/check_consistency.py --deck /tmp/demo/demo.pptx
python3 /skills/weekly-skill/scripts/check_layout.py --deck /tmp/demo/demo.pptx
python3 /skills/weekly-skill/scripts/retemplate.py --source /tmp/demo/demo.pptx --template /path/to/target.pptx --out /tmp/demo/retemplated.pptx
```

示意输出须标明为示例，不得冒充正式案例结果。

## 预算与节奏（900 秒 / 64 次模型请求）

- 1 次读契约 + 1 次 `start` + 1 次 `extract` + 1 次 `inspect-template`，1 次读摘要与模板、
  1 次写 slideplan（或 1 次 `retemplate`）、1 次 `build`/`retemplate`、1 次 `consistency`+
  `layout-check`、1 次 `render`、1 次写 evidence_map 并回填、1 次 `finalize`；其余留核对修复。
- 脚本一次性产出 deck/迁移/校验/预览；模型请求主要用于读任务、设计页序、核对证据与回填契约。
- 先落盘 partial，再增量完善；不在 900 秒内追求额外装饰。
