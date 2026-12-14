#!/usr/bin/env python3
"""Estimate text overflow and propose a font-size / line-count ladder.

Pure stdlib.  Uses a simple, explainable model:
  effective width (in "em") = #CJK chars + 0.55 * #Latin/digit chars
  chars per line = box_width_pt / font_size_pt
  required height = ceil(em / chars_per_line) * (font_size_pt * 1.2)

This is a HEURISTIC to flag likely overflow before rendering; the authoritative
check is the rendered PDF/PNG.  Defaults are used when a run carries no explicit
size (title 28pt, body 18pt) and are reported as such.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L

DEFAULT_SZ = {"title": 28, "ctrTitle": 32, "subTitle": 20, "body": 18,
              "obj": 18}
READABILITY_FLOOR = 10.0


def _is_cjk(ch):
    o = ord(ch)
    return (0x4E00 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or
            0xFF00 <= o <= 0xFFEF)


def _eff_em(text):
    return sum(1.0 if _is_cjk(c) else 0.55 for c in text if not c.isspace())


def _shape_box(sp):
    spPr = sp.find(L._p("spPr"))
    xfrm = spPr.find(L._a("xfrm")) if spPr is not None else None
    if xfrm is None:
        return None, None
    ext = xfrm.find(L._a("ext"))
    if ext is None:
        return None, None
    return (int(ext.get("cx", 0)) / L.EMU_PER_INCH,
            int(ext.get("cy", 0)) / L.EMU_PER_INCH)


def _shape_lines(sp):
    out = []
    for p in sp.iter(L._a("p")):
        txt = "".join(t.text or "" for t in p.iter(L._a("t")))
        if txt.strip():
            out.append(txt)
    return out


def _shape_font_size(sp, ptype):
    for rPr in sp.iter(L._a("rPr")):
        if rPr.get("sz") is not None:
            return int(rPr.get("sz")) // 100
    return DEFAULT_SZ.get(ptype, 18)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.deck):
        print("deck missing", file=sys.stderr)
        return 2

    deck = L.read_deck(args.deck)
    warnings = []
    for i, sp in enumerate(deck["slides"]):
        slide_el = L._parse(deck["parts"][sp])
        for shp in slide_el.iter(L._p("sp")):
            nvPr = shp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
            ptype = None
            if nvPr is not None:
                ph = nvPr.find(L._p("ph"))
                if ph is not None:
                    ptype = ph.get("type") or "obj"
            lines = _shape_lines(shp)
            if not lines:
                continue
            w, h = _shape_box(shp)
            if not w or not h:
                continue
            sz = _shape_font_size(shp, ptype or "body")
            chars_per_line = max(1.0, (w * 72.0) / sz)
            needed = sum(max(1, math.ceil(_eff_em(ln) / chars_per_line))
                         for ln in lines)
            line_h = sz * 1.2 / 72.0
            req_h = needed * line_h
            if req_h > h * 1.08:
                fit_sz = max(READABILITY_FLOOR,
                             round(sz * (h / req_h) * 2) / 2.0)
                advice = []
                if fit_sz > READABILITY_FLOOR:
                    advice.append("reduce font %dpt -> %.1fpt" % (sz, fit_sz))
                advice.append("or trim %d line(s)" % max(1, needed - int(h / line_h)))
                warnings.append({
                    "slide": i + 1,
                    "placeholder": ptype,
                    "box_in": [round(w, 2), round(h, 2)],
                    "font_pt": sz,
                    "estimated_lines": needed,
                    "required_height_in": round(req_h, 2),
                    "advice": advice,
                })
    report = {
        "deck": args.deck,
        "overflow_estimates": warnings,
        "note": ("heuristic estimate; authoritative check is the rendered "
                 "PDF/PNG. Default font sizes used when a run has no explicit "
                 "size."),
        "overflow_count": len(warnings),
    }
    out = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
