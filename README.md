# 《亚里士多德全集》中文译注本

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

*Ἀριστοτέλους Ἅπαντα · Aristotelis Opera · Corpus Aristotelicum*

**[下载十卷合订本 PDF](https://raw.githubusercontent.com/wcz233/Aristotle_Opera_Omnia_CN/main/book/Aristotle_Complete_Works_PublicDomain.pdf)**（3,045 页，20.4 MiB）　·　[查看合订本文件](./book/Aristotle_Complete_Works_PublicDomain.pdf)　·　[编纂与校订路线](./ROADMAP.md)

本书按贝克尔版的顺序编为十卷，收录正编 46 篇、《雅典政制》、罗斯第三版《残篇》及古代注疏选译。合订本卷首另收[编纂凡例](./book/public_chapters/frontmatter/preface_editorial.tex)、第欧根尼·拉尔修《亚里士多德传》和[术语总表](./book/public_chapters/frontmatter/terminology_table.tex)。

## 分卷阅读

点击卷名打开单卷 PDF。查对跨卷引文时请使用合订本，第十卷单行本中指向第六卷、第九卷和卷首传记的引文保留文字，无法在单卷内跳转。

| 卷次 | 分卷 PDF | 页数 | 编译入口 |
| --- | --- | ---: | --- |
| 一 | [工具论（逻辑学六篇）](./book/Aristotle_Vol01_Organon_PublicDomain.pdf) | 346 | [main_vol01.tex](./book/main_vol01.tex) |
| 二 | [自然哲学与宇宙论](./book/Aristotle_Vol02_Physics_PublicDomain.pdf) | 375 | [main_vol02.tex](./book/main_vol02.tex) |
| 三 | [灵魂与自然小论](./book/Aristotle_Vol03_DeAnima_PublicDomain.pdf) | 149 | [main_vol03.tex](./book/main_vol03.tex) |
| 四 | [动物志](./book/Aristotle_Vol04_HistoriaAnimalium_PublicDomain.pdf) | 240 | [main_vol04.tex](./book/main_vol04.tex) |
| 五 | [动物生理与生殖](./book/Aristotle_Vol05_Biology_PublicDomain.pdf) | 244 | [main_vol05.tex](./book/main_vol05.tex) |
| 六 | [自然与力学小品及《问题集》](./book/Aristotle_Vol06_Opuscula_Problemata_PublicDomain.pdf) | 395 | [main_vol06.tex](./book/main_vol06.tex) |
| 七 | [形而上学与埃利亚学派辨难](./book/Aristotle_Vol07_Metaphysics_PublicDomain.pdf) | 245 | [main_vol07.tex](./book/main_vol07.tex) |
| 八 | [伦理学四篇](./book/Aristotle_Vol08_Ethics_PublicDomain.pdf) | 283 | [main_vol08.tex](./book/main_vol08.tex) |
| 九 | [政治、家政、修辞与诗学](./book/Aristotle_Vol09_Politics_Poetics_PublicDomain.pdf) | 396 | [main_vol09.tex](./book/main_vol09.tex) |
| 十 | [雅典政制、残篇与古代注疏精选](./book/Aristotle_Vol10_AthPol_Fragments_PublicDomain.pdf) | 363 | [main_vol10.tex](./book/main_vol10.tex) |

如需一次下载全部 PDF 和源码，可运行以下命令。合订本和十个分卷均保存在 `Aristotle_Opera_Omnia_CN/book/` 目录中。

```shell
git clone --depth 1 https://github.com/wcz233/Aristotle_Opera_Omnia_CN.git
```

## 底本和译注

本项目以普鲁士皇家科学院贝克尔版（Immanuel Bekker，1831–1870）为主要底本，参校历史校勘本与《古代希腊语亚里士多德评注集成》（CAG）。译文直接依据古希腊语和拉丁语原典，不参阅既有中文译本。正文边注保留贝克尔页栏行号，方便与原典对读。

公开仓库收录中文译注、排版源码、TikZ 插图、结构化数据和成书 PDF。原典档案、现代西文比勘资料、个人研读补编与编译缓存仅保存在本地。

## 源码与编译

- [正文与卷首](./book/public_chapters/)按卷、篇和翻译单元组织。[合订本入口](./book/main_public_domain.tex)给出完整编次。
- [排版宏](./book/macros/)控制字体、边注与跨篇互引。[TikZ 插图](./book/figures/)涵盖逻辑、物理、生物、力学与伦理学。
- [数据表](./book/data/)收录术语、专名、物种和跨篇引用。[编校脚本](./book/scripts/)用于语料切分、生成入口和审计。脚本中的 `ROOT` 指向编者本机目录，使用前请核对路径。部分功能还依赖本地原典档案与分块清单。编译现有书稿无需运行这些脚本。

在 Windows 上安装含 CTeX 和 TikZ 的 TeX Live，并准备宋体、黑体、楷体、仿宋、Libertinus Serif 和 Gentium Plus。字体设置见 [ariststyle.tex](./book/macros/ariststyle.tex)。

在仓库根目录打开 PowerShell。首次编译合订本时，运行三轮 XeLaTeX，使目录、页码和交叉引用稳定。

```powershell
Set-Location book
New-Item -ItemType Directory -Force -Path tmp_build | Out-Null
$entry = 'main_public_domain.tex'
foreach ($pass in 1..3) {
    xelatex -interaction=nonstopmode -halt-on-error -output-directory=tmp_build $entry
    if ($LASTEXITCODE -ne 0) { throw "第 $pass 轮编译失败，请检查 tmp_build 中的日志。" }
}
```

合订本输出到 `book/tmp_build/main_public_domain.pdf`。编译单卷时，将 `$entry` 设为表中对应的入口文件名，例如 `main_vol01.tex`。

## 许可证

本仓库中的中文译注、LaTeX 源码、TikZ 插图、数据表和脚本等原创内容采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）。历史原典底本仍属公有领域。
