# 局部编辑规则（editplan.json）

`edit_deck.py` 只改指定页（及其备注），母版/版式/主题逐字节不动，上一版保留可 diff、
可回退。编辑计划 `work/editplan.json`：

```json
{
  "case_id": "原 case_id",
  "edits": [
    {
      "slide": 3,
      "reason": "为 5 分钟版本压缩结果页",
      "ops": [
        {"op": "set_placeholder", "type": "title", "lines": ["Results (compact)"], "levels": [0]},
        {"op": "set_placeholder", "type": "body", "idx": 1,
         "lines": ["20% noise: CR 92.3%", "baseline B 65.8%"], "levels": [0, 1]},
        {"op": "replace_text", "find": "robust", "repl": "resilient"},
        {"op": "set_notes", "text": "Compressed for a 5-minute talk."},
        {"op": "remove_shape", "match": "Appendix"}
      ]
    }
  ]
}
```

## ops 说明

| op | 作用 | 关键字段 |
|---|---|---|
| `set_placeholder` | 整体替换某占位符文字 | `type`/`idx`（与 `template.json` 一致，`idx` 优先）、`lines`、`levels` |
| `set_title` | 等价 `set_placeholder` 且 `type=ctrTitle` 或 `title` | `lines` |
| `replace_text` | 页内所有 `<a:t>` 做 find→replace | `find`、`repl` |
| `set_notes` | 整体替换本页备注 | `text` |
| `remove_shape` | 删除包含 `match` 文本的形状 | `match` |

## 约束

- `slide` 是 1-based 页码；越界报错并退出，不静默跳过。
- 每次编辑输出到**新文件**（`deck-edited.pptx`），不覆盖 `deck.pptx`，保证可 diff/回退。
- `replace_text` 找不到目标时在 `changes` 里记录 `no match`，不假装成功。
- 编辑后的数字/单位/术语/符号必须仍与论文一致；换受众/换语言只改表述，不改事实与数值。
- 压缩是「删减要点」，不是缩小字号硬塞（见 `template-rules.md`）。
- 一次编辑计划可以含多页多条 ops；`edit_deck.py` 逐条执行并返回 `changes` 记录。

## 换受众 / 换语言

- 换受众：同行→方法细节与指标；评审/导师→贡献、证据、风险与限制；跨领域→原理与结论。
- 换语言：只翻译/重述，保留术语、符号、数字、单位；专有名词首次出现保留原文。
- 每次都写进 `change_records`（before/after + reason），供 diff 与复核。

## 失败与降级

| 症状 | 处置 |
|---|---|
| 目标占位符不存在 | `set_placeholder` 报错；改用 `replace_text` 或先 `inspect-template` 核对版式 |
| 页号越界 | 报错退出，写明合法范围 |
| `replace_text` 无匹配 | 记录 `no match`，不静默 |
| 备注页缺失 | `set_notes` 记录 `no notes slide`，正文编辑照常 |
| 编辑后结构异常 | 跑 `validate_pptx.py`；失败则 `version.py rollback` 回退上一版 |
