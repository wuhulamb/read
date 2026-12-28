#!/usr/bin/env python3
"""将 data/<literature>/ 下的中文译稿构建为静态网页。

目录约定：
    data/<literature>/meta.json   文献元数据
    data/<literature>/paper.md    中文译稿（Markdown）
    data/<literature>/paper.pdf   论文原文（可选）
    data/<literature>/index.html  生成的阅读页面

根目录 index.html 也由本脚本生成，卡片显示：
论文原文标题、作者、发表时间、发表期刊，并按 imported_at 倒序排列。

只依赖 Python 标准库，主题色与旧项目保持一致：#a31f34。
用法（在项目根目录执行）：
    python3 build.py
"""

from __future__ import annotations

import html
import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
KATEX_SCRIPT = ROOT / "render_math.js"

BASE_CSS = """
:root {
  --accent: #a31f34;
  --fg: #24212b;
  --muted: #6a6570;
  --border: #e6e2ea;
  --bg: #faf9fb;
  --code-bg: #f7f2f3;
  --quote-bg: #fbf4f5;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  padding: 64px 24px;
  background: var(--bg);
  color: var(--fg);
  font-family: system-ui, "PingFang SC", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif;
  line-height: 1.6;
}
main {
  max-width: 760px;
  margin: 0 auto;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.back {
  margin-bottom: 24px;
  font-size: 15px;
}

.meta-item {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
}
.meta-label {
  flex: none;
  color: var(--muted);
}
.meta-text {
  min-width: 0;
  overflow-wrap: anywhere;
}

@media (max-width: 640px) {
  body {
    padding: 40px 20px;
  }
}
"""

HOME_CSS = """
header {
  margin-bottom: 40px;
}
h1 {
  margin: 0;
  font-size: 32px;
  letter-spacing: 0.02em;
}
.sessions {
  display: grid;
  gap: 16px;
}
a.session {
  display: flex;
  align-items: flex-start;
  gap: 20px;
  padding: 20px 24px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  color: inherit;
  text-decoration: none;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
}
a.session:hover {
  border-color: var(--accent);
  box-shadow: 0 6px 20px rgba(163, 31, 52, 0.08);
  transform: translateY(-2px);
  text-decoration: none;
}
.info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.title {
  font-size: 18px;
  font-weight: 600;
  line-height: 1.45;
}
.meta {
  display: grid;
  grid-template-columns: 4em minmax(0, 1fr) minmax(0, 1.2fr);
  gap: 4px 10px;
  align-items: start;
  font-size: 13px;
  color: var(--muted);
}
.meta .meta-text {
  display: block;
  min-width: 0;
  white-space: normal;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.empty {
  padding: 28px 24px;
  border: 1px dashed var(--border);
  border-radius: 12px;
  color: var(--muted);
  text-align: center;
}
@media (max-width: 640px) {
  header {
    margin-bottom: 28px;
  }
  a.session {
    gap: 14px;
    padding: 16px 18px;
  }
  .title {
    font-size: 20px;
  }
  .meta {
    font-size: 15px;
  }
}
"""

ARTICLE_CSS = """
.paper-header {
  margin-bottom: 36px;
  padding-bottom: 24px;
  border-bottom: 1px solid var(--border);
}
.original-title {
  margin: 0 0 8px;
  color: var(--muted);
  font-size: 15px;
  line-height: 1.55;
  letter-spacing: 0.01em;
}
.paper-meta-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 8px 24px;
  margin-top: 12px;
  font-size: 14px;
  color: var(--muted);
}
.paper-links {
  margin: 16px 0 0;
  font-size: 15px;
}
.paper-links a {
  display: inline-block;
  padding: 6px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #fff;
  color: var(--fg);
}
.paper-links a:hover {
  border-color: var(--accent);
  color: var(--fg);
  text-decoration: none;
}
.toc {
  margin: 0 0 32px;
}
.toc ul {
  margin: 0;
  padding-left: 0;
  list-style: none;
  font-size: 1rem;
  line-height: 1.9;
}
.toc li {
  margin: 2px 0;
}
.toc a {
  color: var(--accent);
}
article h1 {
  margin: 0 0 24px;
  font-size: 32px;
  line-height: 1.35;
  letter-spacing: 0.02em;
}
article h2 {
  margin: 34px 0 14px;
  scroll-margin-top: 20px;
  padding-top: 8px;
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.75rem;
  letter-spacing: 0;
}
article h3 {
  margin: 28px 0 10px;
  font-size: 18px;
  color: var(--muted);
}
article p {
  margin: 0;
  font-size: 1rem;
  line-height: 1.95;
  text-align: justify;
  text-indent: 2em;
}
article p + p {
  margin-top: 0;
}
article ul, article ol {
  margin: 0 0 18px;
  padding-left: 1.5em;
  font-size: 17px;
}
article li { margin: 6px 0; }
article blockquote {
  margin: 0 0 20px;
  padding: 12px 18px;
  background: var(--quote-bg);
  border-left: 4px solid var(--accent);
  border-radius: 0 8px 8px 0;
}
article blockquote p { margin: 0; }
article code {
  padding: 0.12em 0.35em;
  background: var(--code-bg);
  border-radius: 4px;
  font-size: 0.92em;
}
article pre {
  margin: 0 0 20px;
  padding: 16px 18px;
  background: var(--code-bg);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow-x: auto;
}
article pre code { padding: 0; background: none; }
article table {
  width: 100%;
  margin: 24px 0;
  border-collapse: collapse;
  font-size: 15px;
}
article caption {
  caption-side: top;
  margin-bottom: 10px;
  color: var(--muted);
  font-size: 14px;
  text-align: left;
}
article th, article td {
  padding: 10px 12px;
  border: 1px solid var(--border);
  color: var(--fg);
  font-weight: 400;
  text-align: left;
  vertical-align: top;
}
article th {
  background: transparent;
}
article hr {
  margin: 32px 0;
  border: 0;
  border-top: 1px solid var(--border);
}
.math-display {
  margin: 20px 0;
  overflow-x: auto;
}
.math-display .katex-display {
  margin: 0;
}
article img {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 0 auto;
  border-radius: 8px;
}
article figure {
  margin: 26px 0;
  padding: 0;
  background: transparent;
  border: 0;
  border-radius: 0;
}
article figcaption {
  margin: 12px 0 0;
  color: var(--fg);
  font-size: 1rem;
  font-weight: 400;
  line-height: 1.8;
  text-align: left;
}
.data-block {
  margin: 26px 0;
}
.data-block .block-caption {
  margin: 0 0 12px;
  color: var(--fg);
  font-size: 1rem;
  font-weight: 400;
  line-height: 1.8;
  text-indent: 0;
  text-align: left;
}
.data-block table {
  margin: 0;
  font-size: 15px;
}
.table-scroll {
  overflow-x: auto;
}
.data-block .regression-table {
  min-width: 680px;
  font-size: 12px;
}
.data-block .regression-table.wide {
  min-width: 880px;
}
.data-block .regression-table th,
.data-block .regression-table td {
  padding: 6px 8px;
  white-space: nowrap;
}
.data-block .table-note {
  margin: 10px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
  text-align: left;
  text-indent: 0;
}
.summary-list {
  margin: 0;
  padding-left: 1.35em;
  font-size: 15px;
  line-height: 1.75;
}
.summary-list li {
  margin: 6px 0;
}
.footnote {
  margin: 0 0 12px;
  padding-left: 1.5em;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.85;
  text-indent: -1.5em;
}
.footnote .fn-num {
  margin-right: 0.25em;
  color: var(--accent);
  font-weight: 600;
}
.fn-ref {
  padding: 0 1px;
  font-size: 0.72em;
  line-height: 0;
}
.fn-ref a {
  padding: 0 1px;
}
.fn-back {
  margin-left: 0.35em;
  color: var(--accent);
  text-decoration: none;
}
.fn-back:hover {
  text-decoration: none;
}
@media (max-width: 640px) {
  article h1 {
    font-size: 27px;
  }
  article p {
    font-size: 17px;
    line-height: 2;
  }
  article ul, article ol {
    font-size: 17px;
  }
  .toc ul {
    font-size: 17px;
  }
  article table {
    font-size: 14px;
  }
  article pre {
    font-size: 15px;
  }
  .paper-meta-grid {
    grid-template-columns: minmax(0, 1fr);
    font-size: 15px;
  }
}
"""


@lru_cache(maxsize=None)
def render_math(tex: str, display_mode: bool) -> str:
    payload = json.dumps({"tex": tex, "displayMode": display_mode}, ensure_ascii=False)
    result = subprocess.run(
        ["node", str(KATEX_SCRIPT)],
        input=payload,
        text=True,
        capture_output=True,
        cwd=ROOT,
    )
    if result.returncode != 0:
        raise RuntimeError(f"KaTeX render failed for {tex!r}: {result.stderr.strip()}")
    return result.stdout


def inline(text: str) -> str:
    """处理行内 Markdown：代码、脚注、链接、图片、粗体、斜体。"""
    parts: list[str] = []

    def stash(value: str) -> str:
        parts.append(value)
        return f"\x00{len(parts) - 1}\x00"

    # 行内代码先占位，避免其中的符号被后续规则改写
    text = re.sub(
        r"`([^`]+)`",
        lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    # 行内数学公式（构建阶段由 KaTeX 渲染为 HTML + MathML）
    text = re.sub(
        r"\$\$([^$]+)\$\$",
        lambda m: stash(render_math(m.group(1).strip(), True)),
        text,
    )
    text = re.sub(
        r"\$([^$\n]+)\$",
        lambda m: stash(render_math(m.group(1).strip(), False)),
        text,
    )
    # 脚注引用
    text = re.sub(
        r"\[\^([^\]]+)\]",
        lambda m: stash(
            f'<sup class="fn-ref"><a id="fnref-{html.escape(m.group(1))}" '
            f'href="#fn-{html.escape(m.group(1))}">'
            f"{html.escape(m.group(1))}</a></sup>"
        ),
        text,
    )
    text = html.escape(text, quote=False)

    # 图片与链接（转义后括号、冒号等仍为原字符）
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
        lambda m: f'<img src="{m.group(2)}" alt="{m.group(1)}">',
        text,
    )
    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
        lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
        text,
    )
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)

    return re.sub(r"\x00(\d+)\x00", lambda m: parts[int(m.group(1))], text)


def markdown_to_html(md: str) -> str:
    """极简 Markdown 转 HTML，覆盖文献译稿常用的块级语法。"""
    lines = md.splitlines()
    out: list[str] = []
    i = 0

    def is_block_start(line: str) -> bool:
        return bool(
            re.match(
                r"^\s{0,3}(#{1,6}\s|```|\$\$|>|[-*+]\s|\d+\.\s|\[\^[^\]]+\]:|([-*_]\s*){3,}$|<)",
                line,
            )
        )

    while i < len(lines):
        line = lines[i]

        if not line.strip():
            i += 1
            continue

        # 原始 HTML 块（表格、图、提示框等），到空行为止
        if line.lstrip().startswith("<"):
            block: list[str] = []
            while i < len(lines) and lines[i].strip():
                block.append(lines[i])
                i += 1
            out.append("\n".join(block))
            continue

        # 独立数学公式 $$ ... $$
        if line.strip().startswith("$$"):
            first = line.strip()[2:]
            content: list[str] = []
            if first.endswith("$$") and len(first) > 2:
                tex = first[:-2]
                i += 1
            else:
                if first:
                    content.append(first)
                i += 1
                while i < len(lines) and not lines[i].strip().endswith("$$"):
                    content.append(lines[i])
                    i += 1
                if i < len(lines):
                    last = lines[i].strip()
                    if last != "$$":
                        content.append(last[:-2])
                    i += 1
                tex = "\n".join(content)
            out.append(
                f'<div class="math-display">{render_math(tex.strip(), True)}</div>'
            )
            continue

        # 脚注定义 [^1]: ...
        m = re.match(r"^\s*\[\^([^\]]+)\]:\s*(.*)$", line)
        if m:
            marker = html.escape(m.group(1))
            body = inline(m.group(2))
            out.append(
                f'<div class="footnote" id="fn-{marker}">'
                f'<span class="fn-num">{marker}.</span>{body}'
                f'<a class="fn-back" href="#fnref-{marker}" '
                f'aria-label="返回正文">↩</a></div>'
            )
            i += 1
            continue

        # 代码块
        if line.strip().startswith("```"):
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
            continue

        # 标题
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            i += 1
            continue

        # 分隔线
        if re.match(r"^\s*([-*_]\s*){3,}$", line):
            out.append("<hr>")
            i += 1
            continue

        # 引用
        if line.lstrip().startswith(">"):
            quote: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{markdown_to_html(chr(10).join(quote))}</blockquote>")
            continue

        # 表格
        if (
            "|" in line
            and i + 1 < len(lines)
            and re.match(r"^\s*\|?[\s:-]+\|[\s|:-]*$", lines[i + 1])
        ):
            def cells(row: str) -> list[str]:
                return [c.strip() for c in row.strip().strip("|").split("|")]

            header = cells(line)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i]))
                i += 1
            table = ["<table><thead><tr>"]
            table += [f"<th>{inline(c)}</th>" for c in header]
            table.append("</tr></thead><tbody>")
            for row in rows:
                table.append("<tr>")
                table += [f"<td>{inline(c)}</td>" for c in row]
                table.append("</tr>")
            table.append("</tbody></table>")
            out.append("".join(table))
            continue

        # 无序列表
        if re.match(r"^\s*[-*+]\s+", line):
            items: list[str] = []
            while i < len(lines) and re.match(r"^\s*[-*+]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[i]))
                i += 1
            out.append(
                "<ul>" + "".join(f"<li>{inline(it)}</li>" for it in items) + "</ul>"
            )
            continue

        # 有序列表
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]))
                i += 1
            out.append(
                "<ol>" + "".join(f"<li>{inline(it)}</li>" for it in items) + "</ol>"
            )
            continue

        # 段落：收集到空行或下一个块级元素之前
        para: list[str] = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not is_block_start(lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline(' '.join(para))}</p>")

    return "\n".join(out)


def first_h1(path: Path | None) -> str | None:
    if path is None or not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#\s+(.+?)\s*#*\s*$", line)
        if m:
            return m.group(1)
    return None


def find_markdown(literature_dir: Path) -> Path | None:
    for name in ("paper.md", "index.md"):
        path = literature_dir / name
        if path.exists():
            return path
    return None


def load_meta(literature_dir: Path) -> dict:
    meta_path = literature_dir / "meta.json"
    meta: dict = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

    raw_authors = meta.get("authors") or []
    if isinstance(raw_authors, list):
        authors = ", ".join(str(a) for a in raw_authors)
    else:
        authors = str(raw_authors)

    md_path = find_markdown(literature_dir)
    title = str(meta.get("title") or first_h1(md_path) or literature_dir.name)
    return {
        "title": title,
        "title_zh": str(meta.get("title_zh") or ""),
        "authors": authors,
        "published": str(meta.get("published") or meta.get("date") or ""),
        "journal": str(meta.get("journal") or ""),
        "doi": str(meta.get("doi") or ""),
        "imported_at": str(meta.get("imported_at") or ""),
        "literature_dir": literature_dir.name,
    }


def collect_literatures() -> list[tuple[Path, dict]]:
    items: list[tuple[Path, dict]] = []
    if not DATA.exists():
        return items
    for literature_dir in DATA.iterdir():
        if literature_dir.is_dir() and find_markdown(literature_dir) is not None:
            items.append((literature_dir, load_meta(literature_dir)))
    items.sort(
        key=lambda item: (item[1]["imported_at"], item[0].name),
        reverse=True,
    )
    return items


def meta_item(label: str, value: str) -> str:
    if not value:
        return ""
    return (
        '<span class="meta-item">'
        f'<span class="meta-label">{html.escape(label)}：</span>'
        f'<span class="meta-text">{html.escape(value)}</span>'
        "</span>"
    )


def meta_value(value: str) -> str:
    return f'<span class="meta-text">{html.escape(value)}</span>'


def home_page(items: list[tuple[Path, dict]]) -> str:
    cards: list[str] = []
    for path, meta in items:
        rel = path.relative_to(ROOT).as_posix()
        meta_html = "".join(
            [
                meta_value(meta["published"]),
                meta_value(meta["authors"]),
                meta_value(meta["journal"]),
            ]
        )
        cards.append(
            f"""      <a class="session" href="{html.escape(rel)}/index.html">
        <span class="info">
          <span class="title">{html.escape(meta["title"])}</span>
          <span class="meta">
            {meta_html}
          </span>
        </span>
      </a>"""
        )

    if not cards:
        cards.append('      <p class="empty">暂无文献。</p>')

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>文献阅读</title>
  <style>
{BASE_CSS.strip()}
{HOME_CSS.strip()}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>文献阅读</h1>
    </header>

    <section class="sessions" aria-label="文献列表">
{chr(10).join(cards)}
    </section>
  </main>
</body>
</html>
"""


def add_toc(body_html: str) -> tuple[str, str]:
    headings: list[tuple[str, str]] = []

    def add_id(match: re.Match) -> str:
        inner = match.group(1)
        heading_id = f"sec-{len(headings) + 1}"
        text = re.sub(r"<[^>]+>", "", inner)
        headings.append((heading_id, text))
        return f'<h2 id="{heading_id}">{inner}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", add_id, body_html, flags=re.S)
    if not headings:
        return body, ""

    items = "".join(
        f'<li><a href="#{heading_id}">{text}</a></li>'
        for heading_id, text in headings
    )
    toc_html = (
        '<nav class="toc" aria-label="目录">'
        f"<ul>{items}</ul>"
        "</nav>"
    )
    return body, toc_html


def article_page(meta: dict, body_html: str, root_rel: str, literature_dir: Path) -> str:
    body_html, toc_html = add_toc(body_html)
    katex_css = ""
    if 'class="katex"' in body_html:
        katex_css = (
            f'  <link rel="stylesheet" '
            f'href="{html.escape(root_rel)}assets/katex/katex.min.css">\n'
        )
    page_title = meta["title_zh"] or meta["title"]
    meta_html = "".join(
        [
            meta_item("作者", meta["authors"]),
            meta_item("发表时间", meta["published"]),
            meta_item("期刊", meta["journal"]),
            meta_item("DOI", meta["doi"]),
        ]
    )
    pdf_link = ""
    if (literature_dir / "paper.pdf").exists():
        pdf_link = '<p class="paper-links"><a href="paper.pdf">查看 PDF 原文</a></p>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(page_title)}</title>
{katex_css}  <style>
{BASE_CSS.strip()}
{ARTICLE_CSS.strip()}
  </style>
</head>
<body>
  <main>
    <nav class="back"><a href="{html.escape(root_rel)}index.html">← 返回首页</a></nav>
    <header class="paper-header">
      <p class="original-title">{html.escape(meta["title"])}</p>
      <div class="paper-meta-grid">
        {meta_html}
      </div>
      {pdf_link}
    </header>
    {toc_html}
    <article>
{body_html}
    </article>
  </main>
</body>
</html>
"""


def build() -> None:
    items = collect_literatures()

    for literature_dir, meta in items:
        md_path = find_markdown(literature_dir)
        if md_path is None:
            continue
        body = markdown_to_html(md_path.read_text(encoding="utf-8"))
        root_rel = "../" * len(literature_dir.relative_to(ROOT).parts)
        out_path = literature_dir / "index.html"
        out_path.write_text(
            article_page(meta, body, root_rel, literature_dir),
            encoding="utf-8",
        )
        print(f"generated {out_path.relative_to(ROOT)}")

    root_index = ROOT / "index.html"
    root_index.write_text(home_page(items), encoding="utf-8")
    print(f"generated {root_index.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
