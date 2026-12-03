import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/linter"))

from lint import lint_manifest, package_errors, references


class LintTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "devices/hatBlat/manifest.json"
        self.manifest = json.loads(self.path.read_bytes())

    def test_existing_package_accepts_hidden_fields_and_empty_enum_key(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(lint_manifest(self.path, package=True))

    def test_missing_status_reference_is_rejected(self):
        setting = self.manifest["settings"][0]
        setting["cmd"]["args"] = {"value": "$status.unknownField"}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "manifest.json"
            path.write_text(json.dumps(self.manifest))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
                self.assertFalse(lint_manifest(path))
            self.assertIn("$status.unknownField", errors.getvalue())

    def test_requires_and_status_enum_are_checked(self):
        self.manifest["actions"][0]["requires"] = {"status.missing": True}
        block_reason = self.manifest["enums"]["blockReason"][0]
        del block_reason["k"]
        errors = list(references(self.manifest))
        self.assertTrue(any("status.missing" in error for error in errors))
        self.assertTrue(any("enumKey requiere k" in error for error in errors))

    def test_compact_manifest_must_match_source(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "manifest.json"
            raw = b'{"rev":1}'
            path.with_name("manifest.min.json").write_bytes(b'{"rev":2}')
            self.assertEqual(list(package_errors(path, {"rev": 1}, raw)), [
                "manifest.min.json: difiere de manifest.json"
            ])


if __name__ == "__main__":
    unittest.main()
