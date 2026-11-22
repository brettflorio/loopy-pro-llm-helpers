# Control profiles: triggers, actions, subjects

Loopy Pro's "Control" bindings (on-screen gestures, MIDI and project events → actions) live in plist files inside the `.lpproj` ([format.md](format.md#container)). Labels: ✅ confirmed · 🔶 inferred · ❓ unknown.

## Files

| File | Device | When it applies |
|---|---|---|
| `Control Profile.lpcontrolprofile/Internal.Internal.controllerprofile` | `Internal` | 🔶 Always. Widget gestures, track/group events, project events |
| `Control Profiles/<Name>.lpcontrolprofile/<device id>.MIDI.<Device Name>.controllerprofile` | a MIDI input | While profile `<Name>` is active. `Project.activeControlProfileNames` lists the active profiles; the *Switch Control Profile* action changes them |

Each file is a plist dict:

```xml
<dict>
  <key>Bindings</key>     <array> …binding dicts… </array>
  <key>Device</key>       <string>5e6f7a8b</string>        <!-- "Internal" for the internal profile -->
  <key>Device Name</key>  <string>My Pedal</string>
  <key>Type</key>         <string>MIDI</string>            <!-- or "Internal" -->
</dict>
```

## Bindings

```json
{ "Trigger": "14448:Press",
  "Actions": [ { "Identifier": "Trigger Widget",
                 "Subject": "#14475",
                 "Parameters": { "Widget Action": "Select Continuous", "Action": 2, "Wrap Around": true },
                 "Timing": "Sequential" } ] }
```

- 🔶 One binding per trigger per profile; its actions run in order. `lpproj lint` warns about repeated triggers.
- `Timing`: `Sequential` or `Simultaneous` 🔶 (whether the action waits for the previous one).
- 🔶 Deleting a widget in Loopy Pro removes its bindings. Bindings for long-deleted objects can still be found in old projects; they're harmless (`lpproj lint` counts them, and `bindings`/`diff` hide them).

## Triggers

| Form | Example | Meaning |
|---|---|---|
| `<object id>:<gesture>` | `14448:Press`, `14475:Select#1`, `83:Press#3` | A gesture on a widget, or an event on a track/group. Gestures seen are listed in [catalog.md](catalog.md#triggers) |
| `Load Project` | | 🔶 Runs when the project loads |
| `AllTracks:<gesture>` | `AllTracks:Swipe Down` | A gesture on any track |
| MIDI hex (device profiles) | `c00a` | ✅ Raw message bytes: status byte + data. `c00a` = Program Change 10, ch 1 |
| | `ba00` | ✅ **Two bytes for a CC = any value** (CC 0 on ch 11), used for continuous control such as a slider's `Value` |
| | `b00b7f` | 🔶 Three bytes = that exact value |
| | `d:c01f` | ❓ A `d:` prefix seen on bindings to **Double-Tap** and **Long Press** widget actions. Possibly "double" or "duration" detection on the MIDI side |

Gestures of note:
- `Select#N`/`Deselect#N`: a stepped dial (or button state) changing to step N.
- `Value`: a slider moved. MIDI sends in it carry the value, see [Send MIDI](#send-midi).
- `Press#N`: ClipSlicer pad N.
- Track and group events: `Begin Record`, `Finish Initial Record`, `Begin Overdub`, `Finish Overdub`, `Clear`, `Play`, `Stop`, `Group Play`.

## Subjects (what an action acts on)

| Form | Example | Notes |
|---|---|---|
| `#<id>` | `#14448` | An object (widget, track, effect, audio source…) |
| `#<id>,#<id>,…` | `#58,#54` | Several objects (e.g. tracks played or cleared together) |
| `#<effect id>:<parameter id>` | `#14455:RoomSize` | An effect parameter. Ids match the effect's `Parameters` keys ([format.md](format.md#effects)) |
| `#<effect id>:U:<preset name>` | `#14454:U:My preset` | A user preset of an effect |
| `Group #<id>`, `Group #<id>:MIDI` | `Group #4` | A group (note the word and space) |
| `Play Group #<id>` | | A play group |
| `<n>,<n>,…` | `0,5,10,6` | ❓ Tracks by **index** (not id). The index order is unknown |
| `Endpoint:<endpoint id>::<device name>` | `Endpoint:a1b2c3d4::My Pedal` | A MIDI output. ✅ The id **changes when a device re-enumerates** (seen after a firmware change). Older actions keep the old id and 🔶 may send nowhere; `lpproj lint` flags it, `examples/retarget_endpoint.py` fixes it |
| `Plugin:#<id>,<n>,<n>` | | MIDI to a hosted plugin |
| literals | `All Tracks`, `Selected Track`, `Gesture Target`, `Next Tapped`, `All Effects`, `Equalizer`, `None`, empty | |
| a profile name | `delay enabled` | For *Switch Control Profile* |

## Actions and parameters

Every identifier and parameter key seen is in [catalog.md](catalog.md#actions). What's known about the common ones:

### Trigger Widget
Drives another widget as if touched.

| `Widget Action` | Parameters | Effect |
|---|---|---|
| `Press`, `Release`, `Double-Tap`, `Long Press`, … | | ✅ Runs that widget's binding for the gesture |
| `Select#N` | `Action: 2` (as stored by the app) | ✅ Stepped dial: select step N and run its `Select#N` actions |
| `Select Continuous` | `Action: 2`, `Wrap Around`, `Constant: -1` | 🔶 Step to the next (or, with -1, the previous) entry |
| `Retrigger` | `Action: 2` | ✅ Stepped dial: re-runs the current step's actions. ✅ **On a slider it sends nothing** |
| `Value` | `Action: 1, Constant: <0–1>` | ✅ **Set a slider** to that fraction (the UI's "assign value", shown as %), and run its `Value` actions |
| `Value` | `Action: 2/4/5` | ❓ Seen on a "reset pedal" button. Possibly ramp, minimum and maximum |
| `Value` | none | 🔶 Pass the incoming value through (e.g. one slider driving others) |

### Send MIDI
`Subject` = an `Endpoint:` output; `Parameters.Message` = hex bytes; `Message Is Custom: false`.
- ✅ A **complete** message (`bf0b03` = CC 11 value 3 on ch 16) is sent as is.
- ✅ A message **missing its last byte** (`bf01`) in a slider's `Value` binding sends the slider's value (0–127) as that byte.

### Others (🔶 unless marked)

| Identifier | Parameters → meaning |
|---|---|
| Adjust Effect Parameter | `Action: 1, Constant: x` ✅ set to x. No parameters: follow the incoming value. `Ramp Duration` |
| Select Effect Preset | Subject `#<effect>:U:<preset>` |
| Enable/Disable Effect | `Type` 1 = enable, 2 = disable (both from usage), 3 = ❓ toggle |
| Switch Control Profile | Subject = profile name. `Action` 2 = activate, 3 = deactivate (from usage). `Context: 1` ❓ |
| Track Play/Stop | `Type`, `Play Quantization`, `Stop Quantization`, `One Shot Quantization` (**override** the track's own settings), `Record If Empty`, `Respect Play Groups`, `Start Clock`, `Retrigger On Play` |
| Track Record/Stop | `Type`, `Non Empty Track Action`, `Record End Action`, `Quantize Length`, `Count In`/`Count Out`, … |
| Assign Clip Settings | Rewrites clip settings at runtime: `Play Quantization`, `Record Count Out`, `Beat Quantization` (a dict: `type` = `LPBeatQuantization`/`LPBasicBeatQuantization`, `divisions`, `amount`, `swing`, `randomness`, `affectsAudio`, `affectsMIDI`) |
| Audio Source Mute, Group Mute, Mute, MIDI Source Mute | `Type` (1/2/3 ❓ mute/unmute/toggle), `Ramp Duration`, `Ramp Unit` |
| Group Parameter, Track Parameter | `Parameter` (name), `Action` (1 = set to `Constant`, 3 ❓), `Constant`, `Constant Alternate`, `Ramp Duration` |
| Set Tempo | `Action` 1 = set to `Constant` bpm, 2 = change by `Constant`. `Ramp Duration` |
| Clock Pause / Reset / Phase Align, Tap Tempo, Undo, Save Project | Subject empty |

### The `Action` / `Constant` pattern
Across identifiers, `Action: 1` + `Constant` means **set to this value** (✅ for Trigger Widget → Value, 🔶 elsewhere). `Action: 2` appears on most Trigger Widget actions saved by the app, whatever the gesture. `Constant Alternate` 🔶 is the second value of a toggle between two values.
