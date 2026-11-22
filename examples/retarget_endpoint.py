#!/usr/bin/env python3
"""Point every "Send MIDI" action for a device at one endpoint id.

Loopy Pro stores MIDI outputs as "Endpoint:<id>::<name>". When a device re-enumerates (e.g. new firmware),
it can get a new <id>; actions created before still point at the old one and may send nowhere.
`lpproj lint` warns when one name appears under several ids.

  python3 examples/retarget_endpoint.py in.lpproj out.lpproj --name "My Pedal" --to a1b2c3d4
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lpproj import Project  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--name", required=True, help="device name after the '::'")
    ap.add_argument("--to", required=True, help="the endpoint id to keep (the one that currently works)")
    a = ap.parse_args()
    target = f"Endpoint:{a.to}::{a.name}"

    with Project(a.src) as p:
        changed = collections.Counter()
        for _, b in p.all_bindings():
            for act in b.get("Actions", []):
                s = act.get("Subject") or ""
                if s.startswith("Endpoint:") and s.endswith(f"::{a.name}") and s != target:
                    changed[s] += 1
                    act["Subject"] = target
        if not changed:
            sys.exit("nothing to change")
        for s, n in changed.items():
            print(f"{n} actions: {s} → {target}")
        p.save(a.out)
        print(f"→ {a.out}")


if __name__ == "__main__":
    main()
