# Open questions

Each one can be settled with the [experiment loop](../CONTRIBUTING.md#the-experiment-loop): change one setting in Loopy Pro, export before and after, run `lpproj diff`. Please open an issue or PR with what you find. Diffs of tiny test projects are perfect.

## High value

- [ ] **Quantization values.** Map the UI choices (none, beat, bar, loop, project default, …) to the numbers in `playQuantization`, `stopQuantization`, `oneShotQuantization`, `sceneSwitchQuantization`, and to the action parameters `Play/Stop/One Shot Quantization`. Seen so far: -1000, -2, -1, 0, 0.25, 4. 🔶 -2 behaves like "loop" (a start waited for the playing loop's pass; a looper using `Stop Quantization` -2 worked).
- [ ] **Count-in / count-out values** (`recordCountIn`, `overdubCountIn` = -1000, …). 🔶 `Overdub Count In` 0 = start at once.
- [ ] **What Loopy needs to load a copied object graph**: is it enough to add new rows and reference them, or are there caches and indexes elsewhere? (A first test: duplicate a button widget onto another scene.)
- [ ] **MIDI hold bindings:** how is a hold stored (the `d:` prefix is the double tap)?
- [ ] **Scripted tracks and profiles:** does Loopy load a track + group + sequence entry added by script, and a device profile added with `Project.add_profile`? (Untested; first try pending.)
- [ ] **Track index subjects** (`"0,5,10,6"`): index into what?

## Enums

- [ ] `Trigger Widget` `Action` 2/3/4/5, beyond `1` = set to Constant. (4, 2, 5 in a row on a slider's own `Value` re-sends its value.)
- [ ] `Adjust Effect Parameter` `Action: 1` with no `Constant` (the app wrote it for a button gesture left without a value): sets 0, or does nothing?
- [ ] `Type` for the mute actions and *Enable/Disable Effect* (1/2/3).
- [ ] `PlayGroup.mode` (0, 2 seen).
- [ ] `ButtonWidget.state` (0, 1024), `SliderWidget.type`, `SteppedDialWidget.feedbackMode`.
- [ ] `Switch Control Profile` `Context`.
- [ ] `Track Record/Stop` `Type` 2 (it didn't end a recording), and `Non Empty Track Action` 0–2.
- [ ] `Peel Track` `Direction` 1 (unpeel?).
- [ ] `Time Quantum Flags` (always 2 on follow actions the app writes).
- [ ] `HardwareAudioSource.targets` absent: every group, or none?

## Units

- [ ] `Rect` frame units relative to `Scene.rows`/`columns`.
- [ ] `Clock.masterLength`, `AudioSegment.offset`/`duration`, `Track.duration`.

## Behaviour

- [ ] When does Loopy rewrite a project file it loaded (re-save on open? on edit only?), and when does it append duplicate zip entries?
- [ ] Does `Internal` always run, or can it be deactivated?
- [ ] **Two active profiles, same trigger:** do both bindings run (in which order), or does one win? Seen breaking a toggle.
- [ ] Do bindings in a device profile still fire after the device's id changed, if the profile wasn't re-saved under the new id?
- [ ] Why does the Control Profiles screen sometimes not list a binding that the widget's MIDI sheet shows?
- [ ] `Timing: Next Trigger`: confirm the per-trigger stepping, and whether the position resets (on load, after a while).
- [ ] Which `storedUserDefaults` keys override the app-wide settings, and which are only snapshots?
- [ ] Two *Select Effect Preset* actions 30–175 ms apart on the same effect: which preset ends up loaded? (One case kept the first.)
