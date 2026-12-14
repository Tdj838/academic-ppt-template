#!/usr/bin/env python3
"""Apply targeted, local edits to an existing .pptx (pure standard library).

Edits touch ONLY the specified slide (or its notes); the master, layouts and
theme are left byte-for-byte unchanged.  The result is written to a new file so
the previous version stays available for diff/rollback.

Edit plan JSON (see references/edit-rules.md):
  {"case_id": "...", "edits": [
    {"slide": 3, "reason": "...", "ops": [
      {"op": "set_placeholder", "type": "title", "lines": ["..."], "levels": [0]},
      {"op": "set_placeholder", "type": "body", "idx": 1, "lines": [...]},
      {"op": "replace_text", "find": "...", "repl": "..."},
      {"op": "set_notes", "text": "..."}
    ]}
  ]}

`slide` is 1-based.  Exit: 0 ok, 2 missing input, 1 error.
"""
import argparse
import json
import os
import posixpath
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_lib as L


def _find_ph_shape(slide_el, ptype, idx):
    for sp in slide_el.iter(L._p("sp")):
        nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
        if nvPr is None:
            continue
        ph = nvPr.find(L._p("ph"))
        if ph is None:
            continue
        if idx is not None:
            if ph.get("idx") == str(idx):
                return sp
        else:
            raw = ph.get("type")
            kind = raw if raw is not None else (
                "obj" if ph.get("idx") is not None else None)
            if raw == ptype or kind == ptype:
                return sp
    return None


def _slide_notes_part(deck, slide_part):
    """Return the notesSlide part for a slide, or None."""
    rels = deck["parts"].get(L._rels_path_for(slide_part))
    if not rels:
        return None
    for rel in L.parse_rels(rels):
        if rel["type"].endswith("/notesSlide"):
            base = posixpath.dirname(slide_part)
            return L.resolve_target(base, rel["target"])
    return None


def _apply_op(deck, slide_el, op, slide_no):
    kind = op.get("op")
    note = ""
    if kind in ("set_placeholder", "set_title"):
        ptype = op.get("type") or ("ctrTitle" if kind == "set_title" else "title")
        idx = op.get("idx")
        lines = op.get("lines")
        if lines is None and op.get("text") is not None:
            lines = [op["text"]]
        levels = op.get("levels") or [0] * len(lines or [])
        sp = _find_ph_shape(slide_el, ptype, idx)
        if sp is None:
            # fallback: first shape containing the match text
            for s, t in L.slide_text_shapes(slide_el):
                if op.get("match") and op["match"] in t:
                    sp = s
                    break
        if sp is None:
            raise ValueError("slide %d: placeholder %r (idx=%s) not found"
                             % (slide_no, ptype, idx))
        L.set_shape_lines(sp, lines, levels)
        note = "set %s (%s)" % (ptype, idx)
    elif kind == "replace_text":
        n = L.find_replace_slide(slide_el, op.get("find", ""),
                                 op.get("repl", ""))
        note = "replace_text x%d" % n
        if n == 0:
            note = "replace_text: no match for %r" % op.get("find")
    elif kind == "set_notes":
        # handled by caller with the slide part
        return ("notes", op.get("text", ""))
    elif kind == "remove_shape":
        match = op.get("match", "")
        removed = False
        for sp in slide_el.iter(L._p("sp")):
            text = "".join(t.text or "" for t in sp.iter(L._a("t")))
            if match and match in text:
                parent = None
                spTree = sp
                # find parent via a reverse walk is overkill; detach from spTree
                # by iterating spTree children
                tree = next((x for x in slide_el.iter(L._p("spTree"))), None)
                if tree is not None and sp in list(tree):
                    tree.remove(sp)
                    removed = True
                    break
        note = "remove_shape (%s)" % ("removed" if removed else "not found")
    else:
        raise ValueError("unknown op %r" % kind)
    return ("slide", note)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    if not os.path.exists(args.deck):
        print("deck not found", file=sys.stderr)
        return 2
    with open(args.plan, "r", encoding="utf-8-sig") as f:
        plan = json.load(f)

    deck = L.read_deck(args.deck)
    changes = []
    try:
        for e in plan.get("edits", []):
            slide_no = int(e.get("slide", 1))
            if slide_no < 1 or slide_no > len(deck["slides"]):
                raise ValueError("slide %d out of range (1..%d)"
                                 % (slide_no, len(deck["slides"])))
            slide_part = deck["slides"][slide_no - 1]
            slide_el = L._parse(deck["parts"][slide_part])
            for op in e.get("ops", []):
                where, note = _apply_op(deck, slide_el, op, slide_no)
                if where == "notes":
                    notes_part = _slide_notes_part(deck, slide_part)
                    if notes_part and notes_part in deck["parts"]:
                        notes_el = L._parse(deck["parts"][notes_part])
                        # replace notes body text fully
                        body = None
                        for sp in notes_el.iter(L._p("sp")):
                            nvPr = sp.find(L._p("nvSpPr") + "/" + L._p("nvPr"))
                            if nvPr is None:
                                continue
                            ph = nvPr.find(L._p("ph"))
                            if ph is not None and ph.get("type") == "body":
                                body = sp
                                break
                        if body is not None:
                            L.set_shape_lines(body, op.get("text", "").split("\n"),
                                              None)
                        deck["parts"][notes_part] = L._serialize(notes_el)
                        note = "set_notes"
                    else:
                        note = "set_notes: no notes slide"
                changes.append({"slide": slide_no, "note": note,
                                "reason": e.get("reason", "")})
            deck["parts"][slide_part] = L._serialize(slide_el)

        L.write_deck(deck["parts"], args.out)
        print(json.dumps({"status": "ok", "out": args.out,
                          "changes": changes}, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"status": "failed", "detail": str(e)},
                         ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
