import json
import uuid
import unittest
from unittest.mock import patch
from sqlalchemy import select
from aden.models import Entry,GuiaProposal
from aden.service import Service
from tests.test_guia import GuiaTests


class PaymentUpdateTests(unittest.TestCase):
    call=GuiaTests.call
    def setUp(self):
        self.fixture=GuiaTests();self.fixture.setUp();self.__dict__.update(self.fixture.__dict__)
        self.s.save_account(self.c,self.p,dict(code='297',description='Conta antiga',active=True,verified=True,kind='analitica'))
        self.ids=[]
        for index in range(12):
            identifier=self.s.save_multiple_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.b,payment_date='14/10/2026',supplier_name=f'Fornecedor {index}',document=f'{index}A / {index}B',bank_name='Banco do Brasil - 0001-X - Posto Empresa Beta',amount='101,50',credit='297'),[dict(document=f'{index}A',amount='100,00',code='81'),dict(document=f'{index}B',amount='1,50',code='274')])
            self.ids.append(identifier)
        self.correct=self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.b,payment_date='30/10/2026',supplier_name='Tributos',document='CSLL',bank_name='Banco do Brasil - 0001-X - Posto Empresa Beta',amount='100,00',debit='81',credit='786'))

    def tearDown(self):self.fixture.tearDown()
    def proposal(self,ids=None,changes=None):
        data=dict(ids=ids or self.ids,changes=changes or {'replace_account':{'side':'credit','from':'297','to':'786'}})
        return self.call('guia_prepare',response=json.dumps({'message':'Revise a troca das contas.','actions':[{'kind':'payment_update','data':data}]}))

    def test_query_exact_bank_and_account_returns_all_twelve_and_excludes_correct(self):
        result=self.call('guia_query',tool='consultar_pagamentos',arguments={'competencia':'2026-10','planilha':'Outubro','conta_pagadora':'Banco do Brasil – 0001-X – Posto Empresa Beta','conta':'297','lado':'credit'})
        self.assertEqual(result['total'],12);self.assertEqual({row['id'] for row in result['payments']},set(self.ids));self.assertTrue(all(len(row['parts'])==3 for row in result['payments']))
        self.assertEqual(self.call('guia_query',tool='consultar_pagamentos',arguments={'conta_pagadora':'Banco diferente'})['total'],0)

    def test_batch_updates_existing_only_and_preserves_values_debits_documents(self):
        before={entry.id:(entry.debit,entry.amount_cents,entry.document,entry.bank_name) for entry in self.s.entries(self.c)}
        proposal=self.proposal(self.ids+[self.correct])['proposals'][0]
        self.assertEqual(proposal['data']['count'],12);self.assertEqual(len(proposal['data']['skipped']),1)
        self.assertTrue(all(self.s.entry(self.c,id).credit=='297' for id in self.ids))
        applied=self.call('guia_apply',proposal_id=proposal['id']);self.assertEqual(applied['count'],12)
        after=self.s.entries(self.c);self.assertEqual(set(before),{row.id for row in after})
        self.assertEqual(before,{entry.id:(entry.debit,entry.amount_cents,entry.document,entry.bank_name) for entry in after})
        self.assertTrue(all(self.s.entry(self.c,id).credit=='786' for id in self.ids))
        self.assertEqual(self.s.entry(self.c,self.correct).credit,'786')
        self.assertTrue(self.call('guia_apply',proposal_id=proposal['id'])['replayed'])

    def test_stale_revision_refuses_entire_batch(self):
        proposal=self.proposal()['proposals'][0]
        with self.db.Session.begin() as session:session.get(Entry,self.ids[-1]).revision+=1
        with self.assertRaisesRegex(ValueError,'mudou'):self.call('guia_apply',proposal_id=proposal['id'])
        self.assertTrue(all(self.s.entry(self.c,id).credit=='297' for id in self.ids))

    def test_failure_rolls_back_all_and_preserves_proposal(self):
        proposal=self.proposal()['proposals'][0];original=Service.save_entry;calls=[]
        def fail(instance,*args,**kwargs):
            calls.append(1)
            if len(calls)==5:raise RuntimeError('Simulated failure')
            return original(instance,*args,**kwargs)
        with patch.object(Service,'save_entry',fail),self.assertRaises(RuntimeError):self.call('guia_apply',proposal_id=proposal['id'])
        self.assertTrue(all(self.s.entry(self.c,id).credit=='297' for id in self.ids))
        with self.db.Session() as session:self.assertEqual(session.get(GuiaProposal,proposal['id']).status,'pending')

    def test_form_edit_and_scope_validation(self):
        result=self.proposal([self.ids[0]],{'form':{'description':'Conferido pela Contia'}})['proposals'][0]
        self.call('guia_apply',proposal_id=result['id']);self.assertEqual(self.call('payment',id=self.ids[0])['form']['description'],'Conferido pela Contia')
        self.assertFalse(self.proposal(changes={'form':{'company':999}})['proposals'])
        self.assertFalse(self.proposal(changes={'replace_account':{'side':'credit','from':'297','to':'999'}})['proposals'])
        self.assertFalse(self.proposal(changes={'form':{'amount':'200,00'}})['proposals'])
        other=self.s.create_company('Outra',seed_rules=False);other_plan=self.s.plans(other)[0].id
        from aden.desktop_api import handle
        with self.assertRaises(ValueError):handle(self.temp.name,{'action':'guia_apply','payload':dict(company=other,plan=other_plan,proposal_id=result['id'])})


if __name__=='__main__':unittest.main()
