#!/usr/bin/env python3
"""Add the same action to a gesture of many widgets at once.

The action is JSON in the stored format (see docs/control-profiles.md). Placeholders are filled per widget:
  {id} widget id   {n} 1-based position among the matches (sorted by id)   {title} widget title

  # every widget titled "pad 1".."pad 8": on Press, send CC <n> = 127 on ch 16 to a MIDI output
  python3 examples/add_action.py in.lpproj out.lpproj --widgets '^pad \\d$' --gesture Press --action '{
      "Identifier": "Send MIDI", "Subject": "Endpoint:a1b2c3d4::My Pedal",
      "Parameters": {"Message": "bf{n:02x}7f", "Message Is Custom": false}, "Timing": "Sequential"}'

Copy the Subject (e.g. the MIDI endpoint) from an existing action: `lpproj bindings in.lpproj`.
Use --first to insert before the existing actions instead of after them.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lpproj import Project  # noqa: E402
from lpproj.bindings import describe_action, find_binding  # noqa: E402


def fill(v, ctx):
    if isinstance(v, str):
        return v.format(**ctx)
    if isinstance(v, dict):
        return {k: fill(x, ctx) for k, x in v.items()}
    if isinstance(v, list):
        return [fill(x, ctx) for x in v]
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--widgets", required=True, help="regex on widget titles")
    ap.add_argument("--gesture", required=True, help="e.g. Press, Release, Double-Tap, Long Press, Value, Select#0")
    ap.add_argument("--action", required=True, help="action JSON with optional {id} {n} {title} placeholders")
    ap.add_argument("--first", action="store_true")
    a = ap.parse_args()
    template = json.loads(a.action)

    with Project(a.src) as p:
        widgets = p.find(a.widgets, "Widget")
        if not widgets:
            sys.exit("no widgets match")
        prof = p.internal_profile
        for n, w in enumerate(widgets, 1):
            act = fill(template, {"id": w.id, "n": n, "title": w.title or ""})
            b = find_binding(prof, f"{w.id}:{a.gesture}", create=True)
            b["Actions"].insert(0, act) if a.first else b["Actions"].append(act)
            print(f"{w.label()} → {a.gesture}: + {describe_action(p, act)}")
        p.save(a.out)
        print(f"{len(widgets)} widgets updated → {a.out}")


if __name__ == "__main__":
    main()
