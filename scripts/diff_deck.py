#!/usr/bin/env python3
"""Per-page diff between two .pptx decks (pure standard library).

Compares slide-by-slide (and notes) and reports, per slide number, whether the
page changed and which lines were added/removed.  This supports the
"逐页 diff" requirement and lets a reviewer see exactly what an edit touched.

Exit: 0 (diffs computed, even if pages differ), 2 missing input.
"""
import argparse
import difflib
import json
import os
import posixpath
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L


def _slide_text(slide_el):
    lines = []
    for sp in slide_el.iter(L._p("sp")):
        for p in sp.iter(L._a("p")):
            txt = "".join(t.text or "" for t in p.iter(L._a("t"))).strip()
            if txt:
                lines.append(txt)
    return lines


def _notes_text(deck, slide_part):
    rels = deck["parts"].get(L._rels_path_for(slide_part))
    if not rels:
        return []
    for rel in L.parse_rels(rels):
        if rel["type"].endswith("/notesSlide"):
            base = posixpath.dirname(slide_part)
            np_ = L.resolve_target(base, rel["target"])
            if np_ and np_ in deck["parts"]:
                el = L._parse(deck["parts"][np_])
                return [t.text for t in el.iter(L._a("t")) if t.text]
    return []


def _diff_lines(a, b):
    sm = difflib.SequenceMatcher(a=a, b=b)
    added, removed = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "insert":
            added.extend(b[j1:j2])
        elif tag == "delete":
            removed.extend(a[i1:i2])
        elif tag == "replace":
            removed.extend(a[i1:i2])
            added.extend(b[j1:j2])
    return added, removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--out", default=None, help="write JSON report here")
    args = ap.parse_args()

    if not os.path.exists(args.before) or not os.path.exists(args.after):
        print("deck file missing", file=sys.stderr)
        return 2

    d1 = L.read_deck(args.before)
    d2 = L.read_deck(args.after)
    n = max(len(d1["slides"]), len(d2["slides"]))
    pages = []
    changed_pages = 0
    for i in range(n):
        s1 = d1["slides"][i] if i < len(d1["slides"]) else None
        s2 = d2["slides"][i] if i < len(d2["slides"]) else None
        t1 = _slide_text(L._parse(d1["parts"][s1])) if s1 else []
        t2 = _slide_text(L._parse(d2["parts"][s2])) if s2 else []
        n1 = _notes_text(d1, s1) if s1 else []
        n2 = _notes_text(d2, s2) if s2 else []
        changed = (t1 != t2) or (n1 != n2)
        if changed:
            changed_pages += 1
        added, removed = _diff_lines(t1, t2)
        pages.append({
            "slide_no": i + 1,
            "changed": changed,
            "before": t1,
            "after": t2,
            "added": added,
            "removed": removed,
            "notes_changed": n1 != n2,
        })
    report = {
        "before": args.before,
        "after": args.after,
        "total_slides": n,
        "changed_slides": changed_pages,
        "pages": pages,
    }
    out = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
