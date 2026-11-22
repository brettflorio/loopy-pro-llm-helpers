# Working on Loopy Pro projects (instructions for AI assistants)

This repo documents the undocumented `.lpproj` format and ships `lpproj`, a stdlib-only Python package. Read `docs/format.md` and `docs/control-profiles.md` before editing a project; check `docs/open-questions.md` before assuming what a value means.

## Rules when editing a user's project

1. **Never modify the user's file.** Write a new file next to it with a version suffix (`Song v2.1.lpproj`). `Project.save()` refuses to overwrite its source; don't work around that.
2. **Edit through the library** (`lpproj.Project`, `lpproj.bindings`), not by hand-editing unzipped files. It keeps ids, `meta.sequence`, plist and zip layout consistent and rewrites only what changed.
3. **Find things by title, then confirm by id.** Titles repeat (two widgets called "init" are common), so print `p.find(...)` results and pick the right one, using `owner_scene()` to see which page each is on.
4. **Copy unfamiliar actions from the project itself.** When you need an action the docs don't cover, find one like it with `lpproj bindings` and copy its stored form. Or ask the user to create one in Loopy Pro and export, then `lpproj diff`. Don't guess parameter enums; the docs mark which are known.
5. **Before handing back:** run `python3 -m lpproj lint new.lpproj` and `python3 -m lpproj diff old.lpproj new.lpproj`, show the user the diff in plain words, and say what still needs testing in Loopy Pro. Only the app can confirm an edit works.
6. **Report honestly what's inferred.** If an edit relies on a 🔶/❓ item, say so, and suggest the in-app check that would confirm it.
7. **Update the docs when the user confirms something**: move it to ✅ in the right doc and remove it from `docs/open-questions.md`.

## Known pitfalls

- A slider's **Retrigger** sends nothing. To (re)send a slider's value, set it: `trigger_widget(id, "Value", Action=1, Constant=x)`.
- MIDI output endpoints change id when a device re-enumerates. New sends should copy the endpoint string from a recent, working action; `lint` flags drift.
- Ids are per project. Anything copied between projects needs ids remapped in objects **and** bindings (`docs/recipes.md` §3).
- Bindings for deleted objects are normal leftovers; ignore them (`is_stale`).
- Floats: Loopy writes 17-digit floats; Python's shorter ones load fine. Don't "fix" them.

## Privacy

Users' projects contain their song titles, device names and recordings. **Never commit `.lpproj` files or anything derived from them** (`.gitignore` blocks the common ones). Tests use the synthetic fixture in `tests/fixture.py`. To share findings about a real project, use `lpproj catalog`, which outputs structure only.

## Developing the library

- Standard library only; Python 3.9+.
- `python3 -m unittest discover -s tests` must pass. Add a test (on the fixture) for every new behaviour.
- New command → `lpproj/cli.py` + the README table.
