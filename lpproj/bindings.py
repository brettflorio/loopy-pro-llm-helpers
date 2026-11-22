"""Decode binding triggers, subjects and actions into readable text, and build new ones.

Binding = {"Trigger": str, "Actions": [ {"Identifier", "Subject", "Parameters", "Timing"} ]}
See docs/control-profiles.md for what is confirmed vs. inferred.
"""
from __future__ import annotations

import re

from .project import Project

MIDI_HEX = re.compile(r"^(?:(?P<prefix>[a-z]):)?(?P<hex>(?:[0-9a-f]{2}){1,3})$")
WIDGET_TRIGGER = re.compile(r"^(?P<id>\d+):(?P<gesture>.+)$")
# subjects that name one object: "#12", "#12:RoomSize" (effect parameter), "#12:U:My preset", "Group #4",
# "Group #4:MIDI", "Play Group #64"
SUBJECT_OBJECT = re.compile(r"^(?P<kind>#|Group #|Play Group #)(?P<id>\d+)(?::(?P<rest>.*))?$")
TRACK_INDEX_LIST = re.compile(r"^\d+(?:,\d+)+$")
OBJECT_LIST = re.compile(r"^#\d+(?:,#\d+)+$")   # several objects, e.g. "#58,#54" (tracks)
LITERAL_SUBJECTS = {"All Tracks", "Selected Track", "Gesture Target", "Next Tapped", "All Effects", "Equalizer", "None", ""}


def subject_id(subject: str | None) -> int | None:
    m = SUBJECT_OBJECT.match(subject or "")
    return int(m["id"]) if m else None


def subject_ids(subject: str | None) -> list[int]:
    """Every object a subject names: one ("#12", "Group #4") or several ("#58,#54")."""
    if OBJECT_LIST.match(subject or ""):
        return [int(x[1:]) for x in subject.split(",")]
    i = subject_id(subject)
    return [] if i is None else [i]


# ---------------------------------------------------------------------------------------------- MIDI

def decode_midi(hexstr: str) -> str:
    """'c00a' -> 'PC 10 ch1'; 'b00b7f' -> 'CC 11=127 ch1'; 'ba00' -> 'CC 0 ch11' (any value)."""
    b = bytes.fromhex(hexstr)
    status, ch = b[0] & 0xF0, (b[0] & 0x0F) + 1
    d = list(b[1:])
    if status == 0xC0 and len(d) == 1:
        return f"PC {d[0]} ch{ch}"
    if status == 0xB0:
        return f"CC {d[0]}={d[1]} ch{ch}" if len(d) == 2 else f"CC {d[0]} ch{ch}" if d else f"CC ch{ch}"
    if status == 0x90:
        return f"NoteOn {d[0]} vel {d[1]} ch{ch}" if len(d) == 2 else f"Note {d[0]} ch{ch}" if d else f"Note ch{ch}"
    if status == 0x80:
        return f"NoteOff {d[0]} ch{ch}" if d else f"NoteOff ch{ch}"
    if status == 0xE0:
        return f"PitchBend ch{ch}"
    if status == 0xD0:
        return f"ChannelPressure ch{ch}"
    if status == 0xA0:
        return f"PolyPressure {d[0]} ch{ch}" if d else f"PolyPressure ch{ch}"
    return hexstr


def encode_midi(kind: str, channel: int, d1: int | None = None, d2: int | None = None) -> str:
    """encode_midi('CC', 16, 11, 3) -> 'bf0b03'. Omit d2 for 'any value' triggers / value-carrying sends."""
    status = {"NOTEOFF": 0x80, "NOTE": 0x90, "NOTEON": 0x90, "CC": 0xB0, "PC": 0xC0}[kind.upper()]
    if not 1 <= channel <= 16:
        raise ValueError("channel 1-16")
    parts = [status | (channel - 1)] + [x for x in (d1, d2) if x is not None]
    if any(not 0 <= x <= 127 for x in parts[1:]):
        raise ValueError("data bytes 0-127")
    return bytes(parts).hex()


# ---------------------------------------------------------------------------------------------- triggers & subjects

def describe_trigger(p: Project, trigger: str, device_profile: bool) -> str:
    m = WIDGET_TRIGGER.match(trigger)
    if m:
        o = p.get(int(m["id"]))
        who = o.label() if o else f"#{m['id']} (missing object)"
        return f"{who} → {m['gesture']}"
    m = MIDI_HEX.match(trigger)
    if device_profile and m:
        pre = {"d": " [d: prefix — seen on double-tap/long-press style bindings]"}.get(m["prefix"], f" [{m['prefix']}: prefix]") if m["prefix"] else ""
        return decode_midi(m["hex"]) + pre
    return trigger


def describe_subject(p: Project, subject: str | None) -> str:
    if not subject:
        return ""
    m = SUBJECT_OBJECT.match(subject)
    if m:
        o = p.get(int(m["id"]))
        who = o.label() if o else f"{m['kind']}{m['id']} (missing object)"
        return who + (f" : {m['rest']}" if m["rest"] else "")
    if TRACK_INDEX_LIST.match(subject):
        return f"tracks at indices [{subject}]"
    if OBJECT_LIST.match(subject):
        return "[" + ", ".join((p[i].label() if i in p.objects else f"#{i} (missing object)") for i in subject_ids(subject)) + "]"
    if subject.startswith("Endpoint:"):
        return "MIDI out " + subject[len("Endpoint:"):]
    return subject


def describe_action(p: Project, a: dict) -> str:
    ident, params = a.get("Identifier", "?"), dict(a.get("Parameters") or {})
    subj = describe_subject(p, a.get("Subject"))
    if ident == "Send MIDI" and "Message" in params:
        msg = params.pop("Message")
        params.pop("Message Is Custom", None)
        extra = f" {params}" if params else ""
        return f"Send MIDI {decode_midi(msg)} [{msg}] → {subj}{extra}"
    if ident == "Trigger Widget":
        wa = params.pop("Widget Action", "?")
        if wa == "Value" and params.get("Action") == 1 and "Constant" in params:
            params.pop("Action")
            return f"Trigger Widget {subj} : set value {params.pop('Constant') * 100:.1f}%" + (f" {params}" if params else "")
        return f"Trigger Widget {subj} : {wa}" + (f" {params}" if params else "")
    timing = "" if a.get("Timing", "Sequential") == "Sequential" else f" ({a['Timing']})"
    return f"{ident} {subj}{timing}" + (f" {params}" if params else "")


def is_stale(p: Project, binding: dict) -> bool:
    """True if the trigger refers to an object that no longer exists (deleting a widget in Loopy removes its
    bindings, but older leftovers can linger)."""
    m = WIDGET_TRIGGER.match(binding.get("Trigger", ""))
    return bool(m) and int(m["id"]) not in p.objects


def dangling_subjects(p: Project, binding: dict) -> list[str]:
    out = []
    for a in binding.get("Actions", []):
        if any(i not in p.objects for i in subject_ids(a.get("Subject"))):
            out.append(a["Subject"])
    return out


# ---------------------------------------------------------------------------------------------- builders

def action(identifier: str, subject: str, timing: str = "Sequential", **params) -> dict:
    return {"Identifier": identifier, "Parameters": params, "Subject": subject, "Timing": timing}


def trigger_widget(widget_id: int, widget_action: str, **params) -> dict:
    """widget_action: 'Press', 'Release', 'Retrigger', 'Select#2', 'Value', ...
    Set a slider to 63.2%: trigger_widget(id, 'Value', Action=1, Constant=0.632)   (confirmed)."""
    return action("Trigger Widget", f"#{widget_id}", **{"Widget Action": widget_action, **params})


def send_midi(endpoint: str, message_hex: str) -> dict:
    """endpoint as stored, e.g. 'Endpoint:a1b2c3d4::My Device' (copy it from an existing Send MIDI action)."""
    return action("Send MIDI", endpoint, Message=message_hex, **{"Message Is Custom": False})


def find_binding(profile, trigger: str, create: bool = False) -> dict | None:
    for b in profile.bindings:
        if b["Trigger"] == trigger:
            return b
    if create:
        b = {"Trigger": trigger, "Actions": []}
        profile.bindings.append(b)
        return b
    return None
