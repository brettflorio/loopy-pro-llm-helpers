"""lpproj command line. Run `python3 -m lpproj --help`."""
from __future__ import annotations

import argparse
import collections
import json
import sys
import zipfile
from pathlib import Path

from . import analysis
from .bindings import describe_action, describe_trigger, is_stale, subject_ids
from .project import Project


def cmd_summary(a):
    with Project(a.project) as p:
        print(f"{p.path.name}  (Loopy Pro build {p.info.get('Build', '?')}, {len(p.objects)} objects, last id {p.meta.get('sequence')})")
        print("object types: " + ", ".join(f"{t} {n}" for t, n in collections.Counter(o.type for o in p.objects.values()).most_common()))
        for s in p.scenes():
            refs = s.refs()
            print(f"\nscene #{s.id} {s.title!r}  {s.data.get('columns')}x{s.data.get('rows')}")
            for r in refs:
                if r.type.endswith("Widget") or r.type == "Track":
                    o = p.get(r.id)
                    if o:
                        print(f"   {o.label()}")
        print("\nprofiles:")
        for pr in p.profiles:
            stale = sum(is_stale(p, b) for b in pr.bindings)
            print(f"   {pr.name!r:28} {pr.device or 'internal':20} {len(pr.bindings)} bindings" + (f" ({stale} stale)" if stale else ""))
        active = p.project.data.get("activeControlProfileNames", {}).get("_value", [])
        print(f"active profiles: {active}")


def cmd_show(a):
    with Project(a.project) as p:
        for id_ in a.ids:
            o = p[id_]
            print(f"# {o.label()}")
            print(json.dumps(o.data, indent=2, ensure_ascii=False))
            if a.refs:
                for r in o.refs():
                    t = p.get(r.id)
                    print(f"  → {r.path}: {t.label() if t else f'missing #{r.id}'}{' (weak)' if r.weak else ''}")
                for src, r in p.incoming(id_):
                    print(f"  ← {src.label()}.{r.path}{' (weak)' if r.weak else ''}")


def cmd_find(a):
    with Project(a.project) as p:
        for o in p.find(a.pattern, a.type or ""):
            s = p.owner_scene(o.id)
            print(f"{o.label()}" + (f"   in scene {s.title!r}" if s else ""))


def cmd_bindings(a):
    with Project(a.project) as p:
        ids = {o.id for o in p.find(a.widget)} if a.widget else None
        for pr in p.profiles:
            if a.profile and pr.name != a.profile:
                continue
            rows = []
            for b in pr.bindings:
                if is_stale(p, b) and not a.stale:
                    continue
                touches = {int(x) for x in [b["Trigger"].split(":")[0]] if x.isdigit()} | {
                    i for ac in b.get("Actions", []) for i in subject_ids(ac.get("Subject"))}
                if ids is not None and not touches & ids:
                    continue
                rows.append(b)
            if not rows:
                continue
            print(f"== profile {pr.name!r}" + (f"  device {pr.device!r}" if not pr.internal else ""))
            for b in rows:
                print(f"  {describe_trigger(p, b['Trigger'], not pr.internal)}   [{b['Trigger']}]")
                for ac in b.get("Actions", []):
                    print(f"      {describe_action(p, ac)}")


def cmd_lint(a):
    with Project(a.project) as p:
        findings = analysis.lint(p)
        for f in findings:
            print(f)
        if not findings:
            print("no findings")
        sys.exit(1 if any(f.level == "error" for f in findings) else 0)


def cmd_quant(a):
    with Project(a.project) as p:
        r = analysis.quant_report(p)
        if a.json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
            return
        print(f"project defaults: {r['project_defaults']}")
        print(f"clock: {r['clock']}")
        for t in r["tracks"]:
            print(f"\n{t['track']}  scenes={t['scenes']}")
            print(f"   track: {t['track_settings'] or '(defaults)'}")
            if t["group"]:
                print(f"   group: {t['group']} {t['group_settings'] or '(defaults)'}")
            for pg in t["play_groups"]:
                print(f"   play group #{pg['id']} mode={pg['mode']} tracks={pg['tracks']} exclusive_with={pg['mutually_exclusive_with']}")
            for o in t["actions_targeting_with_quantization"]:
                print(f"   bound: {o['trigger']} → {o['action']} {o['target']} {o['quantization']}")
        broad = [o for o in r["actions_with_quantization"] if len(o["target_ids"]) != 1]
        if broad:
            print(f"\nactions with quantization that target several tracks at once ({len(broad)}):")
            for o in broad[:60]:
                print(f"   [{o['profile']}] {o['trigger']} → {o['action']} {o['target']} {o['quantization']}")
            if len(broad) > 60:
                print(f"   … {len(broad) - 60} more (use --json)")


def cmd_diff(a):
    with Project(a.a) as x, Project(a.b) as y:
        lines = analysis.diff(x, y)
        print("\n".join(lines) if lines else "no differences in objects or bindings")


def cmd_subgraph(a):
    with Project(a.project) as p:
        ids = p.subgraph(a.id)
        print(f"{p[a.id].label()} owns {len(ids)} objects (strong references):")
        for i in ids:
            print(f"   {p[i].label()}")
        shared = sorted({p[r.id].label() for i in ids for r in p[i].refs() if r.id in p.shared_ids() and r.id != a.id})
        if shared:
            print("uses shared project-level objects (not copied; must exist in the target):")
            for lbl in shared:
                print(f"   {lbl}")
        reg = p.registrations(ids)
        if reg:
            print(f"registered in Project: {', '.join(reg)}")
        outside = sorted({(src.label(), r.path) for i in ids for src, r in p.incoming(i) if src.id not in ids and i != a.id and src.type != "Project"} |
                         {(src.label(), r.path) for src, r in p.incoming(a.id) if src.id not in ids and src.type != "Project"})
        if outside:
            print("referenced from outside (would need re-pointing when copying):")
            for lbl, path in outside:
                print(f"   {lbl}.{path}")
        bound = [(pr.name, b["Trigger"]) for pr, b in p.all_bindings()
                 if not is_stale(p, b) and (b["Trigger"].split(":")[0] in {str(i) for i in ids} or
                                            any(set(subject_ids(ac.get("Subject"))) & set(ids) for ac in b.get("Actions", [])))]
        if bound:
            print(f"bindings that mention these objects: {len(bound)}")
            for name, t in bound[:40]:
                print(f"   {name!r}: {t}")


def cmd_unpack(a):
    out = Path(a.dir)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    with Project(a.project) as p:
        for name in p.order:
            dst = out / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(p.entries[name])
        (out / "objects").mkdir()
        for o in p.objects.values():
            (out / "objects" / f"{o.id}.{o.type}.json").write_text(json.dumps(o.data, indent=2, ensure_ascii=False))
        for pr in p.profiles:
            (out / (pr.entry + ".json")).write_text(json.dumps(pr.data, indent=2, ensure_ascii=False, default=str))
    print(f"unpacked to {out} (objects/*.json and *.controllerprofile.json are read-only views; edit with the Python API)")


def cmd_catalog(a):
    projects = [Project(x) for x in a.projects]
    try:
        c = analysis.catalog(projects)
    finally:
        for p in projects:
            p.close()
    print(json.dumps(c, indent=2) if a.json else analysis.catalog_markdown(c))


def cmd_export(a):
    with Project(a.project) as p:
        doc = {"info": p.info, "meta": p.meta,
               "objects": {o.id: {"type": o.type, **o.data} for o in sorted(p.objects.values(), key=lambda o: o.id)},
               "profiles": {pr.entry: pr.data for pr in p.profiles}}
        print(json.dumps(doc, indent=1, ensure_ascii=False, default=str))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lpproj", description="Inspect and check Loopy Pro .lpproj files (unofficial).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.set_defaults(fn=fn)
        return s

    add("summary", cmd_summary, "scenes, widgets, tracks, profiles").add_argument("project")
    s = add("show", cmd_show, "pretty-print objects by id"); s.add_argument("project"); s.add_argument("ids", type=int, nargs="+")
    s.add_argument("--refs", action="store_true", help="also list outgoing and incoming references")
    s = add("find", cmd_find, "find objects by title (regex)"); s.add_argument("project"); s.add_argument("pattern")
    s.add_argument("--type", help="type suffix, e.g. Widget, Track")
    s = add("bindings", cmd_bindings, "list bindings in readable form"); s.add_argument("project")
    s.add_argument("--profile", help="profile name ('(internal)' for on-screen/project bindings)")
    s.add_argument("--widget", help="only bindings that trigger or target objects whose title matches this regex")
    s.add_argument("--stale", action="store_true", help="include bindings for deleted objects")
    add("lint", cmd_lint, "find broken references, stale bindings, endpoint drift").add_argument("project")
    s = add("quant", cmd_quant, "per-track quantization / play group / sync report"); s.add_argument("project"); s.add_argument("--json", action="store_true")
    s = add("diff", cmd_diff, "objects and bindings that differ between two projects"); s.add_argument("a"); s.add_argument("b")
    s = add("subgraph", cmd_subgraph, "what an object owns (e.g. a channel strip) and what points at it"); s.add_argument("project"); s.add_argument("id", type=int)
    s = add("unpack", cmd_unpack, "extract to a folder, with every object as pretty JSON"); s.add_argument("project"); s.add_argument("dir")
    s = add("catalog", cmd_catalog, "structure-only catalog (no names/values) safe to share in issues"); s.add_argument("projects", nargs="+")
    s.add_argument("--json", action="store_true")
    add("export", cmd_export, "whole project as one JSON document (for reading/grepping)").add_argument("project")

    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except (zipfile.BadZipFile, ValueError, KeyError, FileExistsError) as e:
        sys.exit(f"error: {e}")
