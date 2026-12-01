# 古论入袖

中国思想性古文手机读本。全套 787 册，每册有分页 PDF 和连续阅读 HTML。两版均按「原文 → 词句注释 → 现代汉语翻译」编排，附校读说明和原典链接。

| 读法 | 入口 |
| --- | --- |
| **分页读** | 92 × 200 mm 竖版 PDF，有可点目录、逐节书签和页码。[按主题选篇](目录/README.md) · [下载全部 PDF](https://github.com/SiyiHuang/sleeve-scrolls/releases/download/2026-11-30-dual/sleeve-scrolls-paged-pdf.zip) |
| **连续下滑** | 浏览器内连续阅读，每册有可跳转目录。[打开在线连读总目](https://siyihuang.github.io/sleeve-scrolls/) · [下载全部 HTML](https://github.com/SiyiHuang/sleeve-scrolls/releases/download/2026-11-30-dual/sleeve-scrolls-continuous-html.zip) |

在 iPhone 上连续阅读时，建议用 Safari 打开在线连读总目。下载合集后，可在「文件」App 解压。分页版可直接打开单册 PDF。连续版可用支持本地 HTML 的浏览器打开 `index.html`，或直接打开 `连读/` 下的单册 HTML。「文件」App 的预览能否在文件间跳转取决于所用阅读器。网页里的原典链接需要联网。

## 项目文件

| 路径 | 用途 |
| --- | --- |
| `总目.md` | 按阅读指南次序列出两种读本和对应源稿，保留异题、组篇和整书条目说明。 |
| `目录/` | 分主题列出两种读本和源稿，便于在 GitHub 浏览和逐册下载。 |
| `卷册/` | 分页 PDF。表内篇目的文件编号对应指南行号。 |
| `index.html`、`连读/` | 连读总目和逐册 HTML，可整篇下滑，支持篇内跳转。 |
| `源稿/` | 每册一份 Markdown，包含重排所需的原文、注释、译文及文献。 |
| `版本说明.md` | 说明题名差异、残文和长篇的收录依据。 |
| `排版/` | 由 Markdown 生成两种读本，并重建篇目总目。 |
| `字体许可.txt` | 记录连读版嵌入的生僻字字体子集及许可。 |

## 重排

用 Python 3 和 Jinja2 渲染模板。生成 PDF 还需要 WeasyPrint 及其系统依赖，以及 Noto Sans CJK SC 和 Noto Serif CJK SC。依赖版本范围见模板的 `requirements.txt`。运行时，双版模板默认从项目同级的「古文iPhone阅读版模板」读取，也可用 `--template` 指定。

生成分页版或连续版时，以 `--out` 的文件扩展名选择输出格式。下例从项目目录运行，`--fonts` 指向工作区中的字体目录。生成 HTML 时，如需嵌入扩展汉字字形，另安装 `fonttools[woff]`。

```bash
python 排版/重排.py "源稿/01-唐宋诸家/0220-苏辙·冯道.md" \
  --out "冯道.pdf" --fonts "../work/fonts"
python 排版/重排.py "源稿/01-唐宋诸家/0220-苏辙·冯道.md" \
  --out "连读/01-唐宋诸家/0220-苏辙·冯道.html" --fonts "../work/fonts" \
  --catalog-link "../../index.html"
```

带梵语转写或带声调读音的卷册另用 Noto Sans 显示拉丁字母。安装该字体，或将 `NotoSans-Regular.ttf` 放在 `--fonts` 所指的目录中。[Noto Sans 及 OFL 许可](https://github.com/notofonts/latin-greek-cyrillic)

罕见异体字使用花园明朝 B、C 补齐。可在本机安装 Hanazono Mincho B、C，或将 `HanaMinB.otf`、`HanaMinC.otf` 放在同一字体目录。[花园明朝 AFDKO 版与 GlyphWiki 许可](https://github.com/cjkvi/HanaMinAFDKO#licence)

更新卷册后，可用 PyMuPDF 从分页 PDF 读取实际页数，同步更新 Markdown 总目和 HTML 总目。

```bash
python 排版/编目.py --index 总目.md --pdf-root 卷册 \
  --out-md 总目.md --out-html index.html --topic-index 目录
```

## 文献与再使用

各册保留古文作者、所用版本和可访问的来源，原作文字属于公有领域。沿用维基文库录文涉及的编辑内容及其改编，适用时依 CC BY-SA 4.0 提供，贡献者见各页历史。其他来源的古籍图像、现代注释、译文及整理文字按来源各自的权利说明处理。两种读本和 Markdown 中的注释与今译由本项目新编。

- [维基媒体基金会使用条款](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use)
- [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans)
- [Noto CJK 字体及 OFL 许可](https://github.com/notofonts/noto-cjk)
