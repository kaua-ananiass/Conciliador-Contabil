import json
import unittest
from datetime import date
from unittest.mock import patch,MagicMock
from . import test_guia as fixtures
from aden.models import Company


class QueryTests(unittest.TestCase):
    tearDown=fixtures.GuiaTests.tearDown
    call=fixtures.GuiaTests.call
    payment=fixtures.GuiaTests.payment
    prepare=fixtures.GuiaTests.prepare
    def setUp(self):
        fixtures.GuiaTests.setUp(self)
        with self.db.Session.begin() as session:
            company=session.get(Company,self.c);company.external_code='101';company.tax_id='12345678000190'

    def query(self,tool,arguments,connections=None):
        return self.call('guia_query',tool=tool,arguments=arguments,connections=connections or {})

    def test_model_cannot_supply_sql_credentials_or_change_company(self):
        for tool,args in [('delete',{}),('consultar_notas',{'sql':'DELETE FROM entries'}),('consultar_contas',{'company':99}),('consultar_historico',{'password':'secret'})]:
            with self.assertRaises(ValueError):self.query(tool,args)
        self.assertEqual(self.s.entries(self.c),[])

    def test_fiscal_uses_real_company_and_private_connection_and_preserves_sources(self):
        connections={'fiscal':{'settings':{'host':'server','dbname':'db','user':'tester','password':'BAD'},'password':'SESSION_ONLY'}}
        with patch('aden.fiscal.find_fiscal_notes',return_value={'notes':[{'number':'123','source_table':'wfiscal.m00101'}],'has_more':True}) as read:
            result=self.query('consultar_notas',{'numero':'123','pagina':1},connections)
        args=read.call_args
        self.assertEqual(args.args[1:5],('SESSION_ONLY','101','123','12345678000190'))
        self.assertNotIn('password',args.args[0]);self.assertEqual(args.kwargs['offset'],100)
        self.assertTrue(result['has_more']);self.assertTrue(result['read_only']);self.assertNotIn('SESSION_ONLY',json.dumps(result))

    def test_missing_connection_and_bad_filters_are_not_empty_results(self):
        with self.assertRaisesRegex(ValueError,'Configurações'):self.query('consultar_notas',{'numero':'123'})
        for args in [{'pagina':True},{'pagina':-1},{'numero':{}},{'numero':'x'*151}]:
            with self.assertRaises(ValueError):self.query('consultar_notas',args)

    def test_supplier_query_handles_name_variations(self):
        with patch('aden.fiscal.fiscal_supplier_catalog',return_value={'suppliers':[dict(code='2',name='RENOVADORA PNEUS FUTURA LTDA',tax_id='999')],'warnings':[]}):
            result=self.query('consultar_fornecedores',{'nome':'PNEUS FUTURA'},{'fiscal':{'password':'SESSION'}})
        self.assertEqual(result['suppliers'][0]['code'],'2')

    def test_rules_are_scoped_and_require_user_confirmation(self):
        rule=self.prepare('rule',dict(contains='BANCO TESTE',supplier_name='Fornecedor teste',debit='81',credit='786'))['proposals'][0]
        self.call('guia_apply',proposal_id=rule['id'])
        result=self.query('consultar_regras',{'fornecedor':'Fornecedor teste','conta_pagadora':'BANCO TESTE / 123'})
        self.assertEqual(len(result['rules']),1);self.assertTrue(result['requires_confirmation']);self.assertEqual(self.s.entries(self.c),[])
        self.assertEqual(self.query('consultar_regras',{'fornecedor':'Outra empresa','conta_pagadora':'BANCO TESTE'})['rules'],[])

    def test_rule_match_blocks_proposal_until_user_chooses(self):
        rule=self.prepare('rule',dict(contains='BANCO TESTE',supplier_name='',debit='81',credit='786'))['proposals'][0]
        saved=self.call('guia_apply',proposal_id=rule['id'])
        response=json.dumps(dict(message='Proposta',actions=[dict(kind='payment',data=self.payment())]))
        waiting=self.call('guia_prepare',response=response)
        self.assertEqual(waiting['proposals'],[]);self.assertEqual(len(waiting['rule_choices']),1)
        identifier=waiting['rule_choices'][0]['id']
        self.assertEqual(self.s.entries(self.c),[])
        for use in (True,False):
            ready=self.call('guia_prepare',response=response,rule_decision=dict(ids=[identifier],use=use))
            self.assertEqual(len(ready['proposals']),1)
        denied=self.call('guia_prepare',response=response,rule_decision=dict(ids=[identifier+9999],use=True))
        self.assertEqual(denied['proposals'],[])

    def test_local_search_finds_older_records_outside_recent_sample(self):
        for i in range(28):
            data=self.payment();data['document']=str(1000+i)
            proposal=self.prepare(data=data)['proposals'][0];self.call('guia_apply',proposal_id=proposal['id'])
        result=self.query('consultar_historico',{'documento':'1000','inicio':'2026-01-01','fim':'2026-12-31','origem':'local'})
        self.assertEqual(result['total'],2);self.assertEqual(result['entries'][0]['document'],'1000')
        self.assertEqual(self.query('consultar_contas',{'pesquisa':'274'})['accounts'][0]['code'],'274')

    def test_remote_history_is_bounded_and_rejects_company_mismatch(self):
        connections={'contabil':{'password':'SESSION'}}
        with patch('aden.alterdata.read_company_history',return_value={'tax_id':'12345678000190','source_table':'wcont.mv00101','movements':[],'has_more':False}) as read:
            result=self.query('consultar_historico',{'documento':'123','origem':'contabil','inicio':'2026-01-01','fim':'2026-12-31'},connections)
            self.assertTrue(result['read_only']);self.assertEqual(read.call_args.kwargs['limit'],100)
            with self.assertRaises(ValueError):self.query('consultar_historico',{'documento':'123','inicio':'2020-01-01','fim':'2026-12-31'},connections)
        with patch('aden.alterdata.read_company_history',return_value={'tax_id':'DIFFERENT','movements':[]}):
            with self.assertRaisesRegex(ValueError,'CNPJ'):self.query('consultar_historico',{'documento':'123','origem':'contabil'},connections)

    def test_history_sql_is_parameterized_paginated_and_readonly(self):
        from aden.alterdata import read_company_history
        connect=MagicMock();con=connect.return_value;cursor=con.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value=('on',)
        columns=['idmovimento','idlote','idlotelancamento','dtlancamento','vllancamento','idconta','idcontrapartida','dshistorico','dsdocumento']
        cursor.fetchall.side_effect=[[(c,) for c in columns],[]]
        with patch('aden.alterdata.read_company_plan',return_value={'external_plan':'16'}):
            read_company_history({'host':'server','dbname':'db','user':'tester'},'SESSION','101','2026-01-01','2026-12-31',connect,document="123' OR 1=1 --",supplier_name='PNEUS FUTURA',limit=100,offset=100)
        params=cursor.execute.call_args.args[1]
        self.assertIn("123' OR 1=1 --",params);self.assertEqual(params[-2:],(101,100))
        con.set_session.assert_called_once_with(readonly=True,autocommit=False);con.commit.assert_not_called();con.close.assert_called_once()
