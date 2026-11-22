# Loopy Pro LLM Helpers

Unofficial documentation of the Loopy Pro project format (`.lpproj`), plus a small Python toolkit, so you and an AI assistant (Claude Code or similar) can **read, check and edit Loopy Pro projects** outside the app.

> **Not affiliated with Loopy Pro or its developer.** The format is undocumented and can change in any release. Everything here comes from inspecting real projects and testing edits in the app. **Always work on a copy**; the tools refuse to overwrite their input.

## What you can do with it

- **Bulk-edit control bindings:** remap a MIDI controller's messages or channel, add the same action to many widgets, repoint MIDI sends at a device whose id changed.
- **Find bugs:** broken references, actions pointing at deleted objects, MIDI outputs that silently go nowhere. Also a per-track **quantization report** for "why do these loops start together?".
- **Understand a project:** readable listings of every binding ("PC 10 ch1 → Trigger Widget 'freeze' : Press"), and diffs between two versions down to individual effect parameters.
- **Groundwork for copying channel strips and pages between projects:** `subgraph` shows exactly what a strip owns and what would need remapping. The copy itself is [not automated yet](docs/recipes.md#3-copy-channel-strips-or-pages-between-projects-groundwork).

## Quick start

Python 3.9+, standard library only.

```sh
git clone https://github.com/brettflorio/loopy-pro-llm-helpers
cd loopy-pro-llm-helpers
python3 -m lpproj summary  "My Song.lpproj"
python3 -m lpproj bindings "My Song.lpproj"
python3 -m lpproj lint     "My Song.lpproj"
```

| Command | What it does |
|---|---|
| `summary` | scenes (pages), widgets, tracks, control profiles |
| `find PATTERN` / `show ID… [--refs]` | find objects by title / pretty-print objects and their references |
| `bindings [--profile P] [--widget REGEX]` | every binding, decoded into readable text |
| `lint` | broken references, stale bindings, endpoint drift, missing audio |
| `quant [--json]` | what decides when each track starts and stops |
| `diff A B` | objects and bindings that differ (effect state decoded) |
| `subgraph ID` | what an object owns, what it shares, what points at it |
| `unpack DIR` / `export` | every object as pretty JSON / the whole project as one JSON document |
| `catalog` | structure-only summary (no names or values), safe to share |

Editing is done in Python. See [docs/recipes.md](docs/recipes.md) and `examples/`:

```python
from lpproj import Project
from lpproj.bindings import find_binding, trigger_widget

with Project("My Song.lpproj") as p:
    button, slider = p.find("^init$", "Widget")[0], p.find("^level$", "Widget")[0]
    find_binding(p.internal_profile, f"{button.id}:Press", create=True)["Actions"].append(
        trigger_widget(slider.id, "Value", Action=1, Constant=0.5))          # set slider to 50%
    p.save("My Song v2.lpproj")
```

## Using it with Claude Code

Open this repository in Claude Code and point it at your project file: *"In ~/Desktop/Live Set.lpproj, make every pad on the Drums page also send CC 20+n on channel 10 to my controller."* [CLAUDE.md](CLAUDE.md) tells the assistant how to work safely: copy first, use the library, lint and diff, and let you test in Loopy Pro before trusting the result.

## Documentation

- [docs/format.md](docs/format.md): the container, `Project.sqlite`, JSON encoding, object model
- [docs/control-profiles.md](docs/control-profiles.md): triggers, actions, subjects, parameters
- [docs/catalog.md](docs/catalog.md): every type, field, trigger and action seen (generated)
- [docs/recipes.md](docs/recipes.md): the use cases above, step by step
- [docs/open-questions.md](docs/open-questions.md): what isn't known yet; good first contributions

Every claim is labelled ✅ confirmed (edited and tested in Loopy Pro), 🔶 inferred, or ❓ unknown.

## Contributing

The most valuable contributions are **findings**: change one thing in Loopy Pro, export before and after, `lpproj diff`, and report what changed. See [CONTRIBUTING.md](CONTRIBUTING.md). Please **don't attach your own projects** to issues: use `lpproj catalog` or a tiny test project instead.

If an official API or MCP integration for Loopy Pro appears, this repo is meant to be useful groundwork for it, not a competitor.

## License

MIT. See [LICENSE](LICENSE). "Loopy Pro" is the name of a third-party app, used here only to describe what these tools work with.
