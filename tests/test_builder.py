import hashlib
import json
from pathlib import Path
import string
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/builder"))

from server import CATALOGS, EXAMPLES, validate


class BuilderValidationTests(unittest.TestCase):
    def test_locale_catalogs_match_keys_and_placeholders(self):
        self.assertEqual(set(CATALOGS), {"en", "es", "de", "fr", "it", "ru", "ja", "zh"})
        base = json.loads(CATALOGS["en"].read_text(encoding="utf-8"))
        formatter = string.Formatter()
        for locale, path in CATALOGS.items():
            with self.subTest(locale=locale):
                catalog = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(set(base), set(catalog))
                for key, message in base.items():
                    self.assertTrue(catalog[key].strip(), key)
                    self.assertCountEqual(
                        [field for _, field, _, _ in formatter.parse(message) if field],
                        [field for _, field, _, _ in formatter.parse(catalog[key]) if field],
                        key,
                    )

    def test_validation_uses_localized_diagnostics(self):
        catalog = json.loads(CATALOGS["fr"].read_text(encoding="utf-8"))
        duplicate = validate('{"id": 1, "id": 2}', catalog)
        self.assertEqual(duplicate["diagnostics"], "Clé JSON dupliquée : id")
        missing = validate("{}", catalog)
        self.assertIn("Propriétés requises manquantes", missing["diagnostics"])
        lcd = validate(EXAMPLES["lcd"].read_bytes(), catalog)
        self.assertTrue(lcd["ok"])
        self.assertIn("blocs BLE", lcd["diagnostics"])

    def test_examples_export_with_exact_digest(self):
        for name, path in EXAMPLES.items():
            with self.subTest(example=name):
                result = validate(path.read_bytes())
                self.assertTrue(result["ok"], result["diagnostics"])
                compact = result["compact"].encode("utf-8")
                self.assertEqual(result["bytes"], len(compact))
                self.assertEqual(result["sha256"], hashlib.sha256(compact).hexdigest())
                self.assertEqual(json.loads(result["pretty"]), json.loads(compact))

    def test_invalid_reference_blocks_export(self):
        manifest = json.loads(EXAMPLES["thermalshield"].read_bytes())
        manifest["settings"][0]["cmd"]["args"] = {"value": "$status.unknownField"}
        result = validate(json.dumps(manifest))
        self.assertFalse(result["ok"])
        self.assertIn("$status.unknownField", result["diagnostics"])
        self.assertNotIn("compact", result)

    def test_invalid_json_and_duplicates_are_rejected(self):
        for raw in ('{', '{"id":"one","id":"two"}', '{"rev":NaN}'):
            with self.subTest(raw=raw):
                result = validate(raw)
                self.assertFalse(result["ok"])
                self.assertTrue(result["parseError"])

    def test_rejects_compact_payload_over_wire_limit(self):
        manifest = json.loads(EXAMPLES["lcd"].read_bytes())
        manifest["extension"] = "界" * 12000
        result = validate(json.dumps(manifest))
        self.assertFalse(result["ok"])
        self.assertIn("32768", result["diagnostics"])


if __name__ == "__main__":
    unittest.main()
