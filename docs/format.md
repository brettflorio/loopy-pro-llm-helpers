# The .lpproj format

What's inside a Loopy Pro project file, as worked out from real projects. Nothing here comes from Loopy Pro's developer; the format can change in any release.

**Confidence labels** used throughout these docs:

| Label | Meaning |
|---|---|
| ✅ confirmed | Changed with these tools, loaded in Loopy Pro, behaved as described |
| 🔶 inferred | Consistent with every project examined, but not tested by editing |
| ❓ unknown | Seen, but the meaning isn't known yet. Contributions welcome (see [CONTRIBUTING](../CONTRIBUTING.md)) |

Observed with Loopy Pro build **725** (`Info.plist` → `Build`).

## Container

A `.lpproj` is a **zip archive** (deflate, no directory entries). ✅ Loopy Pro accepts a re-zipped project with the same entries.

| Entry | Format | What it holds |
|---|---|---|
| `Project.sqlite` | SQLite 3 | Every object in the project: scenes, widgets, tracks, mixer, effects… ([below](#projectsqlite)) |
| `Control Profile.lpcontrolprofile/Internal.Internal.controllerprofile` | XML plist | The **internal** profile: actions bound to on-screen gestures and project events ([control-profiles.md](control-profiles.md)) |
| `Control Profiles/<Profile name>.lpcontrolprofile/<device id>.MIDI.<Device Name>.controllerprofile` | XML plist | One file per named control profile **per MIDI device**: actions bound to incoming MIDI |
| `Info.plist` | XML plist | `Build` (string), `Date`, `Version` |
| `Resources.plist` | XML plist | Array of the file names under `Resources/` |
| `Resources/<UUID>.m4a` | AAC audio | Recorded or imported audio. Referenced by `AudioSegment.resourceId` |
| `Resources/<UUID> #0.700958x.m4a` | AAC audio | 🔶 A cached time-stretched rendering of the same audio (the number is the rate) |
| `Resources/<hash>.moduleState` | binary plist | 🔶 Full Audio Unit state for an effect (referenced by `Effect.resourcePath`) |
| `Thumbnail.jpg` | JPEG | The project browser thumbnail |

Notes:
- ❓ One project that was re-saved by Loopy Pro after being written by a script ended up with **two copies** of `Thumbnail.jpg` and `Resources.plist` in the zip. Tools should take the **last** copy (that's what extraction does). `lpproj` writes one copy and `lpproj lint` reports duplicates.
- Profiles exist only for devices that have bindings; the `Control Profiles/` folder is absent when there are none.

## Project.sqlite

```sql
CREATE TABLE objects (id INTEGER PRIMARY KEY, type TEXT, contents BLOB);
CREATE TABLE meta (name TEXT UNIQUE, value BLOB);
CREATE INDEX types ON objects (type);
```

- `objects.contents` is **UTF-8 JSON** stored as a blob. ✅
- `meta` has one row, `sequence`: 🔶 the **last object id handed out**. A new object takes `sequence + 1`, then `sequence` is updated. Ids are never reused; deleted objects leave gaps.
- 🔶 **Fields at their default value are omitted.** A fresh track can be `{"volume":1,"pitch":0,"rate":1,"layers":[],…}`. A missing field means "default", not "unset". Its absence also tells you nothing about what the default *is*.
- ✅ Loopy writes floats with 17 significant digits (`0.53333336114883423`). Shorter forms (`0.5333333611488342`) load fine.

### JSON value encoding

Typed values are wrapped as `{"_type": T, "_value": …}`:

| `_type` | `_value` | Example |
|---|---|---|
| any object type (`Track`, `Group`, `Effect`, …) | **object id** (int): a reference to another row | `{"_type":"Track","_value":54}` |
| same, plus `"_weak": true` | id: a **back-pointer**, not ownership 🔶 | `Layer.track`, `AudioSegment.layer`, `PlayGroup.mutuallyExclusiveGroups` |
| `Set` | array (unordered) of values or references | `Group.tracks`, `Project.activeControlProfileNames` |
| `Rect` | `[x, y, width, height]` | widget `frame`. ❓ Units: positions on the scene grid in 0.25 steps; x can exceed 1 |
| `Color` | `[r, g, b, a]`, 0–1 | widget/group colour |
| `Point` | `[x, y]` | |
| `TimeRange` | `{"offset": s, "duration": s}` | `AudioSegment.resourceSubregion` |
| `Data` | base64 bytes | `Effect.dictionaryRepresentation` (a binary plist, [below](#effects)) |
| `ChannelSet` | ❓ | hardware input channel selection |

Lists of references (`Scene.widgets`, `Scene.tracks`) are plain JSON arrays of reference values.

## Object model

`Project` is the root (exactly one). Its fields hold either owned children or **registries**: lists of every object of a kind, used across the project.

```
Project
├─ scenes[] ─────────── Scene ── widgets[] → *Widget
│   currentScene          │   ── tracks[]  → Track ── layers[] → Layer ── segments[] → AudioSegment → Resources/<uuid>.m4a
│                         │   ── playGroups[] → PlayGroup ── tracks (Set) / mutuallyExclusiveGroups (weak)
├─ groups[] ─────────── Group ── tracks (Set) → Track, sends[] → AudioBusSend → AudioBus, pre/postFaderEffects[] → Effect
├─ audioSources[] ───── HardwareAudioSource | GroupAudioSource | AudioBusAudioSource   (mixer input strips)
├─ midiSources[] ────── CoreMIDISource | GroupMIDISource
├─ audioBuses[] ─────── AudioBus ── pre/postFaderEffects[], sends[]
├─ masterOutputChannel ─ MasterOutputChannel
├─ effects[] ────────── every Effect in the project (registry; each is also owned by a strip)
├─ clock ────────────── Clock (tempo, beatsPerBar, masterLength)
├─ sequence ─────────── Sequence ── sequenceTracks[] → TrackPlaybackSequenceTrack
├─ keyValueStore ────── Object (persisted action state, e.g. "Trigger_Widget__14484_0": 0.85)
├─ mixerChannelsOrder[]  display order of mixer strips
├─ activeControlProfileNames (Set of profile names)
└─ storedUserDefaults    project-level settings (plain keys, see below)
```

### Types seen

Field lists are in [catalog.md](catalog.md) (generated). What they mean, as far as known:

| Type | What it is | Notes |
|---|---|---|
| `Scene` | A page of the play screen 🔶 | `title` (often an emoji), `rows`, `columns`, `orientation`, `widgets[]`, `tracks[]`, `playGroups[]` |
| `ButtonWidget` | Button | `title`, `color`, `frame`, `state` (❓ seen 0 and 1024) |
| `SliderWidget` | Slider / fader | `value` 0–1 ✅ (the UI shows it as %), `type` ❓ (0, 1) |
| `SteppedDialWidget` | Stepped dial | `count`, `titles` (`{"0":"off","1":"on"}`; missing keys show no label), `selectedIndex` ✅, `feedbackMode` ❓ |
| `XYPadWidget`, `ClipSlicerWidget`, `TextWidget`, `TutorialWidget` | | `ClipSlicerWidget` gestures are `Press#N` (one per slice) |
| `Track` | A clip/loop | quantization and recording overrides (`playQuantization`, `stopQuantization`, `phaseLocked`, `quantizedRecording`, …) are present only when set. 🔶 `loop: false` = one-shot. A track is listed in its `Group.tracks`, its `Scene.tracks` (with its `frame` on that page) and by a `TrackPlaybackSequenceTrack` in `Project.sequence` |
| `Layer`, `AudioSegment` | A track's audio | `AudioSegment.resourceId` = audio file stem in `Resources/`; `offset`/`duration` 🔶 seconds |
| `Group` | Mixer/colour group | `tracks` (Set), `color`, `sends`, effects, group quantization (`playQuantization`, `stopQuantization`, `oneShotQuantization`, `synchronizeLoops`) |
| `PlayGroup` | Play group | `tracks` (Set), `mode` ❓ (0, 2 seen), `mutuallyExclusiveGroups` |
| `HardwareAudioSource` | Hardware input strip | `title`, `pre/postFaderEffects`, `sends`, `monitor`, `channelSet`, … `targets` (Set of `Group`) ✅ = the groups whose tracks record this input (choosing a track colour's inputs in the app changes it). An empty Set records into none. ❓ An absent `targets` was seen on an input that recorded into the project's only group (probably "every group"). |
| `AudioBus`, `AudioBusSend` | Bus, and a send to it | `AudioBusSend.bus` points at the shared bus, `amount` |
| `Effect` | An Audio Unit / built-in effect slot | `enabled` ✅, `dictionaryRepresentation`, `resourcePath`, `hidden`, `windowFrame` |
| `Clock` | Tempo and master loop | `tempo` (bpm), `beatsPerBar`, `masterLength` ❓ units |
| `Object` | Key/value store | 🔶 Persisted state of actions with memory (toggles/ramps), keyed `<Action>__<widget id>_<n>` |

### Effects

`Effect.dictionaryRepresentation` is `{"_type":"Data","_value":"<base64>"}`, a **binary plist**:

```
{ "Name": "", "Components": [ {
    "Identifier": "<number>-<UUID>",
    "Name": "AudioUnit.<manufacturer>:<type>:<subtype>",   e.g. "AudioUnit.Blss:aufx:Tids"
    "Parameters": { "<parameter id>": <float>, … },          readable names, e.g. "DryWet", "RoomSize"
    "State": { …, "AU State": { … opaque plugin state … } }
} ] }
```

`lpproj diff` decodes this, so you can see parameter changes. 🔶 The parameter ids match the `:<parameter id>` used by *Adjust Effect Parameter* actions (`#<effect id>:RoomSize`).

### `Project.storedUserDefaults`

Project-level settings as plain keys, including the global quantization defaults: `playQuantization`, `stopQuantization`, `oneShotQuantization`, `sceneSwitchQuantization`, `synchronizeLoops`, `quantizedRecording`, `recordCountIn`, `overdubCountIn`, …

❓ **Quantization and count-in values** are numbers. The values seen so far:

| Where | Values |
|---|---|
| `storedUserDefaults.playQuantization` | 0, -2, 4 |
| `storedUserDefaults.stopQuantization`, `sceneSwitchQuantization` | -2, 4 |
| `storedUserDefaults.recordCountIn` / `recordCountOut` | -2, -1, 0 / -1, 0 |
| `storedUserDefaults.overdubCountIn` / `overdubCountOut` | -1000 |
| `Track`/`Group` `playQuantization`, `stopQuantization`, `oneShotQuantization` | 0 (absent = default) |
| *Track Play/Stop* action `Play`/`Stop`/`One Shot Quantization` | -2, 0, 0.25 |

Hypothesis, not yet tested: positive values are musical lengths (0.25, 4), `-2` means "use the project default", and `-1000` means "off". Mapping these is the most useful open question; see [open-questions.md](open-questions.md).

## Ids and references across files

Control profiles refer to objects by id (`"Subject": "#14448"`, `"Trigger": "14448:Press"`). Ids are **per project**: the same widget in another project has a different id. Copying anything between projects means remapping ids in the objects **and** in every profile that mentions them.
