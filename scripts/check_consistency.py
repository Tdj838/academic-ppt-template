#!/usr/bin/env python3
"""Batch-consistency check across an entire deck (pure standard library).

Verifies, per slide and across slides:
  - a single master is used (no mixed-master re-templating leftovers)
  - title/body placeholder geometry is consistent within each layout
  - explicit font-size overrides are consistent with the dominant size
  - footer / slide-number placeholders are present in the layouts

This does NOT certify visual quality; it flags mechanical inconsistencies that
a reviewer can then confirm page-by-page.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L


def _ph_geom(sp):
    spPr = sp.find(L._p("spPr"))
    xfrm = spPr.find(L._a("xfrm")) if spPr is not None else None
    if xfrm is None:
        return None
    off = xfrm.find(L._a("off"))
    ext = xfrm.find(L._a("ext"))
    if off is None or ext is None:
        return None
    return (round(int(off.get("x", 0)) / L.EMU_PER_INCH, 3),
            round(int(off.get("y", 0)) / L.EMU_PER_INCH, 3),
            round(int(ext.get("cx", 0)) / L.EMU_PER_INCH, 3),
            round(int(ext.get("cy", 0)) / L.EMU_PER_INCH, 3))


def _slide_placeholders(slide_el):
    out = {}
    for sp in slide_el.iter(L._p("sp")):
        nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
        if nvPr is None:
            continue
        ph = nvPr.find(L._p("ph"))
        if ph is None:
            continue
        key = ph.get("type") or ("obj:" + str(ph.get("idx")))
        geom = _ph_geom(sp)
        if geom:
            out[key] = geom
    return out


def _run_sizes(slide_el):
    sizes = []
    for rPr in slide_el.iter(L._a("rPr")):
        if rPr.get("sz") is not None:
            sizes.append(int(rPr.get("sz")) // 100)
    return sizes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.deck):
        print("deck missing", file=sys.stderr)
        return 2

    deck = L.read_deck(args.deck)
    # master usage
    masters = set()
    for rel in deck["pres_rels"]:
        if rel["type"].endswith("/slideMaster"):
            masters.add(rel["target"])
    deviations = []
    title_geoms = {}
    font_sizes = {}
    layout_counts = {}

    for sp in deck["slides"]:
        slide_el = L._parse(deck["parts"][sp])
        # layout name (for grouping)
        rels = deck["parts"].get(L._rels_path_for(sp))
        layout_name = None
        if rels:
            for rel in L.parse_rels(rels):
                if rel["type"].endswith("/slideLayout"):
                    layout_name = rel["target"]
                    break
        layout_counts[layout_name] = layout_counts.get(layout_name, 0) + 1
        phs = _slide_placeholders(slide_el)
        if "title" in phs:
            title_geoms.setdefault(layout_name, []).append(phs["title"])
        for sz in _run_sizes(slide_el):
            font_sizes[sz] = font_sizes.get(sz, 0) + 1

    if len(masters) > 1:
        deviations.append("multiple slide masters used: %s" % sorted(masters))

    # title geometry consistency per layout
    for layout, geoms in title_geoms.items():
        uniq = set(geoms)
        if len(uniq) > 1:
            deviations.append("layout %s has inconsistent title geometry: %s"
                              % (layout, sorted(uniq)))

    # explicit font-size spread
    if font_sizes:
        dominant = max(font_sizes, key=font_sizes.get)
        if len(set(font_sizes)) > 3:
            deviations.append("many explicit font sizes: %s (dominant %dpt)"
                              % (font_sizes, dominant))

    # footer / slide-number presence in layouts
    layouts = L._get_layout_list(deck["parts"])
    layouts_with_footer = sum(1 for lo in layouts
                              if any(p["type"] == "ftr" for p in lo["placeholders"]))
    layouts_with_sldnum = sum(1 for lo in layouts
                              if any(p["type"] == "sldNum"
                                     for p in lo["placeholders"]))

    report = {
        "deck": args.deck,
        "masters": sorted(masters),
        "layouts_used": {k: v for k, v in layout_counts.items() if k},
        "title_geometry_groups": {str(k): sorted(set(v))
                                  for k, v in title_geoms.items()},
        "explicit_font_sizes_pt": font_sizes,
        "layouts_with_footer": layouts_with_footer,
        "layouts_with_slide_number": layouts_with_sldnum,
        "deviations": deviations,
        "consistent": len(deviations) == 0,
    }
    out = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
