#!/usr/bin/env python3
"""
book/scripts/build_vol_drivers.py
根据 corpus_meta.json 与 manifest.json 自动生成：
1. 每篇著作的聚合文件 book/public_chapters/<vol>/<work_id>.tex（含 \\aristwork、\\workintrobox 及全部 chunk_NNN.tex）；
2. 十卷独立编译驱动 book/main_vol01.tex .. book/main_vol10.tex；
3. 全集主驱动 book/main_public_domain.tex、book/main_complete_personal.tex 与 book/main_private_supplement.tex。
"""
import json, os, glob

ROOT = r"D:\NT\Philosophy\Aristotle\book"
META_PATH = os.path.join(ROOT, "data", "corpus_meta.json")
MANIFEST_PATH = os.path.join(ROOT, "tmp_build", "chunks", "manifest.json")

WORK_INTROS = {
    "Cat": "本篇主要依据 1831 年普鲁士皇家科学院贝克尔标准批判版（Bekker Vol. I, 1a1--15b33）直译，参校 Waitz（1844）《工具论》校注与波菲利、阿蒙尼乌斯、菲洛波诺斯、辛普利丘古代希腊注疏（CAG）。",
    "Int": "本篇主要依据贝克尔标准版（16a1--24b9）直译，参校 Waitz（1844）及阿蒙尼乌斯《〈解释篇〉注》（CAG IV.5）。",
    "APr": "本篇主要依据贝克尔标准版（24a10--70b38）直译，严格保留亚里士多德原典“A 属于所有/某些 B”的谓述方向，参校 Waitz（1844）与亚历山大、菲洛波诺斯古注（CAG）。",
    "APo": "本篇主要依据贝克尔标准版（71a1--100b17）直译，参校 Waitz（1844）与菲洛波诺斯、塞米斯提乌斯古注（CAG）。",
    "Top": "本篇主要依据贝克尔标准版（100a18--164b19）直译，参校 Waitz（1846）与亚历山大《〈论题篇〉注》（CAG II.2）。",
    "SE": "本篇主要依据贝克尔标准版（164a20--184b8）直译，参校 Waitz（1846）与伪亚历山大古注（CAG II.3）。",
    "Phys": "本篇主要依据贝克尔标准版（184a10--267b26）直译，逐章回核 1831 年贝克尔底本，参校辛普利丘（CAG IX--X）与菲洛波诺斯（CAG XVI--XVII）古注；卷七末尾附存贝克尔所录另一古代传本（\\textit{textus alter}）全译。",
    "Cael": "本篇主要依据贝克尔标准版（268a1--313b23）与 Prantl（1881）Teubner 公有校本直译，参校辛普利丘《〈论天〉注》（CAG VII）。",
    "GC": "本篇主要依据贝克尔标准版（314a1--338b19）与 Prantl（1881）Teubner 公有校本直译，参校菲洛波诺斯《〈论生灭〉注》（CAG XIV.2）。",
    "Meteor": "本篇主要依据贝克尔标准版（338a20--390b22）与 Fobes（1919）公有校本直译，参校亚历山大（CAG III.2）与奥林匹奥多罗斯古注。",
    "DeMundo": "本篇是传统归于亚里士多德名下的后期逍遥学派宇宙论短论（391a1--401b29，标注 **），主要依据贝克尔标准版直译。",
    "DeAn": "本篇主要依据贝克尔标准版（402a1--435b25）直译，参校 Hicks（1907）希英大注本及菲洛波诺斯（CAG XV）、塞米斯提乌斯古注；卷二末附抄本 E 异本对校全译。",
    "Met": "本篇主要依据贝克尔标准版（980a21--1093b29）与 Bonitz（1848--1849）两卷校注直译，严格保留传统 14 卷双标号（卷一 \\grk{Α}、卷二 \\grk{α}、卷三 \\grk{Β} 至卷十四 \\grk{Ν}），参校 Schwegler（1847--1848）及亚历山大（CAG I）、叙利亚诺斯、阿斯克勒庇俄斯古注。",
    "EN": "本篇主要依据贝克尔标准版（1094a1--1181b23）与 Bywater（1894）OCT 批判本直译，参校 Grant（1885）、Stewart（1892）与欧斯特拉提乌斯/米海尔古注（CAG XX）。",
    "EE": "本篇主要依据贝克尔标准版（1214a1--1249b25）与苏泽米尔（Susemihl，1884）Teubner 本直译。依传世手稿通例，本篇卷四至卷六与《尼各马可伦理学》卷五至卷七（1129a--1154b）逐字重合，称为“共同卷”，本版在对应卷次设双向交叉锚点并附异文提要，不重复排印。",
    "Pol": "本篇主要依据贝克尔标准版（1252a1--1342b34）直译，严守贝克尔传统八卷序（I--VIII），参校 Newman（1887--1902）四卷大注与苏泽米尔（Susemihl，1879）希德对照本。",
    "Oec": "本篇是传统归于亚里士多德名下的逍遥学派家政论集（1343a1--1353b27，标注 **）。卷一、卷二主要依据贝克尔希腊文标准版直译；卷三希腊原文已散佚，本版直接立足贝克尔卷三（Bekker Vol. III）所收中世纪拉丁孤本直译。",
    "Rhet": "本篇主要依据贝克尔标准版（1354a1--1420a8）直译，参校 Cope--Sandys（1877）三卷评注与无名氏古代希腊注疏（CAG XXI.2）。",
    "Poet": "本篇主要依据贝克尔标准版（1447a8--1462b19）直译，参校 Bywater（1909）希英评注、苏泽米尔（Susemihl，1874）希德本及 10 世纪阿拉伯语传本关键见证。",
    "AthPol": "本篇主要依据 1891 年大英博物馆第 131 号纸草出土后凯尼恩（Kenyon，1891/1903/1920）与 Sandys（1893）全球公有批判本直译，严格保留莱顿校勘括号体系（\\leidenlacuna{...} 拟补、\\leidenadd{...} 校补、\\leidendel{...} 括删）。",
}

VOL_CN = {1:"一",2:"二",3:"三",4:"四",5:"五",6:"六",7:"七",8:"八",9:"九",10:"十"}

# Optional figure hooks appended after specific works/chunks when ready
WORK_FIG_HOOKS = {
    "Cat": [("chunk_001.tex", "\\figCatOntoSquare")],
    "Int": [("chunk_003.tex", "\\figIntSquare")],
    "APr": [("chunk_002.tex", "\\figAPrThreeFigures")],
    "Phys": [("chunk_044.tex", "\\figPhysZenoStadium")],
    "Cael": [("chunk_002.tex", "\\figCaelCosmos")],
    "Meteor": [("chunk_016.tex", "\\figMeteorWindRose"), ("chunk_024.tex", "\\figMeteorRainbow")],
    "PA": [("chunk_015.tex", "\\figPAHeartVessels")],
    "MA": [("chunk_001.tex", "\\figMAJointFulcrum")],
    "IA": [("chunk_005.tex", "\\figIADiagonalGait")],
    "Mech": [
        ("chunk_001.tex", "\\figMechCircleLever\n\\figMechParallelogram"),
        ("chunk_002.tex", "\\figMechLever"),
        ("chunk_005.tex", "\\figMechWheelParadox"),
    ],
    "LI": [("chunk_002.tex", "\\figLIReductio")],
    "EN": [("chunk_024.tex", "\\figENJustice")],
}


def build_all():
    meta = json.load(open(META_PATH, encoding="utf-8"))
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))

    # Group chunks by work_id
    by_work = {}
    for ch in manifest:
        by_work.setdefault(ch["work_id"], []).append(ch)
    for k in by_work:
        by_work[k].sort(key=lambda x: x["chunk_index"])

    for vol in meta["volumes"]:
        vnum = vol["vol"]
        vdir = vol["dir"]
        vpub = os.path.join(ROOT, "public_chapters", vdir)
        os.makedirs(vpub, exist_ok=True)

        work_inputs = []
        for w in vol["works"]:
            wid = w["id"]
            if wid in ("Frag", "CAG"):
                continue  # Handled in vol10 special builder
            wfile = os.path.join(vpub, f"{wid.lower()}.tex")
            chunks = by_work.get(wid, [])
            intro = WORK_INTROS.get(
                wid,
                f"本篇主要依据 1831 年普鲁士皇家科学院贝克尔标准批判版（{w['bekker']}）及 1923 年前全球公有领域权威校勘本直接从古希腊原典独立直译，采用现代学术书面汉语。"
            )
            lines = [
                f"% Auto-assembled work wrapper: {wid} ({w['zh']})",
                f"\\aristwork{{{wid}}}{{{w['zh']}}}{{{w['grc']}}}{{{w['la']}}}{{{w['bekker']}}}{{{w['auth']}}}",
                f"\\workintrobox{{{intro}}}",
                "",
            ]
            fig_map = dict(WORK_FIG_HOOKS.get(wid, []))
            for ch in chunks:
                rel_tex = os.path.relpath(ch["out_tex_path"], ROOT).replace("\\", "/")
                if os.path.exists(ch["out_tex_path"]):
                    lines.append(f"\\input{{{rel_tex}}}")
                    fname = os.path.basename(rel_tex)
                    if fname in fig_map:
                        lines.append(fig_map[fname])
                    # Insert EE common books (IV-VI) cross-anchor right between Book III (chunk_015) and Book VII (chunk_016)
                    if wid == "EE" and fname == "chunk_015.tex":
                        ee_common = os.path.join(vpub, "ee_common_books_anchor.tex")
                        if os.path.exists(ee_common):
                            lines.append(f"\\input{{public_chapters/{vdir}/ee_common_books_anchor.tex}}")
                else:
                    lines.append(f"% [PENDING] \\input{{{rel_tex}}}")

            # Special alt text appendix (Phys_alt, DeAn_alt)
            alt_id = f"{wid}_alt"
            if alt_id in by_work:
                lines.append("")
                lines.append(f"\\aristbook{{{wid}.alt}}{{附：异传本对校译文}}{{}}")
                for ch in by_work[alt_id]:
                    rel_tex = os.path.relpath(ch["out_tex_path"], ROOT).replace("\\", "/")
                    if os.path.exists(ch["out_tex_path"]):
                        lines.append(f"\\input{{{rel_tex}}}")

            # Special Oeconomica Book III Latin
            if wid == "Oec":
                oec3 = os.path.join(vpub, "oec_book3_latin.tex")
                if os.path.exists(oec3):
                    lines.append(f"\\input{{public_chapters/{vdir}/oec_book3_latin.tex}}")

            with open(wfile, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            work_inputs.append(f"\\input{{public_chapters/{vdir}/{wid.lower()}.tex}}")

        # Special additions for Vol 10 (Fragments + CAG + Cross-edition index)
        if vnum == 10:
            for extra in ["frag_rose3.tex", "cag_selections.tex", "appendix_bekker_index.tex"]:
                ep = os.path.join(vpub, extra)
                if os.path.exists(ep):
                    work_inputs.append(f"\\input{{public_chapters/{vdir}/{extra}}}")

        # Build standalone volume driver book/main_volXX.tex
        vol_tex = os.path.join(ROOT, f"main_vol{vnum:02d}.tex")
        driver = f"""% !TEX program = xelatex
% =============================================================================
% book/main_vol{vnum:02d}.tex — 《亚里士多德全集》第{VOL_CN[vnum]}卷独立公有版编译驱动
% =============================================================================
\\PassOptionsToPackage{{no-math}}{{fontspec}}
\\documentclass[zihao=5, oneside, openany, a4paper, fontset=none]{{ctexbook}}

\\input{{macros/ariststyle.tex}}
\\input{{figures/figures_master.tex}}

\\showformalfalse
\\showbonitzfalse
\\showerratatrue

\\begin{{document}}

\\begin{{titlepage}}
  \\centering
  \\vspace*{{2.4cm}}
  {{\\heiti\\Huge\\bfseries\\color{{aristnavy}} 亚里士多德全集\\par}}
  \\vspace{{0.45cm}}
  {{\\Large\\grk{{Ἀριστοτέλους Ἅπαντα}} \\quad $\\cdot$ \\quad \\textit{{Corpus Aristotelicum}}\\par}}
  \\vspace{{0.9cm}}
  {{\\heiti\\LARGE\\color{{aristteal}} 第{VOL_CN[vnum]}卷：{vol['title_zh']}\\par}}
  \\vspace{{0.35cm}}
  {{\\large\\itshape Volume {vnum}: {vol['title_la']}\\par}}
  \\vspace{{1.8cm}}
  {{\\Large [古希腊]\\,斯塔吉拉的亚里士多德（Aristotle of Stagira）\\quad 著\\par}}
  \\vfill
  {{\\kaishu\\normalsize
    主要依据 1831--1870 年普鲁士皇家科学院贝克尔古希腊语标准批判版（Immanuel Bekker）直译\\\\
    并参考 19 世纪至 1923 年前全球公有领域权威校勘评注与古代希腊注疏（CAG 1882--1909）\\\\
    全面禁用既有中文译本，采用明晰、精确、严密的现代学术书面汉语\\par}}
  \\vspace{{0.9cm}}
  {{\\normalsize \\today\\par}}
\\end{{titlepage}}

\\frontmatter
\\tableofcontents

\\mainmatter
\\setcounter{{part}}{{{vnum - 1}}}
\\part{{{vol['title_zh']}}}
{chr(10).join(work_inputs)}

\\end{{document}}
"""
        with open(vol_tex, "w", encoding="utf-8") as f:
            f.write(driver)

    print("Generated all 10 standalone volume drivers and work wrappers successfully.")


if __name__ == "__main__":
    build_all()
