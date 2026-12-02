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
- New device profiles: `Project.add_profile(name, device_id, device_name, bindings)` adds the folder entry. Copy the device id from a working profile for that device, and activate the profile (`activeControlProfileNames`, or *Switch Control Profile*). ❓ Not yet tried in the app.
- `Timing`: `Sequential` or `Simultaneous` 🔶 (whether the action waits for the previous one), or `Next Trigger` 🔶: the actions from here on run the *next* time the trigger fires, so one binding can step through a sequence (1st press: actions before the first `Next Trigger`, 2nd press: up to the next one, …).
- ✅ The device id in a device profile's file name (and its `Device` key) can change when the device re-enumerates. Loopy Pro rewrites a profile under the new id when you edit it; profiles you didn't edit keep the old id, so one project can hold profiles under two ids for the same device. ❓ Whether the old-id ones still fire. `lpproj diff` matches profiles by name + device name and reports the id change.
- ❓ The widget's MIDI binding sheet has been seen listing a binding that the Control Profiles screen didn't show (app-created, in a non-default profile).
- ❓ When two active profiles bind the same trigger, it's unknown whether both run (and in which order) or one wins. Avoid it: a duplicate PC binding in a second profile has been seen to break a toggle.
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
| | `d:c01f` | ✅ **MIDI double tap** of that message (a `d:` binding fired on a controller's double tap). Per the Loopy Pro manual: two ONs within 250 ms; the single binding fires at once, then the double one, unless *Defer Other Actions* is set. Seen binding Double-Tap and Long Press widget actions. ❓ the stored form of a MIDI *hold* binding (500 ms per the manual) |

Gestures of note:
- `Select#N`/`Deselect#N`: a stepped dial (or button state) changing to step N.
- `Value`: a slider moved. MIDI sends in it carry the value, see [Send MIDI](#send-midi).
- `Press#N`: ClipSlicer pad N.
- Track and group events: `Begin Record`, `Finish Record`, `Begin Initial Record`, `Finish Initial Record`, `Begin Overdub`, `Finish Overdub`, `Clear`, `Play`, `Stop`, `Group Play`.
  - ✅ `Begin/Finish Record` fire for every recording, re-records included; `Begin/Finish Initial Record` only for a clip's first recording. Something that must hear every recording needs both.
  - Per the manual, `Play`/`Stop` fire when play is enabled or disabled, not when the audio starts: a queued clip's `Play` fires at once. There's no "queued" or per-cycle event. 🔶 In practice some arrived at the request and some seconds later; don't time anything from them.
  - 🔶 Events lead the audio: `Stop` and `Begin Overdub` arrived ~95–145 ms before the loop boundary (one setup).
  - ✅ Every follow action the app writes on these events (and on `Load Project`) carries `"Time Quantum Flags": 2`; widget gestures and MIDI bindings don't. ❓ meaning; copy it when adding follow actions.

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
| `Value` | `Action: 2/4/5` | ❓ Seen on a "reset pedal" button. Possibly ramp, minimum and maximum. 🔶 **To re-send a slider's value without changing it**, the app's own form is three actions on the slider itself, `Action` 4, then 2, then 5, in its `Press` binding; trigger that `Press` from elsewhere. Used in a working project; what each number does alone is ❓ |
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
| Switch Control Profile | Subject = profile name. `Action` 2 = activate, 3 = deactivate (from usage). `Context: 1` ❓. A pair on a track's `Clear` / `Finish Initial Record` (deactivate one, activate the other) gives a footswitch different jobs for an empty and a recorded clip |
| Track Play/Stop | `Type`, `Play Quantization`, `Stop Quantization`, `One Shot Quantization` (**override** the track's own settings), `Record If Empty`, `Respect Play Groups`, `Start Clock`, `Retrigger On Play`. ✅ On a **recording** track it ends the recording at once, ignoring the clip's *Record Count Out* |
| Track Record/Stop | `Type`, `Non Empty Track Action`, `Record End Action`, `Quantize Length`, `Count In`/`Count Out`, `Overdub Count In` (-1000 in an app example), … `Non Empty Track Action` ✅ 3 = re-record, ✅ 4 = overdub (on a playing track from the next loop top, with the overdub count-in; on a stopped track it only starts playback). Overdub with no parameters at all is the form the on-screen overdub button stores. `Type` 1 🔶 = start recording; `Type` 2 ❓ (a "stop recording" guess was seen **not** to end a recording). ✅ On a track with `overdubAutoCountOut: false` an overdub (`Non Empty Track Action` 4) runs until stopped, and the no-parameter form **ends it at once**, not at the loop end. 🔶 `Begin Overdub If Recording` + `Non Empty Track Action` 4 + `Overdub Count In` 0, sent just after the first recording ends, overdubs at once but adds no new layer (nothing to peel) |
| Peel Track | `Direction` ✅ 0 = peel the top overdub layer, 1 ❓ = put it back. Per the manual, *Peel/Replace Layers* is "a little like undo/redo for a clip"; global *Undo* isn't per clip |
| Cancel Pending Actions, Cancel Count Ins And Outs | 🔶 Together (in that order, the form of the app's Verse-Chorus Looper example) they drop queued starts/stops before e.g. clearing a clip |
| Assign Clip Settings | Rewrites clip settings at runtime: `Play Quantization`, `Record Count Out`, `Beat Quantization` (a dict: `type` = `LPBeatQuantization`/`LPBasicBeatQuantization`, `divisions`, `amount`, `swing`, `randomness`, `affectsAudio`, `affectsMIDI`) |
| Audio Source Mute, Group Mute, Mute, MIDI Source Mute | `Type` (1/2/3 ❓ mute/unmute/toggle), `Ramp Duration`, `Ramp Unit` |
| Group Parameter, Track Parameter | `Parameter` (name), `Action` (1 = set to `Constant`, 3 ❓), `Constant`, `Constant Alternate`, `Ramp Duration` |
| Set Tempo | `Action` 1 = set to `Constant` bpm, 2 = change by `Constant`. `Ramp Duration` |
| Clock Pause / Reset / Phase Align, Tap Tempo, Undo, Save Project | Subject empty. 🔶 *Clock Reset* with no parameters on a track's `Clear` (the form of the app's Verse-Chorus Looper example) restarts the master clock whenever that loop is emptied |

### Behaviour (from the Loopy Pro manual, and testing where marked)
- **Stepped dials:** *Perform actions on change* runs a step's actions when an action selects it. With *Activation trigger*, steps run only on Retrigger or double tap. ✅ *Select Continuous* runs the selected step's actions even without *Perform actions on change*. State feedback: First Action, All Actions or Disabled.
- **Play/Stop, Record and Mute** actions each have toggle / always on / always off. *Record* "if clip has audio": do nothing, toggle playback, play if stopped / overdub if playing, overdub, re-record (❓ how these map to `Non Empty Track Action` numbers beyond 3 and 4).
- **MIDI clock out:** main menu → Synchronization → *MIDI Clock Destinations*, tick each device. *Feedback Enabled* (Control Settings → MIDI Devices) echoes a bound action's state back to the device as the binding's own message. *Use MIDI Timestamps* only affects incoming messages.
- 🔶 A double-tap clear leaves the clock paused, not reset: the next recording continues it.
- 🔶 One double tap on an empty clip records for a moment, then clears it (two `Clear` events).
- ✅ **A MIDI double tap runs the single binding on both taps**, then the `d:` binding 30–175 ms after the second. So a single binding that has side effects (*Tap Tempo*, a preset change) runs twice: two taps were counted as tempo taps, and a `d:` *Select Effect Preset* landed while the single binding's preset was still loading (❓ the earlier preset stayed). Detect the double tap in the controller instead and send one distinct message.
- Sliders can't be made conditional on a dial: moving a slider always applies its `Value` actions, whatever step a dial is on.

### The `Action` / `Constant` pattern
Across identifiers, `Action: 1` + `Constant` means **set to this value** (✅ for Trigger Widget → Value, 🔶 elsewhere). `Action: 2` appears on most Trigger Widget actions saved by the app, whatever the gesture. `Constant Alternate` 🔶 is the second value of a toggle between two values.
