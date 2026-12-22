#!/usr/bin/env python3
r"""
book/scripts/verify_chunk.py
单块译文自动化质检门禁（对齐 D:\Project\translate 古希腊/拉丁译中校订手册与现代学术汉语标准）：
1. LaTeX 语法完整性（花括号、环境、未转义 #/_、零 Markdown 残符、零乱码字符、零裸露希腊字符）；
2. 反删节覆盖率审计（比对原典词数与纯正文汉字数，零占位/省略标记）；
3. 版权零污染纯度审计（零既有中译本污染、零现代版权西文参考泄露、零 \includegraphics）；
4. 现代文风与术语/专名一致性红线（零半文言生硬虚词、零统一专名异写、P2 翻译腔与高危文言搭配计数）；
5. GB/T 15834-2011 标点规范与 GB/T 15835-2011 数字规范。
"""
import json, os, re, sys

# 禁止混入 public_chapters 的既有中文译本及现代版权西文参考关键词
FORBIDDEN_PURITY = [
    (r"\\includegraphics", "P0 Forbidden \\includegraphics (must use original TikZ)"),
    (r"苗力田|吴寿彭|颜一|秦典华|徐开来|廖申白|罗念生|陈中梅|汪子嵩|李真|余纪元|崔延强|商务印书馆|中国人民大学出版社|上海人民出版社", "P0 Existing Chinese translation contamination"),
    (r"Barnes\s*1984|Revised Oxford|Rackham|Tredennick|Freese|Fyfe|CC BY-SA|perseus-grc2|Perseus Digital Library|privatenote", "P0 Copyrighted modern Western reference leakage"),
]

# 全书统一专名表禁用异写（P1 阻断，依据 book/data/proper_names_unified.csv）
UNIFIED_NAME_RULES = [
    (r"克塞诺芬(?!尼)", "P1 Non-standard name: use 色诺芬尼 (Ξενοφάνης) or 色诺芬 (Ξενοφῶν)"),
    (r"安德罗尼柯", "P1 Non-standard name: use 安德罗尼科斯"),
    (r"辛普里丘斯?", "P1 Non-standard name: use 辛普利丘"),
    (r"斐洛波努斯|菲洛波努斯", "P1 Non-standard name: use 菲洛波诺斯"),
    (r"阿莫尼乌斯|阿摩尼乌斯", "P1 Non-standard name: use 阿蒙尼乌斯"),
    (r"泰米斯提乌斯|忒米斯提乌斯", "P1 Non-standard name: use 塞米斯提乌斯"),
    (r"叙利亚努斯", "P1 Non-standard name: use 叙利亚诺斯"),
    (r"阿佛罗狄西亚|阿弗罗狄西亚", "P1 Non-standard name: use 阿芙罗狄西亚"),
    (r"塞奥弗拉斯托斯|忒奥弗拉斯托斯", "P1 Non-standard name: use 泰奥弗拉斯托斯"),
    (r"克塞诺克拉底", "P1 Non-standard name: use 色诺克拉底"),
    (r"斯佩西波斯|斯彪西波斯", "P1 Non-standard name: use 斯珀西波斯"),
    (r"爱利亚", "P1 Non-standard name: use 埃利亚"),
    (r"戈尔吉亚", "P1 Non-standard name: use 高尔吉亚"),
    (r"克利斯提尼", "P1 Non-standard name: use 克里斯提尼"),
    (r"拉刻代蒙|拉栖代蒙|拉栖代梦", "P1 Non-standard name: use 拉凯戴蒙"),
    (r"欧波亚", "P1 Non-standard name: use 优卑亚"),
    (r"克莱奥梅涅斯", "P1 Non-standard name: use 克莱奥美奈斯"),
    (r"埃庇墨尼得斯", "P1 Non-standard name: use 厄庇墨尼得斯"),
    (r"狄奥尼索斯", "P1 Non-standard name: use 狄俄尼索斯 (Dionysus)"),
    (r"狄俄尼修斯", "P1 Non-standard name: use 狄奥尼修斯 (Dionysius)"),
    (r"赫菲斯托斯", "P1 Non-standard name: use 赫淮斯托斯"),
    (r"狄奥根尼", "P1 Non-standard name: use 第欧根尼"),
    (r"赫拉克莱德斯", "P1 Non-standard name: use 赫拉克利德斯"),
    (r"亚里士托克塞诺斯", "P1 Non-standard name: use 阿里斯托克塞诺斯"),
    (r"斯特拉同", "P1 Non-standard name: use 斯特拉托"),
    (r"欧德谟斯|欧德谟伦理学", "P1 Non-standard name: use 欧德摩斯 / 欧德摩斯伦理学"),
    (r"卡利阿斯", "P1 Non-standard name: use 卡利亚斯"),
    (r"德墨忒尔", "P1 Non-standard name: use 得墨忒耳"),
    (r"阿那克西米尼", "P1 Non-standard name: use 阿那克西美尼"),
    (r"阿尔库塔斯", "P1 Non-standard name: use 阿基塔斯"),
    (r"埃帕米农达", "P1 Non-standard name: use 伊巴密浓达"),
    (r"卡利斯忒涅斯", "P1 Non-standard name: use 卡利斯提尼"),
    (r"赫耳弥阿斯", "P1 Non-standard name: use 赫尔米阿斯"),
    (r"哈尔基斯", "P1 Non-standard name: use 卡尔基斯"),
    (r"莱斯博斯", "P1 Non-standard name: use 莱斯沃斯"),
    (r"密提林", "P1 Non-standard name: use 米蒂利尼"),
    (r"阿耳戈斯", "P1 Non-standard name: use 阿尔戈斯"),
    (r"维奥蒂亚|彼奥提亚|玻俄提亚", "P1 Non-standard name: use 波奥提亚"),
    (r"伊奥尼亚", "P1 Non-standard name: use 爱奥尼亚"),
    (r"德尔菲", "P1 Non-standard name: use 德尔斐"),
    (r"奥尔甫斯", "P1 Non-standard name: use 俄耳甫斯"),
    (r"西蒙尼得斯", "P1 Non-standard name: use 西摩尼得斯"),
    (r"索弗隆", "P1 Non-standard name: use 索夫隆"),
    (r"斐洛克塞诺斯", "P1 Non-standard name: use 菲洛克塞诺斯"),
    (r"斐洛克拉底", "P1 Non-standard name: use 菲洛克拉底"),
    (r"亚历山大的斐洛|伪斐洛", "P1 Non-standard name: use 菲洛 / 伪菲洛"),
    (r"苏塞米尔", "P1 Non-standard name: use 苏泽米尔"),
    (r"肯尼恩", "P1 Non-standard name: use 凯尼恩"),
]

# 现代文风与国家出版标点/数字红线（对齐 D:\Project\translate 全部标准）
STYLE_RULES = [
    # P0 阻断级
    (r"`[^`\n]+`", "P0 Raw Markdown backticks in LaTeX"),
    (r"[\u0700-\u07ff\ufffd\u200b\ufeff]", "P0 Corrupted/unrenderable Unicode character"),
    (r"赋能|抓手|闭环|内卷|拉齐|破防|赛道|痛点|底层逻辑", "P0 Anachronistic buzzword"),
    (r"(?:减少|降低|下降|缩短|削减)[了]?[二两三四五六七八九十\d]+倍", "P0 Numerical logic contradiction (减少/降低 N 倍)"),
    # P1 现代文风与出版硬规范
    (r"故曰|盖因|盖以|所由然者|云尔|兹[设作述以]|乃[为是属因系]|实乃|实属|实即|遂[使令成以]|岂非|抑或|假若|倘若|既已|业已|便谓|亦复如是|吾友|吾人|尔等|之谓也|诚然如此|(?<=[，。；：？！—\n\}])是以|故而|然则|如是|如斯|若此|毋宁|凡所|之谓(?!述|词|项)|殊为|甚为|何以故|不啻|莫若|良由|良以|职是之故|由是观之|年方|负笈|享年|辞世", "P1 Semi-classical archaism (replace with crisp modern academic Chinese)"),
    (r"§§", "P1 Western double section sign §§ in Chinese prose (use 第 X--Y 节)"),
    (r"[ \t]+[，。；：？！、》）”’]", "P1 Stray whitespace before fullwidth Chinese punctuation"),
    (r"[《（“‘][ \t]+", "P1 Stray whitespace after opening fullwidth Chinese punctuation"),
    (r"（[^（）\n]*（[^（）\n]*）[^（）\n]*）", "P1 GB/T 15834: Nested round parentheses (use 〔...〕 inside （...） or restructure)"),
    (r"：\\(?:critnote|cagnote|transnote|erratanote)\{", "P1 Footnote mark dangling right after colon (move before colon or after clause)"),
    # P2 现代文风与标点数字精细提示
    (r"(?:公元前|公元)?[一二三四五六七八九十两]{1,3}世纪", "P2 GB/T 15835: Use Arabic numerals for centuries"),
    (r"》、《", "P2 GB/T 15834: No enumeration comma between adjacent book titles"),
    (r"”、\s*“", "P2 GB/T 15834: No enumeration comma between adjacent quoted phrases"),
    (r"……\s*等|\.\.\.\s*等", "P2 GB/T 15834: Do not combine ellipsis with 等"),
    (r"\\(?:critnote|cagnote|transnote|erratanote)\{(?:[^{}]|\{[^{}]*\})*\}\\(?:critnote|cagnote|transnote|erratanote)\{", "P2 Missing \\textsuperscript{,} between adjacent footnotes"),
    (r"(?<![A-Za-z0-9\\])[一二三四五六七八九]、[二三四五六七八九十][个名次年日月天人处条项种]", "P2 GB/T 15834: No enumeration comma in approximate numbers"),
    (r"一方面.{1,80}另一方面", "P2 ZH-03: Check mechanical μέν...δέ '一方面……另一方面……' translationese"),
    (r"(?:之物|之人|之事|之处|之故|之属|之徒|之辈|之流|皆为|皆是|皆有|皆属|皆非|颇为|颇具|悉数|亦然)", "P2 Semi-classical phrase candidate (prefer modern Chinese where natural)"),
]

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
GREEK_CHAR_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")


def strip_non_body(tex):
    """Strip comments, footnotes, philnote/cagbox boxes, and commands to count pure translated body CJK chars."""
    s = re.sub(r"(?<!\\)%.*", "", tex)
    s = re.sub(r"\\begin\{(?:philnote|cagbox|formalcomment)\}.*?\\end\{(?:philnote|cagbox|formalcomment)\}", "", s, flags=re.S)
    s = re.sub(r"\\(?:critnote|cagnote|transnote|erratanote|footnote)\{(?:[^{}]|\{[^{}]*\})*\}", "", s)
    s = re.sub(r"\\(?:grk|greek|lat|bekker|bekkertag|aristanchor|aristid|citearist|leanref|bonitzref|athsec|roseref)\{[^{}]*\}", "", s)
    s = re.sub(r"\\[A-Za-z]+", "", s)
    return s


def find_bare_greek(clean):
    """Detect bare Greek characters outside \\grk{}, \\greek{}, \\aristwork{} 3rd arg, or \\aristbook{} 2nd arg."""
    s = re.sub(r"\\(?:grk|greek)\{(?:[^{}]|\{[^{}]*\})*\}", "", clean)
    s = re.sub(r"\\aristwork\{(?:[^{}]|\{[^{}]*\})*\}\{(?:[^{}]|\{[^{}]*\})*\}\{(?:[^{}]|\{[^{}]*\})*\}", "", s)
    # Note: \aristbook{id}{title}{bekker} - Greek in title (2nd arg) renders in Chinese heiti/Libertinus unless wrapped in \grk{},
    # so only allow single uppercase/lowercase book markers inside \aristbook{} if wrapped or standard; flag all bare Greek!
    return list(GREEK_CHAR_RE.finditer(s))


def check_brace_balance(tex):
    clean = re.sub(r"(?<!\\)%.*", "", tex)
    clean = clean.replace(r"\\", "")
    clean = re.sub(r"\\[{}]", "", clean)
    depth = 0
    for idx, ch in enumerate(clean):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return f"Unmatched closing '}}' around offset {idx}"
    if depth != 0:
        return f"Unbalanced braces: {depth} unclosed '{{'"
    return None


def check_env_balance(tex):
    clean = re.sub(r"(?<!\\)%.*", "", tex)
    stack = []
    for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", clean):
        kind, name = m.group(1), m.group(2)
        if kind == "begin":
            stack.append(name)
        else:
            if not stack or stack[-1] != name:
                return f"Mismatched \\end{{{name}}} (stack={stack})"
            stack.pop()
    if stack:
        return f"Unclosed environments: {stack}"
    return None


def verify_tex_only(tex_path):
    """Verify any .tex file (including frontmatter/wrappers) for syntax, purity, names, bare Greek, and style."""
    errors = []
    warnings = []
    if not os.path.exists(tex_path):
        return {"ok": False, "errors": [f"File missing: {tex_path}"], "warnings": []}
    tex = open(tex_path, encoding="utf-8").read()
    clean = re.sub(r"(?<!\\)%.*", "", tex)

    b_err = check_brace_balance(tex)
    if b_err:
        errors.append(f"P0 LaTeX syntax: {b_err}")
    e_err = check_env_balance(tex)
    if e_err:
        errors.append(f"P0 LaTeX env: {e_err}")

    no_labels = re.sub(r"\\(?:label|ref|hyperref|aristanchor|aristid|citearist|leanref|bonitzref|bekker|bekkertag|input)\{[^}]*\}", "", clean)
    no_math = re.sub(r"\$[^$]*\$", "", no_labels)
    if re.search(r"(?<!\\)#", no_math):
        errors.append("P0 LaTeX syntax: unescaped '#' in body text")
    if re.search(r"(?<!\\)_", no_math):
        errors.append("P0 LaTeX syntax: unescaped '_' outside math/label")

    if re.search(r"TODO|TBD|待译|此处省略|略去|下略|同上略|\[\.\.\.省略", clean):
        errors.append("P0 Placeholder or omission marker detected!")

    # Bare Greek check (ignore single Greek letters inside \aristbook{} title like （Α） only if needed; actually wrap all!)
    bare = find_bare_greek(clean)
    if bare:
        sample_g = ", ".join(m.group(0) for m in bare[:5])
        errors.append(f"P0 Bare Greek outside \\grk{{}} ({len(bare)} hits, e.g. {sample_g})")

    # Greek inside \texttt{}
    for m in re.finditer(r"\\texttt\{([^}]*[\u0370-\u03ff\u1f00-\u1fff][^}]*)\}", clean):
        errors.append(f"P0 Greek inside \\texttt{{}} causes missing glyph in lmmono8 -> '{m.group(0)}'")

    for pat, msg in FORBIDDEN_PURITY:
        for m in re.finditer(pat, clean):
            errors.append(f"{msg} -> '{m.group(0)}'")

    for pat, msg in UNIFIED_NAME_RULES:
        for m in re.finditer(pat, clean):
            errors.append(f"{msg} -> '{m.group(0)}'")

    for pat, msg in STYLE_RULES:
        for m in re.finditer(pat, clean):
            if msg.startswith("P0") or msg.startswith("P1"):
                errors.append(f"{msg} -> '{m.group(0)}'")
            else:
                warnings.append(f"{msg} -> '{m.group(0)}'")

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}


def verify_chunk(chunk_json_path, tex_path=None):
    ch = json.load(open(chunk_json_path, encoding="utf-8"))
    if tex_path is None:
        tex_path = ch["out_tex_path"]

    base = verify_tex_only(tex_path)
    errors = list(base["errors"])
    warnings = list(base["warnings"])

    if not os.path.exists(tex_path):
        return {"ok": False, "errors": errors, "warnings": warnings, "metrics": {}}

    tex = open(tex_path, encoding="utf-8").read()
    clean = re.sub(r"(?<!\\)%.*", "", tex)

    # Coverage / Anti-Abridgment check
    src_words = ch["word_count"]
    body_cjk = len(CJK_RE.findall(strip_non_body(tex)))
    total_cjk = len(CJK_RE.findall(clean))
    ratio = body_cjk / max(src_words, 1)

    min_ratio = 1.45 if ch.get("lang") == "grc" else 1.35
    if src_words >= 150 and ratio < min_ratio:
        errors.append(
            f"P0 Abridgment risk: body CJK={body_cjk} vs source words={src_words} "
            f"(ratio={ratio:.2f} < {min_ratio:.2f}). Must translate EVERY sentence completely!"
        )
    elif src_words >= 30 and body_cjk < src_words * 1.1:
        errors.append(f"P0 Too short: body CJK={body_cjk} for {src_words} source words.")

    if ch.get("bekker_start") and not re.search(r"\\bekker\{", clean):
        warnings.append(f"Missing \\bekker{{...}} margin tag (expected around {ch['bekker_start']})")

    no_grk_macro = re.sub(r"\\(?:grk|greek)\{[^{}]*\}", "", clean)
    for m in re.finditer(r"(?:[\u0370-\u03ff\u1f00-\u1fff]+\s+){12,}", no_grk_macro):
        errors.append(f"P0 Untranslated Greek block outside \\grk{{}}: '{m.group(0)[:60]}...'")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "src_words": src_words,
            "body_cjk": body_cjk,
            "total_cjk": total_cjk,
            "ratio": round(ratio, 3),
        },
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: verify_chunk.py <chunk_json_path | tex_path> [tex_path]")
        sys.exit(2)
    if sys.argv[1].endswith(".tex"):
        res = verify_tex_only(sys.argv[1])
    else:
        res = verify_chunk(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["ok"] else 1)
