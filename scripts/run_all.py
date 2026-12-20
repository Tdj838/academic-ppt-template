#!/usr/bin/env python3
"""Orchestrator for the paper-to-academic-ppt skill (pure standard library).

Subcommands:
  start           scan input, write work/brief.md + sources.json + a partial
                  result.json skeleton (status=partial).
  extract         run pdf_extract.py -> work/paper_digest.{json,md}.
  inspect-template  run pptx_lib.inspect_template -> work/template.json.
  build           run build_pptx.py (needs work/slideplan.json).
  render          run render.py on output/deck.pptx.
  finalize        run validate_pptx.py + check_result_contract.py.

The input root is read-only.  All writes go under --work and --out.
"""
import argparse
import json
import os
import posixpath
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def log(m):
    sys.stderr.write("[run_all] %s\n" % m)


def load_json(p):
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def find_files(root, exts, names=None):
    """Recursively find files by extension (and/or exact basename)."""
    found = []
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            full = os.path.join(dirpath, fn)
            if names and fn in names:
                found.append(full)
            elif os.path.splitext(fn)[1].lower() in exts:
                found.append(full)
    return found


def classify(root):
    pdfs = find_files(root, {".pdf"})
    decks = find_files(root, {".pptx", ".potx", ".ppt"})
    imgs = find_files(root, {".png", ".jpg", ".jpeg", ".tif", ".tiff"})
    cases = find_files(root, set(), names={"case.json"})
    tasks = find_files(root, {".md"}, names={"task.md"})
    # any json that carries case_id is a case file
    if not cases:
        for j in find_files(root, {".json"}):
            d = load_json(j)
            if isinstance(d, dict) and d.get("case_id"):
                cases.append(j)
    md = [f for f in find_files(root, {".md", ".txt"}) if f not in tasks]
    return {"pdf": pdfs, "decks": decks, "images": imgs,
            "case": cases, "task": tasks, "other_text": md}


def extract_constraints(case):
    """Best-effort extraction of audience/time/slide-count constraints."""
    out = {}
    if not isinstance(case, dict):
        return out
    keys = ("audience", "time", "time_minutes", "minutes", "duration",
            "slide_count", "max_slides", "slide_limit", "language", "style",
            "template", "paper", "deck", "output_contract", "case_id")
    for k in keys:
        if k in case:
            out[k] = case[k]
    # nested hint: sometimes constraints sit under task/constraints/requirements
    for sub in ("constraints", "requirements", "task"):
        v = case.get(sub)
        if isinstance(v, dict):
            for k in keys:
                if k in v and k not in out:
                    out[k] = v[k]
    return out


def cmd_start(args):
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.out, exist_ok=True)
    inv = classify(args.root)
    case_path = (args.case if args.case and os.path.exists(args.case)
                 else (inv["case"][0] if inv["case"] else None))
    task_path = (args.task if args.task and os.path.exists(args.task)
                 else (inv["task"][0] if inv["task"] else None))
    case = load_json(case_path) if case_path else {}

    case_id = case.get("case_id") if isinstance(case, dict) else None
    if not case_id and case_path:
        case_id = os.path.basename(os.path.dirname(case_path)) or "unknown"

    paper = args.paper or (inv["pdf"][0] if inv["pdf"] else None)
    template = args.template or (inv["decks"][0] if inv["decks"] else None)

    sources = {"case": case_path, "task": task_path, "paper": paper,
               "template": template, "images": inv["images"],
               "other_text": inv["other_text"], "all_pdf": inv["pdf"],
               "all_decks": inv["decks"]}
    with open(os.path.join(args.work, "sources.json"), "w", encoding="utf-8") as f:
        json.dump(sources, f, ensure_ascii=False, indent=2)

    constraints = extract_constraints(case)
    brief = [
        "# Task brief",
        "- case_id: %s" % case_id,
        "- case.json: %s" % case_path,
        "- task.md: %s" % task_path,
        "- paper: %s" % paper,
        "- template/deck: %s" % template,
        "- constraints: %s" % json.dumps(constraints, ensure_ascii=False),
        "- output_contract: %s" % json.dumps(case.get("output_contract")
                                              if isinstance(case, dict) else None,
                                              ensure_ascii=False),
    ]
    with open(os.path.join(args.work, "brief.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(brief) + "\n")

    result = {
        "case_id": case_id,
        "status": "partial",
        "status_reason": "started; awaiting paper extraction and deck build",
        "presentation": {"narrative": [], "slides": [], "deck_file": None,
                         "previews": []},
        "evidence_map": [],
        "artifacts": {},
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "human_confirm": [],
        "contract_answers": {},
        "contract_coverage": {"present": [], "missing": [],
                              "check": {"status": "pending"}},
        "verification": [],
        "run_meta": {"skill": "paper-to-academic-ppt",
                     "python": sys.version.split()[0]},
    }
    with open(os.path.join(args.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    log("wrote work/brief.md, work/sources.json, output/result.json (partial)")


def cmd_extract(args):
    cmd = [sys.executable, os.path.join(HERE, "pdf_extract.py"),
           "--out-dir", args.work,
           "--images-dir", os.path.join(args.work, "figures")]
    paper = _paper_from_work(args)
    if paper and os.path.exists(paper):
        cmd += ["--pdf", paper]
    elif args.text_file:
        cmd += ["--text-file", args.text_file]
    else:
        log("no paper PDF; run extract after locating paper")
        return 2
    return subprocess.call(cmd)


def cmd_inspect_template(args):
    template = _template_from_work(args)
    if not template or not os.path.exists(template):
        log("no template; cannot inspect")
        return 2
    sys.path.insert(0, HERE)
    import pptx_lib
    info = pptx_lib.inspect_template(template)
    with open(os.path.join(args.work, "template.json"), "w",
              encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_build(args):
    template = _template_from_work(args)
    plan = args.plan or os.path.join(args.work, "slideplan.json")
    if not os.path.exists(plan):
        log("slideplan.json not found at %s" % plan)
        return 2
    os.makedirs(args.out, exist_ok=True)
    deck = os.path.join(args.out, "deck.pptx")
    cmd = [sys.executable, os.path.join(HERE, "build_pptx.py"),
           "--template", template, "--plan", plan, "--out", deck]
    if args.images_dir:
        cmd += ["--images-dir", args.images_dir]
    rc = subprocess.call(cmd)
    if rc == 0 and os.path.exists(deck):
        log("deck written: %s" % deck)
    return rc


def cmd_render(args):
    deck = args.deck or os.path.join(args.out, "deck.pptx")
    if not os.path.exists(deck):
        log("deck missing: %s" % deck)
        return 2
    cmd = [sys.executable, os.path.join(HERE, "render.py"),
           "--deck", deck, "--out-dir", os.path.join(args.out, "previews")]
    return subprocess.call(cmd)


def cmd_assemble(args):
    case = args.case or _case_from_work(args)
    if not case or not os.path.exists(case):
        log("case.json not found for assemble")
        return 2
    cmd = [sys.executable, os.path.join(HERE, "assemble_result.py"),
           "--case", case, "--work", args.work, "--out", args.out, "--write"]
    return subprocess.call(cmd)


def cmd_check_plan(args):
    plan = args.plan or os.path.join(args.work, "slideplan.json")
    if not os.path.exists(plan):
        plan = os.path.join(args.work, "retemplate-plan.json")
    if not os.path.exists(plan):
        log("no slideplan/retemplate-plan found")
        return 2
    case = args.case or _case_from_work(args)
    cmd = [sys.executable, os.path.join(HERE, "check_plan.py"), "--plan", plan]
    if case and os.path.exists(case):
        cmd += ["--case", case]
    return subprocess.call(cmd)


def cmd_finalize(args):
    result_path = os.path.join(args.out, "result.json")
    report = {"checks": []}
    case = args.case or _case_from_work(args)
    # quality gate on the slide plan first (science completeness)
    plan = os.path.join(args.work, "slideplan.json")
    if not os.path.exists(plan):
        plan = os.path.join(args.work, "retemplate-plan.json")
    if os.path.exists(plan):
        rc = subprocess.call([sys.executable, os.path.join(HERE, "check_plan.py"),
                              "--plan", plan] +
                             (["--case", case] if case and os.path.exists(case)
                              else []))
        report["checks"].append({"check": "plan_quality_gate",
                                 "result": "pass" if rc == 0 else "warn",
                                 "exit": rc})
    # auto-assemble a complete result.json from actual artifacts first
    if case and os.path.exists(case):
        subprocess.call([sys.executable, os.path.join(HERE, "assemble_result.py"),
                         "--case", case, "--work", args.work, "--out", args.out,
                         "--write"])
    # structural deck validation
    deck = args.deck or os.path.join(args.out, "deck.pptx")
    if os.path.exists(deck):
        rc = subprocess.call([sys.executable, os.path.join(HERE, "validate_pptx.py"),
                              deck])
        report["checks"].append({"check": "deck_structural",
                                 "result": "pass" if rc == 0 else "fail",
                                 "exit": rc})
    else:
        report["checks"].append({"check": "deck_structural",
                                 "result": "fail", "detail": "no deck"})
    # contract check
    if case and os.path.exists(case) and os.path.exists(result_path):
        rc = subprocess.call([sys.executable,
                              os.path.join(HERE, "check_result_contract.py"),
                              "--case", case, "--result", result_path,
                              "--check-files"])
        report["checks"].append({"check": "result_contract",
                                 "result": "pass" if rc == 0 else "fail",
                                 "exit": rc})
    else:
        report["checks"].append({"check": "result_contract",
                                 "result": "skip",
                                 "detail": "no case or result"})
    with open(os.path.join(args.out, "finalize-report.json"), "w",
              encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_edit(args):
    deck = args.deck or os.path.join(args.out, "deck.pptx")
    plan = args.plan or os.path.join(args.work, "editplan.json")
    if not os.path.exists(plan):
        log("editplan.json not found at %s" % plan)
        return 2
    # edit into a new versioned file, never overwrite the source in place
    out_deck = os.path.join(args.out, "deck-edited.pptx")
    cmd = [sys.executable, os.path.join(HERE, "edit_deck.py"),
           "--deck", deck, "--plan", plan, "--out", out_deck]
    return subprocess.call(cmd)


def cmd_diff(args):
    before = args.before or os.path.join(args.out, "deck.pptx")
    after = args.after or os.path.join(args.out, "deck-edited.pptx")
    if not os.path.exists(before) or not os.path.exists(after):
        log("before/after decks missing: %s / %s" % (before, after))
        return 2
    cmd = [sys.executable, os.path.join(HERE, "diff_deck.py"),
           "--before", before, "--after", after,
           "--out", os.path.join(args.out, "deck-diff.json")]
    return subprocess.call(cmd)


def cmd_version(args):
    sub = args.version_sub
    if sub == "save":
        deck = args.deck or os.path.join(args.out, "deck.pptx")
        cmd = [sys.executable, os.path.join(HERE, "version.py"), "save",
               "--deck", deck, "--work", args.work, "--label", args.label or ""]
        return subprocess.call(cmd)
    if sub == "list":
        return subprocess.call([sys.executable, os.path.join(HERE, "version.py"),
                                "list", "--work", args.work])
    if sub == "rollback":
        if args.to is None:
            log("--to required for rollback")
            return 2
        return subprocess.call([sys.executable, os.path.join(HERE, "version.py"),
                                "rollback", "--to", str(args.to),
                                "--work", args.work, "--out",
                                os.path.join(args.out, "deck.pptx")])
    return 2


def cmd_retemplate(args):
    source = args.source or (args.deck or os.path.join(args.out, "source.pptx"))
    template = _template_from_work(args) or args.template
    if not template or not os.path.exists(template):
        log("target template not found")
        return 2
    if not os.path.exists(source):
        log("source deck not found: %s" % source)
        return 2
    out_deck = args.out_deck or os.path.join(args.out, "deck.pptx")
    images_dir = args.images_dir or os.path.join(args.work, "figures")
    cmd = [sys.executable, os.path.join(HERE, "retemplate.py"),
           "--source", source, "--template", template, "--out", out_deck,
           "--images-dir", images_dir,
           "--plan", os.path.join(args.work, "retemplate-plan.json")]
    return subprocess.call(cmd)


def cmd_consistency(args):
    deck = args.deck or os.path.join(args.out, "deck.pptx")
    if not os.path.exists(deck):
        log("deck missing: %s" % deck)
        return 2
    cmd = [sys.executable, os.path.join(HERE, "check_consistency.py"),
           "--deck", deck, "--out", os.path.join(args.out, "consistency.json")]
    return subprocess.call(cmd)


def cmd_layout_check(args):
    deck = args.deck or os.path.join(args.out, "deck.pptx")
    if not os.path.exists(deck):
        log("deck missing: %s" % deck)
        return 2
    cmd = [sys.executable, os.path.join(HERE, "check_layout.py"),
           "--deck", deck, "--out", os.path.join(args.out, "layout-check.json")]
    return subprocess.call(cmd)


def _paper_from_work(args):
    s = load_json(os.path.join(args.work, "sources.json"))
    return s.get("paper") if s else None


def _template_from_work(args):
    s = load_json(os.path.join(args.work, "sources.json"))
    return s.get("template") if s else None


def _case_from_work(args):
    s = load_json(os.path.join(args.work, "sources.json"))
    return s.get("case") if s else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["start", "extract", "inspect-template",
                                        "build", "render", "edit", "diff",
                                        "version", "retemplate", "consistency",
                                        "layout-check", "check-plan", "assemble",
                                        "finalize"])
    ap.add_argument("--root", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--case", default=None)
    ap.add_argument("--task", default=None)
    ap.add_argument("--paper", default=None)
    ap.add_argument("--template", default=None)
    ap.add_argument("--plan", default=None)
    ap.add_argument("--deck", default=None)
    ap.add_argument("--images-dir", default=None)
    ap.add_argument("--text-file", default=None)
    ap.add_argument("--before", default=None)
    ap.add_argument("--after", default=None)
    ap.add_argument("--version-sub", default=None)
    ap.add_argument("--label", default=None)
    ap.add_argument("--to", type=int, default=None)
    ap.add_argument("--source", default=None)
    ap.add_argument("--out-deck", default=None)
    args = ap.parse_args()

    if args.command == "start":
        return cmd_start(args)
    if args.command == "extract":
        return cmd_extract(args)
    if args.command == "inspect-template":
        return cmd_inspect_template(args)
    if args.command == "build":
        return cmd_build(args)
    if args.command == "render":
        return cmd_render(args)
    if args.command == "edit":
        return cmd_edit(args)
    if args.command == "diff":
        return cmd_diff(args)
    if args.command == "version":
        return cmd_version(args)
    if args.command == "retemplate":
        return cmd_retemplate(args)
    if args.command == "consistency":
        return cmd_consistency(args)
    if args.command == "layout-check":
        return cmd_layout_check(args)
    if args.command == "assemble":
        return cmd_assemble(args)
    if args.command == "check-plan":
        return cmd_check_plan(args)
    if args.command == "finalize":
        return cmd_finalize(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
