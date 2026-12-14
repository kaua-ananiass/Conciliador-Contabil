import json
import unittest
import uuid
from unittest.mock import patch
from sqlalchemy import select
from aden.models import Company,Installment,Decision
from aden.studio_installments import preview
from tests.test_desktop_api import DesktopAPITests


class StudioInstallmentTests(unittest.TestCase):
    def setUp(self):
        self.fixture=DesktopAPITests();self.fixture.setUp()
        self.s=self.fixture.s;self.db=self.fixture.db
        with self.db.Session.begin() as session:
            session.get(Company,self.fixture.c).external_code='219'
        self.note=dict(number='123',supplier='Fornecedor teste',amount_cents=121794,issue_date='2026-01-01',source_table='wfiscal.m00219',source='Entrada',id='42',record_key='wfiscal.m00219:42',fiscal_company_code='219',cancelled='N')
        self.config=dict(note=self.note,total=4,current=1,boleto_cents=30449,current_date='31/01/2026')

    def tearDown(self):self.fixture.tearDown()

    def payment(self):
        result=self.fixture.payload();result['form'].update(document='123',supplier_name='Fornecedor teste',amount='304,49')
        result['parts']=[dict(side='debit',code='81',amount='304,49'),dict(side='credit',code='786',amount='304,49')]
        result['installment']=self.config
        return result

    def rows(self):return self.s.installments(self.fixture.c,self.fixture.p)

    def test_monthly_preview_is_exact_and_creates_nothing(self):
        result=self.fixture.call('installment_preview',**self.config)
        self.assertEqual(result['amounts'],[30449,30449,30449,30447])
        self.assertEqual(result['scheduled_dates'][:3],['2026-01-31','2026-02-28','2026-03-31'])
        self.assertEqual(self.rows(),[]);self.assertEqual(self.s.entries(self.fixture.c),[])

    def test_save_links_only_current_payment_and_replay_does_not_duplicate(self):
        payload=self.payment();saved=self.fixture.call('save_payment',**payload)
        rows=self.rows();self.assertEqual(len(rows),4)
        self.assertEqual(len(self.s.entries(self.fixture.c)),2)
        self.assertTrue(all(row.paid_date is None for row in rows))
        loaded=self.fixture.call('payment',id=saved['id'])
        self.assertEqual(loaded['installment']['number'],1)
        self.assertEqual(loaded['installment']['amount_cents'],30449)
        self.assertEqual(json.loads(rows[1].raw_json)['scheduled_date'],'2026-02-28')
        linked=[entry for entry in self.s.entries(self.fixture.c) if entry.installment_id]
        self.assertEqual(len(linked),1)
        catalog=self.fixture.call('installment_catalog',document='000123')['rows']
        self.assertEqual([row['linked'] for row in catalog],[True,False,False,False])
        self.assertTrue(self.fixture.call('save_payment',**payload)['replayed'])
        self.assertEqual(len(self.rows()),4)
        listed=self.fixture.call('list')['rows'][0]
        self.assertEqual(listed['installment']['total'],4)

    def test_existing_installment_and_edit_preserve_contract(self):
        first=self.fixture.call('save_payment',**self.payment())
        future=self.rows()[1]
        payload=self.payment();payload['request_id']=str(uuid.uuid4());payload['installment']={'id':future.id}
        second=self.fixture.call('save_payment',**payload)
        self.assertNotEqual(first['id'],second['id']);self.assertEqual(len(self.rows()),4)
        loaded=self.fixture.call('payment',id=second['id'])
        payload.update(id=second['id'],revisions=loaded['revisions'])
        self.fixture.call('save_payment',**payload)
        self.assertEqual(len(self.rows()),4)
        payload['installment']=None
        payload['revisions']=self.fixture.call('payment',id=second['id'])['revisions']
        self.fixture.call('save_payment',**payload)
        self.assertFalse(self.fixture.call('payment',id=second['id'])['installment'])

    def test_failed_payment_rolls_back_contract_and_audit(self):
        with patch.object(self.s.__class__,'save_entry',side_effect=RuntimeError('Simulated save failure')):
            with self.assertRaises(RuntimeError):self.fixture.call('save_payment',**self.payment())
        self.assertEqual(self.rows(),[])
        with self.db.Session() as session:
            self.assertEqual(list(session.scalars(select(Decision).where(Decision.field=='installment_contract'))),[])

    def test_legacy_installment_link_is_visible_and_preserved(self):
        contract=self.s.create_fiscal_installment_contract(self.fixture.c,self.fixture.p,self.note,4,1,30449)
        identifier=self.s.save_entry(self.fixture.c,self.fixture.p,dict(period='2026-10',workbook_id=self.fixture.b,document='123',supplier_name='Fornecedor teste',payment_date='14/10/2026',amount='304,49',debit='81',credit='786',installment_id=contract['current_id']))
        loaded=self.fixture.call('payment',id=identifier)
        self.assertEqual(loaded['installment']['id'],contract['current_id'])
        listed=self.fixture.call('list')['rows'][0]
        self.assertEqual(listed['installment']['total'],4)

    def test_invalid_or_stale_inputs_never_create_contract(self):
        for change in [dict(note={**self.note,'cancelled':'S'}),dict(note={**self.note,'fiscal_company_code':'292'}),dict(boleto_cents=30000),dict(scheduled_dates=['invalid']*4)]:
            payload=self.payment();payload['installment']={**self.config,**change}
            with self.assertRaises(ValueError):self.fixture.call('save_payment',**payload)
            self.assertEqual(self.rows(),[])


if __name__=='__main__':unittest.main()
