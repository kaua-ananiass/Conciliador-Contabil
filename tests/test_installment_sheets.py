import os,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from openpyxl import Workbook
from PySide6.QtWidgets import QMessageBox
from aden.parcelamentos import read_installments,installment_sheets
from aden.parcelamentos_ui import import_file
from aden.ui import MainWindow
from tests import test_history_suggestions as fixture

class InstallmentSheetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.c=self.case.c;self.p=self.case.p;self.path=Path(self.case.tmp.name)/'duas-empresas.xlsx'
        book=Workbook();book.active.title='Empresa A';headers=['Data Emissao NF','Numero','Fornecedor','Valor NF','Qnt Parcela','Valor Parcela','Pagamento Boleto','Descricao']
        for title,doc in [('Empresa A','123'),('Empresa B','456')]:
            sheet=book[title] if title in book.sheetnames else book.create_sheet(title);sheet.append(headers);sheet.append(['01/10/2026',doc,'Fornecedor '+title,200,'1/2',100,'02/10/2026','']);sheet.append(['01/10/2026',doc,'Fornecedor '+title,200,'2/2',100,None,''])
        book.create_sheet('Resumo');book.save(self.path);book.close()
    def tearDown(self):self.case.tearDown()
    def test_explicit_sheet_import_is_scoped_idempotent_and_original_unchanged(self):
        digest=hashlib.sha256(self.path.read_bytes()).hexdigest();self.assertEqual(installment_sheets(self.path),['Empresa A','Empresa B'])
        with self.assertRaises(ValueError):read_installments(self.path)
        with self.assertRaises(ValueError):read_installments(self.path,'Resumo')
        report=self.s.import_installments(self.c,self.p,self.path,'Empresa A');self.assertEqual(report['imported'],2);self.assertEqual(report['source_sheet'],'Empresa A');self.assertEqual({r.document for r in self.s.installments(self.c,self.p)},{'123'})
        self.assertEqual(self.s.import_installments(self.c,self.p,self.path,'Empresa A')['imported'],0)
        other=self.s.create_company('Segunda',seed_rules=False);plan=self.s.plans(other)[0].id;self.s.import_installments(other,plan,self.path,'Empresa B');self.assertEqual({r.document for r in self.s.installments(other,plan)},{'456'});self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),digest)
    def test_ui_choose_cancel_and_confirm_company(self):
        window=MainWindow(self.s)
        with patch('aden.parcelamentos_ui.QFileDialog.getOpenFileName',return_value=(str(self.path),'')),patch('aden.parcelamentos_ui.QInputDialog.getItem',return_value=('Empresa B',False)):
            import_file(window);self.assertEqual(self.s.installments(self.c,self.p),[])
        with patch('aden.parcelamentos_ui.QFileDialog.getOpenFileName',return_value=(str(self.path),'')),patch('aden.parcelamentos_ui.QInputDialog.getItem',return_value=('Empresa B',True)),patch('aden.parcelamentos_ui.QMessageBox.question',return_value=QMessageBox.No):
            import_file(window);self.assertEqual(self.s.installments(self.c,self.p),[])
        with patch('aden.parcelamentos_ui.QFileDialog.getOpenFileName',return_value=(str(self.path),'')),patch('aden.parcelamentos_ui.QInputDialog.getItem',return_value=('Empresa B',True)),patch('aden.parcelamentos_ui.QMessageBox.question',return_value=QMessageBox.Yes),patch('aden.parcelamentos_ui.QMessageBox.information'):
            import_file(window);self.assertEqual({r.document for r in window.installment_rows},{'456'})
        window.close()
    def test_unselected_invalid_rows_do_not_block_selected_sheet(self):
        from openpyxl import load_workbook
        book=load_workbook(self.path);book['Empresa B']['E2']='inválida';book.save(self.path);book.close();self.assertEqual(len(read_installments(self.path,'Empresa A')),2)
        with self.assertRaises(ValueError):read_installments(self.path,'Empresa B')
    def test_single_sheet_still_imports_without_selection(self):
        from openpyxl import load_workbook
        book=load_workbook(self.path);del book['Empresa B'];book.save(self.path);book.close();self.assertEqual(len(read_installments(self.path)),2);self.assertEqual(self.s.import_installments(self.c,self.p,self.path)['imported'],2)

if __name__=='__main__':unittest.main()
