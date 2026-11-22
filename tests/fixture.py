"""Build a tiny synthetic .lpproj that mirrors the real structure, so tests never need anyone's projects."""
import json
import plistlib
import sqlite3
import tempfile
import warnings
import zipfile
from pathlib import Path


def R(t, i, weak=False):
    r = {"_type": t, "_value": i}
    if weak:
        r["_weak"] = True
    return r


OBJECTS = {
    1: ("Project", {"scenes": [R("Scene", 2)], "groups": [R("Group", 6)], "clock": R("Clock", 7),
                    "audioBuses": [R("AudioBus", 8)], "audioSources": [R("HardwareAudioSource", 10)],
                    "effects": [R("Effect", 11)], "activeControlProfileNames": {"_type": "Set", "_value": ["Default"]},
                    "storedUserDefaults": {"playQuantization": 0, "synchronizeLoops": True}}),
    2: ("Scene", {"title": "Main", "columns": 2, "rows": 2, "tracks": [R("Track", 5)],
                  "widgets": [R("ButtonWidget", 3), R("SliderWidget", 4)]}),
    3: ("ButtonWidget", {"title": "init", "frame": {"_type": "Rect", "_value": [0, 0, 0.25, 0.25]},
                         "color": {"_type": "Color", "_value": [0.5, 0.5, 0.5, 1]}}),
    4: ("SliderWidget", {"title": "fs1", "value": 0.25, "type": 0}),
    5: ("Track", {"title": "Loop A", "playQuantization": 2, "layers": []}),
    6: ("Group", {"tracks": {"_type": "Set", "_value": [R("Track", 5)]}, "sends": [R("AudioBusSend", 9)]}),
    7: ("Clock", {"tempo": 120, "beatsPerBar": 4}),
    8: ("AudioBus", {"gain": 1, "postFaderEffects": []}),
    9: ("AudioBusSend", {"amount": 0.5, "bus": R("AudioBus", 8)}),
    10: ("HardwareAudioSource", {"title": "Guitar", "postFaderEffects": [R("Effect", 11)]}),
    11: ("Effect", {"enabled": True}),
}

INTERNAL = {"Device Name": "Internal", "Type": "Internal", "Device": "Internal", "Bindings": [
    {"Trigger": "3:Press", "Actions": [
        {"Identifier": "Trigger Widget", "Subject": "#4", "Timing": "Sequential",
         "Parameters": {"Widget Action": "Value", "Action": 1, "Constant": 0.5}},
        {"Identifier": "Send MIDI", "Subject": "Endpoint:aaaa1111::Pedal", "Timing": "Sequential",
         "Parameters": {"Message": "bf0b02", "Message Is Custom": False}}]},
    {"Trigger": "99:Press", "Actions": [  # stale: object 99 was deleted
        {"Identifier": "Clear Track", "Subject": "#5", "Timing": "Sequential", "Parameters": {}}]},
    {"Trigger": "Load Project", "Actions": [
        {"Identifier": "Trigger Widget", "Subject": "#3", "Timing": "Sequential", "Parameters": {"Widget Action": "Press"}}]},
    {"Trigger": "4:Value", "Actions": [
        {"Identifier": "Send MIDI", "Subject": "Endpoint:bbbb2222::Pedal", "Timing": "Sequential",
         "Parameters": {"Message": "bf01", "Message Is Custom": False}},
        {"Identifier": "Track Play/Stop", "Subject": "All Tracks", "Timing": "Sequential",
         "Parameters": {"Play Quantization": 0.0, "Type": 1}}]},
]}

DEVICE = {"Device Name": "Pedal", "Type": "MIDI", "Device": "cccc3333", "Bindings": [
    {"Trigger": "c00a", "Actions": [
        {"Identifier": "Trigger Widget", "Subject": "#3", "Timing": "Sequential", "Parameters": {"Widget Action": "Press"}}]},
    {"Trigger": "d:c00a", "Actions": [
        {"Identifier": "Trigger Widget", "Subject": "#3", "Timing": "Sequential", "Parameters": {"Widget Action": "Double-Tap"}}]},
]}


def build(path: Path, duplicate_entry: bool = True) -> Path:
    tmp = Path(tempfile.mkdtemp())
    db = sqlite3.connect(tmp / "Project.sqlite")
    db.execute("CREATE TABLE objects (id INTEGER PRIMARY KEY, type TEXT, contents BLOB)")
    db.execute("CREATE TABLE meta (name TEXT UNIQUE, value BLOB)")
    db.execute("CREATE INDEX types ON objects (type)")
    for i, (t, d) in OBJECTS.items():
        db.execute("insert into objects values (?,?,?)", (i, t, json.dumps(d).encode()))
    db.execute("insert into meta values ('sequence', ?)", (max(OBJECTS),))
    db.commit()
    db.close()
    info = plistlib.dumps({"Build": "725", "Version": 0})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Project.sqlite", (tmp / "Project.sqlite").read_bytes())
        z.writestr("Control Profiles/Default.lpcontrolprofile/cccc3333.MIDI.Pedal.controllerprofile", plistlib.dumps(DEVICE))
        z.writestr("Control Profile.lpcontrolprofile/Internal.Internal.controllerprofile", plistlib.dumps(INTERNAL))
        z.writestr("Info.plist", info)
        z.writestr("Resources.plist", plistlib.dumps([]))
        z.writestr("Thumbnail.jpg", b"old")
        if duplicate_entry:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                z.writestr("Thumbnail.jpg", b"new")   # Loopy sometimes appends a second copy
    return path
