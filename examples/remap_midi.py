#!/usr/bin/env python3
"""Bulk-remap the MIDI triggers of a device's control profiles.

  # everything the device sends on channel 1 now arrives on channel 2
  python3 examples/remap_midi.py in.lpproj out.lpproj --device "My Pedal" --channel 1:2

  # explicit message map (hex as stored, see docs/control-profiles.md), e.g. PC 10 -> PC 20 on ch1
  python3 examples/remap_midi.py in.lpproj out.lpproj --device "My Pedal" --map c00a=c014 --map c00b=c015

Add --profile NAME to touch only one profile. Prints every change; writes a new file, never the input.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lpproj import Project  # noqa: E402
from lpproj.bindings import MIDI_HEX, decode_midi  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--device", required=True, help="Device Name as shown by `lpproj summary`")
    ap.add_argument("--profile", help="only this profile (default: all of the device's profiles)")
    ap.add_argument("--channel", help="FROM:TO, e.g. 1:2")
    ap.add_argument("--map", action="append", default=[], help="OLDHEX=NEWHEX (repeatable)")
    a = ap.parse_args()
    mapping = dict(m.lower().split("=") for m in a.map)
    ch_from, ch_to = (int(x) for x in a.channel.split(":")) if a.channel else (None, None)

    with Project(a.src) as p:
        profiles = [pr for pr in p.profiles if not pr.internal and pr.device == a.device and (not a.profile or pr.name == a.profile)]
        if not profiles:
            sys.exit(f"no profiles for device {a.device!r}; devices: {sorted({pr.device for pr in p.profiles if not pr.internal})}")
        n = 0
        for pr in profiles:
            existing = {b["Trigger"] for b in pr.bindings}
            for b in pr.bindings:
                m = MIDI_HEX.match(b["Trigger"])
                if not m:
                    continue
                hexs = mapping.get(m["hex"], m["hex"])
                if ch_from and (int(hexs[:2], 16) & 0x0F) == ch_from - 1:
                    hexs = f"{(int(hexs[:2], 16) & 0xF0) | (ch_to - 1):02x}" + hexs[2:]
                new = (f"{m['prefix']}:" if m["prefix"] else "") + hexs
                if new != b["Trigger"]:
                    if new in existing:
                        sys.exit(f"[{pr.name}] {new} already has a binding; refusing to create a duplicate trigger")
                    print(f"[{pr.name}] {b['Trigger']} ({decode_midi(m['hex'])}) → {new} ({decode_midi(hexs)})")
                    existing.discard(b["Trigger"])
                    existing.add(new)
                    b["Trigger"] = new
                    n += 1
        if not n:
            sys.exit("nothing to change")
        p.save(a.out)
        print(f"{n} triggers remapped → {a.out}")


if __name__ == "__main__":
    main()
