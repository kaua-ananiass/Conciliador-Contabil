import asyncio
import base64
import copy
from datetime import date
from decimal import Decimal
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock,patch

PACKAGE=Path(__file__).resolve().parents[1]/'integrations/conciliador_mcp'
sys.path.insert(0,str(PACKAGE))
from universal.guard import compile_query,parse_query
from universal.policy import Policy,DEFAULT
from universal import exports
from universal.database import Catalog,verify_role,value,fetch_page,session,ROLE_CACHE,execute_read
import servidor

class FakeCatalog:
    def __init__(self,policy=None):self.policy=policy or Policy(copy.deepcopy(DEFAULT));self.company=42
    def describe(self,schema,table):
        rule=self.policy.rule(schema,table,42)
        raw=[dict(name=name,sql_type=kind) for name,kind in [('cdnota','TEXT'),('nmnumero','TEXT'),('vlcontabil','DECIMAL'),('dtescrituracao','TIMESTAMP'),('idempresa','INT'),('senha','TEXT'),('segredo_fiscal','TEXT')]]
        return dict(columns=self.policy.columns(schema,table,42,raw),primary_key=['cdnota'],escopo=rule)
    def shield_sql(self,schema,table,info):
        fields=','.join('"'+c['name']+'"' for c in info['columns'])
        condition='"idempresa"=42' if table=='isstomador' else 'TRUE'
        return f'SELECT {fields} FROM "{schema}"."{table}" WHERE {condition}'
    def name(self,*names):return '.'.join('"'+n+'"' for n in names)
    def literal(self,v):return "'"+str(v).replace("'","''")+"'"

class SqlAuthorizationTests(unittest.TestCase):
    def setUp(self):self.catalog=FakeCatalog()
    def test_supported_analytic_queries_are_scoped_and_deterministically_ordered(self):
        queries=[
            'SELECT * FROM wfiscal.m00042',
            'SELECT cdnota,SUM(vlcontabil) AS total FROM wfiscal.m00042 GROUP BY cdnota HAVING SUM(vlcontabil)>0',
            'WITH a AS (SELECT cdnota FROM wfiscal.m00042) SELECT * FROM a',
            'SELECT a.cdnota,b.nmnumero FROM wfiscal.m00042 a LEFT JOIN wfiscal.isstomador b ON a.cdnota=b.cdnota',
            'SELECT cdnota FROM wfiscal.m00042 UNION ALL SELECT cdnota FROM wfiscal.isstomador',
            'SELECT cdnota,ROW_NUMBER() OVER(ORDER BY cdnota) AS seq FROM wfiscal.m00042',
            'SELECT cdnota FROM wfiscal.m00042 WHERE EXISTS(SELECT 1 FROM wfiscal.isstomador s WHERE s.cdnota=m00042.cdnota)',
            'SELECT EXTRACT(YEAR FROM dtescrituracao) AS ano,COUNT(*) AS qtd FROM wfiscal.m00042 GROUP BY EXTRACT(YEAR FROM dtescrituracao)',
        ]
        for query in queries:
            with self.subTest(query=query):
                statement,sources=compile_query(query,self.catalog)
                self.assertIn('ORDER BY',statement);self.assertNotIn('"senha"',statement);self.assertIn('wfiscal.m00042',sources)
                if 'isstomador' in query:self.assertIn('"idempresa" = 42',statement)

    def test_write_functions_files_network_system_metadata_and_escape_attempts_fail(self):
        queries=[
            'DELETE FROM wfiscal.m00042', 'SELECT 1; DROP TABLE wfiscal.m00042',
            'WITH x AS (DELETE FROM wfiscal.m00042 RETURNING *) SELECT * FROM x',
            'SELECT * INTO TEMP x FROM wfiscal.m00042','SELECT * FROM wfiscal.m00042 FOR UPDATE',
            "SELECT pg_read_file('/etc/passwd') FROM wfiscal.m00042",'SELECT pg_sleep(1) FROM wfiscal.m00042',
            "SELECT dblink('other','SELECT 1') FROM wfiscal.m00042",'SELECT lo_import(\'/tmp/x\') FROM wfiscal.m00042',
            "SELECT set_config('transaction_read_only','off',false) FROM wfiscal.m00042",
            "SELECT 'wfiscal.m00042'::regclass FROM wfiscal.m00042",'SELECT secret_function(cdnota) FROM wfiscal.m00042',
            'SELECT * FROM pg_catalog.pg_authid','SELECT * FROM information_schema.columns',
            'SELECT * FROM wfiscal.m00043','SELECT * FROM wfiscal.m00042 UNION ALL SELECT * FROM wfiscal.m00043',
            'SELECT * FROM wfiscal.m00042 WHERE EXISTS(SELECT 1 FROM wfiscal.m00043)',
            'SELECT senha FROM wfiscal.m00042','SELECT m.senha FROM wfiscal.m00042 m',
            'SELECT * FROM m00042','SELECT * FROM otherdb.wfiscal.m00042',
            'SELECT pg_catalog.pg_read_file(\'/etc/passwd\') FROM wfiscal.m00042',
            'WITH RECURSIVE x AS (SELECT 1 UNION ALL SELECT * FROM x) SELECT * FROM x',
            'COPY wfiscal.m00042 TO PROGRAM \'cmd\'', 'EXPLAIN ANALYZE SELECT * FROM wfiscal.m00042',
            'SELECT * FROM generate_series(1,1000000000)',
        ]
        for query in queries:
            with self.subTest(query=query),self.assertRaises(ValueError):compile_query(query,self.catalog)

    def test_column_policy_applies_to_asterisk_join_and_cte(self):
        config=copy.deepcopy(DEFAULT);config['tabelas']['wfiscal.m00042']={'tabela_empresa':True,'colunas_negadas':['segredo_fiscal']}
        catalog=FakeCatalog(Policy(config))
        sql,_=compile_query('SELECT * FROM wfiscal.m00042',catalog);self.assertNotIn('segredo_fiscal',sql)
        for query in ['WITH a AS (SELECT * FROM wfiscal.m00042) SELECT segredo_fiscal FROM a','SELECT a.cdnota FROM wfiscal.m00042 a WHERE a.segredo_fiscal IS NOT NULL']:
            with self.assertRaises(ValueError):compile_query(query,catalog)

    def test_policy_denies_other_companies_admin_tables_and_unscoped_tables(self):
        config=copy.deepcopy(DEFAULT);config['empresas']=[42];config['tabelas']['wfiscal.usuarios']={'global':True}
        p=Policy(config)
        for operation in [lambda:p.company(43),lambda:p.rule('wfiscal','usuarios',42),lambda:p.rule('wfiscal','m00043',42),lambda:p.rule('public','m00042',42)]:
            with self.assertRaises(ValueError):operation()

    def test_dedicated_role_required_and_privileged_role_rejected(self):
        for flags,writable in [((True,False,False,False,False),False),((False,False,False,False,False),True)]:
            ROLE_CACHE.clear();con=MagicMock();cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.side_effect=[('db','user',*flags),(writable,)]
            with self.assertRaises(ValueError):verify_role(con)
        ROLE_CACHE.clear();con=MagicMock();cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.side_effect=[('db','reader',False,False,False,False,False),(False,)]
        verify_role(con);con.commit.assert_not_called()

    def test_controlled_read_mode_accepts_operational_account_without_checking_write_grants(self):
        con=MagicMock();cur=con.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value=('db','postgres',False,False,False,False,False)
        status=verify_role(con,require_readonly=False)
        self.assertEqual(status,{'usuario':'postgres','modo':'sessao_leitura_controlada'})
        self.assertEqual(cur.execute.call_count,1);con.commit.assert_not_called()
        cur.fetchone.return_value=('db','admin',True,False,False,False,False)
        with self.assertRaises(ValueError):verify_role(con,require_readonly=False)

    def test_policy_keeps_explicit_strict_mode_and_rejects_non_boolean_mode(self):
        self.assertFalse(Policy(copy.deepcopy(DEFAULT)).require_readonly_role)
        strict=copy.deepcopy(DEFAULT);strict['exigir_usuario_leitura']=True
        self.assertTrue(Policy(strict).require_readonly_role)
        invalid=copy.deepcopy(DEFAULT);invalid['exigir_usuario_leitura']='false'
        with self.assertRaises(ValueError):Policy(invalid)

    def test_controlled_mode_never_accepts_writable_transaction(self):
        con=MagicMock();con.cursor.return_value.__enter__.return_value.fetchone.return_value=('off',)
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'ADEN_MCP_DATA':tmp}),patch('universal.database.verify_role') as role:
            with self.assertRaisesRegex(ValueError,'somente leitura'):
                with session(lambda:con,42,'readonly-test'):self.fail('Writable transaction was accepted')
            role.assert_not_called();con.close.assert_called_once();con.commit.assert_not_called()

    def test_session_snapshot_readonly_and_cleanup_even_on_error(self):
        con=MagicMock();con.cursor.return_value.__enter__.return_value.fetchone.return_value=('on',)
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'ADEN_MCP_DATA':tmp}),patch('universal.database.verify_role'),patch('universal.database.exact_json'):
            with self.assertRaisesRegex(RuntimeError,'test'):
                with session(lambda:con,42,'test','SELECT secret_literal') as (_,_,state):raise RuntimeError('test')
            con.set_session.assert_called_once_with(isolation_level='REPEATABLE READ',readonly=True,autocommit=False);con.close.assert_called_once();con.commit.assert_not_called()
            log=(Path(tmp)/'consultas-auditoria.jsonl').read_text(encoding='utf-8');self.assertNotIn('secret_literal',log);self.assertIn('consulta_sha256',log)

    def test_exact_serialization_preserves_null_empty_identifier_and_decimals(self):
        original={'id':'000901','key':'0'*44,'value':Decimal('12345678901234567890.12345678'),'empty':'','null':None,'date':date(2013,3,6)}
        result=value(original);self.assertEqual(result['value'],'12345678901234567890.12345678');self.assertEqual(result['id'],'000901');self.assertIsNone(result['null']);self.assertEqual(result['empty'],'')

    def test_all_dynamic_literals_are_bound_parameters_including_percent(self):
        cur=MagicMock();execute_read(cur,"SELECT 'a%b''c' AS valor FROM wfiscal.m00042 WHERE cdnota='000901' OFFSET 0 LIMIT 1")
        query,params=cur.execute.call_args.args
        self.assertNotIn('000901',query);self.assertNotIn("a%b",query);self.assertIn("a%b'c",params.values());self.assertIn('000901',params.values())
        statement,_=compile_query('SELECT CDNOTA FROM WFISCAL.M00042',self.catalog);self.assertIn('wfiscal',statement)

@unittest.skipUnless(os.name=='nt','Exportações usam DPAPI do Windows')
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'ADEN_MCP_DATA':self.temp.name});self.env.start()
        self.clean=patch.object(exports,'start_cleaner');self.clean.start()
        self.catalog=FakeCatalog();self.con=MagicMock();self.cursor=MagicMock()
        self.con.cursor.side_effect=lambda *args,**kw:self.cursor if kw.get('name') else MagicMock()
        self.cursor.__enter__.return_value=self.cursor
        self.cursor.description=[(name,25,None,None,None,None,None) for name in ('id','amount','empty','nullable')]
    def tearDown(self):self.clean.stop();self.env.stop();self.temp.cleanup()
    def create(self,fmt):
        self.cursor.fetchmany.side_effect=[[('000901',Decimal('2000.00000000'),'',None)],[]]
        return exports.export(self.con,self.catalog,'SELECT * FROM authorized',['wfiscal.m00042'],fmt)
    def test_csv_json_and_parquet_recoverable_expire_and_preserve_precision(self):
        for fmt in ('csv','json','parquet'):
            with self.subTest(fmt=fmt):
                item=self.create(fmt);raw=exports.read_data(item['id']);self.assertEqual(len(raw),item['bytes']);self.assertEqual(item['linhas'],1)
                self.assertNotIn(b'000901',exports.paths(item['id'])[1].read_bytes())
                restored=bytearray();offset=0
                while True:
                    chunk=exports.chunk(item['id'],offset,7);restored.extend(base64.b64decode(chunk['conteudo']))
                    if chunk['concluido']:break
                    offset=chunk['proximo_offset']
                self.assertEqual(bytes(restored),raw)
                if fmt=='json':
                    row=json.loads(raw)[0];self.assertEqual(row,{'id':'000901','amount':'2000.00000000','empty':'','nullable':None})
                elif fmt=='parquet':
                    import pyarrow.parquet as pq
                    self.assertEqual(pq.read_table(io.BytesIO(raw)).to_pylist()[0]['amount'],'2000.00000000')
                else:self.assertIn(b'\\N',raw)
    def test_expiry_policy_owner_and_path_traversal_are_enforced(self):
        item=self.create('json')
        with patch.dict(os.environ,{'ADEN_DB_USER':'other'}),self.assertRaises(ValueError):exports.metadata(item['id'])
        with patch('universal.exports.time.time',return_value=10**12),self.assertRaises(ValueError):exports.metadata(item['id'])
        self.assertFalse(exports.paths(item['id'])[1].exists())
        with self.assertRaises(ValueError):exports.read_data('../credentials')
    def test_limit_failure_never_publishes_partial_file(self):
        self.catalog.policy.data['limites']['exportacao_bytes']=5
        with self.assertRaises(ValueError):self.create('json')
        self.assertEqual(list(exports.folder().glob('*.json')),[]);self.assertEqual(list(exports.folder().glob('*.dpapi')),[])

    def test_mcp_export_has_real_resource_link_and_structured_manifest(self):
        from contextlib import contextmanager
        @contextmanager
        def scope(*args):yield self.con,self.catalog,{'rows':0}
        self.cursor.fetchmany.side_effect=[[('000901',Decimal('2000.00'),'',None)],[]]
        with patch('universal.tools.session',scope):
            result=asyncio.run(servidor.mcp.call_tool('exportar_dados',{'empresa':42,'consulta':'SELECT cdnota FROM wfiscal.m00042','formato':'json'}))
        # FastMCP retorna CallToolResult para preservar o resource_link e não serializá-lo como texto.
        self.assertTrue(any(item.type=='resource_link' for item in result.content));self.assertEqual(result.structuredContent['arquivo']['linhas'],1)

    def test_bulk_export_counts_every_row_in_single_cursor_and_recovers_all_bytes(self):
        rows=5000
        self.cursor.fetchmany.side_effect=([ (f'{i:08}',Decimal('2000.12345678'),'',None) ] for i in range(rows))
        original=self.cursor.fetchmany.side_effect
        import itertools
        self.cursor.fetchmany.side_effect=itertools.chain(original,[[]])
        item=exports.export(self.con,self.catalog,'SELECT * FROM authorized',['wfiscal.m00042'],'json')
        raw=exports.read_data(item['id']);result=json.loads(raw)
        self.assertEqual(item['linhas'],rows);self.assertEqual(len(result),rows);self.assertEqual(result[-1]['id'],'00004999');self.assertEqual(result[-1]['amount'],'2000.12345678')
        self.assertEqual(sum(1 for call in self.con.cursor.call_args_list if call.kwargs.get('name')),1)
        self.assertEqual(item['bytes'],len(raw));self.assertFalse(item['parcial'])

class ToolCatalogTests(unittest.TestCase):
    def test_access_key_exact_44_digits_and_absence_are_distinguished(self):
        from aden.fiscal_sources import FIELDS
        from psycopg2 import sql
        fields=dict(id='178',number='000901',series='2',supplier='CONCEITO',source_table='wfiscal.m00042',source='Entrada',source_type='E',party_key='F:1')
        for key,state in [('0'*44,'present'),(None,'not_registered'),(None,'column_unavailable')]:
            connect=MagicMock();con=connect.return_value;cur=con.cursor.return_value.__enter__.return_value;cur.fetchone.return_value=('on',)
            row={**fields,'access_key':key,'access_key_state':state}
            cur.fetchall.side_effect=[[(42,'BUG','12345678000190')],[tuple(row.get(k) for k in FIELDS)+(1,)]]
            with patch.object(servidor.fiscal,'fiscal_period',return_value=(None,None)),patch('aden.fiscal_sources.fiscal_union',return_value=(sql.SQL('SELECT 1'),[],[],[],[])):
                result=servidor.fiscal.find_fiscal_notes({},'dummy',42,'901',connect=connect)
            note=result['notes'][0];self.assertEqual(note['access_key'],key);self.assertEqual(note['access_key_state'],state);self.assertEqual(note['number'],'000901')
            self.assertEqual(note['access_key_format_valid'],key is not None)

    def test_legacy_policy_never_returns_fields_denied_by_custom_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'policy.json';data=copy.deepcopy(DEFAULT);data['tabelas']['wfiscal.m00042']={'tabela_empresa':True,'colunas_negadas':['chave_acesso_nota_eletronica']};p.write_text(json.dumps(data),encoding='utf-8')
            with patch.dict(os.environ,{'ADEN_MCP_POLICY':str(p)}),self.assertRaises(ValueError):servidor.legacy_result_policy({'tabelas_consultadas':['wfiscal.m00042']},42)

    def test_all_seven_previous_tools_and_universal_tools_registered_readonly(self):
        tools=asyncio.run(servidor.mcp.list_tools());names={t.name for t in tools}
        self.assertEqual(len(names),21)
        self.assertTrue({'testar_conexao','consultar_empresas','consultar_contas','consultar_notas','consultar_notas_saida','consultar_fornecedores','consultar_lancamentos','executar_select','consultar_tabela','exportar_dados','consultar_xml'}<=names)
        self.assertTrue(all(t.annotations.readOnlyHint and not t.annotations.destructiveHint for t in tools))
        resources=asyncio.run(servidor.mcp.list_resource_templates());self.assertTrue(any('exportacoes' in str(r.uriTemplate) for r in resources))

if __name__=='__main__':unittest.main()
