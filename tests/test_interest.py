import json,tempfile,unittest
from pathlib import Path
from openpyxl import load_workbook
from aden.database import Database
from aden.service import Service

class InterestTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.w=self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
        for code,name in [('81','Fornecedores'),('274','Juros'),('786','Banco')]:self.s.save_account(self.c,self.p,dict(code=code,description=name,active=True))
        self.data=dict(payment_date='02/10/2026',supplier_name='EP - Distribuidora de lubrificantes',description='1/4',document='396144',amount='592,38',bank_name='Banco',debit='81',credit='786',period='2026-10',workbook_id=self.w,history_auto=True,reviewed=True)
        self.charges=[dict(name='Juros',amount='12,46',code='274')]
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def test_exact_screenshot_and_balanced_export(self):
        anchor=self.s.save_split_entry(self.c,self.p,self.data,self.charges);rows=self.s.entries(self.c);self.assertEqual([(r.amount_cents,r.debit,r.credit) for r in rows],[(59238,'','786'),(57992,'81',''),(1246,'274','')]);self.assertEqual(len({r.group_id for r in rows}),1);self.assertTrue(all(r.workbook_id==self.w for r in rows));self.assertEqual(rows[2].supplier_name,self.data['supplier_name']);self.assertIn('Juros',rows[2].history);self.assertFalse(self.s.validate(self.c,rows))
        path=Path(self.tmp.name)/'saida.xlsx';self.s.export(self.c,'2026-10',path);book=load_workbook(path);sheet=book.active;self.assertEqual(sheet.max_column,9);self.assertEqual(sheet['F2'].value,592.38);self.assertEqual(sheet['F3'].value,579.92);self.assertEqual(sheet['F4'].value,12.46);book.close()
        bundle=self.s.split_entry(self.c,rows[2].id);self.assertEqual(bundle['anchor'].id,anchor)
    def test_multiple_charges_principal_mode_and_reverse_side(self):
        self.s.save_split_entry(self.c,self.p,dict(self.data,amount='579,92',debit='786',credit='81'),self.charges+[dict(name='Multa',amount='5,00',code='274')],amount_mode='principal',side='credit')
        rows=self.s.entries(self.c);self.assertEqual(rows[0].amount_cents,59738);self.assertEqual(rows[0].debit,'786');self.assertEqual(rows[1].credit,'81');self.assertFalse(self.s.validate(self.c,rows))
    def test_invalid_fee_does_not_partially_save(self):
        for charges in [[dict(name='Juros',amount='600,00',code='274')],[dict(name='Juros',amount='12,46',code='inexistente')],[dict(name='',amount='12,46',code='274')]]:
            with self.assertRaises(ValueError):self.s.save_split_entry(self.c,self.p,self.data,charges)
            self.assertEqual(len(self.s.entries(self.c)),0)
    def test_edit_convert_remove_fees_and_concurrent_revision(self):
        original=self.s.save_entry(self.c,self.p,self.data);anchor=self.s.save_split_entry(self.c,self.p,self.data,self.charges,entry_id=original,expected_revision=self.s.entry(self.c,original).revision);bundle=self.s.split_entry(self.c,anchor)
        self.s.save_split_entry(self.c,self.p,dict(self.data,amount='600,00'),self.charges,entry_id=anchor,expected_revisions=bundle['revisions']);rows=self.s.entries(self.c);self.assertEqual(len(rows),3);self.assertEqual(rows[1].amount_cents,58754)
        with self.assertRaises(ValueError):self.s.save_split_entry(self.c,self.p,self.data,self.charges,entry_id=anchor,expected_revisions=bundle['revisions'])
        fresh=self.s.split_entry(self.c,anchor);self.s.save_split_entry(self.c,self.p,self.data,[],entry_id=anchor,expected_revisions=fresh['revisions']);rows=self.s.entries(self.c);self.assertEqual(len(rows),1);self.assertFalse(rows[0].group_id);self.assertEqual((rows[0].debit,rows[0].credit),('81','786'));self.assertFalse(json.loads(rows[0].formulas_json).get('split_role'))
    def test_partial_edits_blocked_and_review_allowed(self):
        anchor=self.s.save_split_entry(self.c,self.p,self.data,self.charges)
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,{'amount':'1,00'},anchor)
        with self.assertRaises(ValueError):self.s.batch_update(self.c,self.p,[anchor],{'debit':'274'})
        with self.assertRaises(ValueError):self.s.paste_entries(self.c,self.p,[(anchor,{'amount':'1,00'})])
        self.s.batch_update(self.c,self.p,[anchor],{'reviewed':True});self.assertFalse(self.s.validate(self.c,self.s.entries(self.c)))
    def test_blank_accounts_save_without_filling_other_side(self):
        for debit,credit,fee in [('81','','274'),('','786','274'),('','','')]:
            with self.subTest(debit=debit,credit=credit,fee=fee):
                anchor=self.s.save_split_entry(self.c,self.p,dict(self.data,debit=debit,credit=credit),[dict(self.charges[0],code=fee)])
                bundle=self.s.split_entry(self.c,anchor);self.assertEqual(bundle['anchor'].credit,credit);self.assertEqual(bundle['principal'].debit,debit);self.assertEqual(bundle['charges'][0]['code'],fee)
                self.assertTrue(self.s.validate(self.c,bundle['rows']))
                reopened=self.s.split_entry(self.c,anchor);self.s.save_split_entry(self.c,self.p,dict(self.data,debit=debit,credit=credit),[dict(self.charges[0],code=fee)],entry_id=anchor,expected_revisions=reopened['revisions']);self.assertEqual(self.s.split_entry(self.c,anchor)['anchor'].credit,credit)
    def test_regular_entry_can_have_only_one_account_or_none(self):
        for debit,credit in [('81',''),('','786'),('','')]:
            identifier=self.s.save_entry(self.c,self.p,dict(self.data,debit=debit,credit=credit));row=self.s.entry(self.c,identifier);self.assertEqual((row.debit,row.credit),(debit,credit))
