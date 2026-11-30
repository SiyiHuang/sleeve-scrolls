# 古论入袖

中国思想性古文手机读本。每册按「原文 → 词句注释 → 现代汉语翻译」编排，末附校读说明与原典链接。页面为 92 × 200 mm，适合 iPhone 竖屏按页阅读。

[篇目总目](总目.md)按阅读指南的次序列出文章及其源稿。指南指定的篇、组篇和选段均按给定范围收录，整本书的推荐列在总目末尾。PDF 内的目录和书签可跳到各节，文献链接可打开底本或对校材料。

| 目录 | 用途 |
| --- | --- |
| `卷册/` | 手机阅读版 PDF。按指南的五大部分排列。表内篇目的文件编号对应指南行号。 |
| `源稿/` | 每册一份 Markdown，包含排版所需的全部内容。标题下是作者、时代等信息，正文按分节保存原文、注释和译文。 |
| [下载 PDF 合集](https://github.com/SiyiHuang/sleeve-scrolls/releases/latest) | 一次下载全部 PDF，在 iPhone「文件」App 中解压。本地副本在 `下载/`。 |
| `版本说明.md` | 说明指南题名与原典异名，记录残文及长篇的收录依据。 |
| `排版/` | Markdown 到模板 PDF 的重排工具。修改源稿后可重新生成同版式 PDF。 |

## 重排

运行需要 Python 3、Jinja2、WeasyPrint 及其系统依赖，以及模板规定的 Noto Sans CJK SC 和 Noto Serif CJK SC。依赖版本范围见本地原模板的 `requirements.txt`。也可以用其他排版工具直接读取 Markdown。

带梵语转写或带声调读音的卷册另用 Noto Sans 显示拉丁字母。安装该字体，或将 `NotoSans-Regular.ttf` 放在 `--fonts` 所指的目录中。[Noto Sans 及 OFL 许可](https://github.com/notofonts/latin-greek-cyrillic)

罕见异体字使用花园明朝 B、C 补齐。可安装 Hanazono Mincho B、C，或将 `HanaMinB.otf`、`HanaMinC.otf` 放在同一字体目录。[花园明朝 AFDKO 版与 GlyphWiki 许可](https://github.com/cjkvi/HanaMinAFDKO#licence)

从本地工作区运行，传入要重排的源稿和输出路径。模板默认从项目同级的「古文iPhone阅读版模板」读取，也可用 `--template` 指定。字体未安装到系统时，用 `--fonts` 指向准备好的 Noto CJK 字体目录。

```bash
python "古论入袖/排版/重排.py" "古论入袖/源稿/01-唐宋诸家/0220-苏辙·冯道.md" \
  --out "冯道.pdf" --fonts "work/fonts"
```

## 文献与再使用

各册保留古文作者、所用版本和可访问的来源，原作文字属于公有领域。沿用维基文库录文涉及的编辑内容及其改编，适用时依 CC BY-SA 4.0 提供，贡献者见各页历史。其他来源的古籍图像、现代注释、译文及整理文字按来源各自的权利说明处理。PDF 和 Markdown 中的注释与今译由本项目新编。

- [维基媒体基金会使用条款](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use)
- [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans)
- [Noto CJK 字体及 OFL 许可](https://github.com/notofonts/noto-cjk)
