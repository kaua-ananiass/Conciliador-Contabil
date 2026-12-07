import os,unittest
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QLineEdit,QPushButton
from aden.ui import MainWindow
from aden.companies_ui import CompanyPicker
from tests import test_history_suggestions as fixture

class CompanySwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.c=self.case.c;self.p=self.case.p
    def tearDown(self):self.case.tearDown()
    def test_switch_reloads_all_scoped_data_and_restores_workbook(self):
        self.s.save_entry(self.c,self.p,dict(period='2026-10',document='123',supplier_name='Original',amount='10,00'))
        self.s.create_installment_contract(self.c,self.p,'123','Original',2,'10,00','','')
        other=self.s.create_company('Outra empresa',seed_rules=False);plan=self.s.plans(other)[0].id;book=self.s.create_workbook(other,plan,'Outros pagamentos','2026-11')
        w=MainWindow(self.s);w.company_combo.setCurrentIndex(w.company_combo.findData(self.c));original_book=w.workbook_id;w.search.setText('Original');w.installment_search.setText('123');w.status_filter.setCurrentIndex(1);w.allow_pending.setChecked(True)
        w.company_combo.setCurrentIndex(w.company_combo.findData(other));self.assertEqual((w.company,w.plan,w.workbook_id),(other,plan,book));self.assertEqual(w.period(),'2026-11');self.assertEqual(w.model.rowCount(),0);self.assertEqual(w.account_rows,[]);self.assertEqual(w.installment_rows,[]);self.assertEqual(w.rule_rows,[]);self.assertEqual(w.supplier_rows,[]);self.assertEqual(w.history_rows,[]);self.assertEqual(w.search.text(),'');self.assertEqual(w.installment_search.text(),'');self.assertFalse(w.allow_pending.isChecked())
        w.company_combo.setCurrentIndex(w.company_combo.findData(self.c));self.assertEqual(w.workbook_id,original_book);self.assertEqual(w.period(),'2026-10');self.assertEqual(w.model.rowCount(),1);self.assertTrue(w.account_rows);self.assertTrue(w.installment_rows);w.close()
    def test_picker_search_and_new_company_selects_exact_id(self):
        w=MainWindow(self.s);picker=CompanyPicker(w);picker.search.setText('101');self.assertEqual(picker.list.count(),1);picker.choose();self.assertEqual(w.company,self.c)
        def fill():
            dialog=QApplication.activeModalWidget();fields=dialog.findChildren(QLineEdit);fields[0].setText('AAA Nova empresa');fields[1].setText('12345678000199')
            next(b for b in dialog.findChildren(QPushButton) if b.text()=='Criar empresa').click()
        QTimer.singleShot(0,fill);w.add_company();self.assertEqual(w.company_combo.currentText(),'AAA Nova empresa');self.assertNotEqual(w.company,self.c);self.assertEqual(self.s.account_search(w.company,w.plan),[]);self.assertEqual(self.s.bank_rules(w.company,w.plan),[]);self.assertEqual(self.s.workbooks(w.company,w.plan),[])
        picker=CompanyPicker(w);picker.search.setText('12345678');self.assertEqual(picker.list.count(),1);picker.reject();w.close()

if __name__=='__main__':unittest.main()
