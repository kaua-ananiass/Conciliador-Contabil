import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aden import database_credentials as credentials
from aden.database import Database
from aden.service import Service
from aden.desktop_api import handle


@unittest.skipUnless(os.name == 'nt', 'Windows DPAPI integration')
class DatabaseCredentialTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.directory = self.base / 'data'
        self.environment = patch.dict(os.environ, {'LOCALAPPDATA': str(self.base / 'local')})
        self.environment.start()
        self.settings = dict(host='fixture.invalid', port=5432, dbname='fixture', user='fixture', sslmode='prefer')
        self.secret = 'only-a-dummy-password-for-test'
        self.diagnose = patch('aden.alterdata.diagnose', return_value={'database': 'fixture', 'read_only': True})
        self.mock_diagnose = self.diagnose.start()

    def tearDown(self):
        self.diagnose.stop()
        self.environment.stop()
        self.tmp.cleanup()

    def call(self, action, **payload):
        return handle(self.directory, {'action': action, 'payload': payload})

    def remember(self, kind='fiscal'):
        return self.call('connection_remember', kind=kind, enabled=True, settings=self.settings, password=self.secret)

    def test_opt_in_and_current_user_encryption_round_trip(self):
        self.assertFalse(any(self.call('bootstrap')['auto_login'].values()))
        self.mock_diagnose.assert_not_called()
        self.assertTrue(self.remember()['connected'])
        path = credentials.location(self.directory, 'fiscal')
        self.assertNotIn(self.directory, path.parents)
        self.assertNotIn(self.secret.encode(), path.read_bytes())
        self.assertNotIn(self.settings['host'].encode(), path.read_bytes())
        profile = json.loads((self.directory / 'fiscal_conexao.json').read_text(encoding='utf-8'))
        self.assertNotIn('password', profile)
        boot = self.call('bootstrap')
        self.assertTrue(boot['auto_login']['fiscal'])
        self.assertNotIn(self.secret, json.dumps(boot))
        restored = self.call('connection_restore', kind='fiscal')
        self.assertTrue(restored['connected'])
        self.assertEqual(restored['password'], self.secret)

    def test_failed_validation_never_saves_password(self):
        self.mock_diagnose.side_effect = ValueError('Dummy connection failure')
        with self.assertRaises(ValueError):
            self.remember()
        self.assertFalse(credentials.enabled(self.directory, 'fiscal'))

    def test_restoration_failure_is_isolated_and_redacted(self):
        self.remember()
        self.mock_diagnose.side_effect = ValueError(self.secret)
        result = self.call('connection_restore', kind='fiscal')
        self.assertTrue(result['enabled'])
        self.assertFalse(result['connected'])
        self.assertNotIn(self.secret, result['error'])
        self.assertEqual(result['password'], self.secret)
        credentials.location(self.directory, 'fiscal').write_bytes(b'corrupted')
        result = self.call('connection_restore', kind='fiscal')
        self.assertNotIn('password', result)
        self.assertFalse(result['connected'])

    def test_changed_identity_never_receives_old_password(self):
        self.remember()
        profile = self.directory / 'fiscal_conexao.json'
        profile.write_text(json.dumps({**self.settings, 'user': 'another-user'}), encoding='utf-8')
        self.mock_diagnose.reset_mock()
        result = self.call('connection_restore', kind='fiscal')
        self.assertNotIn('password', result)
        self.assertFalse(result['connected'])
        self.mock_diagnose.assert_not_called()

    def test_forget_is_per_connection_and_scope_is_per_installation(self):
        self.remember('contabil')
        self.remember('fiscal')
        self.call('connection_remember', kind='fiscal', enabled=False)
        self.assertFalse(credentials.enabled(self.directory, 'fiscal'))
        self.assertTrue(credentials.enabled(self.directory, 'contabil'))
        self.assertFalse(credentials.enabled(self.base / 'other-data', 'contabil'))
        with self.assertRaises(ValueError):
            self.call('connection_remember', kind='../fiscal', enabled=False)

    def test_successful_manual_connection_updates_remembered_password(self):
        self.remember()
        db = Database(self.directory)
        try:
            service = Service(db)
            company = service.create_company('Empresa de teste', seed_rules=False)
            plan = service.plans(company)[0].id
        finally:
            db.engine.dispose()
        self.call('connection_test', company=company, plan=plan, kind='fiscal', settings=self.settings, password='updated-dummy-secret')
        self.assertEqual(self.call('connection_restore', kind='fiscal')['password'], 'updated-dummy-secret')


if __name__ == '__main__':
    unittest.main()
