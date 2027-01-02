#!/usr/bin/env python3
"""将 data/<literature>/ 下的中文译稿构建为静态网页。

目录约定：
    data/<literature>/meta.json   文献元数据
    data/<literature>/paper.md    中文译稿（Markdown）
    data/<literature>/stats.md    引用统计（Markdown，可选）
    data/<literature>/note.md     阅读笔记（Markdown，可选）
    data/<literature>/paper.pdf   论文原文（可选）
    data/<literature>/index.html  生成的阅读页面

根目录 index.html 也由本脚本生成，卡片显示：
论文原文标题、作者、发表时间、发表期刊，并按 imported_at 倒序排列。

前端样式、HTML 模板与脚本位于 templates/ 目录。
Python 脚本本身只依赖标准库；渲染含数学公式的论文时，构建阶段会调用 Node.js + KaTeX。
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
from string import Template

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
KATEX_SCRIPT = ROOT / "render_math.js"
TEMPLATES = ROOT / "templates"

@lru_cache(maxsize=None)
def read_template(relative_path: str) -> str:
    return (TEMPLATES / relative_path).read_text(encoding="utf-8")


def render_template(relative_path: str, **values: str) -> str:
    return Template(read_template(relative_path)).substitute(values)


def load_styles(*names: str) -> str:
    return "\n".join(
        read_template(f"styles/{name}").strip() for name in names
    )


def script_tag(name: str) -> str:
    return f"  <script>\n{read_template(f'scripts/{name}')}  </script>\n"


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
            raw = "\n".join(block)
            # 图注位于原始 HTML 中，仍需按行内 Markdown 处理数学公式
            raw = re.sub(
                r"(<figcaption>)(.*?)(</figcaption>)",
                lambda m: m.group(1) + inline(m.group(2)) + m.group(3),
                raw,
                flags=re.S,
            )
            out.append(raw)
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


def load_meta(literature_dir: Path, md_path: Path | None = None) -> dict:
    meta_path = literature_dir / "meta.json"
    meta: dict = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

    raw_authors = meta.get("authors") or []
    if isinstance(raw_authors, list):
        authors = ", ".join(str(a) for a in raw_authors)
    else:
        authors = str(raw_authors)

    if md_path is None:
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


def collect_literatures() -> list[tuple[Path, Path, dict]]:
    items: list[tuple[Path, Path, dict]] = []
    if not DATA.exists():
        return items
    for literature_dir in DATA.iterdir():
        if not literature_dir.is_dir():
            continue
        md_path = find_markdown(literature_dir)
        if md_path is None:
            continue
        items.append((literature_dir, md_path, load_meta(literature_dir, md_path)))
    items.sort(
        key=lambda item: (item[2]["imported_at"], item[0].name),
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


def home_page(items: list[tuple[Path, Path, dict]]) -> str:
    cards: list[str] = []
    for path, _md_path, meta in items:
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

    return render_template(
        "home.html",
        styles=load_styles("base.css", "home.css"),
        cards=chr(10).join(cards),
    )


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


def load_paper_panel(
    literature_dir: Path, filename: str, panel_id: str, label: str
) -> tuple[str, str, str]:
    path = literature_dir / filename
    if not path.exists():
        return "", "", ""
    body = markdown_to_html(path.read_text(encoding="utf-8"))
    button = (
        '<button type="button" class="panel-toggle" '
        f'aria-expanded="false" aria-controls="{panel_id}">{label}</button>'
    )
    panel = f"""    <section class="paper-panel" id="{panel_id}" aria-label="{label}" hidden>
      <article class="paper-panel-article">
{body}
      </article>
    </section>
"""
    return body, button, panel


def article_page(meta: dict, body_html: str, root_rel: str, literature_dir: Path) -> str:
    body_html, toc_html = add_toc(body_html)

    stats_body, stats_button, stats_panel = load_paper_panel(
        literature_dir, "stats.md", "stats-panel", "引用统计"
    )
    note_body, note_button, note_panel = load_paper_panel(
        literature_dir, "note.md", "note-panel", "阅读笔记"
    )
    panels = stats_panel + note_panel

    scripts = script_tag("paper-header.js")
    if panels:
        scripts += script_tag("paper-panels.js")

    katex_css = ""
    if 'class="katex"' in body_html + stats_body + note_body:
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
    links = []
    if (literature_dir / "paper.pdf").exists():
        links.append('<a href="paper.pdf">查看 PDF 原文</a>')
    if stats_button:
        links.append(stats_button)
    if note_button:
        links.append(note_button)
    links_html = (
        f'      <p class="paper-links">{"".join(links)}</p>\n' if links else ""
    )

    return render_template(
        "article.html",
        page_title=html.escape(page_title),
        katex_css=katex_css,
        styles=load_styles("base.css", "article.css"),
        root_rel=html.escape(root_rel),
        original_title=html.escape(meta["title"]),
        meta_html=meta_html,
        links_html=links_html,
        panels=panels,
        toc_html=toc_html,
        body_html=body_html,
        scripts=scripts,
    )


def build() -> None:
    items = collect_literatures()

    for literature_dir, md_path, meta in items:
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
