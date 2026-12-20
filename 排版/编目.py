#!/usr/bin/env python3
"""从篇目总目生成双版 Markdown 目录与连续阅读入口。"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path, PurePosixPath
import re
from urllib.parse import quote, unquote

WEB_BASE = "https://siyihuang.github.io/sleeve-scrolls/"
PDF_LINK = r"\[(?:打开|PDF)\]\((?P<pdf>[^)]+\.pdf)\)"
SOURCE_LINK = r"\[Markdown\]\((?P<source>[^)]+\.md)\)"
SCROLL_LINK = r"\[连续阅读\]\([^)]+\.html\)"
TABLE_ROW = re.compile(
    rf"^\| (?P<guide>\d+) \| (?P<title>.+?) \| {PDF_LINK} \| "
    rf"(?:{SCROLL_LINK} \| )?{SOURCE_LINK} \| (?P<pages>\d+) \|$"
)
EXTRA_ROW = re.compile(
    rf"^- (?P<guide_label>第 \d+ 行|补编 \d+) · (?P<title>.+?) · {PDF_LINK} · "
    rf"(?:{SCROLL_LINK} · )?{SOURCE_LINK} · (?P<pages>\d+) 页$"
)
GUIDE_BOOKS = "整书条目"
CREATED = re.compile(r"^(?:已生成|全套收录) \d+ 册.*$")
USAGE = (
    "总目按指南次序排列，另列专题补编。可逐册打开分页 PDF、连续阅读或 Markdown 源稿。"
    "组篇的具体范围见各册校读说明。"
)

STYLES = """
:root {
  color-scheme: light;
  --paper: #f9f8f2;
  --ink: #212a24;
  --accent: #214e41;
  --muted: #4e6358;
  --rule: #b9cbc0;
  --title: "Songti SC", "Noto Serif CJK SC", serif;
  --body: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans CJK SC", sans-serif;
}
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); }
body { padding: 0 clamp(1.15rem, 5vw, 2.5rem); margin: 0 auto; max-width: 46rem; font: 1rem/1.65 var(--body); }
header { margin-block: 3rem 1.5rem; padding-top: .75rem; border-top: 3px solid var(--accent); }
h1, h2, h3, p { margin: 0; }
h1, h2 { font-family: var(--title); }
h1 { color: var(--accent); font-size: clamp(2.6rem, 10vw, 4.5rem); line-height: 1.2; }
header p { margin-top: .7rem; color: var(--muted); }
a { color: var(--accent); text-underline-offset: .18em; }
.download { display: inline-block; padding-block: .55rem; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.search { display: grid; gap: .3rem; margin-block: 1.5rem; }
.search label { font-weight: 650; }
.search input { font: inherit; width: 100%; min-height: 2.75rem; color: var(--ink); background: transparent; padding: .55rem .65rem; border: 1px solid var(--muted); border-radius: .2rem; }
.search output { color: var(--muted); font-size: .9rem; }
details { border-block: 1px solid var(--rule); padding-block: .75rem; }
summary { color: var(--accent); font-weight: 650; cursor: pointer; }
.topic-links { padding: 0; margin: .55rem 0 0; list-style: none; }
.topic-links a { display: block; padding-block: .4rem; }
.catalog section { margin-block: 2.3rem 0; scroll-margin-top: 1rem; }
.catalog section h2 { font-size: clamp(1.3rem, 4.7vw, 1.65rem); line-height: 1.4; color: var(--accent); }
.entries { list-style: none; padding: 0; margin-block: .5rem 0; }
.entries li { border-bottom: 1px solid var(--rule); }
.entry { display: grid; grid-template-columns: 4.05rem minmax(0, 1fr); align-items: baseline; gap: .55rem; padding: .5rem 0; min-height: 44px; }
.guide { color: var(--muted); font-size: .84rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
.book-note { margin-block: .6rem; color: var(--muted); }
.books { padding-left: 1.3em; }
.books li { margin-block: .35rem; }
footer { padding-block: 2rem 3rem; }
[hidden] { display: none !important; }
"""

SEARCH = """
const searchForm = document.querySelector('.search');
const queryField = searchForm.querySelector('input');
const sections = [...document.querySelectorAll('.catalog [data-topic]')].map(section => ({
  section,
  rows: [...section.querySelectorAll('[data-search]')].map(row => ({
    row, text: row.dataset.search.toLowerCase()
  }))
}));
searchForm.hidden = false;
searchForm.addEventListener('submit', event => event.preventDefault());
function filterEntries() {
  const terms = queryField.value.trim().toLowerCase().split(/\\s+/);
  let visible = 0;
  for (const {section, rows} of sections) {
    let matches = 0;
    for (const {row, text} of rows) {
      row.hidden = !terms.every(term => text.includes(term));
      if (!row.hidden) matches++;
    }
    section.hidden = matches === 0;
    visible += matches;
  }
  searchForm.querySelector('output').value =
    queryField.value.trim() ? '找到 ' + visible + ' 条篇目' : '';
}
queryField.addEventListener('input', filterEntries);
document.querySelector('.topic-links').addEventListener('click', event => {
  const link = event.target.closest('a');
  if (link && document.querySelector(link.hash).hidden) {
    queryField.value = '';
    filterEntries();
  }
});
"""


def markdown_path(url: str) -> str:
    # GitHub 按页面大小决定是否渲染 Markdown。保留中文路径可缩小总目。
    return ''.join(char if not char.isascii() else quote(char, safe='/') for char in unquote(url))


@dataclass(frozen=True)
class Entry:
    guide: str
    title: str
    pdf: str
    source: str
    pages: int
    table: bool
    guide_label: str = ''

    @property
    def reading_path(self) -> PurePosixPath:
        path = PurePosixPath(unquote(self.pdf))
        return PurePosixPath("连读", *path.parts[1:]).with_suffix(".html")

    @property
    def reading_href(self) -> str:
        return quote(self.reading_path.as_posix())

    def markdown(self, pages: int, web_base: str) -> str:
        scroll_link = f"[连续阅读]({web_base}{markdown_path(self.reading_href)})"
        source_link = f"[Markdown]({markdown_path(self.source)})"
        pdf_href = markdown_path(self.pdf)
        if self.table:
            return (
                f"| {self.guide} | {self.title} | [打开]({pdf_href}) | "
                f"{scroll_link} | {source_link} | {pages} |"
            )
        return (
            f"- {self.guide_label} · {self.title} · [PDF]({pdf_href}) · "
            f"{scroll_link} · {source_link} · {pages} 页"
        )

    def html(self, topic: str) -> str:
        supplemental = self.reading_path.stem.partition("-")[2]
        searchable = escape(f"{self.title} {supplemental} {topic} {self.guide}", quote=True)
        return (
            f'<li data-search="{searchable}"><a class="entry" href="{self.reading_href}">'
            f'<span class="guide">{escape(self.guide_label or f"第 {self.guide} 行")}</span>'
            f"<span>{escape(self.title)}</span></a></li>"
        )


def parse_row(line: str) -> Entry | None:
    for rule, table in ((TABLE_ROW, True), (EXTRA_ROW, False)):
        if match := rule.fullmatch(line):
            data = match.groupdict()
            data["pages"] = int(data["pages"])
            if not table:
                data["guide"] = data["guide_label"].split()[1]
            return Entry(**data, table=table)
    if ".pdf)" in line or ".md)" in line:
        raise ValueError(f"总目中的卷册行结构有误：{line}")
    return None


def page_count(pdf_root: Path | None):
    @lru_cache(maxsize=None)
    def pages(pdf_link: str, current: int) -> int:
        if pdf_root is None:
            return current
        import pymupdf

        path = PurePosixPath(unquote(pdf_link))
        with pymupdf.open(pdf_root.joinpath(*path.parts[1:])) as document:
            return document.page_count

    return pages


def render(lines: list[str], pdf_root: Path | None, web_base: str) -> tuple[str, str]:
    pages = page_count(pdf_root)
    rows = [parse_row(line) for line in lines]
    volumes = {row.pdf: pages(row.pdf, row.pages) for row in rows if row is not None}
    counts = sum(volumes.values())
    topics: list[tuple[str, list[str]]] = []
    books: list[str] = []
    result: list[str] = []
    in_books = False
    for line, row in zip(lines, rows, strict=True):
        if row:
            result.append(row.markdown(volumes[row.pdf], web_base))
            heading, entries = topics[-1]
            entries.append(row.html(heading))
            continue
        if line.startswith("## "):
            heading = line[3:]
            in_books = heading == GUIDE_BOOKS
            if not in_books:
                topics.append((heading, []))
        if in_books and line.startswith("- "):
            books.append(line[2:])
        if CREATED.fullmatch(line):
            line = f"全套收录 {len(volumes)} 册，均有分页 PDF 和连续阅读 HTML。分页版共 {counts:,} 页。"
        elif line.startswith("总目按指南次序排列"):
            line = USAGE
        elif line.startswith("| 指南行 |"):
            line = "| 指南行 | 篇目 | 分页 PDF | 连续 HTML | 源稿 | 页数 |"
        elif line.startswith("| --- |"):
            line = "| --- | --- | --- | --- | --- | ---: |"
        result.append(line)
    if any(not entries for _, entries in topics) or not volumes:
        raise ValueError("总目缺少卷册或主题分组")
    return "\n".join(result) + "\n", render_html(len(volumes), topics, books)


def render_html(count: int, topics: list[tuple[str, list[str]]], books: list[str]) -> str:
    navigation = []
    sections = []
    for index, (heading, links) in enumerate(topics, 1):
        tag = f"topic-{index}"
        title = escape(heading)
        navigation.append(f'<li><a href="#{tag}">{title}</a></li>')
        sections.append(
            f'<section id="{tag}" data-topic><h2>{title}</h2>\n'
            f'<ul class="entries">{"".join(links)}</ul></section>'
        )
    navigation.append('<li><a href="#whole-books">整书条目</a></li>')
    book_list = "".join(f"<li>{escape(book)}</li>" for book in books)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>古论入袖｜连续阅读总目</title>
<style>{STYLES}</style>
</head>
<body id="top">
<header>
  <h1>古论入袖</h1>
  <p>{count} 册古文连续阅读版。每册可跳到原文、注释、今译所在的各节。</p>
  <a class="download" href="offline.html">下载 iPhone 离线版 EPUB</a>
</header>
<main class="catalog">
  <form class="search" role="search" hidden>
    <label for="query">查找篇目</label>
    <input type="search" id="query" autocomplete="off" placeholder="输入篇名、作者或编号">
    <output for="query" aria-live="polite"></output>
  </form>
  <details>
    <summary>按主题跳转</summary>
    <nav aria-label="主题目录"><ul class="topic-links">{"".join(navigation)}</ul></nav>
  </details>
  {chr(10).join(sections)}
  <section id="whole-books">
    <h2>整书条目</h2>
    <p class="book-note">按阅读指南收录指定分篇。以下整部著作列为参考。</p>
    <ul class="books">{book_list}</ul>
  </section>
</main>
<footer><a href="#top">返回页首</a></footer>
<script>{SEARCH}</script>
</body>
</html>
"""


def write_topic_index(markdown: str, directory: Path) -> None:
    sections = re.split(r"(?m)^## ", markdown)[1:]
    directory.mkdir(parents=True, exist_ok=True)
    index = ["# 古论入袖｜按主题选篇", "", f"[在线连读总目]({WEB_BASE}) · [完整篇目表](../总目.md)", ""]
    for number, section in enumerate(sections, 1):
        heading, _, body = section.partition("\n")
        filename = f"{number:02}.md"
        index.append(f"- [{heading}]({filename})")
        body = re.sub(r"\]\((卷册|源稿)/", r"](../\1/", body)
        (directory / filename).write_text(
            f"# {heading}\n\n[返回主题目录](README.md)\n{body.rstrip()}\n", encoding="utf-8"
        )
    (directory / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True, help="现有篇目总目 Markdown")
    parser.add_argument("--pdf-root", type=Path, help="实际卷册目录。未指定时沿用总目页数。")
    parser.add_argument("--out-md", type=Path, required=True, help="输出双版篇目总目 Markdown")
    parser.add_argument("--out-html", type=Path, required=True, help="输出连续阅读 index.html")
    parser.add_argument("--topic-index", type=Path, help="生成与源稿、卷册同级的分主题目录")
    parser.add_argument("--web-base", default=WEB_BASE, help="在线连续阅读入口的基地址")
    args = parser.parse_args()
    markdown, html = render(
        args.index.read_text(encoding="utf-8").splitlines(),
        args.pdf_root,
        args.web_base.rstrip("/") + "/",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_html.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(markdown, encoding="utf-8")
    args.out_html.write_text(html, encoding="utf-8")
    if args.topic_index is not None:
        write_topic_index(markdown, args.topic_index)


if __name__ == "__main__":
    main()
