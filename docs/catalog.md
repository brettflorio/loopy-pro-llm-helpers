# Structure catalog

Generated with `python3 -m lpproj catalog <projects…>`: object types and their fields, trigger forms, action identifiers and their parameter keys. The command records **structure only**: no titles, names, presets, device ids or values (except small enum-like integers and gesture names). That makes it safe to paste into an issue from your own projects, and new rows are a useful contribution.

Built from ten projects: the maintainer's own, plus example projects. Meanings are in [format.md](format.md) and [control-profiles.md](control-profiles.md).

_Loopy Pro builds seen: 725_

## Triggers

| Source | Trigger forms |
|---|---|
| (object since deleted) | `Begin Initial Record`, `Begin Overdub`, `Begin Record`, `Clear`, `Deselect#N`, `Double-Tap`, `Finish Initial Record`, `Finish Overdub`, `Finish Record`, `Group Play`, `Long Press`, `Long Swipe`, `Long Swipe Down`, `Long Swipe Up`, `Play`, `Press`, `Release`, `Select#N`, `Stop`, `Swipe`, `Swipe Right`, `Swipe Up`, `Toggle`, `Two-Finger Tap`, `Value` |
| ButtonWidget | `Double-Tap`, `Hold`, `Long Press`, `Long Swipe Down`, `Long Swipe Up`, `Press`, `Release`, `Swipe`, `Swipe Down`, `Swipe Up`, `Toggle`, `Two-Finger Tap` |
| ClipSlicerWidget | `Press#N` |
| Group | `Begin Record`, `Clear`, `Group Play` |
| MIDI (device profile) | `CC (2 bytes)`, `PC (2 bytes)`, `d:PC (2 bytes)` |
| SliderWidget | `Double-Tap`, `Press`, `Value` |
| SteppedDialWidget | `Double-Tap`, `Press`, `Release`, `Select#N`, `Stepped Value` |
| Track | `Clear`, `Finish Initial Record`, `Swipe Right` |
| XYPadWidget | `Hold`, `Press`, `Release`, `X-Value`, `Y-Value` |
| project-level | `AllTracks:Release`, `AllTracks:Swipe Down`, `AllTracks:Swipe Left`, `AllTracks:Swipe Right`, `Load Project` |

## Actions

| Identifier | Uses | Subject | Parameters (observed values or types) |
|---|---|---|---|
| Adjust Effect Parameter | 101 | `#<id>:<parameter id>` | `(Timing)`: Simultaneous; `Action`: 1, 3; `Constant`: float; `Constant Alternate`: float; `Ramp Duration`: float |
| Adjust MIDI Unit MIDI Source Parameter | 12 | `#<id>:<parameter id>` | — |
| Assign Clip Settings | 324 | `All Tracks`, `Group #<id>:MIDI` | `Beat Quantization`: dict; `Play Quantization`: float; `Record Count Out`: float |
| Audio Bus Mute | 528 | `#<id>` | `Invert`: True; `Ramp Duration`: float; `Ramp Unit`: 0; `Type`: 3 |
| Audio Bus Parameter | 5 | `#<id>` | — |
| Audio Source Mute | 798 | `#<id>` | `(Timing)`: Simultaneous; `Mute At Input`: True; `Ramp Duration`: float; `Ramp Unit`: 0; `Type`: 1, 2, 3 |
| Audio Source Parameter | 5 | `#<id>` | — |
| Clear Track | 302 | `#<id>`, `#<id>,#<id>,… (several objects)`, `<comma-separated track indices>`, `All Tracks`, `Gesture Target`, `Next Tapped` | `(Timing)`: Simultaneous; `Clear If Recording`: True |
| Clock Pause | 264 | `(empty)` | `(Timing)`: Simultaneous; `Type`: 2 |
| Clock Phase Align | 18 | `(empty)` | `(Timing)`: Simultaneous; `Quantum`: float |
| Clock Reset | 134 | `(empty)` | `(Timing)`: Simultaneous |
| Enable/Disable Effect | 482 | `#<id>`, `All Effects`, `Equalizer` | `(Timing)`: Simultaneous; `Type`: 1, 2, 3 |
| Group Mute | 797 | `Group #<id>` | `Ramp Duration`: float; `Ramp Unit`: 0; `Type`: 1, 2 |
| Group Parameter | 609 | `Group #<id>` | `(Timing)`: Simultaneous; `Action`: 1, 3; `Constant`: float; `Constant Alternate`: float; `Parameter`: str; `Ramp Duration`: float |
| Group Play/Stop | 414 | `Group #<id>` | `Type`: 2 |
| Group Solo | 10 | `Group #<id>` | `Record If Empty`: False; `Solo`: True; `Type`: 0 |
| MIDI Source Mute | 1170 | `#<id>` | `Type`: 1, 2, 3 |
| Master Volume | 7 | `(empty)` | `(Timing)`: Simultaneous; `Action`: 1; `Constant`: float; `Ramp Duration`: float |
| Mute | 804 | `#<id>`, `All Tracks`, `Group #<id>`, `Selected Track` | `(Timing)`: Simultaneous; `Ramp Duration`: float; `Ramp Unit`: 0; `Type`: 1, 2 |
| Open Effect | 18 | `#<id>` | `Type`: 1 |
| Peel Track | 12 | `#<id>` | `Direction`: 0, 1 |
| Save Project | 1 | `(empty)` | — |
| Scene Activate | 2 | `#<id>` | `Quantization`: float |
| Select Audio Unit Audio Source Preset | 6 | `#<id>:U:<user preset name>` | — |
| Select Effect Preset | 41 | `#<id>`, `#<id>:U:<user preset name>` | `List`: list; `Type`: 1 |
| Send MIDI | 2354 | `Endpoint:<id>::<device name>`, `Plugin:#<plugin id>,<n>,<n>` | `Message`: str; `Message Is Custom`: False |
| Set Master Length | 24 | `#<id>` | `Mode`: 3 |
| Set Tempo | 18 | `(empty)` | `Action`: 1, 2; `Constant`: float; `Ramp Duration`: float; `Ramp Unit`: 0 |
| Switch Control Profile | 54 | `<name, e.g. a control profile>` | `Action`: 2, 3; `Context`: 1 |
| Tap Tempo | 18 | `(empty)` | — |
| Track Merge | 1 | `#<id>` | — |
| Track Parameter | 56 | `#<id>`, `#<id>,#<id>,… (several objects)`, `(empty)`, `Group #<id>`, `Selected Track` | `(Timing)`: Simultaneous; `Action`: 1, 3; `Constant`: float; `Constant Alternate`: float; `Parameter`: str; `Ramp Duration`: float |
| Track Play/Stop | 1006 | `#<id>`, `#<id>,#<id>,… (several objects)`, `<comma-separated track indices>`, `All Tracks`, `Play Group #<id>` | `(Timing)`: Simultaneous; `Continue Playback From Subsample`: False; `Duration`: float; `Offset`: float; `One Shot Quantization`: float; `Play Quantization`: float; `Preserve Group Playback State`: False; `Record If Empty`: False; `Respect Play Groups`: False; `Retrigger On Play`: True; `Start Clock`: False, True; `Stop Quantization`: float; `Subsample`: True; `Time Unit`: 2; `Time Unit Subdivisions`: 8; `Type`: 0, 1, 2 |
| Track Record/Stop | 1283 | `#<id>`, `Gesture Target`, `Selected Track` | `(Timing)`: Simultaneous; `Audio Threshold Recording`: 0, True; `Auto Count Out`: 0; `Auto End Detected Loops`: False; `Auto Loop Detection`: False; `Begin Overdub If Recording`: False; `Count In`: float; `Count Out`: float; `Immediate If Count In Progress`: False; `Intro Recording`: False; `Midi Control Event Replacement Mode`: 3; `Non Empty Track Action`: 0, 1, 2, 3, 4; `One Shot Audio Threshold Recording`: True; `Phase Shift`: True; `Quantize Length`: False, True; `Record End Action`: 0, 1; `Retrospective`: False, True; `Retrospective Quantization`: True; `Simultaneous Recording`: True; `Tail Recording`: False; `Type`: 1, 2; `Wait For Playback`: False |
| Track Select | 57 | `#<id>`, `Gesture Target` | `(Timing)`: Simultaneous |
| Track Solo | 13 | `#<id>,#<id>,… (several objects)`, `Selected Track` | `(Timing)`: Simultaneous; `One Shot Quantization`: float; `Play Quantization`: float; `Record If Empty`: False; `Solo`: True; `Solo Track Context`: 2; `Stop Quantization`: float; `Type`: 1, 2 |
| Trigger Widget | 4268 | `#<id>` | `(Timing)`: Simultaneous; `Action`: 1, 2, 3, 4, 5; `Constant`: float; `Constant Alternate`: float; `Perform Actions On Change`: True; `Ramp Duration`: float; `Ramp Unit`: 0; `Widget Action`: Double-Tap, Long Press, Long Swipe Down, Long Swipe Up, Press, Release, Retrigger, Select Continuous, Select#N, Swipe, Swipe Up, Value, Y-Value; `Wrap Around`: True |
| Undo | 132 | `(empty)` | — |

## Object fields

| Type | Fields (JSON kinds) |
|---|---|
| AudioBus | `gain`:int, `muted`:bool, `outputConfigurations`:dict, `postFaderEffects`:list, `preFaderEffects`:list, `sends`:list |
| AudioBusAudioSource | `bus`:AudioBus, `gain`:int, `hidden`:bool, `monitor`:bool, `sends`:list, `targets`:Set |
| AudioBusSend | `amount`:float/int, `bus`:AudioBus, `position`:int |
| AudioSegment | `balance`:int, `duration`:float/int, `enabled`:bool, `followingRampDuration`:float/int, `layer`:Layer(weak), `offset`:float/int, `originalTempo`:float/int, `pitchOffset`:int, `precedingRampDuration`:float/int, `rampEnd`:bool, `rampStart`:bool, `resourceId`:str, `resourceSubregion`:TimeRange, `scaledPitch`:int, `scaledSpeed`:float/int, `volume`:int, `wrapRegion`:TimeRange |
| AudioUnitMIDIDestination | `targetIdentifier`:str |
| ButtonWidget | `color`:Color, `frame`:Rect, `state`:int, `title`:str |
| ClipSlicerWidget | `color`:Color, `count`:int, `frame`:Rect |
| Clock | `beatsPerBar`:int, `isDerivedFromInitialLoop`:bool, `loopRegionEnabled`:bool, `masterLength`:float/int, `tempo`:float/int |
| CoreMIDISource | `destinations`:list, `gain`:int, `hidden`:bool, `identifier`:str, `name`:str, `type`:int |
| Effect | `dictionaryRepresentation`:Data, `enableIdleMode`:bool, `enabled`:bool, `hidden`:bool, `moduleButtonAccessoryShown`:bool, `presentationType`:int, `resourcePath`:str, `windowFrame`:Rect, `windowVisible`:bool |
| Group | `balance`:int, `color`:Color, `fadeInDuration`:int, `fadeOutDuration`:int, `gain`:int, `holdToPlayOneShots`:bool, `inputGain`:int, `loopCrossfadeDuration`:float, `muted`:bool, `mutedBySolo`:bool, `oneShotQuantization`:int, `outputBusDestinations`:Set, `outputConfigurations`:dict, `overdubFeedback`:int, `playQuantization`:int, `postFaderEffects`:list, `preFaderEffects`:list, `previouslyPlayingTracks`:Set, `rate`:int, `recordTracksIfEmpty`:bool, `sends`:list, `speed`:int, `stopQuantization`:int, `synchronizeLoops`:bool, `timeFitOneShots`:int, `timeFitType`:int, `timeStretchLoops`:bool, `tracks`:Set, `volume`:int |
| GroupAudioSource | `gain`:int, `group`:Group, `hidden`:bool, `monitor`:bool, `sends`:list, `targets`:Set |
| GroupMIDISource | `destinations`:list, `gain`:float/int, `group`:Group, `hidden`:bool, `muted`:bool |
| HardwareAudioSource | `associatedOutputDeviceIdentifier`:str, `balance`:int, `busNumber`:int, `channelSet`:ChannelSet, `deviceIdentifier`:str, `enabled`:bool, `gain`:float/int, `hidden`:bool, `inputConfigurations`:dict, `inputGain`:int, `inputMuted`:bool, `isOnlyChannel`:bool, `monitor`:bool, `monitorThroughTargets`:Set, `monitorWithSpeakerOutput`:bool, `muted`:bool, `mutedAutomatically`:bool, `mutedBySolo`:bool, `outputConfigurations`:dict, `postFaderEffects`:list, `preFaderEffects`:list, `sends`:list, `solo`:bool, `targets`:Set, `title`:str |
| Layer | `balance`:int, `enabled`:bool, `segments`:list, `track`:Track(weak), `volume`:int |
| MasterOutputChannel | `gain`:int, `postFaderEffects`:list, `preFaderEffects`:list, `tracksGain`:int |
| Object | `Trigger_Widget__14484_0`:float/int |
| PlayGroup | `gain`:int, `inputGain`:int, `mode`:int, `mutuallyExclusiveGroups`:list, `previouslyPlayingTracks`:Set, `rate`:int, `speed`:int, `tracks`:Set, `volume`:int |
| Project | `activeControlProfileNames`:Set, `audioBuses`:list, `audioSources`:list, `auxiliaryOutputBuses`:list, `clock`:Clock, `currentScene`:Scene, `effects`:list, `groups`:list, `keyValueStore`:Object, `lastConnectedAudioInterface`:str, `masterOutputChannel`:MasterOutputChannel, `midiSources`:list, `mixerChannelsOrder`:list, `mixerCollapsedGroups`:int, `mixerCollapsedSections`:int, `mixerScrollOffset`:int, `mixerVisibleCollapsedItems`:list, `scenes`:list, `seenAudioInterfaces`:Set, `sequence`:Sequence, `storedUserDefaults`:dict, `version`:int |
| Scene | `columns`:int, `orientation`:int, `playGroups`:list, `previouslyPlayingTracks`:Set, `rows`:int, `title`:str, `tracks`:list, `widgets`:list |
| Sequence | `enabled`:bool, `sequenceTracks`:list |
| SliderWidget | `color`:Color, `frame`:Rect, `title`:str, `type`:int, `value`:float/int |
| SteppedDialWidget | `color`:Color, `count`:int, `feedbackMode`:int, `frame`:Rect, `selectedIndex`:int, `title`:str, `titles`:dict |
| TextWidget | `color`:Color, `frame`:Rect, `originalWidth`:int, `size`:int, `title`:str, `weight`:int |
| Track | `adaptedToClockTempo`:bool, `audioThresholdRecording`:bool, `balance`:int, `clearTitleOnClear`:bool, `duration`:float/int, `fadeInDuration`:int, `fixedLengthRecording`:bool, `frame`:Rect, `gain`:int, `holdToPlay`:bool, `introRecording`:bool, `layers`:list, `loop`:bool, `overdubAutoCountOut`:bool, `phaseLocked`:bool, `pitch`:int, `playQuantization`:int, `playing`:bool, `preSetDuration`:int, `quantizedRecording`:bool, `rate`:int, `recordAutoCountOut`:bool, `recordCountIn`:int, `recordCountOut`:int, `recordEndAction`:int, `recordIfEmpty`:bool, `recordPhaseShift`:bool, `renderedPitch`:int, `renderedSpeed`:int, `retrospectiveQuantization`:bool, `retrospectiveRecording`:bool, `reverse`:bool, `sends`:list, `simultaneousRecording`:bool, `speed`:int, `stopQuantization`:int, `tailRecording`:bool, `tempo`:float/int, `tempoIsStandIn`:bool, `title`:str, `type`:int, `volume`:float/int, `wasImported`:bool |
| TrackPlaybackSequenceTrack | `segments`:list, `track`:Track, `trackDuration`:float/int |
| TutorialWidget | `color`:Color, `frame`:Rect, `hideAfterViewing`:bool, `iconPosition`:Point, `label`:str, `nextTutorialId`:int, `previousTutorialId`:int, `showAutomatically`:bool, `text`:str, `title`:str |
| XYPadWidget | `color`:Color, `frame`:Rect, `state`:int, `title`:str, `xValue`:float, `yValue`:float |

