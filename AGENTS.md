# AGENTS.md

本文件说明如何将一篇 PDF 论文整理为中文翻译阅读页面。

## 目录结构

```text
data/
└── <literature>/
    ├── meta.json        # 文献元数据
    ├── paper.pdf        # 论文原文
    ├── paper.md         # 中文译稿
    ├── figure-1.png     # 从论文原图中裁切的插图（按需）
    └── index.html       # 生成页面，勿手工编辑
```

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

## 整理论文

1. **提取 PDF 原文**
   - 优先使用 `pdftotext -layout`。
   - 若文本层缺词、截断或乱序，渲染页面后使用 tesseract OCR。

2. **填写 `meta.json`**
   - 从论文首页、页眉或版权信息确认标题、作者、年份、期刊和 DOI。

3. **翻译 `paper.md`**
   - 按论文原有结构翻译正文、脚注和表格。

4. **生成页面**
   ```bash
   python3 build.py
   ```
   生成 `data/<literature>/index.html` 和根目录 `index.html`。

## 注意事项

- 参考文献条目保留英文原文，不翻译。
- 所有插图必须使用论文原图；从 PDF 页面渲染高分辨率图像后裁切，保留原图自带图注。
- 正文中的脚注用 `[^1]` 标记，注释区按 `[^1]: 注释内容` 格式记录。
