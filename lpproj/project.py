"""Read, inspect and safely write Loopy Pro project files (.lpproj).

A .lpproj is a zip. The parts this module understands:
  Project.sqlite                          objects(id, type, contents=JSON) + meta(name, value)
  Control Profile.lpcontrolprofile/...    the internal profile: on-screen gestures, project events
  Control Profiles/<name>.lpcontrolprofile/<device>.MIDI.<Device Name>.controllerprofile
                                          one switchable profile per name and per MIDI device
Everything else (Info.plist, Resources/, Thumbnail.jpg) is carried through untouched.
See docs/format.md.
"""
from __future__ import annotations

import json
import os
import plistlib
import re
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

SQLITE = "Project.sqlite"
INTERNAL_PROFILE_DIR = "Control Profile.lpcontrolprofile/"
PROFILES_DIR = "Control Profiles/"


# ---------------------------------------------------------------------------------------------- objects

@dataclass
class Ref:
    """A reference inside an object's JSON: {"_type": T, "_value": id[, "_weak": true]}."""
    path: str      # JSON path inside the owner, e.g. "tracks[2]" or "group"
    type: str
    id: int
    weak: bool     # back-pointer (e.g. Layer.track); not ownership


@dataclass
class Obj:
    id: int
    type: str
    data: dict
    _original: str = field(default="", repr=False)

    @property
    def title(self) -> str | None:
        return self.data.get("title") if isinstance(self.data.get("title"), str) else None

    def label(self) -> str:
        t = self.title
        return f"{self.type} #{self.id}" + (f" '{t}'" if t else "")

    def refs(self) -> list[Ref]:
        out: list[Ref] = []

        def walk(v: Any, path: str) -> None:
            if isinstance(v, dict):
                if "_type" in v:
                    if isinstance(v.get("_value"), int) and v["_type"] not in VALUE_TAGS:
                        out.append(Ref(path, v["_type"], v["_value"], bool(v.get("_weak"))))
                    else:
                        walk(v.get("_value"), path)   # e.g. a Set of refs; Rect/Color hold plain numbers
                    return
                for k, x in v.items():
                    walk(x, f"{path}.{k}" if path else k)
            elif isinstance(v, list):
                for i, x in enumerate(v):
                    walk(x, f"{path}[{i}]")

        walk(self.data, "")
        return out

    def dirty(self) -> bool:
        return dumps(self.data) != self._original


# tagged values that are data, not references to other objects
VALUE_TAGS = {"Rect", "Color", "Point", "Data", "Set", "TimeRange", "ChannelSet"}


def dumps(o: Any) -> str:
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False)


def ref(type_: str, id_: int, weak: bool = False) -> dict:
    r = {"_type": type_, "_value": id_}
    if weak:
        r["_weak"] = True
    return r


# ---------------------------------------------------------------------------------------------- profiles

@dataclass
class Profile:
    """One .controllerprofile plist: {"Bindings": [...], "Device", "Device Name", "Type"}."""
    entry: str     # zip entry name
    data: dict
    _original: bytes = field(default=b"", repr=False)

    @property
    def internal(self) -> bool:
        return self.entry.startswith(INTERNAL_PROFILE_DIR)

    @property
    def name(self) -> str:
        """'(internal)' or the profile name as shown in Loopy Pro (folder name)."""
        if self.internal:
            return "(internal)"
        return self.entry[len(PROFILES_DIR):].split("/")[0].removesuffix(".lpcontrolprofile")

    @property
    def device(self) -> str:
        return self.data.get("Device Name", "")

    @property
    def bindings(self) -> list[dict]:
        return self.data.setdefault("Bindings", [])

    def dirty(self) -> bool:
        return plistlib.dumps(self.data, fmt=plistlib.FMT_XML) != self._original


# ---------------------------------------------------------------------------------------------- project

class Project:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.entries: dict[str, bytes] = {}
        self.order: list[str] = []
        self.duplicate_entries: list[str] = []
        with zipfile.ZipFile(self.path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                if info.filename in self.entries:
                    self.duplicate_entries.append(info.filename)   # Loopy can append on re-save; last wins
                else:
                    self.order.append(info.filename)
                self.entries[info.filename] = z.read(info)
        if SQLITE not in self.entries:
            raise ValueError(f"{self.path}: no {SQLITE} inside; is this a Loopy Pro project?")

        self._tmp = tempfile.TemporaryDirectory(prefix="lpproj-")
        self._db_path = Path(self._tmp.name) / SQLITE
        self._db_path.write_bytes(self.entries[SQLITE])
        self.db = sqlite3.connect(self._db_path)

        self.objects: dict[int, Obj] = {}
        for id_, type_, contents in self.db.execute("select id, type, contents from objects"):
            text = contents.decode() if isinstance(contents, bytes) else contents
            data = json.loads(text)
            # compare edits against the re-serialized original: Loopy writes floats with more digits than
            # Python, so the raw text would make every untouched object look changed
            self.objects[id_] = Obj(id_, type_, data, dumps(data))
        self.meta = {k: v for k, v in self.db.execute("select name, value from meta")}
        self._new_ids: set[int] = set()

        self.profiles: list[Profile] = []
        for name in self.order:
            if name.endswith(".controllerprofile"):
                raw = self.entries[name]
                self.profiles.append(Profile(name, plistlib.loads(raw), plistlib.dumps(plistlib.loads(raw), fmt=plistlib.FMT_XML)))
        self.info = plistlib.loads(self.entries["Info.plist"]) if "Info.plist" in self.entries else {}

    # ---- lookup
    def __getitem__(self, id_: int) -> Obj:
        return self.objects[id_]

    def get(self, id_: int) -> Obj | None:
        return self.objects.get(id_)

    def of_type(self, *types: str) -> list[Obj]:
        return sorted((o for o in self.objects.values() if o.type in types), key=lambda o: o.id)

    @property
    def project(self) -> Obj:
        (p,) = self.of_type("Project")
        return p

    def scenes(self) -> list[Obj]:
        """Scenes (Loopy Pro 'pages'/'layouts') in project order."""
        return [self[r.id] for r in self.project.refs() if r.path.startswith("scenes")]

    def widgets(self) -> list[Obj]:
        return sorted((o for o in self.objects.values() if o.type.endswith("Widget")), key=lambda o: o.id)

    def find(self, pattern: str, type_suffix: str = "") -> list[Obj]:
        """Objects whose title matches the regex (case-insensitive); optionally filter by type suffix."""
        rx = re.compile(pattern, re.I)
        return [o for o in sorted(self.objects.values(), key=lambda o: o.id)
                if o.type.endswith(type_suffix) and o.title is not None and rx.search(o.title)]

    def incoming(self, id_: int) -> list[tuple[Obj, Ref]]:
        return [(o, r) for o in self.objects.values() for r in o.refs() if r.id == id_]

    def owner_scene(self, id_: int) -> Obj | None:
        for s in self.scenes():
            if any(r.id == id_ for r in s.refs()):
                return s
        return None

    # Project fields that hold shared, project-level objects: a subgraph stops at these (they're not owned
    # by e.g. a channel strip that sends to a bus). Project.effects is only a registry of every effect, so
    # effects stay owned by their strip.
    SHARED_REGISTRIES = ("audioBuses", "auxiliaryOutputBuses", "groups", "scenes", "masterOutputChannel",
                         "clock", "sequence", "currentScene", "keyValueStore")

    def shared_ids(self) -> set[int]:
        return {r.id for r in self.project.refs() if r.path.split("[")[0].split(".")[0] in self.SHARED_REGISTRIES}

    def subgraph(self, root: int, follow_weak: bool = False, stop_at_shared: bool = True) -> list[int]:
        """Ids reachable from root via strong references: what an object 'owns' (e.g. a channel strip).
        By default doesn't descend into shared project-level objects (buses, other groups, scenes...)."""
        shared = self.shared_ids() - {root} if stop_at_shared else set()
        seen, stack = [], [root]
        while stack:
            i = stack.pop()
            if i in seen or i not in self.objects or i in shared:
                continue
            seen.append(i)
            stack.extend(r.id for r in self[i].refs() if follow_weak or not r.weak)
        return seen

    def registrations(self, ids) -> list[str]:
        """Where these objects are listed in Project (copying them means adding them there too)."""
        ids = set(ids)
        return [r.path for r in self.project.refs() if r.id in ids]

    def profile(self, name: str, device: str | None = None) -> list[Profile]:
        return [p for p in self.profiles if p.name == name and (device is None or p.device == device)]

    @property
    def internal_profile(self) -> Profile | None:
        return next((p for p in self.profiles if p.internal), None)

    def all_bindings(self) -> Iterator[tuple[Profile, dict]]:
        for p in self.profiles:
            for b in p.bindings:
                yield p, b

    # ---- mutation
    def new_object(self, type_: str, data: dict) -> Obj:
        """Create an object with the next id (meta.sequence is the last id handed out)."""
        seq = max(int(self.meta.get("sequence", 0)), max(self.objects, default=0)) + 1
        self.meta["sequence"] = seq
        o = Obj(seq, type_, data, "")
        self.objects[seq] = o
        self._new_ids.add(seq)
        return o

    def add_profile(self, name: str, device_id: str, device_name: str, bindings: list | None = None) -> Profile:
        """Create a MIDI device profile (a new `Control Profiles/<name>.lpcontrolprofile/` entry).

        Copy `device_id` from a profile that already works for that device (ids change when a device re-enumerates).
        The profile only runs while active: add `name` to `project.data["activeControlProfileNames"]`, or switch to it
        with a *Switch Control Profile* action.
        """
        if self.profile(name, device_name):
            raise ValueError(f"profile {name!r} for {device_name!r} already exists")
        entry = f"{PROFILES_DIR}{name}.lpcontrolprofile/{device_id}.MIDI.{device_name}.controllerprofile"
        prof = Profile(entry, {"Bindings": list(bindings or []), "Device": device_id, "Device Name": device_name,
                               "Type": "MIDI"})
        last = max((self.order.index(p.entry) for p in self.profiles), default=len(self.order) - 1)
        self.order.insert(last + 1, entry)
        self.entries[entry] = b""
        self.profiles.append(prof)
        return prof

    def delete_object(self, id_: int) -> None:
        self.objects.pop(id_)
        self.db.execute("delete from objects where id=?", (id_,))

    def changes(self) -> dict[str, list[str]]:
        return {
            "objects": [self[i].label() for i in sorted(self.objects) if self[i].dirty() or i in self._new_ids],
            "profiles": [p.entry for p in self.profiles if p.dirty()],
        }

    def save(self, out: str | os.PathLike, overwrite: bool = False) -> Path:
        """Write a new .lpproj. Refuses to overwrite (and never writes over the file it was opened from)."""
        out = Path(out)
        if out.resolve() == self.path.resolve():
            raise ValueError("refusing to overwrite the source project; save under a new name")
        if out.exists() and not overwrite:
            raise FileExistsError(f"{out} exists (pass overwrite=True)")
        for o in self.objects.values():
            if o.dirty() or o.id in self._new_ids:
                blob = dumps(o.data).encode()
                self.db.execute("insert or replace into objects (id, type, contents) values (?, ?, ?)", (o.id, o.type, blob))
        for k, v in self.meta.items():
            self.db.execute("insert or replace into meta (name, value) values (?, ?)", (k, v))
        self.db.commit()
        self.entries[SQLITE] = self._db_path.read_bytes()
        for p in self.profiles:
            if p.dirty():
                self.entries[p.entry] = plistlib.dumps(p.data, fmt=plistlib.FMT_XML)
        tmp = out.with_name(out.name + ".part")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name in self.order:
                z.writestr(name, self.entries[name])
        tmp.replace(out)
        return out

    def close(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def __enter__(self) -> "Project":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
