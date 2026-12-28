from copy import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import tempfile
from openpyxl import load_workbook
from aden.excel_io import compact_ledger_rows,read_ledger
import tests.test_desktop_api as fixtures


class ExcelCompactionTests(unittest.TestCase):
    def test_late_multiple_parts_remain_next_to_original_in_every_export(self):
        import uuid
        first=self.payment()
        second_data=self.f.payload()
        second_data['form'].update(payment_date='04/11/2026',document='OTHER',supplier_name='OUTRO FORNECEDOR')
        second=self.f.call('save_payment',**second_data)
        opened=self.f.call('payment',id=first['id'])
        data=dict(workbook=opened['workbook'],id=first['id'],revisions=opened['revisions'],request_id=str(uuid.uuid4()),form=opened['form'],parts=opened['parts'])
        data['parts'][0]['amount']='30.000,40'
        data['parts'].append(dict(side='debit',code='274',amount='50,00',name='Juros posteriores'))
        self.f.call('save_payment',**data)
        rows=self.f.s.entries(self.f.c)
        first_group=next(row.group_id for row in rows if row.id==first['id'])
        positions=[index for index,row in enumerate(rows) if row.group_id==first_group]
        self.assertEqual(positions,list(range(3)))
        self.assertGreater(rows[2].id,second['id'])
        snapshots=[(row.id,row.revision,row.amount_cents) for row in rows]
        for mode,period in [('month','2026-11'),('year','2026'),('all','')]:
            self.f.call('payment_export_excel',range=mode,period=period,path=str(self.path))
            book=load_workbook(self.path)
            try:
                self.assertEqual([book.active.cell(index,2).value for index in range(2,5)],['FORNECEDOR EXEMPLO']*3)
                self.assertEqual(book.active.cell(4,8).value,'274')
                self.assertEqual(book.active.cell(5,2).value,'OUTRO FORNECEDOR')
            finally:book.close()
        self.assertEqual(snapshots,[(row.id,row.revision,row.amount_cents) for row in self.f.s.entries(self.f.c)])

    def test_export_groups_interleaved_multiple_rows_without_merging_values(self):
        first=self.row(1,amount_cents=6000)
        unrelated=self.row(2,group_id='other',debit='99',credit='131')
        charge=self.row(10,debit='274',amount_cents=4000)
        credit=self.row(11,debit='',credit='131')
        self.assertEqual([row.id for row in compact_ledger_rows([first,unrelated,charge,credit])],[1,10,11,2])
    def setUp(self):
        self.f=fixtures.DesktopAPITests();self.f.setUp()
        self.f.s.save_account(self.f.c,self.f.p,dict(code='131',description='Banco de teste',verified=True,kind='analitica'))
        book=self.f.s.create_workbook(self.f.c,self.f.p,'Novembro','2026-11')
        self.f.scope.update(workbook=book,period='2026-11')
        self.output=tempfile.TemporaryDirectory();self.path=Path(self.output.name)/'exportacao.xlsx'
    def tearDown(self):self.f.tearDown();self.output.cleanup()
    def payment(self,reverse=False):
        payload=self.f.payload()
        payload['form'].update(payment_date='03/11/2026',supplier_name='FORNECEDOR EXEMPLO',document='000161091',description='',bank_name='Banco de teste',amount='30.050,40')
        payload['parts']=[dict(side='debit',code='81',amount='30.050,40'),dict(side='credit',code='131',amount='30.050,40')]
        if reverse:payload['parts'].reverse()
        return self.f.call('save_payment',**payload)
    def test_equal_debit_and_credit_export_one_row_without_changing_saved_parts(self):
        saved=self.payment()
        before=[(r.id,r.debit,r.credit,r.amount_cents,r.revision,r.formulas_json) for r in self.f.s.entries(self.f.c)]
        result=self.f.call('export',path=str(self.path))
        self.assertEqual((result['rows'],result['source_parts']),(1,2))
        book=load_workbook(self.path,data_only=False)
        try:
            sheet=book.active
            self.assertEqual(sheet.max_row,2)
            self.assertEqual((sheet['E2'].value,sheet['F2'].value,sheet['H2'].value,sheet['I2'].value),('000161091',30050.4,'81','131'))
            self.assertEqual(sheet['E2'].data_type,'s');self.assertEqual(sheet['E2'].number_format,'@')
            self.assertIn('E2',sheet['D2'].value);self.assertIn('B2',sheet['D2'].value)
            self.assertEqual(sheet['H2'].fill.fgColor.rgb,sheet['I2'].fill.fgColor.rgb)
            self.assertEqual(next(iter(sheet.tables.values())).ref,'A1:I2')
        finally:book.close()
        data=read_ledger(self.path,period='2026-11')['rows']
        self.assertEqual(len(data),1);self.assertEqual((data[0]['debit'],data[0]['credit'],data[0]['amount_cents']),('81','131',3005040))
        report=json.loads(self.path.with_suffix('.conferencia.json').read_text(encoding='utf-8'))
        self.assertEqual((report['rows'],report['source_parts']),(1,2))
        self.assertEqual(before,[(r.id,r.debit,r.credit,r.amount_cents,r.revision,r.formulas_json) for r in self.f.s.entries(self.f.c)])
        portable=Path(self.output.name)/'pagamento.conciliador'
        result=self.f.call('payment_transfer_export',id=saved['id'],path=str(portable))
        self.assertEqual(result['parts'],2)
        self.assertEqual(len(json.loads(portable.read_text(encoding='utf-8'))['data']['entries']),2)
    def test_reverse_part_order_and_all_months_export_keep_both_accounts(self):
        self.payment(reverse=True)
        result=self.f.call('payment_export_excel',range='all',path=str(self.path))
        self.assertEqual((result['rows'],result['source_parts']),(1,2))
        book=load_workbook(self.path)
        try:self.assertEqual((book.active['H2'].value,book.active['I2'].value),('81','131'))
        finally:book.close()
    def row(self,identifier,**overrides):
        defaults=dict(id=identifier,company_id=1,plan_id=1,workbook_id=1,period='2026-11',group_id='payment',
            payment_date=None,supplier_name='FICTICIO',description='',history='NF 001',document='001',bank_name='Banco',
            amount_cents=10000,debit='81',credit='',formulas_json='{}',installment_id=None)
        defaults.update(overrides);return SimpleNamespace(**defaults)
    def test_different_dates_documents_histories_and_banks_remain_separate(self):
        first=self.row(1);second=self.row(2,debit='',credit='131')
        for field,value in [('document','002'),('supplier_name','OUTRO'),('description','Juros'),('history','Outro historico'),('bank_name','Outro banco'),('payment_date','2026-11-04'),('amount_cents',9999),('formulas_json','{"history_auto":true}')]:
            with self.subTest(field=field):
                changed=copy(second);setattr(changed,field,value)
                self.assertEqual(compact_ledger_rows([first,changed]),[first,changed])
    def test_different_companies_plans_workbooks_periods_and_groups_never_merge(self):
        first=self.row(1)
        for field,value in [('company_id',2),('plan_id',2),('workbook_id',2),('period','2026-10'),('group_id','other')]:
            second=self.row(2,debit='',credit='131',**{field:value})
            self.assertEqual(len(compact_ledger_rows([first,second])),2)
        self.assertEqual(len(compact_ledger_rows([self.row(1,group_id=None),self.row(2,group_id=None,debit='',credit='131')])),2)
    def test_multiple_accounts_pending_and_already_paired_rows_are_preserved(self):
        multiple=[self.row(1,amount_cents=6000),self.row(2,debit='274',amount_cents=4000),self.row(3,debit='',credit='131')]
        self.assertEqual(compact_ledger_rows(multiple),multiple)
        paired=[self.row(1,credit='131'),self.row(2,credit='131')]
        self.assertEqual(compact_ledger_rows(paired),paired)
        pending=[self.row(1,amount_cents=None),self.row(2,debit='',credit='131',amount_cents=None)]
        self.assertEqual(compact_ledger_rows(pending),pending)
    def test_installment_color_reference_and_unrelated_order_survive_compaction(self):
        first=self.row(1);unrelated=self.row(9,group_id=None);second=self.row(2,debit='',credit='131',installment_id=5)
        result=compact_ledger_rows([first,unrelated,second])
        self.assertEqual([r.id for r in result],[1,9]);self.assertEqual(result[0].installment_id,5)
        self.assertEqual(first.credit,'');self.assertIsNone(first.installment_id)


if __name__=='__main__':unittest.main()
