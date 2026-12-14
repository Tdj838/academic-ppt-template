#!/usr/bin/env python3
"""Version management and rollback for deck iteration (pure stdlib).

Keeps versioned copies under <work>/versions/deck-vNNN.pptx plus a
<work>/changelog.json recording what changed and why, so an edited deck can be
compared and rolled back deterministically.

Subcommands:
  save   --deck deck.pptx --work /app/work --label "..." [--from VERSION]
         copies the deck to versions/deck-vNNN.pptx and appends a changelog
         entry; prints the new version number.
  list   --work /app/work
         prints versions + changelog.
  rollback --to N --work /app/work --out /app/output/deck.pptx
         restores versions/deck-vNNN.pptx to --out.
"""
import argparse
import json
import os
import re
import shutil
import sys


def _versions(work):
    d = os.path.join(work, "versions")
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"deck-v(\d+)\.pptx$", f)
        if m:
            out.append((int(m.group(1)), os.path.join(d, f)))
    return out


def _changelog_path(work):
    return os.path.join(work, "changelog.json")


def _load_changelog(work):
    p = _changelog_path(work)
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return []
    return []


def _save_changelog(work, log):
    with open(_changelog_path(work), "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def cmd_save(args):
    if not os.path.exists(args.deck):
        print("deck not found", file=sys.stderr)
        return 2
    os.makedirs(os.path.join(args.work, "versions"), exist_ok=True)
    vs = _versions(args.work)
    next_v = (max(v for v, _ in vs) + 1) if vs else 1
    dst = os.path.join(args.work, "versions", "deck-v%d.pptx" % next_v)
    shutil.copyfile(args.deck, dst)
    log = _load_changelog(args.work)
    log.append({"version": next_v, "file": "versions/deck-v%d.pptx" % next_v,
                "label": args.label or "", "from_version": args.__dict__.get("from_version")})
    _save_changelog(args.work, log)
    print(json.dumps({"version": next_v, "file": dst}, ensure_ascii=False))
    return 0


def cmd_list(args):
    vs = _versions(args.work)
    log = _load_changelog(args.work)
    print(json.dumps({"versions": [{"version": v, "file": f} for v, f in vs],
                      "changelog": log}, ensure_ascii=False, indent=2))
    return 0


def cmd_rollback(args):
    vs = dict(_versions(args.work))
    if args.to not in vs:
        print("version %d not found; available: %s"
              % (args.to, sorted(vs)), file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    shutil.copyfile(vs[args.to], args.out)
    print(json.dumps({"restored": args.to, "to": args.out}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["save", "list", "rollback"])
    ap.add_argument("--deck", default=None)
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--out", default="/app/output/deck.pptx")
    ap.add_argument("--label", default="")
    ap.add_argument("--to", type=int, default=None)
    ap.add_argument("--from-version", dest="from_version", default=None)
    args = ap.parse_args()
    if args.command == "save":
        return cmd_save(args)
    if args.command == "list":
        return cmd_list(args)
    if args.command == "rollback":
        return cmd_rollback(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
