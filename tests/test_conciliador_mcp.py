import importlib.util
import os
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'integrations/conciliador_mcp'
spec=importlib.util.spec_from_file_location('conciliador_mcp_server',PACKAGE/'servidor.py')
server=importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class McpTests(unittest.TestCase):
    def setUp(self):
        self.audit_temp=tempfile.TemporaryDirectory()
        self.audit_env=patch.dict(os.environ,{'ADEN_MCP_DATA':self.audit_temp.name});self.audit_env.start()
    def tearDown(self):
        self.audit_env.stop();self.audit_temp.cleanup()

    def test_note_query_requires_period_or_optional_search_filter(self):
        with patch.object(server,'config') as config:
            with self.assertRaises(ValueError):server.consultar_notas(202)
            config.assert_not_called()

    def test_note_period_rejected_before_configuration(self):
        with patch.object(server,'config') as config:
            for start,end in [('2026-01-01',''),('','2026-11-30'),('2026-02-30','2026-11-30'),('2026-11-30','2020-01-01'),('2020-01-01 OR 1=1','2026-11-30')]:
                with self.subTest(start=start,end=end),self.assertRaises(ValueError):
                    server.consultar_notas(202,tipo='saida',data_inicial=start,data_final=end)
            config.assert_not_called()

    def test_company_period_only_query_and_sequential_pagination(self):
        result=dict(notes=[{'id':'a'}],sources=[{'table':'wfiscal.m00202'}],warnings=[],total_count=201,has_more=True)
        with patch.object(server,'config',return_value=({},'pw')),patch.object(server.fiscal,'find_fiscal_notes',return_value=result) as find:
            reply=server.consultar_notas(202,tipo='saida',data_inicial='2020-01-01',data_final='2026-11-30',pagina=1)
        find.assert_called_once_with({},'pw',202,'',supplier_name=None,offset=100,direction='outgoing',date_start='2020-01-01',date_end='2026-11-30')
        self.assertEqual(reply['paginacao']['proxima_pagina'],2)
        self.assertEqual(reply['paginacao']['total_registros'],201)
        self.assertEqual(reply['filtros']['campo_data'],'escrituração/referência fiscal')

    def test_number_and_client_can_be_combined_with_period(self):
        result=dict(notes=[],sources=[],warnings=[],total_count=0,has_more=False)
        with patch.object(server,'config',return_value=({},'pw')),patch.object(server.fiscal,'find_fiscal_notes',return_value=result) as find:
            reply=server.consultar_notas(202,numero='123',cliente='Cliente Exemplo',data_inicial='2020-01-01',data_final='2026-11-30')
        self.assertEqual(find.call_args.kwargs['supplier_name'],'Cliente Exemplo')
        self.assertEqual(find.call_args.args[3],'123')
        self.assertIsNone(reply['paginacao']['proxima_pagina'])

    def test_invalid_company_and_page_rejected(self):
        for value in ['202;DROP TABLE x','0','100000',True]:
            with self.assertRaises(ValueError):server.company_code(value)
        for page in [-1,10001,True]:
            with self.assertRaises(ValueError):server.page_offset(page)

    def test_period_validation_prevents_unbounded_accounting_query(self):
        with patch.object(server,'config') as config:
            with self.assertRaises(ValueError):server.consultar_lancamentos(202,'2020-01-01','2026-12-31')
            with self.assertRaises(ValueError):server.consultar_lancamentos(202,'2026-02-01','2026-01-01')
            config.assert_not_called()

    def test_invalid_note_direction_does_not_connect(self):
        with patch.object(server,'config') as config:
            with self.assertRaises(ValueError):server.consultar_notas(202,'123',tipo='invalid')
            config.assert_not_called()

    def test_explicit_outgoing_tool_preserves_outgoing_filter(self):
        with patch.object(server, 'consultar_notas', return_value={'resultado': {}}) as notes:
            result = server.consultar_notas_saida(202, numero='8575', pagina=2)
        notes.assert_called_once_with(202, numero='8575', fornecedor='', pagina=2, tipo='saida',data_inicial='',data_final='')
        self.assertTrue(result['somente_leitura'])

    def test_errors_do_not_expose_secrets(self):
        with patch.dict(os.environ,{'ADEN_DB_PASSWORD':'test-db-secret','CONTROL_PLANE_API_KEY':'test-runtime-secret'}):
            with patch.object(server,'connect',side_effect=RuntimeError('failure test-db-secret test-runtime-secret')):
                with self.assertRaises(ValueError) as error:server.testar_conexao()
                self.assertNotIn('test-db-secret',str(error.exception))
                self.assertNotIn('test-runtime-secret',str(error.exception))

    def test_readonly_is_verified_and_connection_closed_on_failure(self):
        con=MagicMock();cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.return_value=('off',)
        with patch.object(server,'config',return_value=({},'pw')),patch.object(server.psycopg2,'connect',return_value=con):
            with self.assertRaises(ValueError):server.connect()
        con.set_session.assert_called_once_with(readonly=True,autocommit=False)
        con.close.assert_called_once()


@unittest.skipUnless(os.name=='nt','DPAPI requer Windows')
class SavedCredentialTests(unittest.TestCase):
    def setUp(self):
        cred_spec=importlib.util.spec_from_file_location('conciliador_mcp_credentials',PACKAGE/'credenciais.py')
        self.credentials=importlib.util.module_from_spec(cred_spec);cred_spec.loader.exec_module(self.credentials)
        launch_spec=importlib.util.spec_from_file_location('conciliador_mcp_launcher',PACKAGE/'iniciar.py')
        self.launcher=importlib.util.module_from_spec(launch_spec)
        with patch.dict(sys.modules,{'credenciais':self.credentials}):launch_spec.loader.exec_module(self.launcher)
        self.temporary=tempfile.TemporaryDirectory()
        self.environment=patch.dict(os.environ,{'LOCALAPPDATA':self.temporary.name})
        self.environment.start()
        self.data=dict(host='127.0.0.1',port='5432',dbname='ALTERDATA_PACK',user='postgres',password='example-db-secret',
                       tunnel='tunnel_'+'0'*32,api_key='example-openai-secret',cliente='C:/fake/client.exe')

    def tearDown(self):
        self.environment.stop();self.temporary.cleanup()

    def test_encrypted_roundtrip_does_not_store_plaintext_password_or_key(self):
        path=self.credentials.salvar(self.data)
        self.assertEqual(self.credentials.carregar(),self.data)
        content=path.read_bytes()
        self.assertNotIn(b'example-db-secret',content)
        self.assertNotIn(b'example-openai-secret',content)
        self.assertEqual(path.parent,Path(self.temporary.name)/'ConciliadorMCP')

    def test_corrupted_credentials_do_not_fall_back_to_unprotected_storage(self):
        path=self.credentials.arquivo();path.parent.mkdir(parents=True);path.write_bytes(b'broken')
        with self.assertRaisesRegex(RuntimeError,'configurar'):self.credentials.carregar()

    def test_saved_configuration_starts_without_prompt_and_secrets_are_not_arguments(self):
        self.credentials.salvar(self.data)
        from contextlib import redirect_stdout
        import io
        with patch.dict(sys.modules,{'servidor':server}),patch.object(server,'testar_conexao',return_value={'transacao_somente_leitura':True,'fontes':{'contabil':True,'fiscal':True}}),patch.object(self.launcher,'conferir_porta'),patch.object(self.launcher,'localizar_cliente',return_value=Path('C:/fake/client.exe')),patch.object(self.launcher.subprocess,'run',return_value=MagicMock(returncode=0)) as run,patch('builtins.input',side_effect=AssertionError('Não deve perguntar')),patch.object(self.launcher.getpass,'getpass',side_effect=AssertionError('Não deve pedir senha')),patch.object(sys,'argv',['iniciar.py']),redirect_stdout(io.StringIO()):
            self.launcher.main()
        args=run.call_args.args[0];environment=run.call_args.kwargs['env']
        self.assertNotIn(self.data['password'],' '.join(args));self.assertNotIn(self.data['api_key'],' '.join(args))
        self.assertEqual(environment['ADEN_DB_USER'],'postgres')
        self.assertEqual(environment['ADEN_DB_PASSWORD'],self.data['password'])
        self.assertEqual(environment['CONTROL_PLANE_API_KEY'],self.data['api_key'])
        self.assertNotIn('ADEN_DB_PASSWORD',os.environ)
        self.assertNotIn('CONTROL_PLANE_API_KEY',os.environ)

    def test_first_configuration_saves_after_database_validation(self):
        from contextlib import redirect_stdout
        import io
        with patch.dict(sys.modules,{'servidor':server}),patch.object(server,'testar_conexao',return_value={'transacao_somente_leitura':True,'fontes':{'contabil':True,'fiscal':True}}),patch.object(self.launcher,'conferir_porta'),patch.object(self.launcher,'localizar_cliente',return_value=Path('C:/fake/client.exe')),patch.object(self.launcher.subprocess,'run',return_value=MagicMock(returncode=0)),patch('builtins.input',side_effect=['','','','','tunnel_'+'0'*32]),patch.object(self.launcher.getpass,'getpass',side_effect=['new-db-secret','new-openai-secret']),patch.object(sys,'argv',['iniciar.py','--salvar']),redirect_stdout(io.StringIO()):
            self.launcher.main()
        saved=self.credentials.carregar()
        self.assertEqual(saved['user'],'conciliador_leitura')
        self.assertEqual(saved['password'],'new-db-secret')
        self.assertEqual(saved['api_key'],'new-openai-secret')

    def test_frozen_command_uses_the_executable_server_not_external_python(self):
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable','C:/Portable App/ConciliadorMCP.exe'):
            command=self.launcher.comando_servidor()
        self.assertEqual(command,'"C:/Portable App/ConciliadorMCP.exe" --servidor')
        self.assertNotIn('servidor.py',command)

    def test_frozen_package_prefers_its_bundled_tunnel_client(self):
        bundle=Path(self.temporary.name)/'bundle';bundle.mkdir()
        client=bundle/'tunnel-client-runtime-cloudflared.exe';client.touch()
        previous=Path(self.temporary.name)/'old-client.exe';previous.touch()
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'_MEIPASS',str(bundle),create=True):
            self.assertEqual(self.launcher.localizar_cliente('',str(previous)),client.resolve())

if __name__=='__main__':unittest.main()
