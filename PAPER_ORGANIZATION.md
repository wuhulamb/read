# 整理论文

本文件说明如何将一篇 PDF 论文整理为中文阅读页面。

## 目录命名

- 每篇文献放在 `data/<literature>/` 下。
- 目录名包含：第一作者姓氏 + 发表年份 + 标题关键词。
- 使用英文、连字符分隔，长度适中。

示例：

```text
data/Boschma-2006-evolutionary-economic-geography
```

## `meta.json`

```json
{
  "title": "论文原文标题",
  "title_zh": "论文中文标题",
  "authors": ["作者一", "作者二"],
  "published": "2006",
  "journal": "Journal of Economic Geography",
  "doi": "10.xxxx/xxxxx",
  "imported_at": "2026-12-27 22:38:18"
}
```

`imported_at` 为论文整理时间，格式为 `YYYY-MM-DD HH:MM:SS`，用于首页按整理时间倒序排列，最新整理的论文显示在最上方。

## 整理论文

1. **提取 PDF 原文**
   - 优先使用 `pdftotext -layout`。
   - 若文本层缺词、截断或乱序，渲染页面后使用 tesseract OCR。

2. **填写 `meta.json`**
   - 从论文首页、页眉或版权信息确认标题、作者、年份、期刊和 DOI。
   - 英文论文：`title` 填写英文原题，`title_zh` 填写中文标题。
   - 中文论文：`title` 填写中文原题，`title_zh` 与 `title` 相同。

3. **整理 `paper.md`**
   - 按论文原有结构整理正文、脚注和表格。
   - 英文论文：翻译为中文。
   - 中文论文：直接整理原文，不需要翻译。

4. **生成页面**
   ```bash
   python3 build.py
   ```
   生成 `data/<literature>/index.html` 和根目录 `index.html`。

## 引用统计（可选）

- 如需为论文记录引用统计，可在 `data/<literature>/` 下添加 `stats.md`。
- `stats.md` 用于记录正文中论文与作者的出现次数统计。
- 统计作者信息时，如遇到同名作者或作者缩写不确定的情况，应使用 Crossref 等网站核实实际作者信息。
- 修改或添加 `stats.md` 后，重新运行 `python3 build.py` 生成页面。

## 阅读笔记（可选）

- 如需为论文记录笔记，可在 `data/<literature>/` 下添加 `note.md`。
- 修改或添加 `note.md` 后，重新运行 `python3 build.py` 生成页面。

## 注意事项

- 整理表格时，需要依据 PDF 原文截图核对后再整理，不要直接依据转换后的 txt 文本，避免内容错乱。
- 整理公式时，需要依据 PDF 原文截图核对后再整理，不要直接依据转换后的 txt 文本，避免内容错乱。
- 参考文献条目保留原文，不翻译。
- 所有插图必须使用论文原图；从 PDF 页面渲染高分辨率图像后裁切，保留原图自带图注。
- 正文中的脚注用 `[^1]` 标记，注释区按 `[^1]: 注释内容` 格式记录。
