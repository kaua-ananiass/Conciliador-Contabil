import uuid
from tests.test_intercompany import IntercompanyTests
from aden.models import Company


class AutoPaymentBankTests(IntercompanyTests):
    def setup_confirmed_rule(self):
        data=self.relation_payload()
        with self.db.Session.begin() as session:
            session.get(Company,self.c).external_code='101'
            session.get(Company,self.payer).external_code='202'
        return data

    def test_bank_identifies_confirmed_company_and_excludes_other_bank_or_own_account(self):
        self.setup_confirmed_rule()
        self.s.create_company('Empresa Alfa provisório',seed_rules=False)
        result=self.call('identify_payment_bank',bank_name='Banco do Brasil - 90001-4 - Empresa Alfa')
        self.assertEqual(result['relation']['company'],self.payer)
        self.assertEqual(result['relation']['workbook'],self.payer_book)
        self.assertEqual(result['credit'],'786')
        self.assertIsNone(self.call('identify_payment_bank',bank_name='Bradesco - 90002-1 - Empresa Alfa')['relation'])
        own=self.call('identify_payment_bank',bank_name='Banco do Brasil - 90003-X - Empresa Beta')
        self.assertIsNone(own['relation']);self.assertEqual(own['credit'],'131')

    def test_new_month_automatic_destination_is_created_only_when_payment_is_saved(self):
        data=self.setup_confirmed_rule()
        bank='Banco do Brasil - 90001-4 - Empresa Alfa'
        detected=self.call('identify_payment_bank',bank_name=bank,period='2026-11')['relation']
        self.assertTrue(detected['auto_create']);self.assertEqual(detected['workbook'],0)
        self.assertFalse(any(b.period=='2026-11' for b in self.s.workbooks(self.payer,self.payer_plan)))
        november=self.s.create_workbook(self.c,self.p,'Novembro','2026-11')
        data['form'].update(payment_date='10/11/2026',bank_name=bank)
        data.update(intercompany=detected,workbook=november,period='2026-11')
        created=self.call('save_payment',**data)
        books=[b for b in self.s.workbooks(self.payer,self.payer_plan) if b.period=='2026-11']
        self.assertEqual(len(books),1)
        self.assertEqual(self.s.entries(self.payer)[0].workbook_id,books[0].id)
        loaded=self.call('payment',id=created['id'])
        self.assertEqual(loaded['intercompany']['workbook'],books[0].id)
        self.assertNotIn('auto_create',loaded['intercompany'])

    def test_all_months_includes_new_month_and_preserves_workbook_when_editing(self):
        october=self.call('save_payment',**self.payload())
        november=self.s.create_workbook(self.c,self.p,'Novembro','2026-11')
        data=self.payload();data['form']['payment_date']='14/11/2026';data['form']['document']='NOV'
        nov=self.call('save_payment',**data,workbook=november,period='2026-11')
        all_rows=self.call('list',all_months=True)['rows']
        self.assertEqual({r['id'] for r in all_rows},{october['id'],nov['id']})
        self.assertEqual({r['period'] for r in all_rows},{'2026-10','2026-11'})
        self.assertEqual(len(self.call('list')['rows']),1)
        self.assertEqual(self.call('payment',id=nov['id'])['workbook'],november)

    def test_failed_new_month_save_does_not_leave_an_empty_payer_workbook(self):
        data=self.setup_confirmed_rule()
        detected=self.call('identify_payment_bank',bank_name='BB Empresa Alfa',period='2026-12')['relation']
        december=self.s.create_workbook(self.c,self.p,'Dezembro','2026-12')
        data.update(intercompany=detected,workbook=december,period='2026-12')
        data['form']['payment_date']='10/12/2026';data['parts'][0]['code']='invalid'
        with self.assertRaises(ValueError):self.call('save_payment',**data)
        self.assertFalse(any(b.period=='2026-12' for b in self.s.workbooks(self.payer,self.payer_plan)))
