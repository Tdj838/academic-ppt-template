#!/usr/bin/env python3
"""Migrate an existing deck's content into a target template (pure stdlib).

Extracts title / body bullets (with levels) / speaker notes / embedded images
from a source .pptx, then rebuilds the slides in the target template so the
target's master/layout/theme and placeholder inheritance are genuinely applied
(not just a palette swap).  Figures are re-inserted with aspect-ratio
preservation (contain by default).

Output: a slideplan.json (for review/re-run) plus the rebuilt deck.

Usage:
  retemplate.py --source deck.pptx --template target.pptx \
      --out out.pptx --images-dir /app/work/figures --plan /app/work/retemplate.json
"""
import argparse
import json
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L


def _ph_text(slide_el, ptype, idx=None):
    for sp in slide_el.iter(L._p("sp")):
        nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
        if nvPr is None:
            continue
        ph = nvPr.find(L._p("ph"))
        if ph is None:
            continue
        if idx is not None and ph.get("idx") != str(idx):
            continue
        raw = ph.get("type")
        if raw == ptype or (raw is None and ptype == "obj" and
                            ph.get("idx") is not None):
            txt = "".join(t.text or "" for t in sp.iter(L._a("t"))).strip()
            if txt:
                return txt
    return None


def _ph_lines(slide_el, ptype, idx=None):
    """Return {"lines": [...], "levels": [...]} for a body/content placeholder."""
    for sp in slide_el.iter(L._p("sp")):
        nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
        if nvPr is None:
            continue
        ph = nvPr.find(L._p("ph"))
        if ph is None:
            continue
        if idx is not None and ph.get("idx") != str(idx):
            continue
        raw = ph.get("type")
        if raw == ptype or (raw is None and ptype == "obj"):
            lines, levels = [], []
            for p in sp.iter(L._a("p")):
                txt = "".join(t.text or "" for t in p.iter(L._a("t"))).strip()
                if not txt:
                    continue
                lines.append(txt)
                pPr = p.find(L._a("pPr"))
                levels.append(int(pPr.get("lvl", 0)) if pPr is not None else 0)
            if lines:
                return {"lines": lines, "levels": levels}
    return None


def _notes_text(deck, slide_part):
    rels = deck["parts"].get(L._rels_path_for(slide_part))
    if not rels:
        return ""
    for rel in L.parse_rels(rels):
        if rel["type"].endswith("/notesSlide"):
            base = posixpath.dirname(slide_part)
            np_ = L.resolve_target(base, rel["target"])
            if np_ and np_ in deck["parts"]:
                el = L._parse(deck["parts"][np_])
                return "\n".join(t.text for t in el.iter(L._a("t")) if t.text)
    return ""


def _extract_images(deck, slide_el, slide_part, images_dir):
    """Return image items, writing media bytes into images_dir."""
    rels = deck["parts"].get(L._rels_path_for(slide_part))
    rel_by_id = {r["id"]: r for r in L.parse_rels(rels)} if rels else {}
    os.makedirs(images_dir, exist_ok=True)
    out = []
    n = 0
    for pic in slide_el.iter(L._p("pic")):
        blip = pic.find(".//" + L._a("blip"))
        if blip is None:
            continue
        rid = blip.get(L._r("embed"))
        rel = rel_by_id.get(rid)
        if not rel or rel["type"].endswith("/image") is False:
            continue
        base = posixpath.dirname(slide_part)
        media = L.resolve_target(base, rel["target"])
        if media not in deck["parts"]:
            continue
        ext = os.path.splitext(media)[1].lstrip(".").lower() or "png"
        n += 1
        fname = "slide%d-img%d.%s" % (slide_no(slide_part), n, ext)
        fpath = os.path.join(images_dir, fname)
        with open(fpath, "wb") as f:
            f.write(deck["parts"][media])
        xfrm = pic.find(L._p("spPr") + "/" + L._a("xfrm"))
        x = y = 0.5
        w = h = 3.0
        if xfrm is not None:
            off = xfrm.find(L._a("off"))
            ext_el = xfrm.find(L._a("ext"))
            if off is not None:
                x = int(off.get("x", 0)) / L.EMU_PER_INCH
                y = int(off.get("y", 0)) / L.EMU_PER_INCH
            if ext_el is not None:
                w = int(ext_el.get("cx", 0)) / L.EMU_PER_INCH
                h = int(ext_el.get("cy", 0)) / L.EMU_PER_INCH
        out.append({"kind": "image", "path": fpath, "x": x, "y": y,
                    "w": w, "h": h, "fit": "contain", "alt": fname})
    return out


def slide_no(slide_part):
    m = re.search(r"slide(\d+)", slide_part)
    return int(m.group(1)) if m else 0


def _infer_layout_hint(title, subtitle, body):
    if title and subtitle:
        return "Title Slide"
    if title and body:
        return "Title and Content"
    if title:
        return "Title Only"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--images-dir", default=None)
    ap.add_argument("--plan", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.source) or not os.path.exists(args.template):
        print("source or template missing", file=sys.stderr)
        return 2

    images_dir = args.images_dir or os.path.join(
        os.path.dirname(os.path.abspath(args.out)), "figures")
    deck = L.read_deck(args.source)
    slides = []
    for sp in deck["slides"]:
        slide_el = L._parse(deck["parts"][sp])
        ctr_title = _ph_text(slide_el, "ctrTitle")
        title = _ph_text(slide_el, "title") or ctr_title
        subtitle = _ph_text(slide_el, "subTitle")
        body = _ph_lines(slide_el, "body") or _ph_lines(slide_el, "obj")
        notes = _notes_text(deck, sp)
        items = []
        if ctr_title or (title and subtitle):
            items.append({"kind": "placeholder", "type": "ctrTitle",
                          "lines": [title], "levels": [0]})
        elif title:
            items.append({"kind": "placeholder", "type": "title",
                          "lines": [title], "levels": [0]})
        if subtitle:
            items.append({"kind": "placeholder", "type": "subTitle",
                          "lines": [subtitle], "levels": [0]})
        if body:
            items.append({"kind": "placeholder", "idx": 1,
                          "lines": body["lines"], "levels": body["levels"]})
        items += _extract_images(deck, slide_el, sp, images_dir)
        claim = title or (body["lines"][0] if body and body["lines"] else "")
        slides.append({
            "layout": _infer_layout_hint(title, subtitle, body),
            "purpose": "",
            "claim": claim,
            "items": items,
            "evidence": [],
            "speaker_notes": notes,
            "source_loc": "",
        })

    plan = {"case_id": "", "slides": slides}
    if args.plan:
        with open(args.plan, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)

    try:
        res = L.build_deck(args.template, plan, args.out, images_dir=images_dir)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"status": "failed", "detail": str(e)},
                         ensure_ascii=False))
        return 1
    res["status"] = "ok" if not res.get("warnings") else "warnings"
    res["slides_migrated"] = len(slides)
    if args.plan:
        res["plan"] = args.plan
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
