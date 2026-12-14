import json
import unittest
import uuid
from datetime import date
from sqlalchemy import select
from aden.models import Installment,Entry,Company
from tests import test_studio_installments as fixture


class InstallmentHistoryTests(unittest.TestCase):
    def setUp(self):
        self.case=fixture.StudioInstallmentTests();self.case.setUp()
        self.api=self.case.fixture;self.s=self.case.s;self.db=self.case.db
        self.c=self.api.c;self.p=self.api.p
    def tearDown(self):self.case.tearDown()

    def test_all_months_grouped_and_multiple_payment_not_counted_twice(self):
        first=self.api.call('save_payment',**self.case.payment())
        second=self.case.payment();second['request_id']=str(uuid.uuid4());second['installment']={'id':self.case.rows()[1].id}
        book=self.s.create_workbook(self.c,self.p,'Novembro','2026-11')
        second.update(workbook=book,period='2026-11');second['form']['payment_date']='20/11/2026'
        saved=self.api.call('save_payment',**second)
        before=[(e.id,e.revision,e.formulas_json) for e in self.s.entries(self.c)]
        history=self.api.call('installment_history')
        self.assertTrue(history['all_periods']);self.assertTrue(history['read_only'])
        self.assertEqual(history['total_count'],1)
        group=history['groups'][0];self.assertEqual((group['recorded_count'],group['remaining_count']),(2,2))
        self.assertEqual(group['recorded_cents'],60898)
        self.assertEqual([p['id'] for row in group['rows'] for p in row['payments']],[first['id'],saved['id']])
        self.assertEqual(group['rows'][1]['payments'][0]['workbook'],'Novembro')
        self.assertEqual([(e.id,e.revision,e.formulas_json) for e in self.s.entries(self.c)],before)
        self.assertTrue(all(p.paid_date is None for p in self.case.rows()))

    def test_third_installment_and_past_forecasts_are_not_assumed_paid(self):
        payload=self.case.payment();payload['installment']={**self.case.config,'current':3}
        self.api.call('save_payment',**payload)
        group=self.api.call('installment_history')['groups'][0]
        self.assertEqual((group['recorded_count'],group['remaining_count']),(1,3))
        self.assertEqual(len(group['rows'][0]['payments']),0)
        self.assertIsNone(group['rows'][0]['paid_date'])
        self.assertEqual(group['rows'][0]['scheduled_date'],'2025-11-30')

    def test_unlinked_legacy_description_detected_without_inventing_other_payments(self):
        payload=self.api.payload();payload['form']['description']='Pagamento parcela 3/3'
        saved=self.api.call('save_payment',**payload)
        group=self.api.call('installment_history')['groups'][0]
        self.assertEqual(group['source'],'detected')
        self.assertEqual((group['recorded_count'],group['remaining_count']),(1,2))
        self.assertEqual(group['missing_numbers'],[1,2])
        self.assertEqual(group['rows'][0]['payments'][0]['amount_cents'],10150)
        self.assertEqual(group['rows'][0]['amount_cents'],10150)
        self.assertEqual(group['rows'][0]['payments'][0]['id'],saved['id'])
        self.assertTrue(group['warnings']);self.assertEqual(self.case.rows(),[])

    def test_scope_imported_paid_dates_search_and_pagination(self):
        for i in range(13):
            self.s.create_installment_contract(self.c,self.p,str(1000+i),'Fornecedor '+str(i),3,'100,00')
        with self.db.Session.begin() as session:
            row=session.scalar(select(Installment).where(Installment.company_id==self.c,Installment.document=='1000',Installment.number==1));row.paid_date=date(2025,1,2)
        first=self.api.call('installment_history');second=self.api.call('installment_history',page=1)
        self.assertEqual((len(first['groups']),len(second['groups'])),(12,1))
        found=self.api.call('installment_history',search='1000')['groups'][0]
        self.assertEqual((found['recorded_count'],found['remaining_count']),(1,2))
        self.assertEqual(found['rows'][0]['paid_date'],'2025-01-02')
        self.assertEqual(found['color'],self.api.call('installment_history',search='1000')['groups'][0]['color'])
        other=self.s.create_company('Outra empresa',seed_rules=False);other_plan=self.s.plans(other)[0].id
        self.assertEqual(self.api.call('installment_history',company=other,plan=other_plan)['total_count'],0)
        with self.assertRaises(ValueError):self.api.call('installment_history',page=-1)

    def test_catalog_filters_supplier_and_does_not_hide_unrelated_ungrouped_link(self):
        self.s.create_installment_contract(self.c,self.p,'123','Fornecedor A',2,'100,00')
        self.s.create_installment_contract(self.c,self.p,'123','Fornecedor B',2,'100,00')
        rows=self.api.call('installment_catalog',document='123',supplier='Fornecedor B')['rows']
        self.assertEqual(len(rows),2);self.assertTrue(all(row['supplier']=='Fornecedor B' for row in rows))
        reopened=self.api.call('installment_catalog',document='000123',supplier='Nome fiscal diferente',installment_id=rows[1]['id'])['rows']
        self.assertEqual([row['id'] for row in reopened],[row['id'] for row in rows])
        entry=self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.api.b,document='123',supplier_name='Fornecedor B',amount='100,00',installment_id=rows[0]['id']))
        own=self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.api.b,document='999',supplier_name='Fornecedor B',amount='100,00'))
        catalog=self.api.call('installment_catalog',document='123',supplier='Fornecedor B',entry_id=own)['rows']
        self.assertTrue(catalog[0]['linked'])
        self.assertFalse(self.api.call('installment_catalog',document='123',supplier='Fornecedor B',entry_id=entry)['rows'][0]['linked'])
