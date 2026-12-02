# Recipes

Every recipe writes a **new** file. Then: `lpproj lint new.lpproj`, `lpproj diff old.lpproj new.lpproj`, and open it in Loopy Pro to check before you rely on it.

## Getting a project in and out of Loopy Pro

Export the project from Loopy Pro as a `.lpproj` file and copy it to your computer (AirDrop, Files, a cloud drive). After editing, send it back and open it with Loopy Pro. Use a new file name each time (`… v2.1.lpproj`) so the original stays untouched.

## Look around

```sh
python3 -m lpproj summary  song.lpproj                 # scenes, widgets, tracks, profiles
python3 -m lpproj find     song.lpproj 'reverb'        # objects by title
python3 -m lpproj show     song.lpproj 14448 --refs    # one object, plus what points at it
python3 -m lpproj bindings song.lpproj --widget '^delay$'
python3 -m lpproj export   song.lpproj > song.json     # everything as one JSON document
```

## 1. Bulk-edit MIDI bindings

**Move a controller to another channel, or renumber its messages:**

```sh
python3 examples/remap_midi.py song.lpproj song-ch2.lpproj --device "My Pedal" --channel 1:2
python3 examples/remap_midi.py song.lpproj song-new.lpproj --device "My Pedal" --map c00a=c014 --map c00b=c015
```

**Fix sends that go nowhere after a device changed id** (`lint` reports "appears under 2 endpoint ids"):

```sh
python3 examples/retarget_endpoint.py song.lpproj fixed.lpproj --name "My Pedal" --to a1b2c3d4
```

**Add the same action to many widgets:**

```sh
python3 examples/add_action.py song.lpproj out.lpproj --widgets '^pad \d$' --gesture Press --action '{
  "Identifier": "Send MIDI", "Subject": "Endpoint:a1b2c3d4::My Pedal",
  "Parameters": {"Message": "bf{n:02x}7f", "Message Is Custom": false}, "Timing": "Sequential"}'
```

**Anything else** is a few lines with the Python API:

```python
from lpproj import Project
from lpproj.bindings import find_binding, trigger_widget, encode_midi, send_midi

with Project("song.lpproj") as p:
    init = p.find("^init$", "Widget")[0]
    slider = p.find("^fs1$", "Widget")[0]
    b = find_binding(p.internal_profile, f"{init.id}:Press", create=True)
    b["Actions"].append(trigger_widget(slider.id, "Value", Action=1, Constant=0.632))   # set slider to 63.2%
    print(p.changes())
    p.save("song v2.lpproj")
```

To learn the stored form of an action you don't know yet, make it once in Loopy Pro and diff (see [CONTRIBUTING](../CONTRIBUTING.md#the-experiment-loop)).

## 2. Find bugs in a project

```sh
python3 -m lpproj lint song.lpproj
```

Reports broken references, actions that target deleted objects, repeated triggers, MIDI outputs split across endpoint ids, audio segments whose file is missing, and an out-of-date `meta.sequence`.

**"These loops shouldn't be quantized together, but are":**

```sh
python3 -m lpproj quant song.lpproj          # or --json
```

Per track, it shows the track's own overrides, its group's settings, its play groups (and which they exclude), and **every bound action that starts or stops it with its own quantization**. Then the project defaults, and actions that hit several tracks at once (`All Tracks`, `#a,#b`, play groups). Things to look for:
- tracks sharing a group whose `synchronizeLoops` / `playQuantization` is set;
- an *Assign Clip Settings* or *Track Play/Stop* action on `All Tracks` that rewrites quantization at runtime;
- play groups that hold both loops (`mode`, `mutually_exclusive_with`).

The numeric quantization values aren't fully mapped yet ([format.md](format.md#projectstoreduserdefaults)), so compare tracks with each other rather than reading the numbers in isolation.

## 3. Copy channel strips or pages between projects (groundwork)

Not automated yet. Here's what a copy involves and what the tools already show:

```sh
python3 -m lpproj subgraph song.lpproj 621     # e.g. a HardwareAudioSource (input strip)
```

lists:
1. **What the strip owns:** the objects to copy (effects, sends, tracks for a group…). It stops at shared, project-level objects.
2. **Shared objects it uses** (buses, other groups): these must already exist in the target, or be mapped to an equivalent there.
3. **Registries** it's listed in (`Project.audioSources`, `effects`, `mixerChannelsOrder`…): the copies must be added there too.
4. **References from outside** (scenes listing its tracks, sequence entries): decide whether to re-create them in the target.
5. **Bindings** that trigger or target these objects: copy them with the ids remapped.

A copy tool then has to:
- allocate new ids from the target's `meta.sequence`;
- rewrite every `{"_type","_value"}` reference inside the copied objects;
- copy `Resources/` files for any `AudioSegment.resourceId` and any `Effect.resourcePath`;
- carry over the bindings, rewriting `<id>:` triggers and `#<id>` / `Group #<id>` subjects.

The `Project` API (`subgraph`, `registrations`, `incoming`, `new_object`, `save`) covers all of these. What's missing is testing which references Loopy Pro needs to load the copy cleanly. Contributions welcome. Start with a strip that has one effect and no sends, then a page of widgets.

## 4. Make Loopy Pro report what it does (feedback to a controller)

If your controller can receive MIDI and show or log it, have Loopy Pro tell it what actually happens. Append a
*Send MIDI* action to the follow actions of the events you care about (a track's `Begin Initial Record`, `Finish
Initial Record`, `Play`, `Stop`, `Clear`, `Begin Overdub`, `Finish Overdub`; a stepped dial's `Select#n`; `Load
Project`), each sending a distinct message (for example CC *n* = an event number on a channel the controller
listens to). Copy the endpoint string of an existing working *Send MIDI* (see the pitfall about endpoint ids).

```python
from lpproj import Project
from lpproj.bindings import find_binding

p = Project("Song v1.lpproj")
ip = p.internal_profile
send = {"Identifier": "Send MIDI", "Subject": "Endpoint:<id>::<device>", "Timing": "Sequential",
        "Parameters": {"Message": "bf1501"}, "Time Quantum Flags": 2}   # CC21=1 ch16; flags: as LP writes on follow actions
find_binding(ip, "<track id>:Begin Initial Record", create=True)["Actions"].append(send)
p.save("Song v1.1.lpproj")
```

Two uses:
- **Feedback:** LEDs and displays that follow the looper's real state instead of guessing from the controller's
  own presses.
- **Debugging:** if the controller logs every press it sends *and* every report it receives with a millisecond
  timestamp, one session's log shows exactly what each press did and when. This is the fastest way to answer
  "why did that wait / not stop / stop the wrong loop".

What one such log showed (🔶 seen in one project, not exhaustive):
- A section started behind a playing one reports `Play` at the press; in other cases `Play` arrived seconds later.
  Don't time anything from `Play`/`Stop` alone.
- When starting one section ends another's first recording, the new section's `Play`/`Begin Initial Record`
  arrives ~20–35 ms *before* the old one's `Finish`, and no `Stop` is sent for the old one. Counters moved by
  begin/finish pairs drift because of this ordering.
- A stepped dial's *Select Continuous* runs the selected step's actions; selecting a step whose actions include
  *Assign Clip Settings* on all tracks also changes the project's defaults for new clips.
- LP's MIDI double-tap binding fires 30–175 ms *after* the single binding of the second tap, so both taps' own
  actions still happen (two *Tap Tempo*s, two preset loads). If that matters, detect the double tap in the
  controller and send one message instead.
- *Cancel Pending Actions* followed by *Cancel Count Ins And Outs* (the form LP's own Verse-Chorus Looper example
  uses) clears queued starts and stops before, e.g., clearing a clip.
