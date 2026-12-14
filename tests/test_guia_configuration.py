import json
import unittest
from sqlalchemy import select
from tests import test_guia
from aden.models import BankRule, Bank, GuiaProposal
from aden.desktop_api import handle


class ConfigurationTests(unittest.TestCase):
    call=test_guia.GuiaTests.call
    prepare=test_guia.GuiaTests.prepare
    tearDown=test_guia.GuiaTests.tearDown

    def setUp(self):
        test_guia.GuiaTests.setUp(self)
        self.s.save_account(self.c,self.p,dict(code='131',description='Banco Brasil',active=True,verified=True,kind='analitica'))
        self.first=self.rule('Empresa Alfa','786')
        self.second=self.rule('Empresa Beta','131')
        self.bradesco=self.rule('Bradesco - 0003-0 - Posto Empresa Alfa','786')

    def rule(self,contains,credit):
        result=self.prepare('rule',dict(contains=contains,supplier_name='',debit='',credit=credit))
        return self.call('guia_apply',proposal_id=result['proposals'][0]['id'])['id']

    def proposal(self,kind,data,**kwargs):
        result=self.call('guia_prepare',response=json.dumps(dict(message='Confira.',actions=[dict(kind=kind,data=data)])),**kwargs)
        self.assertEqual(result['errors'],[])
        return result['proposals'][0]

    def test_user_example_edits_existing_rules_preserving_bradesco_and_ids(self):
        before=self.call('guia_rules')
        first=self.proposal('rule_update',dict(id=self.first,changes=dict(credit='131',contains='Banco do Brasil - 0002-0 - Posto Empresa Alfa')))
        second=self.proposal('rule_update',dict(id=self.second,changes=dict(credit='786')),rules_only=True)
        self.assertEqual(self.call('guia_rules'),before)
        self.assertEqual(first['data']['before']['contains'],'Empresa Alfa')
        for proposal in (first,second):
            saved=self.call('guia_apply',proposal_id=proposal['id'],rules_only=True)
            replay=self.call('guia_apply',proposal_id=proposal['id'])
            self.assertTrue(replay['replayed']);self.assertEqual(saved['id'],replay['id'])
        rows={r['id']:r for r in self.call('guia_rules')}
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[self.first]['credit'],'131')
        self.assertEqual(rows[self.first]['contains'],'Banco do Brasil - 0002-0 - Posto Empresa Alfa')
        self.assertEqual(rows[self.second]['credit'],'786')
        self.assertEqual(rows[self.bradesco],before[2])
        self.assertEqual(self.s.entries(self.c),[])

    def test_pause_catalog_inactive_and_delete_with_concurrency_guard(self):
        pause=self.proposal('rule_update',dict(id=self.first,changes=dict(active=False)))
        self.call('guia_apply',proposal_id=pause['id'])
        catalog=self.call('guia_query',tool='consultar_configuracoes',arguments=dict(tipo='regras',pesquisa='Empresa Alfa'))
        self.assertTrue(any(r['id']==self.first and not r['active'] for r in catalog['items']))
        delete=self.proposal('rule_delete',dict(id=self.first))
        with self.db.Session.begin() as session:session.get(BankRule,self.first).credit='131'
        with self.assertRaisesRegex(ValueError,'mudou'):self.call('guia_apply',proposal_id=delete['id'])
        delete=self.proposal('rule_delete',dict(id=self.first))
        self.call('guia_apply',proposal_id=delete['id'])
        self.assertNotIn(self.first,[r['id'] for r in self.call('guia_rules')])

    def test_bank_create_edit_duplicate_revalidation_and_workbook_rename(self):
        proposal=self.proposal('bank',dict(name='Banco teste',credit='131',agency='123'))
        self.assertEqual(self.s.banks(self.c,self.p),[])
        saved=self.call('guia_apply',proposal_id=proposal['id'])
        edit=self.proposal('bank_update',dict(id=saved['id'],changes=dict(credit='786',notes='Atualizado')))
        self.call('guia_apply',proposal_id=edit['id'])
        bank=self.s.banks(self.c,self.p)[0]
        self.assertEqual((bank.credit,bank.agency,bank.notes),('786','123','Atualizado'))
        catalog=self.call('guia_query',tool='consultar_configuracoes',arguments=dict(tipo='contas_pagadoras'))
        self.assertEqual(catalog['items'][0]['id'],saved['id'])
        stale=self.proposal('bank_update',dict(id=saved['id'],changes=dict(credit='131')))
        with self.db.Session.begin() as session:session.get(Bank,saved['id']).notes='Mudou em outra janela'
        with self.assertRaisesRegex(ValueError,'mudou'):self.call('guia_apply',proposal_id=stale['id'])
        self.assertEqual(self.prepare('bank',dict(name='Banco teste',credit='131'))['proposals'],[])
        rename=self.proposal('workbook_update',dict(id=self.b,changes=dict(name='Nome novo')))
        self.call('guia_apply',proposal_id=rename['id'])
        book=self.s.workbooks(self.c,self.p)[0]
        self.assertEqual((book.name,book.period),('Nome novo','2026-10'))

    def test_invalid_ids_fields_accounts_and_scope_never_prepare(self):
        for data in [dict(id=True,changes=dict(credit='131')),dict(id=self.first,changes=dict(credit='999')),dict(id=self.first,changes=dict(company=99)),dict(id=self.first,changes=dict(active='false'))]:
            self.assertEqual(self.prepare('rule_update',data)['proposals'],[])
        self.assertEqual(self.prepare('workbook_update',dict(id=self.b,changes=dict(period='2027-01')))['proposals'],[])
        proposal=self.proposal('rule_update',dict(id=self.first,changes=dict(credit='131')))
        other=self.s.create_company('Outra empresa',seed_rules=False);plan=self.s.plans(other)[0].id
        with self.assertRaises(ValueError):handle(self.temp.name,dict(action='guia_apply',payload=dict(company=other,plan=plan,proposal_id=proposal['id'])))
        with self.db.Session() as session:self.assertEqual(session.get(GuiaProposal,proposal['id']).status,'pending')

    def test_rules_screen_rejects_bank_proposals(self):
        with self.assertRaises(ValueError):
            self.call('guia_prepare',rules_only=True,response=json.dumps(dict(message='Banco',actions=[dict(kind='bank',data=dict(name='X',credit='131'))])))
