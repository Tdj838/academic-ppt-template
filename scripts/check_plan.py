#!/usr/bin/env python3
"""Quality gate for slideplan.json / retemplate-plan.json (pure stdlib).

Checks the science/completeness rules the rubric grades, BEFORE the deck is
built or finalized, so the model can fix omissions cheaply:

  - case_id present
  - page count <= case.max_slides
  - every slide has a non-empty claim, at least one evidence item, non-empty
    speaker_notes, and at least one content item
  - evidence items carry a ref and a locator

Exit 0 = pass, 1 = issues found (printed), 2 = cannot read input.
"""
import argparse
import json
import os
import sys


def load(p):
    if not p or not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    plan = load(args.plan)
    if plan is None:
        print("cannot read plan", file=sys.stderr)
        return 2

    case = load(args.case) if args.case else None
    max_slides = None
    if case and isinstance(case, dict):
        max_slides = case.get("max_slides")

    issues = []
    slides = plan.get("slides", [])
    if not plan.get("case_id"):
        issues.append("case_id missing in plan")
    if max_slides and len(slides) > max_slides:
        issues.append("page count %d > max_slides %d" % (len(slides), max_slides))
    if not slides:
        issues.append("no slides")

    NON_EVIDENCE = {"cover", "agenda", "thanks", "section", "divider", "title"}
    for i, s in enumerate(slides):
        n = i + 1
        purpose = (s.get("purpose") or "").strip().lower()
        needs_evidence = purpose not in NON_EVIDENCE and not (n == 1 and purpose == "")
        if not s.get("claim"):
            issues.append("slide %d: missing claim" % n)
        ev = s.get("evidence", [])
        if needs_evidence and not ev:
            issues.append("slide %d: no evidence" % n)
        elif ev:
            for e in ev:
                if isinstance(e, dict) and not (e.get("ref") or e.get("locator")):
                    issues.append("slide %d: evidence missing ref/locator" % n)
        if not s.get("speaker_notes"):
            issues.append("slide %d: no speaker_notes" % n)
        if not s.get("items"):
            issues.append("slide %d: no items" % n)

    report = {
        "plan": args.plan,
        "slides": len(slides),
        "max_slides": max_slides,
        "issue_count": len(issues),
        "issues": issues,
        "ok": not issues,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
