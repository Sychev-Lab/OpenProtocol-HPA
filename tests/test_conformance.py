import contextlib
import copy
import importlib.util
import io
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from validate_manifest import check
from catalog_to_manifest import convert
from oph_resources import decode_resource, LIMIT

class ConformanceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / 'devices/hatBlat/manifest.json').read_text())

    def valid(self, manifest):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            p = Path(td) / 'manifest.json'
            p.write_text(json.dumps(manifest))
            return check(p)

    def test_examples(self):
        for path in [*ROOT.glob('devices/*/manifest.json'), *ROOT.glob('examples/*.json')]:
            with self.subTest(path=path):
                self.assertTrue(self.valid(json.loads(path.read_text())))

    def test_reject_inconsistent_documents(self):
        mutations = [
            lambda m: m['settings'][0]['cmd'].update(args={'value': '$undeclared'}),
            lambda m: m['actions'][0].update(key=m['actions'][1]['key']),
            lambda m: m['actions'][0].update(params=[{'name':'amount','type':'int'}]),
            lambda m: m.update(groups=[]),
            lambda m: m['settings'][0].update(step=0),
            lambda m: m.update(settings=[{}]),
        ]
        for i, mutation in enumerate(mutations):
            with self.subTest(case=i):
                m = copy.deepcopy(self.manifest)
                mutation(m)
                self.assertFalse(self.valid(m))

    def test_conversion_preserves_exceptions_and_requirements(self):
        dev = {'id':'test-device','revision':1,'name':'Test','category':'accessory',
               'settings':[{'key':'level','group':'main','type':'int','label':'Level',
                            'statusKey':'level','command':{'cmd':'set'},'min':1,'max':10,'allowZero':True}],
               'actions':[{'key':'reset','label':'Reset','command':{'cmd':'reset'},'requires':{'status.ready':1}}]}
        m = convert(dev, ['en'])
        self.assertTrue(m['settings'][0]['allowZero'])
        self.assertEqual(m['actions'][0]['requires'], {'status.ready':1})

    def test_resource_integrity_and_bounds(self):
        raw = b'{"oph":1}'
        digest = hashlib.sha256(raw).hexdigest()
        for encoding, served in [('identity', raw), ('gzip', gzip.compress(raw))]:
            self.assertEqual(decode_resource(served, encoding, digest), raw)
        for served, encoding, expected in [
            (raw, 'identity', digest[:16]),
            (raw, 'identity', '0' * 64),
            (gzip.compress(raw)[:-1], 'gzip', digest),
            (gzip.compress(raw) + b'trailing', 'gzip', digest),
            (gzip.compress(b'x' * (LIMIT + 1)), 'gzip', digest),
            (raw, 'unknown', digest),
        ]:
            with self.subTest(encoding=encoding, size=len(served)):
                with self.assertRaises(ValueError): decode_resource(served, encoding, expected)

    def test_embedded_digest_and_icon_presence(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d/'manifest.json').write_text(json.dumps(self.manifest))
            (d/'icon.png').write_bytes((ROOT/'devices/hatBlat/icon.png').read_bytes())
            subprocess.run([sys.executable,str(ROOT/'tools/embed_header.py'),str(d),'-o',str(d/'assets.h')],check=True,capture_output=True)
            header = (d/'assets.h').read_text()
            self.assertIn('#define OPH_HAS_ICON 1', header)
            self.assertIn('\\"sha256\\"', header)
            self.assertIn('#define OPH_SHA256', header)

if __name__ == '__main__': unittest.main()
