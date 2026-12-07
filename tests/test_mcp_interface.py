import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

PACKAGE = Path(__file__).resolve().parents[1] / 'integrations/conciliador_mcp'
sys.path.insert(0, str(PACKAGE))
spec = importlib.util.spec_from_file_location('mcp_interface', PACKAGE / 'interface.py')
gui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui)


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(host='server', port='5432', dbname='db', user='user',
            password='db-secret', api_key='runtime-secret', tunnel=gui.DEFAULT_TUNNEL)

    def test_child_environment_has_secrets_but_does_not_modify_parent(self):
        with patch.dict(os.environ, {'MCP_SERVER_URL': 'stale', 'TUNNEL_CLIENT_PROFILE': 'old'}, clear=True):
            env = gui.ambiente(self.data)
            self.assertEqual(env['ADEN_DB_PASSWORD'], 'db-secret')
            self.assertEqual(env['CONTROL_PLANE_API_KEY'], 'runtime-secret')
            self.assertNotIn('ADEN_DB_PASSWORD', os.environ)
            self.assertNotIn('CONTROL_PLANE_API_KEY', os.environ)
            self.assertNotIn('MCP_SERVER_URL', env)
            self.assertNotIn('TUNNEL_CLIENT_PROFILE', env)

    def test_error_messages_redact_both_secrets(self):
        text = gui.protegido(RuntimeError('db-secret runtime-secret'), self.data)
        self.assertNotIn('db-secret', text)
        self.assertNotIn('runtime-secret', text)

    def test_invalid_settings_rejected(self):
        for key, value in [('port', '0'), ('port', '65536'), ('tunnel', 'invalid'), ('api_key', '')]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                gui.validar({**self.data, key: value})

    def test_database_validation_rejects_writable_session_and_closes_connection(self):
        con = MagicMock()
        con.cursor.return_value.__enter__.return_value.fetchone.return_value = ('off', 'companies', 'accounts', 'fiscal')
        with patch('psycopg2.connect', return_value=con) as connect, self.assertRaises(ValueError):
            gui.conferir_banco(self.data)
        self.assertIn('default_transaction_read_only=on', connect.call_args.kwargs['options'])
        con.set_session.assert_called_once_with(readonly=True, autocommit=False)
        con.rollback.assert_called_once()
        con.close.assert_called_once()

    def test_interface_uses_policy_controlled_mode_with_current_account(self):
        con=MagicMock();con.cursor.return_value.__enter__.return_value.fetchone.return_value=('on','companies','accounts','fiscal')
        from universal.policy import Policy,DEFAULT
        import copy
        policy=Policy(copy.deepcopy(DEFAULT))
        with patch('psycopg2.connect',return_value=con),patch('universal.policy.Policy',return_value=policy),patch('universal.database.verify_role') as role:
            result=gui.conferir_banco(self.data)
        role.assert_called_once_with(con,require_readonly=False)
        self.assertTrue(result['universal']);self.assertEqual(result['modo'],'sessao_leitura_controlada')
        con.commit.assert_not_called();con.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
