import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('prepare_update',Path(__file__).resolve().parents[1]/'tools/prepare-update.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class UpdateManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        for name in ('studio/src-tauri','studio/src-tauri/target/release/bundle/nsis'):
            (self.root/name).mkdir(parents=True,exist_ok=True)
        for name in ('studio/package.json','studio/src-tauri/tauri.conf.json'):
            (self.root/name).write_text(json.dumps({'version':'0.4.1'}))
        self.installer=self.root/'studio/src-tauri/target/release/bundle/nsis/Conciliador_0.4.1_x64-setup.exe'
        self.installer.write_bytes(b'fictional installer')
        self.signature=Path(str(self.installer)+'.sig')
        self.signature.write_text('fictional signature')
        self.override=patch.object(module,'ROOT',self.root)
        self.override.start()

    def tearDown(self):
        self.override.stop()
        self.temp.cleanup()

    def test_feed_points_to_matching_signed_installer(self):
        target=module.prepare('Fictional release notes')
        feed=json.loads((target/'latest.json').read_text())
        platform=feed['platforms']['windows-x86_64']
        self.assertEqual(feed['version'],'0.4.1')
        self.assertEqual(platform['signature'],'fictional signature')
        self.assertTrue(platform['url'].endswith('/v0.4.1/Conciliador-Contabil-0.4.1-Windows-x64-Setup.exe'))
        self.assertEqual((target/'Conciliador-Contabil-0.4.1-Windows-x64-Setup.exe').read_bytes(),self.installer.read_bytes())

    def test_unsigned_release_is_rejected(self):
        self.signature.unlink()
        with self.assertRaisesRegex(ValueError,'Assinatura'):module.prepare('notes')

    def test_mismatched_versions_are_rejected(self):
        (self.root/'studio/package.json').write_text(json.dumps({'version':'0.4.0'}))
        with self.assertRaises(ValueError):module.prepare('notes')
