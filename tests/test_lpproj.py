import io
import json
import sys
import tempfile
import unittest
import warnings
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixture import build  # noqa: E402
from lpproj import Project, analysis, bindings  # noqa: E402
from lpproj.cli import main  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        warnings.simplefilter("ignore", ResourceWarning)
        self.dir = Path(tempfile.mkdtemp())
        self.src = build(self.dir / "fixture.lpproj")

    def cli(self, *args) -> str:
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                main([str(a) for a in args])
            except SystemExit:
                pass
        return buf.getvalue()


class TestRead(Base):
    def test_objects_and_labels(self):
        with Project(self.src) as p:
            self.assertEqual(p[3].label(), "ButtonWidget #3 'init'")
            self.assertEqual([s.title for s in p.scenes()], ["Main"])
            self.assertEqual([o.id for o in p.find("^fs")], [4])
            self.assertEqual(p.duplicate_entries, ["Thumbnail.jpg"])
            self.assertEqual(p.entries["Thumbnail.jpg"], b"new")   # last copy wins

    def test_refs_look_inside_sets(self):
        with Project(self.src) as p:
            self.assertIn(5, [r.id for r in p[6].refs()])       # Group.tracks is a Set of refs
            self.assertNotIn("Rect", [r.type for r in p[3].refs()])

    def test_subgraph_stops_at_shared_bus(self):
        with Project(self.src) as p:
            owned = p.subgraph(6)
            self.assertIn(9, owned)          # the group's send
            self.assertNotIn(8, owned)       # the bus it sends to is project-level
            self.assertEqual(p.registrations([10, 11]), ["audioSources[0]", "effects[0]"])

    def test_profiles(self):
        with Project(self.src) as p:
            self.assertEqual(p.internal_profile.name, "(internal)")
            (dev,) = p.profile("Default")
            self.assertEqual(dev.device, "Pedal")


class TestBindings(Base):
    def test_midi_codec(self):
        self.assertEqual(bindings.decode_midi("c00a"), "PC 10 ch1")
        self.assertEqual(bindings.decode_midi("b00b7f"), "CC 11=127 ch1")
        self.assertEqual(bindings.decode_midi("ba00"), "CC 0 ch11")
        self.assertEqual(bindings.encode_midi("CC", 16, 11, 3), "bf0b03")
        self.assertEqual(bindings.encode_midi("PC", 1, 10), "c00a")

    def test_describe(self):
        with Project(self.src) as p:
            self.assertEqual(bindings.describe_trigger(p, "3:Press", False), "ButtonWidget #3 'init' → Press")
            self.assertIn("PC 10 ch1", bindings.describe_trigger(p, "d:c00a", True))
            a = p.internal_profile.bindings[0]["Actions"][0]
            self.assertEqual(bindings.describe_action(p, a), "Trigger Widget SliderWidget #4 'fs1' : set value 50.0%")
            self.assertEqual(bindings.describe_subject(p, "Group #6"), "Group #6")
            self.assertEqual(bindings.describe_subject(p, "Play Group #77"), "Play Group #77 (missing object)")

    def test_stale(self):
        with Project(self.src) as p:
            stale = [b["Trigger"] for _, b in p.all_bindings() if bindings.is_stale(p, b)]
            self.assertEqual(stale, ["99:Press"])


class TestWrite(Base):
    def test_untouched_save_round_trips(self):
        out = self.dir / "copy.lpproj"
        with Project(self.src) as p:
            self.assertEqual(p.changes(), {"objects": [], "profiles": []})
            p.save(out)
        with Project(self.src) as a, Project(out) as b:
            self.assertEqual(analysis.diff(a, b), [])
            self.assertEqual(b.duplicate_entries, [])

    def test_edit_object_and_binding(self):
        out = self.dir / "edited.lpproj"
        with Project(self.src) as p:
            p[4].data["value"] = 0.75
            b = bindings.find_binding(p.internal_profile, "4:Press", create=True)
            b["Actions"].append(bindings.trigger_widget(3, "Press"))
            self.assertEqual(p.changes(), {"objects": ["SliderWidget #4 'fs1'"],
                                           "profiles": ["Control Profile.lpcontrolprofile/Internal.Internal.controllerprofile"]})
            p.save(out)
        with Project(out) as q:
            self.assertEqual(q[4].data["value"], 0.75)
            self.assertIsNotNone(bindings.find_binding(q.internal_profile, "4:Press"))
        with Project(self.src) as a, Project(out) as b:
            d = analysis.diff(a, b)
            self.assertTrue(any("value: 0.25 → 0.75" in x for x in d), d)
            self.assertTrue(any(x.startswith("+ binding") for x in d), d)

    def test_new_object_uses_next_id(self):
        out = self.dir / "new.lpproj"
        with Project(self.src) as p:
            o = p.new_object("ButtonWidget", {"title": "added"})
            self.assertEqual(o.id, 12)
            p[2].data["widgets"].append({"_type": "ButtonWidget", "_value": o.id})
            p.save(out)
        with Project(out) as q:
            self.assertEqual(q.meta["sequence"], 12)
            self.assertEqual(q[12].title, "added")
            self.assertFalse([f for f in analysis.lint(q) if f.level == "error"])

    def test_add_profile(self):
        out = self.dir / "profile.lpproj"
        with Project(self.src) as p:
            (dev,) = p.profile("Default")
            b = {"Trigger": bindings.encode_midi("pc", 1, 20),
                 "Actions": [bindings.trigger_widget(3, "Press")]}
            prof = p.add_profile("extra", dev.data["Device"], dev.device, [b])
            self.assertIn(prof.entry, p.changes()["profiles"])
            with self.assertRaises(ValueError):
                p.add_profile("extra", dev.data["Device"], dev.device)
            p.save(out)
        with Project(out) as q:
            (prof,) = q.profile("extra", "Pedal")
            self.assertEqual(prof.data["Device"], dev.data["Device"])
            self.assertIsNotNone(bindings.find_binding(prof, b["Trigger"]))
        with Project(self.src) as a, Project(out) as c:
            self.assertTrue(any(x.startswith("+ binding profile 'extra' / Pedal") for x in analysis.diff(a, c)))

    def test_refuses_to_overwrite(self):
        with Project(self.src) as p:
            with self.assertRaises(ValueError):
                p.save(self.src)
            (self.dir / "exists.lpproj").write_bytes(b"x")
            with self.assertRaises(FileExistsError):
                p.save(self.dir / "exists.lpproj")


class TestAnalysis(Base):
    def test_lint(self):
        with Project(self.src) as p:
            text = "\n".join(map(str, analysis.lint(p)))
        self.assertIn("duplicate entries", text)
        self.assertIn("1 bindings for deleted objects", text)
        self.assertIn("2 endpoint ids", text)      # same device name, two ids

    def test_dangling_reference_is_an_error(self):
        out = self.dir / "broken.lpproj"
        with Project(self.src) as p:
            p[2].data["widgets"].append({"_type": "ButtonWidget", "_value": 500})
            p.save(out)
        with Project(out) as q:
            self.assertTrue(any(f.level == "error" and "#500" in f.message for f in analysis.lint(q)))

    def test_quant_report(self):
        with Project(self.src) as p:
            r = analysis.quant_report(p)
        (t,) = r["tracks"]
        self.assertEqual(t["track_settings"]["playQuantization"], 2)
        self.assertEqual(t["group"], "Group #6")
        self.assertEqual(r["actions_with_quantization"][0]["target"], "All Tracks")

    def test_catalog_shares_no_titles_or_names(self):
        with Project(self.src) as p:
            text = json.dumps(analysis.catalog([p]))
        for private in ("init", "fs1", "Loop A", "Guitar", "Pedal", "aaaa1111", "Main"):
            self.assertNotIn(private, text)
        self.assertIn("Trigger Widget", text)


class TestCli(Base):
    def test_commands_run(self):
        self.assertIn("scene #2 'Main'", self.cli("summary", self.src))
        self.assertIn("set value 50.0%", self.cli("bindings", self.src))
        self.assertIn("Load Project", self.cli("bindings", self.src, "--profile", "(internal)"))
        self.assertIn("[warn]", self.cli("lint", self.src))
        self.assertIn("Loop A", self.cli("quant", self.src))
        self.assertIn("owns", self.cli("subgraph", self.src, 10))
        self.assertIn("## Actions", self.cli("catalog", self.src))
        self.assertIn('"objects"', self.cli("export", self.src))


if __name__ == "__main__":
    unittest.main()
