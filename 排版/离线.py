#!/usr/bin/env python3
"""将按主题编排的 Markdown 源稿制作成 Apple Books 可导入的 EPUB。"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import quote, unquote
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from fontTools import subset
from fontTools.ttLib import TTFont

from 编目 import parse_row
from 重排 import font_codepoints, read_markdown

XHTML = 'http://www.w3.org/1999/xhtml'
EPUB = 'http://www.idpf.org/2007/ops'
RARE_HAN = re.compile(r'[\u3400-\u4dbf\U00020000-\U000323af]')
FONT_FILES = ('NotoSansCJKsc-Regular.otf', 'HanaMinB.otf', 'HanaMinC.otf')
CSS = """
body { line-height: 1.75; overflow-wrap: break-word; }
h1, h2, h3 { line-height: 1.4; }
h1 { font-size: 1.6em; margin: 1.15em 0 .4em; }
h2 { font-size: 1.3em; margin: 1.55em 0 .5em; }
h3 { font-size: 1em; margin: .85em 0 .3em; }
p { margin: 0 0 .65em; }
.original { font-family: serif; }
.notes { border-inline-start: 1px solid currentColor; padding-inline-start: .7em; }
.notes p { font-size: .9em; }
.note-number { font-variant-numeric: tabular-nums; }
a { color: inherit; text-decoration: underline; }
li { margin-block: .25em; }
.rare { font-weight: normal; }
"""


def xhtml(title: str, body: str) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<html xmlns="{XHTML}" xmlns:epub="{EPUB}" xml:lang="zh-CN" lang="zh-CN">'
            f'<head><title>{escape(title)}</title><link rel="stylesheet" href="reading.css"/></head>'
            f'<body>{body}</body></html>')


def text(value: str) -> str:
    return RARE_HAN.sub(lambda match: f'<span class="rare u{ord(match[0]):X}">{match[0]}</span>',
                       escape(value))


def paragraphs(value: str) -> str:
    return ''.join(f'<p>{text(part)}</p>' for part in re.split(r'\n\s*\n', value))


def article(data: dict) -> tuple[str, list[tuple[str, str]]]:
    title = data['title']
    toc = []
    sections = [
        f'<header><h1 id="article">{text(title)}</h1>'
        f'<p>{text(data["dynasty"])} · {text(data["author"])}</p>'
    ]
    if data.get('subtitle'):
        sections.append(f'<p>{text(data["subtitle"])}</p>')
    if data['is_excerpt']:
        sections.append('<p>收录范围　残文</p>')
    sections.append(f'</header><section><h2>阅读导语</h2>{paragraphs(data["intro"])}</section>')
    note_number = 0
    for number, record in enumerate(data['sections'], 1):
        anchor = f'section-{number:03}'
        toc.append((anchor, record['title']))
        sections.append(
            f'<section id="{anchor}"><h2>{text(record["title"])}</h2><h3>原文</h3>'
            f'<div class="original">{paragraphs(record["original"])}</div>'
        )
        if record['notes']:
            sections.append('<h3>词句注释</h3><div class="notes">')
            for note in record['notes']:
                note_number += 1
                sections.append(f'<p><span class="note-number">{note_number:02}　</span>'
                                f'<strong>{text(note["term"])}</strong>　{text(note["explanation"])}</p>')
            sections.append('</div>')
        sections.append(f'<h3>现代汉语翻译</h3><div class="translation">'
                        f'{paragraphs(record["translation"])}</div></section>')
    toc.append(('sources', '校读说明与文献'))
    sections.append('<section id="sources"><h2>校读说明与文献</h2><h3>文字校读说明</h3>')
    sections.append(paragraphs(data['editor_notes']))
    sections.append('<h3>参考原典与查阅链接</h3><ol>')
    for reference in data['references']:
        detail = f'：{text(reference["detail"])}' if reference['detail'] else ''
        sections.append(f'<li><a href="{escape(reference["url"])}">{text(reference["title"])}</a>{detail}</li>')
    sections.append('</ol>')
    date = f'编订于 {text(data["date_label"])}。' if data.get('date_label') else ''
    sections.append(f'<p>分节标题为编者所加。{date}</p></section>')
    return xhtml(title, ''.join(sections)), toc


def prepare_fonts(archive: ZipFile, glyphs: set[int], fonts: Path) -> tuple[str, str]:
    rules = []
    items = []
    for index, filename in enumerate(FONT_FILES, 1):
        if not glyphs:
            break
        path = fonts / filename
        selected = glyphs & font_codepoints(path)
        if not selected:
            continue
        name = f'SleeveScrollsHan{index}'
        options = subset.Options()
        options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        options.hinting = False
        with TTFont(path, recalcTimestamp=False) as font:
            builder = subset.Subsetter(options=options)
            builder.populate(unicodes=sorted(selected))
            builder.subset(font)
            for record in font['name'].names:
                if record.nameID in (1, 3, 4, 6):
                    record.string = name
            if 'CFF ' in font:
                cff = font['CFF '].cff
                cff.fontNames[0] = name
                cff[0].FamilyName = name
                cff[0].FullName = name
            buffer = BytesIO()
            font.save(buffer)
        href = f'han-{index}.otf'
        archive.writestr(f'EPUB/{href}', buffer.getvalue())
        items.append(f'<item id="font{index}" href="{href}" media-type="font/otf"/>')
        rules.append(f'@font-face {{ font-family: {name}; src: url("{href}"); }}')
        selectors = ', '.join(f'.u{char:X}' for char in sorted(selected))
        rules.append(f'{selectors} {{ font-family: {name}, serif; }}')
        glyphs -= selected
    if glyphs:
        raise ValueError(f'缺少扩展汉字字形：{"".join(map(chr, sorted(glyphs)))}')
    return ''.join(items), '\n'.join(rules)


def build(title: str, identifier: str, records: list[Path], output: Path, fonts: Path,
          license_text: str, timestamp: str) -> None:
    temporary = output.with_suffix('.epub.tmp')
    manifest = []
    spine = []
    links = []
    glyphs = set()
    with ZipFile(temporary, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('mimetype', 'application/epub+zip', compress_type=ZIP_STORED)
        archive.writestr('META-INF/container.xml',
                         '<?xml version="1.0" encoding="UTF-8"?>'
                         '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">'
                         '<rootfiles><rootfile full-path="EPUB/package.opf" '
                         'media-type="application/oebps-package+xml"/></rootfiles></container>')
        for number, source in enumerate(records, 1):
            entry = f'entry-{number:03}'
            href = f'{entry}.xhtml'
            data = read_markdown(source.read_text(encoding='utf-8'))
            document, anchors = article(data)
            archive.writestr(f'EPUB/{href}', document)
            manifest.append(f'<item id="{entry}" href="{href}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="{entry}"/>')
            children = ''.join(f'<li><a href="{href}#{anchor}">{text(label)}</a></li>'
                               for anchor, label in anchors)
            author = data['author']
            label = data['title'] + f' · {author}'
            links.append(f'<li><a href="{href}#article">{text(label)}</a><ol>{children}</ol></li>')
            glyphs.update(ord(match[0]) for match in RARE_HAN.finditer(document + label))

        font_items, font_css = prepare_fonts(archive, glyphs, fonts)
        archive.writestr('EPUB/reading.css', CSS + font_css)
        archive.writestr('EPUB/contents.xhtml', xhtml(
            title, '<nav epub:type="toc" id="toc"><h1>目录</h1><ol>' + ''.join(links) + '</ol></nav>'))
        archive.writestr('EPUB/about.xhtml', xhtml(
            title, f'<h1>{text(title)}</h1><p>全卷 {len(records)} 篇。</p>'
            '<p>每篇依次编排原文、词句注释和现代汉语翻译，附校读说明与原典链接。</p>'
            '<p>用阅读菜单里的「目录」按篇目或段落跳转。</p>'
            '<p>在 Apple Books 的「主题与设置」选择「滚动」，即可纵向连读。</p>'
            '<p><a href="https://github.com/SiyiHuang/sleeve-scrolls">古论入袖公开仓库</a></p>'))
        if font_items:
            archive.writestr('META-INF/font-licenses.txt', license_text)
        archive.writestr('EPUB/package.opf', f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="pub-id" version="3.0"
         prefix="ibooks: http://vocabulary.itunes.apple.com/rdf/ibooks/vocabulary-extensions-1.0/">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="pub-id">{escape(identifier)}</dc:identifier>
    <dc:title>{escape(title)}</dc:title>
    <dc:language>zh-CN</dc:language>
    <dc:creator>古论入袖编者</dc:creator>
    <meta property="dcterms:modified">{timestamp}</meta>
    <meta property="rendition:layout">reflowable</meta>
    <meta property="rendition:flow">scrolled-continuous</meta>
    <meta property="ibooks:scroll-axis">vertical</meta>
    <meta property="ibooks:specified-fonts">true</meta>
  </metadata>
  <manifest>
    <item id="toc" href="contents.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="about" href="about.xhtml" media-type="application/xhtml+xml"/>
    <item id="css" href="reading.css" media-type="text/css"/>
    {font_items}
    {''.join(manifest)}
  </manifest>
  <spine page-progression-direction="ltr"><itemref idref="about"/>{''.join(spine)}</spine>
</package>""")
    temporary.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--fonts', required=True, type=Path)
    parser.add_argument('--font-license', required=True, type=Path)
    parser.add_argument('--volume', action='append', help='仅生成指定编号的册，可多次指定')
    parser.add_argument('--edition', help='新版的包标识和书名附注，如「墨学增订」')
    args = parser.parse_args()
    volumes = defaultdict(list)
    seen = set()
    for line in args.index.read_text(encoding='utf-8').splitlines():
        entry = parse_row(line)
        if entry:
            relative = Path(unquote(entry.source))
            if relative not in seen:
                seen.add(relative)
                volumes[relative.parent.name].append(args.index.parent / relative)
    sources = {path.relative_to(args.index.parent) for path in (args.index.parent / '源稿').rglob('*.md')}
    if seen != sources or not sources:
        parser.error('总目和源稿目录的篇目需要逐一对应')
    selected = set(args.volume or ())
    if selected.difference(group.partition('-')[0] for group in volumes):
        parser.error('分册编号不在总目中')
    args.out.mkdir(parents=True, exist_ok=True)
    license_text = args.font_license.read_text(encoding='utf-8')
    modified = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for group, records in sorted(volumes.items()):
        number, name = group.split('-', 1)
        if selected and number not in selected:
            continue
        target = args.out / f'sleeve-scrolls-{number}.epub'
        identifier = f'https://siyihuang.github.io/sleeve-scrolls/books/{number}'
        title = f'古论入袖 · {name}'
        if args.edition:
            identifier += '/editions/' + quote(args.edition, safe='')
            title += f'（{args.edition}）'
        build(title, identifier, records, target, args.fonts, license_text, modified)
        print(f'{target.name}  {name}  {len(records)} 篇  {target.stat().st_size:,} bytes')


if __name__ == '__main__':
    main()
