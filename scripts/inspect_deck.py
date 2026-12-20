#!/usr/bin/env python3
"""Per-page placement & template-inheritance records for a built deck.

Produces, for independent reproduction (结果可核验性):
  - which master and layout each slide uses (母版/版式继承可查)
  - which placeholders were filled (type/idx) and a short text preview
  - how many free textboxes / pictures / notes each slide has
  - explicit per-slide "deviations" (textbox instead of placeholder, no notes,
    no body placeholder, etc.)
  - theme fonts and colors

Usage:
  inspect_deck.py --deck /app/output/deck.pptx --out /app/output/page-records.json
"""
import argparse
import json
import os
import posixpath
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L


def _slide_layout_path(parts, slide_path):
    rels = parts.get(L._rels_path_for(slide_path))
    if not rels:
        return None
    for rel in L.parse_rels(rels):
        if rel["type"].endswith("/slideLayout"):
            base = posixpath.dirname(slide_path)
            return L.resolve_target(base, rel["target"])
    return None


def _notes_present(parts, slide_path):
    rels = parts.get(L._rels_path_for(slide_path))
    if not rels:
        return False
    for rel in L.parse_rels(rels):
        if rel["type"].endswith("/notesSlide"):
            base = posixpath.dirname(slide_path)
            np_ = L.resolve_target(base, rel["target"])
            if np_ and np_ in parts:
                el = L._parse(parts[np_])
                if any((t.text or "").strip() for t in el.iter(L._a("t"))):
                    return True
    return False


def _slide_placeholders(slide_el):
    out = []
    for sp in slide_el.iter(L._p("sp")):
        nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
        ph = nvPr.find(L._p("ph")) if nvPr is not None else None
        if ph is None:
            continue
        txt = "".join(t.text or "" for t in sp.iter(L._a("t"))).strip()
        out.append({
            "type": ph.get("type"),
            "idx": ph.get("idx"),
            "text_preview": txt[:80],
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.deck):
        print("deck missing", file=sys.stderr)
        return 2

    deck = L.read_deck(args.deck)
    parts = deck["parts"]
    layouts = L._get_layout_list(parts)
    name_by_path = {lo["path"]: lo["name"] for lo in layouts}
    masters = set()
    for rel in deck["pres_rels"]:
        if rel["type"].endswith("/slideMaster"):
            masters.add(rel["target"])

    slides = []
    for i, sp in enumerate(deck["slides"]):
        slide_el = L._parse(parts[sp])
        layout_path = _slide_layout_path(parts, sp)
        layout_name = name_by_path.get(layout_path) or \
            (posixpath.basename(layout_path) if layout_path else None)
        phs = _slide_placeholders(slide_el)
        n_textbox = sum(1 for _ in slide_el.iter(L._p("sp"))
                        if _.find(L._p("nvSpPr") + "/" + L._p("nvPr")) is not None
                        and _.find(L._p("nvSpPr") + "/" + L._p("nvPr")).find(L._p("ph")) is None)
        n_pic = sum(1 for _ in slide_el.iter(L._p("pic")))
        has_notes = _notes_present(parts, sp)
        has_body = any(p.get("type") == "body" or
                       (p.get("type") is None and p.get("idx")) for p in phs)
        deviations = []
        if n_textbox:
            deviations.append("free_textbox=%d (not layout placeholder)" % n_textbox)
        if not has_notes:
            deviations.append("no speaker notes")
        if not has_body and i > 0:
            deviations.append("no body placeholder on content slide")
        slides.append({
            "slide_no": i + 1,
            "layout": layout_name,
            "master": sorted(masters)[0] if len(masters) == 1 else sorted(masters),
            "placeholders": phs,
            "textboxes": n_textbox,
            "pictures": n_pic,
            "has_notes": has_notes,
            "deviations": deviations,
        })

    theme = L.inspect_theme(args.deck)
    report = {
        "deck": args.deck,
        "masters": sorted(masters),
        "master_count": len(masters),
        "layouts_used": sorted({s["layout"] for s in slides if s["layout"]}),
        "theme_fonts": (theme or {}).get("fonts", {}),
        "theme_colors": (theme or {}).get("colors", {}),
        "slides": slides,
        "deviation_count": sum(len(s["deviations"]) for s in slides),
    }
    out_text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out_text + "\n")
    print(out_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
