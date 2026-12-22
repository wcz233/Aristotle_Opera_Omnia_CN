#!/usr/bin/env python3
r"""
book/scripts/audit_aristotle.py
《亚里士多德全集》人类公有版全本与分卷自动化质检审计脚本（全书校订升级版）：
1. 分块覆盖率与反删节审计（比对 manifest.json 与实际译稿 CJK/词比）；
2. 全局规范锚点唯一性（零重复标签）与 \citearist 跨篇互引闭合检查（零断链）；
3. TikZ 图形宏闭合检查（零未定义图宏、零 \includegraphics）；
4. 全球公有领域版权纯度与“零既有中译污染”清查；
5. 现代学术汉语语体、统一专名表、裸露希腊字符/乱码与 GB/T 15834/15835 规范门禁；
6. 自动汇总 book/data/crossrefs.csv 跨篇互引表。
"""
import argparse, csv, glob, json, os, re, sys
from collections import defaultdict
from verify_chunk import FORBIDDEN_PURITY, STYLE_RULES, UNIFIED_NAME_RULES, find_bare_greek, verify_chunk, verify_tex_only

ROOT = r"D:\NT\Philosophy\Aristotle\book"
PUB_DIR = os.path.join(ROOT, "public_chapters")
FIG_DIR = os.path.join(ROOT, "figures")
MANIFEST_PATH = os.path.join(ROOT, "tmp_build", "chunks", "manifest.json")


def read_all_tex(base_dir):
    files = sorted(glob.glob(os.path.join(base_dir, "**", "*.tex"), recursive=True))
    return {fp: open(fp, encoding="utf-8", errors="replace").read() for fp in files}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vol", help="Audit only a specific volume dir, e.g. vol01_organon")
    ap.add_argument("--update-crossrefs", action="store_true", help="Export detected \\citearist refs to data/crossrefs.csv")
    args = ap.parse_args()

    target_dir = os.path.join(PUB_DIR, args.vol) if args.vol else PUB_DIR
    pub_files = read_all_tex(target_dir)
    all_pub_files = read_all_tex(PUB_DIR)
    fig_files = read_all_tex(FIG_DIR)

    # 1. Collect all registered anchors across entire book & detect duplicate anchors
    defined_anchors = set()
    anchor_locs = defaultdict(list)
    anchor_pats = [
        r"\\aristanchor\{([^}]+)\}",
        r"\\aristid\{([^}]+)\}",
        r"\\aristwork\{([^}]+)\}",
        r"\\aristbook\{([^}]+)\}",
        r"\\aristchap\{([^}]+)\}",
        r"\\aristproblem\{([^}]+)\}",
        r"\\aristfrag\{([^}]+)\}",
        r"\\label\{arist:([^}]+)\}",
    ]
    for fp, txt in all_pub_files.items():
        rel = os.path.relpath(fp, ROOT)
        clean = re.sub(r"(?<!\\)%.*", "", txt)
        for pat in anchor_pats:
            for m in re.finditer(pat, clean):
                aid = m.group(1).strip()
                defined_anchors.add(aid)
                anchor_locs[aid].append(rel)

    dup_anchors = [(k, v) for k, v in anchor_locs.items() if len(v) > 1]

    # 2. Check cross-refs in target_dir
    broken_refs = []
    all_refs = []
    for fp, txt in pub_files.items():
        rel = os.path.relpath(fp, ROOT)
        clean = re.sub(r"(?<!\\)%.*", "", txt)
        cur_anchor = ""
        for m in re.finditer(r"\\arist(?:work|book|chap|problem|frag)\{([^}]+)\}|\\citearist(?:text)?\{([^}]+)\}\{([^}]*)\}", clean):
            if m.group(1):
                cur_anchor = m.group(1).strip()
            else:
                tgt = m.group(2).strip()
                tbek = m.group(3).strip()
                all_refs.append((cur_anchor or rel, tgt, tbek, rel))
                if tgt not in defined_anchors:
                    broken_refs.append((rel, tgt))

    # 3. Check figure macros
    defined_figs = set()
    for fp, txt in fig_files.items():
        for m in re.finditer(r"\\newcommand\{\\(fig[A-Za-z0-9]+)\}", txt):
            defined_figs.add(m.group(1))
    missing_figs = []
    used_figs = set()
    for fp, txt in pub_files.items():
        rel = os.path.relpath(fp, ROOT)
        for m in re.finditer(r"\\(fig[A-Za-z0-9]+)\b", txt):
            fn = m.group(1)
            used_figs.add(fn)
            if fn not in defined_figs:
                missing_figs.append((rel, fn))

    # 4. Copyright purity, bare Greek, unified names, and modern style scan
    purity_errors = []
    bare_greek_errors = []
    name_errors = []
    style_errors = []
    style_warnings = []
    for fp, txt in {**pub_files, **fig_files}.items():
        rel = os.path.relpath(fp, ROOT)
        clean = re.sub(r"(?<!\\)%.*", "", txt)
        for pat, msg in FORBIDDEN_PURITY:
            for m in re.finditer(pat, clean):
                purity_errors.append((rel, msg, m.group(0)))
        if fp in pub_files:
            bare = find_bare_greek(clean)
            if bare:
                bare_greek_errors.append((rel, len(bare), bare[0].group(0)))
            for pat, msg in UNIFIED_NAME_RULES:
                for m in re.finditer(pat, clean):
                    name_errors.append((rel, msg, m.group(0)))
            for pat, msg in STYLE_RULES:
                for m in re.finditer(pat, clean):
                    if msg.startswith("P0") or msg.startswith("P1"):
                        style_errors.append((rel, msg, m.group(0)))
                    else:
                        style_warnings.append((rel, msg, m.group(0)))

    # 5. Chunk manifest coverage audit
    chunk_checked = 0
    chunk_missing = 0
    chunk_failed = []
    if os.path.exists(MANIFEST_PATH):
        manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
        for ch in manifest:
            if args.vol and ch["vol_dir"] != args.vol:
                continue
            chunk_checked += 1
            if not os.path.exists(ch["out_tex_path"]):
                chunk_missing += 1
                continue
            res = verify_chunk(ch["chunk_json_path"], ch["out_tex_path"])
            if not res["ok"]:
                chunk_failed.append((ch["chunk_id"], res["errors"]))

    print("=" * 74)
    print(f"ARISTOTLE CORPUS QA AUDIT REPORT ({args.vol or 'ALL VOLUMES'})")
    print("=" * 74)
    print(f"Public .tex files scanned : {len(pub_files)}")
    print(f"Defined anchors (global)  : {len(defined_anchors)} (duplicates: {len(dup_anchors)})")
    print(f"Cross-refs checked        : {len(all_refs)} (broken: {len(broken_refs)})")
    print(f"TikZ figures defined/used : {len(defined_figs)} / {len(used_figs)} (missing: {len(missing_figs)})")
    print(f"Manifest chunks total     : {chunk_checked} (missing: {chunk_missing}, failed QA: {len(chunk_failed)})")
    print(f"Copyright purity errors   : {len(purity_errors)}")
    print(f"Bare Greek files          : {len(bare_greek_errors)}")
    print(f"Unified name P1 errors    : {len(name_errors)}")
    print(f"Style P0/P1 errors        : {len(style_errors)}")
    print(f"Style P2 warnings         : {len(style_warnings)}")
    print("-" * 74)
    if dup_anchors:
        print("DUPLICATE ANCHORS:", dup_anchors[:15])
    if broken_refs:
        print("BROKEN CROSS-REFS:", broken_refs[:20])
    if missing_figs:
        print("MISSING FIGURE MACROS:", missing_figs[:20])
    if purity_errors:
        print("COPYRIGHT PURITY VIOLATIONS:", purity_errors[:20])
    if bare_greek_errors:
        print("BARE GREEK OUTSIDE \\grk{}:", bare_greek_errors[:20])
    if name_errors:
        print("UNIFIED NAME P1 ERRORS:", name_errors[:20])
    if style_errors:
        print("STYLE P0/P1 ERRORS:", style_errors[:25])
    if chunk_failed:
        print("FAILED CHUNKS:")
        for cid, errs in chunk_failed[:20]:
            print(f"  - {cid}: {errs[:2]}")

    if args.update_crossrefs and all_refs:
        out_csv = os.path.join(ROOT, "data", "crossrefs.csv")
        seen = set()
        rows = []
        for src_a, tgt_a, tbek, rel in all_refs:
            key = (src_a, tgt_a, tbek)
            if key not in seen:
                seen.add(key)
                rows.append([src_a, "", tgt_a, tbek, "tex_citearist", rel])
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["source_anchor", "source_bekker", "target_anchor", "target_bekker", "ref_type", "notes"])
            w.writerows(rows)
        print(f"Updated {out_csv} with {len(rows)} unique cross-references.")

    ok = (
        (not dup_anchors)
        and (not broken_refs)
        and (not missing_figs)
        and (not purity_errors)
        and (not bare_greek_errors)
        and (not name_errors)
        and (not style_errors)
        and (chunk_missing == 0)
        and (not chunk_failed)
    )
    print("=" * 74)
    print("OVERALL GATE:", "PASS" if ok else "FAIL / INCOMPLETE")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
