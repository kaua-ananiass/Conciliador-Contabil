import os,unittest,hashlib
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
from openpyxl import Workbook,load_workbook
from tests import test_history_suggestions as fixture

class InstallmentSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.c=self.case.c;self.p=self.case.p;self.path=Path(self.case.tmp.name)/'parcelas.xlsx'
        book=Workbook();sheet=book.active;sheet.title='Parcelas';sheet.append(['Data Emissao NF','Numero','Fornecedor','Valor NF','Qnt Parcela','Valor Parcela','Pagamento Boleto','Descricao']);sheet.append(['01/10/2026','123','Fornecedor',200,'1/2',100,None,'']);sheet.append(['01/10/2026','123','Fornecedor',200,'2/2',100,None,'']);book.create_sheet('Outra empresa')['A1']='Preservar';book.save(self.path);book.close();self.s.import_installments(self.c,self.p,self.path,'Parcelas');self.s.bind_installment_excel(self.c,self.p,self.path,'Parcelas')
    def tearDown(self):self.case.tearDown()
    def test_payment_date_edit_unlink_new_contract_backup_and_other_sheet(self):
        part=self.s.installments(self.c,self.p)[0];entry=self.s.save_entry(self.c,self.p,dict(period='2026-10',document='123',payment_date='19/11/2026',amount='100,00',installment_id=part.id));self.s.sync_installment_excel(self.c,self.p);self.assertEqual(str(self.s.installments(self.c,self.p)[0].paid_date),'2026-11-19')
        book=load_workbook(self.path);self.assertEqual(book['Parcelas']['G2'].value.strftime('%d/%m/%Y'),'19/11/2026');self.assertEqual(book['Outra empresa']['A1'].value,'Preservar');book.close();self.assertTrue(list(self.case.db.backups.glob('parcelamentos_excel_*.xlsx')))
        self.s.save_entry(self.c,self.p,dict(payment_date='20/11/2026'),entry);self.s.sync_installment_excel(self.c,self.p);self.assertEqual(str(self.s.installments(self.c,self.p)[0].paid_date),'2026-11-20')
        self.s.save_entry(self.c,self.p,dict(installment_id=None),entry);self.s.sync_installment_excel(self.c,self.p);self.assertIsNone(self.s.installments(self.c,self.p)[0].paid_date)
        self.s.create_installment_contract(self.c,self.p,'456','Novo fornecedor',3,'50,00');self.s.sync_installment_excel(self.c,self.p);book=load_workbook(self.path);self.assertEqual(book['Parcelas'].max_row,6);self.assertEqual(book['Parcelas']['B4'].value,'456');book.close();digest=hashlib.sha256(self.path.read_bytes()).hexdigest();self.s.sync_installment_excel(self.c,self.p);self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),digest)
    def test_external_change_and_excel_lock_preserve_file(self):
        book=load_workbook(self.path);book['Outra empresa']['A2']='Alterado externamente';book.save(self.path);book.close();digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError,'fora do Aden'):self.s.sync_installment_excel(self.c,self.p)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),digest);self.s.bind_installment_excel(self.c,self.p,self.path,'Parcelas');lock=self.path.with_name('~$'+self.path.name);lock.write_text('locked')
        with self.assertRaisesRegex(ValueError,'Feche o Excel'):self.s.sync_installment_excel(self.c,self.p)
    def test_other_company_cannot_bind_same_sheet(self):
        other=self.s.create_company('Outra',seed_rules=False);plan=self.s.plans(other)[0].id
        with self.assertRaises(ValueError):self.s.bind_installment_excel(other,plan,self.path,'Parcelas')
        self.assertEqual(self.s.installment_excel_config(other,plan),{})
    def test_delete_restores_original_payment_date_and_blank_date_is_not_invented(self):
        part=self.s.installments(self.c,self.p)[0]
        self.s.save_installment(self.c,self.p,dict(document=part.document,supplier_name=part.supplier_name,number=part.number,total=part.total,amount='100,00',issue_date='01/10/2026',paid_date='02/10/2026',invoice='200,00'),part.id)
        entry=self.s.save_entry(self.c,self.p,dict(period='2026-10',document='123',amount='100,00',installment_id=part.id));self.s.sync_installment_excel(self.c,self.p);self.assertEqual(str(self.s.installments(self.c,self.p)[0].paid_date),'2026-10-02')
        self.s.save_entry(self.c,self.p,dict(payment_date='19/11/2026'),entry);self.s.sync_installment_excel(self.c,self.p);row=self.s.entry(self.c,entry);revisions=self.s.deletion_preview(self.c,self.p,row.workbook_id,[entry]);self.s.delete_entries(self.c,self.p,row.workbook_id,[entry],revisions);self.s.sync_installment_excel(self.c,self.p);self.assertEqual(str(self.s.installments(self.c,self.p)[0].paid_date),'2026-10-02')
    def test_empty_workbook_accepts_new_contract(self):
        book=load_workbook(self.path);book['Parcelas'].delete_rows(2,2);book.save(self.path);book.close();self.s.bind_installment_excel(self.c,self.p,self.path,'Parcelas');self.s.sync_installment_excel(self.c,self.p);book=load_workbook(self.path);self.assertEqual(book['Parcelas'].max_row,3);book.close()

if __name__=='__main__':unittest.main()
