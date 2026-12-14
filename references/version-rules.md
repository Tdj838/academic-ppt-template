# 版本迭代、逐页 diff 与回退

评分判「演示稿迭代」「逐页 diff」「版本记录」：多轮修改要保持可比对，记录每轮改了
什么、为什么改、改坏后能回退，说不清哪一版是交付版是主要失分点。

## 版本号与文件

- 用 `version.py save` 把当前 deck 快照到 `work/versions/deck-vNNN.pptx`（NNN 递增），
  并追加 `work/changelog.json` 条目（version / file / label / from_version）。
- **交付版永远是 `/app/output/deck.pptx`**；编辑中间态放 `deck-edited.pptx`，确认后
  `version.py save` 再覆盖回 `deck.pptx`，避免「说不清哪版是交付版」。
- changelog 的 `label` 写清这轮改动目的（如「压缩到 8 页」「换导师受众」「回退第 2 页」）。

## 逐页 diff

- `diff_deck.py --before deck.pptx --after deck-edited.pptx` 输出每页的
  `changed / added / removed / notes_changed`，写 `output/deck-diff.json`。
- 交付时把最终 `deck-diff.json` 放进 `result.json` 的 `artifacts`，让复核者看到
  「实际替换了什么」。
- diff 只看文本增删；图/版式的替换在 `change_records` 里补充说明。

## 回退

- `version.py rollback --to N` 把 `versions/deck-vN.pptx` 恢复到 `/app/output/deck.pptx`。
- 回退也是一次版本操作：先在 changelog 记「rollback to N」，再 save 一个新版本，不覆盖历史。
- 改坏判定：`validate_pptx.py` 失败、渲染溢出/裁图、或内容与论文不一致；先回退，再修。

## 推荐迭代节奏（预算内）

1. `build` 出 v1（`version.py save --label "v1 generate"`）。
2. `edit` 出 `deck-edited.pptx`；`diff` 检查改动是否符合预期。
3. 确认后 `version.py save` 回 `deck.pptx`（`--label "v2 <改动目的>"`）。
4. `render` 复查导出；`validate_pptx.py` 结构自检。
5. 需要时 `rollback` 重来；循环直到 `ppt-checklist.md` 全过。

## 与 result.json 的对应

- `change_records`：每条编辑写 `{anchor: "slide N / <op>", before, after, reason}`。
- `artifacts.deck_diff`：指向 `deck-diff.json`。
- `artifacts.versions`：列出 `work/versions/` 的关键版本与 changelog 摘要。
- `run_meta`：记录 build/edit/render/validate 的实际命令与退出码。
