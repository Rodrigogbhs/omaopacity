"""Distribution contract checks that need no desktop session or third-party tools."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_manifest_entry_points_are_installable(self):
        manifest = json.loads((ROOT / "manifest.json").read_text())
        self.assertEqual(type(manifest["schemaVersion"]), int)
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["id"], "io.github.rodrigogbhs.omaopacity")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?$")
        self.assertTrue(manifest["kinds"])
        required_entries = {
            "bar": "bar", "bar-widget": "barWidget", "menu": "menu",
            "overlay": "overlay", "panel": "panel", "service": "service",
        }
        for kind in manifest["kinds"]:
            if kind in required_entries:
                self.assertIn(required_entries[kind], manifest["entryPoints"])
        for entry in manifest["entryPoints"].values():
            self.assertIsInstance(entry, str)
            self.assertFalse(Path(entry).is_absolute())
            self.assertNotIn("..", entry)
            self.assertNotIn("\n", entry)
            self.assertTrue((ROOT / entry).is_file(), entry)
        for path in ROOT.rglob("*"):
            if ".git" not in path.relative_to(ROOT).parts:
                self.assertFalse(path.is_symlink(), str(path))

    def test_translation_catalogs_have_matching_keys_and_placeholders(self):
        directory = ROOT / "i18n"
        english = json.loads((directory / "en.json").read_text())
        self.assertIsInstance(english, dict)
        self.assertTrue(english)
        self.assertTrue((directory / "pt-BR.json").is_file())
        for path in directory.glob("*.json"):
            with self.subTest(locale=path.stem):
                catalog = json.loads(path.read_text())
                self.assertEqual(set(catalog), set(english))
                for key, value in catalog.items():
                    self.assertIsInstance(value, str, key)
                    self.assertTrue(value.strip(), key)
                    self.assertEqual(
                        sorted(re.findall(r"%\d+", value)),
                        sorted(re.findall(r"%\d+", english[key])), key,
                    )

    def test_literal_translation_references_exist(self):
        english = json.loads((ROOT / "i18n" / "en.json").read_text())
        # Computed keys (e.g. backend error codes) remain the responsibility of
        # their contract tests; a misspelled UI label must never ship unnoticed.
        references = set()
        for path in ROOT.rglob("*.qml"):
            references.update(re.findall(r"\b(?:strings|translations)\.t\(\s*[\"']([^\"']+)[\"']", path.read_text()))
        self.assertTrue(references, "No translated UI bindings were found")
        self.assertFalse(references - english.keys(), references - english.keys())


if __name__ == "__main__":
    unittest.main()
