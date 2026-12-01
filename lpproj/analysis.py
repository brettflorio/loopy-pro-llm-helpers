"""Checks and reports: lint, quantization audit, diff, structure catalog."""
from __future__ import annotations

import base64
import collections
import json
import plistlib
import re
from dataclasses import dataclass

from .bindings import (LITERAL_SUBJECTS, MIDI_HEX, SUBJECT_OBJECT, TRACK_INDEX_LIST, WIDGET_TRIGGER, dangling_subjects,
                       describe_action, describe_subject, describe_trigger, is_stale, subject_ids, OBJECT_LIST)
from .project import Project, dumps


# ---------------------------------------------------------------------------------------------- lint

@dataclass
class Finding:
    level: str     # error | warn | info
    message: str

    def __str__(self) -> str:
        return f"[{self.level}] {self.message}"


def lint(p: Project) -> list[Finding]:
    f: list[Finding] = []
    if p.duplicate_entries:
        f.append(Finding("info", f"zip has duplicate entries (Loopy appended on re-save; last copy wins): "
                                 f"{sorted(set(p.duplicate_entries))}. Saving with this tool writes one copy."))
    seq = int(p.meta.get("sequence", 0))
    if p.objects and seq < max(p.objects):
        f.append(Finding("error", f"meta.sequence {seq} < highest object id {max(p.objects)}: new objects would collide"))

    reachable = set(p.subgraph(p.project.id, stop_at_shared=False))
    for o in p.objects.values():
        for r in o.refs():
            if r.id not in p.objects:
                f.append(Finding("error" if not r.weak else "warn", f"{o.label()}.{r.path} → missing {r.type} #{r.id}"))
            elif p[r.id].type != r.type:
                f.append(Finding("warn", f"{o.label()}.{r.path} says {r.type} but #{r.id} is {p[r.id].type}"))
    orphans = [o for o in p.objects.values() if o.id not in reachable]
    if orphans:
        kinds = collections.Counter(o.type for o in orphans)
        f.append(Finding("info", f"{len(orphans)} objects not reachable from Project by strong refs: {dict(kinds)}"))

    stale = collections.Counter()
    for prof, b in p.all_bindings():
        if is_stale(p, b):
            stale[prof.name] += 1
            continue
        for s in dangling_subjects(p, b):
            f.append(Finding("warn", f"profile {prof.name!r} {describe_trigger(p, b['Trigger'], not prof.internal)}: action targets missing {s}"))
    for name, n in stale.items():
        f.append(Finding("info", f"profile {name!r}: {n} bindings for deleted objects (harmless leftovers; Loopy keeps most of them)"))

    for prof in p.profiles:
        trig = collections.Counter(b["Trigger"] for b in prof.bindings)
        for t, n in trig.items():
            if n > 1:
                f.append(Finding("warn", f"profile {prof.name!r} ({prof.device or 'internal'}): {n} bindings share trigger {t!r}"))

    # the same device name behind several endpoint ids usually means a device was re-enumerated
    eps = collections.defaultdict(collections.Counter)
    for _, b in p.all_bindings():
        for a in b.get("Actions", []):
            s = a.get("Subject") or ""
            if s.startswith("Endpoint:"):
                ident, _, name = s[len("Endpoint:"):].partition("::")
                eps[name][ident] += 1
    for name, ids in eps.items():
        if len(ids) > 1:
            f.append(Finding("warn", f"MIDI output {name!r} appears under {len(ids)} endpoint ids {dict(ids)}; "
                                     "sends to an old id may go nowhere"))

    resources = {n.split("/", 1)[1] for n in p.order if n.startswith("Resources/")}
    stems = {r.rsplit(".", 1)[0].split(" #")[0] for r in resources}
    for o in p.of_type("AudioSegment"):
        rid = o.data.get("resourceId")
        if rid and rid not in stems:
            if o.id in reachable:
                f.append(Finding("error", f"{o.label()} uses audio {rid} but Resources/ has no such file"))
            else:
                f.append(Finding("info", f"unused {o.label()} refers to audio {rid} that isn't in Resources/ (leftover)"))
    return f


# ---------------------------------------------------------------------------------------------- quantization

QUANT_TRACK_KEYS = ["playQuantization", "stopQuantization", "phaseLocked", "quantizedRecording", "holdToPlay", "type", "loop"]
QUANT_GROUP_KEYS = ["playQuantization", "stopQuantization", "oneShotQuantization", "synchronizeLoops", "timeStretchLoops"]
QUANT_DEFAULT_KEYS = ["playQuantization", "stopQuantization", "oneShotQuantization", "synchronizeLoops",
                      "quantizedRecording", "secondQuantization", "sceneSwitchQuantization", "playToggleOnTap"]


def quant_report(p: Project) -> dict:
    """Everything that plausibly decides when a track starts/stops, per track. Raw values; absent = default."""
    defaults = p.project.data.get("storedUserDefaults") or {}
    group_of = {}
    for g in p.of_type("Group"):
        for r in g.refs():
            if r.path.startswith("tracks"):
                group_of[r.id] = g
    playgroups = collections.defaultdict(list)
    for pg in p.of_type("PlayGroup"):
        for r in pg.refs():
            if r.path.startswith("tracks"):
                playgroups[r.id].append(pg)
    scenes = collections.defaultdict(list)
    for s in p.scenes():
        for r in s.refs():
            if r.type == "Track":
                scenes[r.id].append(s.title or f"#{s.id}")
    # actions that start/stop tracks with their own quantization override the track/group settings
    overrides = []
    for prof, b in p.all_bindings():
        if is_stale(p, b):
            continue
        for a in b.get("Actions", []):
            q = {k: v for k, v in (a.get("Parameters") or {}).items() if "uantiz" in k}
            if q:
                overrides.append({"profile": prof.name, "trigger": describe_trigger(p, b["Trigger"], not prof.internal),
                                  "action": a.get("Identifier"), "target": describe_subject(p, a.get("Subject")),
                                  "target_ids": subject_ids(a.get("Subject")), "quantization": q})
    rows = []
    for t in p.of_type("Track"):
        g = group_of.get(t.id)
        rows.append({
            "track": t.label(),
            "scenes": scenes.get(t.id, []),
            "track_settings": {k: t.data[k] for k in QUANT_TRACK_KEYS if k in t.data},
            "group": g.label() if g else None,
            "group_settings": {k: g.data[k] for k in QUANT_GROUP_KEYS if g and k in g.data},
            "play_groups": [{"id": pg.id, "mode": pg.data.get("mode"),
                             "tracks": [r.id for r in pg.refs() if r.path.startswith("tracks")],
                             "mutually_exclusive_with": [r.id for r in pg.refs() if r.path.startswith("mutuallyExclusiveGroups")]}
                            for pg in playgroups.get(t.id, [])],
            "actions_targeting_with_quantization": [o for o in overrides if set(o["target_ids"]) &
                                                    {t.id, g.id if g else None, *(pg.id for pg in playgroups.get(t.id, []))}],
        })
    return {"project_defaults": {k: defaults[k] for k in QUANT_DEFAULT_KEYS if k in defaults},
            "clock": next((o.data for o in p.of_type("Clock")), {}), "tracks": rows,
            "actions_with_quantization": overrides}


# ---------------------------------------------------------------------------------------------- diff

def decode_data(v):
    """An embedded {"_type":"Data"} value: base64 of a binary plist (effect state) or raw bytes."""
    raw = base64.b64decode(v["_value"])
    try:
        return plistlib.loads(raw)
    except Exception:
        return f"<{len(raw)} bytes>"


def _is_ref(v) -> bool:
    return isinstance(v, dict) and "_type" in v and isinstance(v.get("_value"), int)


def _flat(o, prefix=""):
    if isinstance(o, dict):
        if o.get("_type") == "Data" and isinstance(o.get("_value"), str):
            yield from _flat(decode_data(o), prefix + "⟨decoded⟩")
            return
        if o.get("_type") == "Set":
            o = o.get("_value", [])
        else:
            for k, v in o.items():
                yield from _flat(v, f"{prefix}.{k}" if prefix else k)
            return
    if isinstance(o, list):
        if o and all(_is_ref(v) for v in o):   # reference lists: compare as sets (order is layout noise)
            yield prefix + "{refs}", frozenset(f"{v['_type']} #{v['_value']}" for v in o)
            return
        for i, v in enumerate(o):
            yield from _flat(v, f"{prefix}[{i}]")
    elif isinstance(o, bytes):
        yield prefix, f"<{len(o)} bytes, hash {hash(o) & 0xffff:04x}>"
    else:
        yield prefix, o


def _show(v) -> str:
    if isinstance(v, frozenset):
        return "{" + ", ".join(sorted(v)) + "}"
    r = repr(v)
    return r if len(r) <= 60 else r[:57] + "..."


def _field_changes(x: dict, y: dict) -> list[str]:
    fx, fy = dict(_flat(x)), dict(_flat(y))
    out = []
    for k in sorted(set(fx) | set(fy)):
        a, b = fx.get(k, "∅"), fy.get(k, "∅")
        if a == b:
            continue
        if isinstance(a, frozenset) and isinstance(b, frozenset):
            parts = ([f"+{_show(frozenset(b - a))}"] if b - a else []) + ([f"-{_show(frozenset(a - b))}"] if a - b else [])
            if parts:
                out.append(f"{k}: " + " ".join(parts))
        else:
            out.append(f"{k}: {_show(a)} → {_show(b)}")
    return out


def _canon(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), default=str)


def diff(a: Project, b: Project, max_fields: int = 8) -> list[str]:
    out = []
    for i in sorted(set(a.objects) | set(b.objects)):
        x, y = a.get(i), b.get(i)
        if x and not y:
            out.append(f"- {x.label()}")
        elif y and not x:
            out.append(f"+ {y.label()}")
        elif _canon(x.data) != _canon(y.data):
            changes = _field_changes(x.data, y.data)
            if changes:
                more = f"; … +{len(changes) - max_fields} more" if len(changes) > max_fields else ""
                out.append(f"~ {y.label()}: " + "; ".join(changes[:max_fields]) + more)
    stale_removed = 0
    removed = collections.OrderedDict()   # (where, object label) -> [gesture, ...]
    # key profiles by (profile name, device name): the device id in the file name changes when a
    # device re-enumerates, and that shouldn't show every binding as removed and re-added
    def pkey(pr):
        return (pr.name, pr.device)
    ids_a = {pkey(pr): pr.data.get("Device") for pr in a.profiles}
    for pr in b.profiles:
        old_id = ids_a.get(pkey(pr))
        if old_id and old_id != pr.data.get("Device"):
            out.append(f"~ profile {pr.name!r} / {pr.device}: device id {old_id} → {pr.data.get('Device')}")
    pa = {(*pkey(pr), bd["Trigger"]): (pr, bd) for pr, bd in a.all_bindings()}
    pb = {(*pkey(pr), bd["Trigger"]): (pr, bd) for pr, bd in b.all_bindings()}
    for key in sorted(set(pa) | set(pb)):
        x, y = pa.get(key), pb.get(key)
        proj, (prof, bd) = (b, y) if y else (a, x)
        where = f"profile {prof.name!r}{' / ' + prof.device if prof.device and not prof.internal else ''}"
        trig = describe_trigger(proj, key[2], not prof.internal)
        if (not x or is_stale(a, x[1])) and (not y or is_stale(b, y[1])):
            stale_removed += bool(x and not y)
            continue
        if x and not y:
            obj, _, gesture = trig.partition(" → ")
            removed.setdefault((where, obj if gesture else trig), []).append(gesture)
        elif y and not x:
            out.append(f"+ binding {where}: {trig}: " + " | ".join(describe_action(b, ac) for ac in bd["Actions"]))
        elif _canon(x[1]) != _canon(y[1]):
            out.append(f"~ binding {where}: {trig}\n" + "\n".join(f"      {describe_action(b, ac)}" for ac in bd["Actions"]))
    for (where, obj), gestures in removed.items():
        g = [x for x in gestures if x]
        out.append(f"- binding {where}: {obj}" + (f" → {', '.join(g)}" if g else ""))
    if stale_removed:
        out.append(f"  ({stale_removed} bindings for already-deleted objects were dropped)")
    return out


# ---------------------------------------------------------------------------------------------- catalog

ENUM_STRING_PARAMS = {"Widget Action", "Timing"}   # string values safe to share (no user content)


def _kind(v) -> str:
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return v.get("_type", "dict") + ("(weak)" if v.get("_weak") else "") if "_type" in v else "dict"
    return type(v).__name__


def _subject_kind(s: str | None) -> str:
    if not s:
        return "(empty)"
    m = SUBJECT_OBJECT.match(s)
    if m:
        rest = m["rest"]
        tail = "" if rest is None else ":U:<user preset name>" if rest.startswith("U:") else ":MIDI" if rest == "MIDI" else ":<parameter id>"
        return f"{m['kind']}<id>{tail}"
    if TRACK_INDEX_LIST.match(s):
        return "<comma-separated track indices>"
    if OBJECT_LIST.match(s):
        return "#<id>,#<id>,… (several objects)"
    if s.startswith("Endpoint:"):
        return "Endpoint:<id>::<device name>"
    if s.startswith("Plugin:"):
        return "Plugin:#<plugin id>,<n>,<n>"
    return s if s in LITERAL_SUBJECTS else "<name, e.g. a control profile>"


def catalog(projects: list[Project]) -> dict:
    """Structure only (types, field names, parameter keys, gesture names); no titles, names or values."""
    fields = collections.defaultdict(lambda: collections.defaultdict(set))
    actions = collections.defaultdict(lambda: {"count": 0, "params": collections.defaultdict(set), "subjects": set()})
    triggers = collections.defaultdict(set)
    builds = set()
    for p in projects:
        builds.add(str(p.info.get("Build", "?")))
        for o in p.objects.values():
            for k, v in o.data.items():
                fields[o.type][k].add(_kind(v))
        for prof, b in p.all_bindings():
            t = b["Trigger"]
            m = WIDGET_TRIGGER.match(t)
            if m:
                o = p.get(int(m["id"]))
                gesture = re.sub(r"#\d+$", "#N", m["gesture"])
                triggers[f"{o.type if o else '(object since deleted)'}"].add(gesture)
            elif not prof.internal and MIDI_HEX.match(t):
                mm = MIDI_HEX.match(t)
                kind = {0x80: "NoteOff", 0x90: "Note", 0xA0: "PolyPressure", 0xB0: "CC", 0xC0: "PC", 0xD0: "ChannelPressure", 0xE0: "PitchBend"}.get(int(mm["hex"][:2], 16) & 0xF0, "other")
                triggers["MIDI (device profile)"].add((f"{mm['prefix']}:" if mm["prefix"] else "") + f"{kind} ({len(mm['hex']) // 2} bytes)")
            else:
                triggers["project-level"].add(re.sub(r"^\d+", "<id>", t))
            for a in b.get("Actions", []):
                e = actions[a.get("Identifier", "?")]
                e["count"] += 1
                e["subjects"].add(_subject_kind(a.get("Subject")))
                for k, v in (a.get("Parameters") or {}).items():
                    e["params"][k].add(re.sub(r"#\d+$", "#N", v) if k in ENUM_STRING_PARAMS and isinstance(v, str)
                                       else (v if isinstance(v, (int, bool)) and not isinstance(v, float) and abs(v) < 16 else _kind(v)))
                if a.get("Timing") and a["Timing"] != "Sequential":
                    e["params"]["(Timing)"].add(a["Timing"])
    srt = lambda s: sorted(s, key=str)
    return {
        "loopy_builds": sorted(builds),
        "object_fields": {t: {k: srt(v) for k, v in sorted(fs.items())} for t, fs in sorted(fields.items())},
        "triggers": {k: srt(v) for k, v in sorted(triggers.items())},
        "actions": {k: {"count": v["count"], "subjects": srt(v["subjects"]), "params": {pk: srt(pv) for pk, pv in sorted(v["params"].items())}}
                    for k, v in sorted(actions.items())},
    }


def catalog_markdown(c: dict) -> str:
    o = [f"_Loopy Pro builds seen: {', '.join(c['loopy_builds'])}_", "", "## Triggers", "", "| Source | Trigger forms |", "|---|---|"]
    o += [f"| {k} | {', '.join(f'`{x}`' for x in v)} |" for k, v in c["triggers"].items()]
    o += ["", "## Actions", "", "| Identifier | Uses | Subject | Parameters (observed values or types) |", "|---|---|---|---|"]
    for k, v in c["actions"].items():
        params = "; ".join(f"`{pk}`: {', '.join(map(str, pv))}" for pk, pv in v["params"].items()) or "—"
        o.append(f"| {k} | {v['count']} | {', '.join(f'`{s}`' for s in v['subjects'])} | {params} |")
    o += ["", "## Object fields", "", "| Type | Fields (JSON kinds) |", "|---|---|"]
    for t, fs in c["object_fields"].items():
        o.append(f"| {t} | " + ", ".join(f"`{k}`:{'/'.join(v)}" for k, v in fs.items()) + " |")
    return "\n".join(o) + "\n"
