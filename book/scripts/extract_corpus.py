#!/usr/bin/env python3
"""
book/scripts/extract_corpus.py
从 sources/ 全球公有领域古希腊语/拉丁语机读语料（TEI-XML 与 UTF-8 原文）中，
按卷/篇/卷次/章精确切分为 800--1600 古希腊词的纯净翻译单元（JSON），
保留全部贝克尔页栏行号标记与莱顿校勘括号，输出至 book/tmp_build/chunks/。
"""
import json, os, re, sys, math
import xml.etree.ElementTree as ET

ROOT = r"D:\NT\Philosophy\Aristotle"
SRC_XML = os.path.join(ROOT, "sources", "02_machine_readable_greek_corpus_tei_xml")
SRC_ROOT = os.path.join(ROOT, "sources")
META_PATH = os.path.join(ROOT, "book", "data", "corpus_meta.json")
OUT_BASE = os.path.join(ROOT, "book", "tmp_build", "chunks")

TEI_NS = "{http://www.tei-c.org/ns/1.0}"
GRK_WORD_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")
LAT_WORD_RE = re.compile(r"[A-Za-z]+")

TARGET_WORDS = 1350
MAX_WORDS = 1750


def local_tag(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def count_words(text, lang="grc"):
    if lang == "lat":
        return len(LAT_WORD_RE.findall(text))
    return len(GRK_WORD_RE.findall(text))


def clean_ws(s):
    return re.sub(r"[ \t\r\n]+", " ", s).strip()


def render_node(elem, preserve_leiden=False):
    """Serialize TEI element into clean plain Greek text with inline [BEKKER ...] / Leiden markers."""
    parts = []
    tag = local_tag(elem.tag)

    # Skip apparatus notes unless marginal Bekker page numbers
    if tag == "note":
        ntype = elem.attrib.get("type", "")
        if ntype == "marginal":
            t = clean_ws("".join(elem.itertext()))
            if re.match(r"^\d+[ab]?$", t):
                return f" [BEKKER {t}] "
        return ""

    if tag == "milestone":
        unit = elem.attrib.get("unit", "")
        n = elem.attrib.get("n", "")
        resp = elem.attrib.get("resp", "")
        if unit == "page" and re.match(r"^\d+[ab]$", n):
            return f" [BEKKER {n}] "
        elif unit == "bekker" and n:
            return f" [BEKKER {n}] "
        elif unit == "line" and resp == "Bekker" and n:
            return f" [L{n}] "
        elif unit == "section" and n:
            return f" [§{n}] "
        return ""

    if tag == "lb":
        n = elem.attrib.get("n", "")
        if n and n.isdigit():
            return f" [L{n}] "
        return " "

    if tag == "pb":
        return " "

    if tag == "gap":
        return " [...] "

    if tag == "supplied":
        inner = "".join(render_children(elem, preserve_leiden))
        return f"[{inner}]" if preserve_leiden else f"[{inner}]"

    if tag == "add":
        inner = "".join(render_children(elem, preserve_leiden))
        return f"⟨{inner}⟩"

    if tag == "del":
        inner = "".join(render_children(elem, preserve_leiden))
        return f"{{{inner}}}"

    if tag == "head":
        inner = clean_ws("".join(render_children(elem, preserve_leiden)))
        return f"\n### {inner}\n" if inner else ""

    if tag == "p":
        inner = clean_ws("".join(render_children(elem, preserve_leiden)))
        return f"\n{inner}\n" if inner else ""

    if tag in ("l", "ab"):
        inner = clean_ws("".join(render_children(elem, preserve_leiden)))
        return f"\n{inner}" if inner else ""

    return "".join(render_children(elem, preserve_leiden))


def render_children(elem, preserve_leiden=False):
    out = []
    if elem.text:
        out.append(elem.text)
    for ch in elem:
        out.append(render_node(ch, preserve_leiden))
        if ch.tail:
            out.append(ch.tail)
    return out


def extract_divs(elem, context_path=(), preserve_leiden=False):
    """Recursively extract leaf textpart divs with their (book, chapter, section) path."""
    units = []
    child_divs = [c for c in elem if local_tag(c.tag) == "div" and c.attrib.get("type") == "textpart"]
    if not child_divs:
        text = render_node(elem, preserve_leiden).strip()
        if text:
            units.append({"path": list(context_path), "text": text})
        return units

    # Check if there is direct preamble text before first child div
    pre_parts = []
    for ch in elem:
        if local_tag(ch.tag) == "div" and ch.attrib.get("type") == "textpart":
            break
        pre_parts.append(render_node(ch, preserve_leiden))
    pre_txt = clean_ws("".join(pre_parts))
    if pre_txt and count_words(pre_txt) > 5:
        units.append({"path": list(context_path) + [("preamble", "0")], "text": pre_txt})

    for cd in child_divs:
        subtype = cd.attrib.get("subtype", "part")
        n = cd.attrib.get("n", "")
        units.extend(extract_divs(cd, context_path + ((subtype, n),), preserve_leiden))
    return units


def parse_bekker_span(bekker_str):
    """Parse '1a1--15b33' into (start_col_idx, end_col_idx) where page p col a = 2*p, col b = 2*p+1."""
    m = re.match(r"(\d+)([ab])(\d*)--(\d+)([ab])(\d*)", bekker_str)
    if not m:
        return None
    p1, c1, l1, p2, c2, l2 = m.groups()
    s = int(p1) * 2 + (0 if c1 == "a" else 1)
    e = int(p2) * 2 + (0 if c2 == "a" else 1)
    return (s, e, int(l1 or 1), int(l2 or 35))


def col_idx_to_str(idx):
    p = idx // 2
    c = "a" if idx % 2 == 0 else "b"
    return f"{p}{c}"


def split_large_text(text, max_words=MAX_WORDS):
    """Split an overly long chapter cleanly at paragraph or sentence boundaries."""
    paras = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    pieces = []
    cur = []
    cur_w = 0

    def flush():
        nonlocal cur, cur_w
        if cur:
            pieces.append("\n\n".join(cur))
            cur = []
            cur_w = 0

    for p in paras:
        pw = count_words(p)
        if cur_w + pw <= max_words:
            cur.append(p)
            cur_w += pw
        elif pw <= max_words:
            flush()
            cur.append(p)
            cur_w = pw
        else:
            # Split long paragraph by sentence delimiters (. ; ·)
            flush()
            sents = re.split(r"(?<=[.;·])\s+", p)
            scur, scw = [], 0
            for s in sents:
                sw = count_words(s)
                if scw + sw > max_words and scur:
                    pieces.append(" ".join(scur))
                    scur, scw = [s], sw
                else:
                    scur.append(s)
                    scw += sw
            if scur:
                pieces.append(" ".join(scur))
    flush()
    return pieces


def parse_xml_work(xml_path, subpart=None, preserve_leiden=False):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    body = None
    for el in root.iter():
        if local_tag(el.tag) == "body":
            body = el
            break
    if body is None:
        return []
    edition = None
    for ch in body:
        if local_tag(ch.tag) == "div" and ch.attrib.get("type") == "edition":
            edition = ch
            break
    target = edition if edition is not None else body

    if subpart:
        # e.g. tlg001 has book n="priora" and book n="posteriora"
        for ch in target:
            if local_tag(ch.tag) == "div" and ch.attrib.get("n") == subpart:
                target = ch
                break

    units = extract_divs(target, (), preserve_leiden=preserve_leiden)
    return units


def parse_wikisource_txt(txt_path):
    raw = open(txt_path, encoding="utf-8").read()
    # Strip wikisource header template {{...}}
    raw = re.sub(r"\{\{Κεφαλίδα.*?\}\}", "", raw, flags=re.S)
    raw = re.sub(r"\{\{π\|(\d+)\}\}", r" [§\1] ", raw)
    raw = re.sub(r"\{\{[^}]+\}\}", "", raw)
    # Split on ==Heading== or chapter headings
    blocks = re.split(r"\n(?===+[^=]+===+)", raw)
    units = []
    chap_idx = 0
    for b in blocks:
        b = b.strip()
        if not b or count_words(b) < 5:
            continue
        chap_idx += 1
        m = re.match(r"^=+([^=]+)=+\s*", b)
        label = m.group(1).strip() if m else str(chap_idx)
        body = b[m.end():].strip() if m else b
        body = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", body)
        body = re.sub(r"\[\[([^\]]+)\]\]", r"\1", body)
        units.append({"path": [("chapter", label)], "text": body})
    if not units:
        units.append({"path": [("chapter", "1")], "text": raw.strip()})
    return units


def format_path(path):
    parts = []
    for st, n in path:
        if st in ("book", "part"):
            parts.append(f"Book {n}")
        elif st in ("chapter", "section", "paragraph"):
            parts.append(f"Ch.{n}")
        elif st == "subsection":
            parts.append(f"§{n}")
        else:
            parts.append(f"{st} {n}")
    return " / ".join(parts) if parts else "Text"


def pack_units_to_chunks(units, work_meta, vol_num, vol_dir, suffix="", lang="grc"):
    """Group units into ~TARGET_WORDS chunks, splitting any huge unit cleanly."""
    # First normalize/expand oversized units
    norm_units = []
    for u in units:
        w = count_words(u["text"], lang)
        if w == 0:
            continue
        lbl = format_path(u["path"])
        if w > MAX_WORDS:
            subpieces = split_large_text(u["text"], max_words=TARGET_WORDS)
            for idx, sp in enumerate(subpieces, 1):
                norm_units.append({
                    "label": f"{lbl} (Part {idx}/{len(subpieces)})",
                    "path": u["path"],
                    "text": sp,
                    "words": count_words(sp, lang),
                })
        else:
            norm_units.append({
                "label": lbl,
                "path": u["path"],
                "text": u["text"],
                "words": w,
            })

    # Detect top-level book change so chunks do not cross major book boundaries unnecessarily
    def book_key(path):
        for st, n in path:
            if st in ("book", "part"):
                return n
        return ""

    chunks_raw = []
    cur = []
    cur_w = 0
    cur_bk = None

    for u in norm_units:
        bk = book_key(u["path"])
        if cur and (cur_w + u["words"] > TARGET_WORDS or (bk != cur_bk and cur_w >= 400)):
            chunks_raw.append(cur)
            cur = []
            cur_w = 0
        cur.append(u)
        cur_w += u["words"]
        cur_bk = bk
    if cur:
        chunks_raw.append(cur)

    # Calculate total words to interpolate Bekker range if explicit [BEKKER ...] tags are absent
    total_w = sum(sum(u["words"] for u in ch) for ch in chunks_raw) or 1
    bspan = parse_bekker_span(work_meta.get("bekker", ""))

    cum_w = 0
    out_chunks = []
    wid = work_meta["id"] + suffix
    for i, grp in enumerate(chunks_raw, 1):
        gw = sum(u["words"] for u in grp)
        combined = []
        for u in grp:
            combined.append(f"=== {u['label']} ===\n{u['text']}")
        full_text = "\n\n".join(combined)

        # Extract explicit Bekker tags if present
        btags = re.findall(r"\[BEKKER\s+(\d+[ab])\]", full_text)
        if btags:
            b_start, b_end = btags[0], btags[-1]
            has_explicit_bekker = True
        elif bspan:
            s_idx, e_idx, _, _ = bspan
            frac0 = cum_w / total_w
            frac1 = (cum_w + gw) / total_w
            b_start = col_idx_to_str(int(round(s_idx + frac0 * (e_idx - s_idx))))
            b_end = col_idx_to_str(int(round(s_idx + frac1 * (e_idx - s_idx))))
            has_explicit_bekker = False
        else:
            b_start, b_end = "", ""
            has_explicit_bekker = False

        cum_w += gw

        out_tex = os.path.join(
            ROOT, "book", "public_chapters", vol_dir, wid.lower(), f"chunk_{i:03d}.tex"
        )
        chunk_obj = {
            "chunk_id": f"{wid}_c{i:03d}",
            "chunk_index": i,
            "total_chunks_in_work": len(chunks_raw),
            "vol": vol_num,
            "vol_dir": vol_dir,
            "work_id": wid,
            "base_work_id": work_meta["id"],
            "work_zh": work_meta["zh"] + ("（异传本）" if suffix == "_alt" else ""),
            "work_grc": work_meta["grc"],
            "work_la": work_meta["la"],
            "auth": work_meta.get("auth", ""),
            "bekker_work": work_meta.get("bekker", ""),
            "bekker_start": b_start,
            "bekker_end": b_end,
            "has_explicit_bekker": has_explicit_bekker,
            "audit_bekker": work_meta.get("audit_bekker", False),
            "lang": lang,
            "word_count": gw,
            "labels": [u["label"] for u in grp],
            "out_tex_path": out_tex,
            "source_text": full_text,
        }
        out_chunks.append(chunk_obj)
    return out_chunks


def extract_diogenes_laertius_aristotle():
    dl_p = os.path.join(
        SRC_ROOT, "05_ancient_commentaries_cag_and_lexica", "lexica_and_ancient_vitae",
        "Diogenes_Laertius_Book5_Vita_Aristotelis_el_wikisource.txt"
    )
    raw = open(dl_p, encoding="utf-8").read()
    start = raw.find("==Αριστοτέλης==")
    end = raw.find("==Θεόφραστος==")
    if end == -1:
        end = raw.find("== Θεόφραστος ==")
    sec = raw[start:end] if start != -1 and end != -1 else raw[:15000]
    sec = re.sub(r"\{\{π\|(\d+)\}\}", r"\n[§\1] ", sec)
    sec = re.sub(r"\{\{[^}]+\}\}", "", sec)
    sec = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", sec)
    sec = re.sub(r"\[\[([^\]]+)\]\]", r"\1", sec)
    # Split into paragraphs by section
    units = [{"path": [("section", "1--35")], "text": sec.strip()}]
    meta = {
        "id": "DL_Vita",
        "zh": "第欧根尼·拉尔修《名哲言行录》卷五·亚里士多德传",
        "grc": "Διογένους Λαερτίου Βίοι φιλοσόφων Ε΄ · Ἀριστοτέλης",
        "la": "Diogenes Laertius, Vitae Philosophorum V.1--35",
        "bekker": "V.1--35",
        "auth": "",
        "audit_bekker": False,
    }
    return pack_units_to_chunks(units, meta, 0, "frontmatter")


def cap_units_words(units, max_total_words=4000, keyword=None):
    """Extract a clean ~max_total_words selection from a large CAG commentary XML."""
    full_paras = []
    for u in units:
        for p in re.split(r"\n+", u["text"]):
            p = p.strip()
            if p:
                full_paras.append((u["path"], p))
    start_idx = 0
    if keyword:
        for i, (_, p) in enumerate(full_paras):
            if keyword in p:
                start_idx = max(0, i - 1)
                break
    picked = []
    wsum = 0
    for path, p in full_paras[start_idx:]:
        w = count_words(p)
        if w == 0:
            continue
        if wsum + w > max_total_words and picked:
            break
        picked.append(p)
        wsum += w
    return [{"path": [("selection", "1")], "text": "\n\n".join(picked)}]


def extract_cag_selections():
    cag_base = os.path.join(SRC_ROOT, "05_ancient_commentaries_cag_and_lexica", "first1kgreek_cag_tei_xml")
    all_cag_chunks = []

    # 1. Porphyry Isagoge (FULL!)
    porph_xml = os.path.join(cag_base, "Porphyry_tlg2034", "tlg006", "tlg2034.tlg006.opp-grc1.xml")
    p_units = parse_xml_work(porph_xml)
    p_meta = {
        "id": "CAG_Porphyry_Isagoge",
        "zh": "波菲利《导论》（全译）",
        "grc": "Πορφυρίου Εἰσαγωγή",
        "la": "Porphyrii Isagoge (CAG IV.1)",
        "bekker": "CAG IV.1, pp. 1--22",
        "auth": "",
        "audit_bekker": False,
    }
    all_cag_chunks.extend(pack_units_to_chunks(p_units, p_meta, 10, "vol10_athpol_fragments"))

    # 2. Alexander In Metaphysica A Prooemium & A.1 (~3800 words)
    alex_xml = os.path.join(cag_base, "Alexander_of_Aphrodisias_tlg0732", "tlg004", "tlg0732.tlg004.1st1K-grc1.xml")
    a_units = cap_units_words(parse_xml_work(alex_xml), max_total_words=3800)
    a_meta = {
        "id": "CAG_Alex_MetA",
        "zh": "亚历山大《〈形而上学〉卷一注》（导论选译）",
        "grc": "Ἀλεξάνδρου Ἀφροδισιέως εἰς τὰ Μετὰ τὰ φυσικὰ Α",
        "la": "Alexandri Aphrodisiensis In Metaphysica A (CAG I)",
        "bekker": "CAG I, pp. 1--15",
        "auth": "",
        "audit_bekker": False,
    }
    all_cag_chunks.extend(pack_units_to_chunks(a_units, a_meta, 10, "vol10_athpol_fragments"))

    # 3. Simplicius In Physica Book I (opening & Presocratic testimonies, ~3800 words)
    simp_xml = os.path.join(cag_base, "Simplicius_tlg4013", "tlg004", "tlg4013.tlg004.1st1K-grc1.xml")
    s_units = cap_units_words(parse_xml_work(simp_xml), max_total_words=3800)
    s_meta = {
        "id": "CAG_Simp_Phys1",
        "zh": "辛普利丘《〈物理学〉卷一注》（导论与前苏格拉底证言选译）",
        "grc": "Σιμπλικίου εἰς τὰ Ἀριστοτέλους Φυσικῆς ἀκροάσεως Α",
        "la": "Simplicii In Physica I (CAG IX)",
        "bekker": "CAG IX, pp. 1--14",
        "auth": "",
        "audit_bekker": False,
    }
    all_cag_chunks.extend(pack_units_to_chunks(s_units, s_meta, 10, "vol10_athpol_fragments"))

    # 4. Philoponus In De Anima (Active Intellect / III.5, ~3800 words)
    phil_xml = os.path.join(cag_base, "John_Philoponus_tlg4015", "tlg008", "tlg4015.tlg008.1st1K-grc1.xml")
    ph_units = cap_units_words(parse_xml_work(phil_xml), max_total_words=3800, keyword="430a")
    ph_meta = {
        "id": "CAG_Philop_DeAn",
        "zh": "菲洛波诺斯《〈论灵魂〉注》（能动理智论选译）",
        "grc": "Ἰωάννου Φιλοπόνου εἰς τὸ Περὶ ψυχῆς",
        "la": "Ioannis Philoponi In De Anima III.5 (CAG XV)",
        "bekker": "CAG XV 选段",
        "auth": "",
        "audit_bekker": False,
    }
    all_cag_chunks.extend(pack_units_to_chunks(ph_units, ph_meta, 10, "vol10_athpol_fragments"))
    return all_cag_chunks


def main():
    os.makedirs(OUT_BASE, exist_ok=True)
    meta = json.load(open(META_PATH, encoding="utf-8"))
    manifest = []
    vol_stats = {}

    # Extract all 46 Bekker works + AthPol + Epist + Div
    for vol in meta["volumes"]:
        vnum = vol["vol"]
        vdir = vol["dir"]
        for w in vol["works"]:
            wid = w["id"]
            if wid in ("Frag", "CAG"):
                continue  # Handled separately
            src = w["source"]
            full_src = os.path.join(SRC_XML, src)
            if not os.path.exists(full_src):
                print(f"[WARN] Missing source: {full_src}")
                continue
            preserve_leiden = (wid == "AthPol")
            if full_src.endswith(".xml"):
                units = parse_xml_work(full_src, subpart=w.get("subpart"), preserve_leiden=preserve_leiden)
            else:
                units = parse_wikisource_txt(full_src)
            chunks = pack_units_to_chunks(units, w, vnum, vdir)
            for ch in chunks:
                cdir = os.path.join(OUT_BASE, vdir, ch["work_id"].lower())
                os.makedirs(cdir, exist_ok=True)
                cpath = os.path.join(cdir, f"chunk_{ch['chunk_index']:03d}.json")
                with open(cpath, "w", encoding="utf-8") as f:
                    json.dump(ch, f, ensure_ascii=False, indent=2)
                ch_summary = {k: v for k, v in ch.items() if k != "source_text"}
                ch_summary["chunk_json_path"] = cpath
                manifest.append(ch_summary)
                vol_stats[vdir] = vol_stats.get(vdir, [0, 0])
                vol_stats[vdir][0] += 1
                vol_stats[vdir][1] += ch["word_count"]

            # Handle alt_source (Physics VII alt, De Anima E alt)
            if "alt_source" in w:
                alt_src = os.path.join(SRC_XML, w["alt_source"])
                alt_units = parse_xml_work(alt_src)
                alt_chunks = pack_units_to_chunks(alt_units, w, vnum, vdir, suffix="_alt")
                for ch in alt_chunks:
                    cdir = os.path.join(OUT_BASE, vdir, ch["work_id"].lower())
                    os.makedirs(cdir, exist_ok=True)
                    cpath = os.path.join(cdir, f"chunk_{ch['chunk_index']:03d}.json")
                    with open(cpath, "w", encoding="utf-8") as f:
                        json.dump(ch, f, ensure_ascii=False, indent=2)
                    ch_summary = {k: v for k, v in ch.items() if k != "source_text"}
                    ch_summary["chunk_json_path"] = cpath
                    manifest.append(ch_summary)
                    vol_stats[vdir][0] += 1
                    vol_stats[vdir][1] += ch["word_count"]

    # Extract Diogenes Laertius Book V (frontmatter)
    for ch in extract_diogenes_laertius_aristotle():
        cdir = os.path.join(OUT_BASE, "frontmatter", "dl_vita")
        os.makedirs(cdir, exist_ok=True)
        cpath = os.path.join(cdir, f"chunk_{ch['chunk_index']:03d}.json")
        with open(cpath, "w", encoding="utf-8") as f:
            json.dump(ch, f, ensure_ascii=False, indent=2)
        ch_summary = {k: v for k, v in ch.items() if k != "source_text"}
        ch_summary["chunk_json_path"] = cpath
        manifest.append(ch_summary)
        vol_stats["frontmatter"] = vol_stats.get("frontmatter", [0, 0])
        vol_stats["frontmatter"][0] += 1
        vol_stats["frontmatter"][1] += ch["word_count"]

    # Extract CAG selections (vol10)
    for ch in extract_cag_selections():
        cdir = os.path.join(OUT_BASE, "vol10_athpol_fragments", ch["work_id"].lower())
        os.makedirs(cdir, exist_ok=True)
        cpath = os.path.join(cdir, f"chunk_{ch['chunk_index']:03d}.json")
        with open(cpath, "w", encoding="utf-8") as f:
            json.dump(ch, f, ensure_ascii=False, indent=2)
        ch_summary = {k: v for k, v in ch.items() if k != "source_text"}
        ch_summary["chunk_json_path"] = cpath
        manifest.append(ch_summary)
        vol_stats["vol10_athpol_fragments"] = vol_stats.get("vol10_athpol_fragments", [0, 0])
        vol_stats["vol10_athpol_fragments"][0] += 1
        vol_stats["vol10_athpol_fragments"][1] += ch["word_count"]

    mpath = os.path.join(OUT_BASE, "manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("=== CORPUS EXTRACTION COMPLETE ===")
    tot_c, tot_w = 0, 0
    for vdir in sorted(vol_stats):
        c, w = vol_stats[vdir]
        tot_c += c
        tot_w += w
        print(f"  {vdir:28s}: {c:4d} chunks | {w:8d} words")
    print(f"  {'TOTAL':28s}: {tot_c:4d} chunks | {tot_w:8d} words")
    print(f"Manifest saved to: {mpath}")


if __name__ == "__main__":
    main()
