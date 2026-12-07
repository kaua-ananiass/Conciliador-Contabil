import json
import tempfile
import unittest
from unittest.mock import patch
from sqlalchemy import select
from aden.database import Database
from aden.service import Service
from aden.desktop_api import handle
from aden.models import Account,GuiaProposal


class GuiaTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.db=Database(self.temp.name);self.s=Service(self.db)
        self.c=self.s.create_company('Empresa atual',seed_rules=False);self.p=self.s.plans(self.c)[0].id
        self.b=self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
        for code in ('81','274','786'):self.s.save_account(self.c,self.p,dict(code=code,description='Conta '+code,active=True,verified=True,kind='analitica'))

    def tearDown(self):self.db.engine.dispose();self.temp.cleanup()
    def call(self,action,**payload):return handle(self.temp.name,dict(action=action,payload=dict(company=self.c,plan=self.p,**payload)))
    def payment(self):return dict(payment_date='2026-12-01',supplier_name='Fornecedor exemplo',document='123',description='Compra de materiais',bank_name='BANCO TESTE',amount='100,00',parts=[dict(side='debit',code='81',amount='100,00'),dict(side='credit',code='786',amount='100,00')])
    def prepare(self,kind='payment',data=None):return self.call('guia_prepare',response=json.dumps(dict(message='Revise a proposta.',actions=[dict(kind=kind,data=data or self.payment())])))

    def test_prepare_has_no_ledger_rule_or_supplier_side_effect(self):
        result=self.prepare();self.assertEqual(len(result['proposals']),1)
        self.assertEqual(self.s.entries(self.c),[]);self.assertEqual(self.s.bank_rules(self.c,self.p),[])
        self.assertEqual(self.s.supplier_search(self.c),[])
        self.assertEqual(result['proposals'][0]['status'],'pending')

    def test_receipt_interest_is_split_without_adding_it_twice(self):
        data=self.payment();data['amount']='1.012,46';data['parts']=[dict(side='debit',code='81',amount='1.000,00'),dict(side='debit',code='274',amount='12,46',name='Juros'),dict(side='credit',code='786',amount='1.012,46')]
        proposal=self.prepare(data=data)['proposals'][0]
        self.assertEqual(len(proposal['data']['parts']),3);self.assertEqual(self.s.entries(self.c),[])
        saved=self.call('guia_apply',proposal_id=proposal['id']);loaded=self.call('payment',id=saved['id'])
        self.assertEqual(loaded['form']['amount'],'1.012,46');self.assertEqual(len(loaded['parts']),3)
        data['amount']='1.024,92';self.assertEqual(self.prepare(data=data)['proposals'],[])

    def test_apply_is_atomic_scoped_and_idempotent_and_ignores_client_data(self):
        proposal=self.prepare()['proposals'][0]
        first=self.call('guia_apply',proposal_id=proposal['id'],data={'amount':'999999,00'})
        second=self.call('guia_apply',proposal_id=proposal['id'])
        self.assertEqual(first['id'],second['id']);self.assertTrue(second['replayed'])
        entries=self.s.entries(self.c);self.assertEqual(len(entries),2)
        self.assertTrue(all(e.amount_cents==10000 and not e.reviewed for e in entries))
        self.assertEqual(len(self.s.workbooks(self.c,self.p,'2026-12')),1)
        loaded=self.call('payment',id=first['id']);self.assertEqual(loaded['form']['document'],'123')

    def test_proposal_cannot_cross_company_or_plan(self):
        proposal=self.prepare()['proposals'][0]
        other=self.s.create_company('Outra empresa',seed_rules=False);other_plan=self.s.plans(other)[0].id
        with self.assertRaises(ValueError):handle(self.temp.name,dict(action='guia_apply',payload=dict(company=other,plan=other_plan,proposal_id=proposal['id'])))
        self.assertEqual(self.s.entries(other),[]);self.assertEqual(self.s.entries(self.c),[])

    def test_invalid_codes_unbalanced_amounts_and_forbidden_actions_are_rejected(self):
        invalid=self.payment();invalid['parts'][0]['code']='999'
        self.assertEqual(self.prepare(data=invalid)['proposals'],[])
        invalid=self.payment();invalid['parts'][0]['amount']='99,99'
        self.assertEqual(self.prepare(data=invalid)['proposals'],[])
        invalid=self.payment();invalid['intercompany']={'company':999}
        self.assertEqual(self.prepare(data=invalid)['proposals'],[])
        self.assertEqual(self.prepare(kind='delete')['proposals'],[])
        self.assertEqual(self.s.entries(self.c),[])

    def test_account_change_during_review_is_revalidated(self):
        proposal=self.prepare()['proposals'][0]
        with self.db.Session.begin() as session:
            account=session.scalar(select(Account).where(Account.company_id==self.c,Account.code=='81'));account.active=False
        with self.assertRaises(ValueError):self.call('guia_apply',proposal_id=proposal['id'])
        self.assertEqual(self.s.entries(self.c),[])

    def test_failed_payment_rolls_back_workbook_entries_supplier_and_status(self):
        proposal=self.prepare()['proposals'][0];original=Service.save_entry;calls=[]
        def fail(instance,*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise RuntimeError('Falha simulada')
            return original(instance,*args,**kwargs)
        with patch.object(Service,'save_entry',fail),self.assertRaises(RuntimeError):self.call('guia_apply',proposal_id=proposal['id'])
        self.assertEqual(self.s.entries(self.c),[]);self.assertEqual(self.s.workbooks(self.c,self.p,'2026-12'),[])
        self.assertEqual(self.s.supplier_search(self.c),[])
        with self.db.Session() as session:self.assertEqual(session.get(GuiaProposal,proposal['id']).status,'pending')

    def test_rule_is_saved_once_and_participant_and_bank_conditions_apply(self):
        data=dict(contains='Banco teste',supplier_name='Fornecedor novo',debit='81',credit='786')
        proposal=self.prepare('rule',data)['proposals'][0]
        result=self.call('guia_apply',proposal_id=proposal['id']);self.assertEqual(result['kind'],'rule')
        self.call('guia_apply',proposal_id=proposal['id'])
        self.assertEqual(len(self.s.bank_rules(self.c,self.p)),1)
        self.assertEqual(self.call('guia_rule_values',bank_name='BANCO TESTE AG 1',supplier_name='Fornecedor novo')['values'],{'debit':'81','credit':'786'})
        self.assertEqual(self.call('guia_rule_values',bank_name='Outro banco',supplier_name='Fornecedor novo')['values'],{})
        self.assertEqual(self.prepare('rule',data)['proposals'],[])

    def test_dismissed_proposal_cannot_be_applied(self):
        proposal=self.prepare()['proposals'][0];self.call('guia_dismiss',proposal_id=proposal['id'])
        with self.assertRaises(ValueError):self.call('guia_apply',proposal_id=proposal['id'])
        self.assertEqual(self.s.entries(self.c),[])

    def test_intercompany_payment_requires_explicit_form_review(self):
        with patch('aden.intercompany.identify',return_value={'relation':{'company':999}}):
            result=self.prepare()
        self.assertEqual(result['proposals'],[])
        self.assertIn('entre empresas',result['errors'][0])

    def test_unstructured_response_never_executes_and_context_has_no_credentials(self):
        result=self.call('guia_prepare',response='Uma explicação, sem comandos.')
        self.assertEqual(result['proposals'],[])
        context=self.call('guia_context');self.assertEqual(context['company']['id'],self.c)
        self.assertNotIn('password',json.dumps(context));self.assertNotIn('host',context)
        self.assertEqual({a['code'] for a in context['accounts']},{'81','274','786'})


if __name__=='__main__':unittest.main()
