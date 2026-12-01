#!/usr/bin/env python3
"""用 Markdown 源稿重排手机分页 PDF 或连续阅读 HTML。"""
from __future__ import annotations

import argparse
from base64 import b64encode
from functools import lru_cache
import importlib.util
from io import BytesIO
import json
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

DEFAULT_TEMPLATE = Path(__file__).resolve().parents[2] / "古文iPhone阅读版模板"
LABELS = {
    "author": "作者",
    "dynasty": "时代",
    "subtitle": "副题",
    "date_label": "编订日期",
}
SOURCE_LINK = re.compile(r"^\d+\. \[(.+)\]\((https?://[^\s)]+)\)(?: — (.+))?$")
NOTE = re.compile(r"^(\d+)\. \*\*(.+?)\*\*　(.+)$")
LATIN_WORD = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ\u0300-\u036f]+")


def latin_font_spans(html: str) -> str:
    def mark(match: re.Match[str]) -> str:
        word = match[0]
        if word.isascii():
            return word
        return f'<span class="accented-latin">{word}</span>'

    nodes = re.split(r"(<[^>]+>)", html)
    nodes[::2] = [LATIN_WORD.sub(mark, node) for node in nodes[::2]]
    return "".join(nodes)


def write_markdown(data: dict) -> str:
    lines = [f'# {data["title"]}', ""]
    for key, label in LABELS.items():
        if data.get(key):
            lines.append(f"- {label}　{data[key]}")
    if data.get("is_excerpt"):
        lines.append("- 收录范围　残文")
    lines.extend(("", "## 阅读导语", "", data["intro"], ""))
    number = 0
    for section in data["sections"]:
        lines.extend((f'## {section["title"]}', "", "### 原文", "", section["original"], ""))
        if section["notes"]:
            lines.extend(("### 词句注释", ""))
            for note in section["notes"]:
                number += 1
                lines.append(f'{number}. **{note["term"]}**　{note["explanation"]}')
            lines.append("")
        lines.extend(("### 现代汉语翻译", "", section["translation"], ""))
    lines.extend(("## 校读说明与文献", "", "### 文字校读说明", "", data["editor_notes"], "",
                  "### 参考原典与查阅链接", ""))
    for number, reference in enumerate(data["references"], 1):
        url = reference["url"].replace("(", "%28").replace(")", "%29")
        link = f'[{reference["title"]}]({url})'
        detail = f' — {reference["detail"]}' if reference.get("detail") else ""
        lines.append(f"{number}. {link}{detail}")
    return "\n".join(lines) + "\n"


def read_markdown(source: str) -> dict:
    first, *blocks = re.split(r"^## ", source.strip(), flags=re.M)
    title, *metadata = first.strip().splitlines()
    data = {"title": title.removeprefix("# "), "sections": [], "references": [], "is_excerpt": False}
    fields = dict(re.findall(r"^- (\S+)　(.+)$", "\n".join(metadata), re.M))
    data.update({key: fields[label] for key, label in LABELS.items() if label in fields})
    data["is_excerpt"] = fields.get("收录范围") == "残文"
    note_number = 0
    for block in blocks:
        heading, _, body = block.partition("\n")
        if heading == "阅读导语":
            data["intro"] = body.strip()
            continue
        parts = re.split(r"^### (.+)\n", body, flags=re.M)
        sections = dict(zip(parts[1::2], map(str.strip, parts[2::2]), strict=True))
        if heading == "校读说明与文献":
            data["editor_notes"] = sections["文字校读说明"]
            for line in sections["参考原典与查阅链接"].splitlines():
                match = SOURCE_LINK.fullmatch(line)
                if not match:
                    raise ValueError(f"文献格式有误：{line}")
                label, url, detail = match.groups()
                data["references"].append({"title": label, "url": url, "detail": detail or ""})
            continue
        notes = []
        for line in sections.get("词句注释", "").splitlines():
            match = NOTE.fullmatch(line)
            if not match or int(match[1]) != note_number + 1:
                raise ValueError(f"注释编号或格式有误：{line}")
            note_number += 1
            notes.append({"term": match[2], "explanation": match[3]})
        data["sections"].append({"title": heading, "original": sections["原文"], "notes": notes,
                                 "translation": sections["现代汉语翻译"]})
    return data


def render_markup(data: dict, template: Path, **options: str) -> str:
    spec = importlib.util.spec_from_file_location("template_renderer", template / "render_mobile_pdf.py")
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)
    env = Environment(loader=FileSystemLoader(template),
                      autoescape=select_autoescape(["html", "xml"]),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    content = renderer.prepare(data)
    if data.get("is_excerpt"):
        # 残文册的校读已说明范围，使用模板中指向校读说明的页脚。
        content["is_excerpt"] = False
    return env.get_template("mobile_template.html").render(**content, **options)


@lru_cache(maxsize=8)
def font_codepoints(path: Path) -> frozenset[int]:
    from fontTools.ttLib import TTFont

    with TTFont(path, lazy=True) as font:
        return frozenset(font.getBestCmap())


@lru_cache(maxsize=256)
def font_subset(path: Path, glyphs: tuple[int, ...]) -> str:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    options = subset.Options()
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    options.hinting = False
    with TTFont(path, recalcTimestamp=False) as font:
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=glyphs)
        subsetter.subset(font)
        # 子集使用独立名称，并保留字体原有署名和许可字段。
        for name_id in (1, 3, 4, 6):
            font['name'].setName('Sleeve Scrolls Han' if name_id != 6 else 'SleeveScrollsHan', name_id, 3, 1, 0x409)
        font.flavor = 'woff2'
        buffer = BytesIO()
        font.save(buffer)
    encoded = b64encode(buffer.getvalue()).decode('ascii')
    ranges = ','.join(f'U+{glyph:X}' for glyph in glyphs)
    return (f'@font-face {{font-family:"Reading Han";src:url(data:font/woff2;base64,{encoded}) format("woff2");'
            f'unicode-range:{ranges};font-display:swap;}}')


def embedded_han(html: str, fonts: Path) -> str:
    remaining = {ord(char) for char in html if '\u3400' <= char <= '\u4dbf' or '\U00020000' <= char <= '\U000323af'}
    styles = []
    for filename in ('NotoSansCJKsc-Regular.otf', 'HanaMinB.otf', 'HanaMinC.otf'):
        path = (fonts / filename).resolve()
        if not remaining or not path.is_file():
            continue
        selected = remaining & font_codepoints(path)
        if selected:
            styles.append(font_subset(path, tuple(sorted(selected))))
            remaining -= selected
    if remaining:
        raise ValueError(f'字形目录缺少这些扩展区汉字：{"".join(map(chr, sorted(remaining)))}')
    return '\n'.join(styles)


def render_browser(data: dict, output: Path, template: Path, fonts: Path | None,
                   *, catalog_href: str = '') -> None:
    css = Path(__file__).with_name('连读.css').read_text(encoding='utf-8')
    html = render_markup(data, template, scroll_css=css, catalog_href=catalog_href)
    if '<nav class="reading-nav"' not in html:
        raise ValueError('请使用支持连续阅读的双版模板')
    if fonts:
        html = html.replace('</style>', '\n' + embedded_han(html, fonts) + '\n</style>', 1)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')


def render(data: dict, output: Path, template: Path, fonts: Path | None) -> None:
    from weasyprint import CSS, HTML
    from weasyprint.text.fonts import FontConfiguration

    html = latin_font_spans(render_markup(data, template))
    font_config = FontConfiguration()
    styles = []
    fallback = ('"Reading Han B", "Hanazono Mincho B", "Reading Han C", "Hanazono Mincho C"')
    rules = [
        f'html, .book-title, .section-heading, .notes-box, .translation '
        f'{{ font-family: "Noto Sans CJK SC", {fallback}, sans-serif !important; }}',
        f'.original {{ font-family: "Noto Serif CJK SC", "Source Han Serif SC", {fallback}, serif !important; }}',
        '.accented-latin { font-family: "Reading Latin", "Noto Sans", sans-serif; }',
    ]
    # 允许使用独立的字体目录，模板仍可使用系统安装的相同字体。
    if fonts:
        faces = [
            ("Noto Sans CJK SC", "400", "NotoSansCJKsc-Regular.otf"),
            ("Noto Sans CJK SC", "700", "NotoSansCJKsc-Bold.otf"),
            ("Noto Serif CJK SC", "400", "NotoSerifCJKsc-Regular.otf"),
        ]
        for family, weight, filename in faces:
            path = (fonts / filename).resolve(strict=True)
            rules.append(f'@font-face {{ font-family: "{family}"; font-weight: {weight}; '
                         f'src: url("{path.as_uri()}"); }}')
        supplements = [
            ("Reading Latin", "NotoSans-Regular.ttf"),
            ("Reading Han B", "HanaMinB.otf"),
            ("Reading Han C", "HanaMinC.otf"),
        ]
        for family, filename in supplements:
            path = (fonts / filename).resolve()
            if path.is_file():
                rules.append(f'@font-face {{ font-family: "{family}"; src: url("{path.as_uri()}"); }}')
    styles.append(CSS(string="\n".join(rules), font_config=font_config))
    output.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(template)).write_pdf(
        str(output), stylesheets=styles, font_config=font_config, pdf_variant="pdf/a-2u")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--fonts", type=Path)
    parser.add_argument("--catalog-link", default='', help='HTML 中返回总目的相对路径')
    args = parser.parse_args()
    content = read_markdown(args.markdown.read_text(encoding="utf-8"))
    if args.out.suffix.lower() == '.pdf':
        render(content, args.out, args.template.resolve(), args.fonts)
    elif args.out.suffix.lower() == '.html':
        render_browser(content, args.out, args.template.resolve(), args.fonts, catalog_href=args.catalog_link)
    else:
        parser.error('输出扩展名须为 .pdf 或 .html')


if __name__ == "__main__":
    main()
