import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
os.environ['ADEN_REDUCED_MOTION']='1'
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from aden.database import Database
from aden.service import Service
from aden.ui import MainWindow, EntryDialog

class PaymentPresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for font in ['segoeui.ttf','segoeuib.ttf','seguisb.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa')
        self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste')
        self.p=self.s.plans(self.c)[0].id;self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
        self.w=MainWindow(self.s);self.d=EntryDialog(self.w);self.d.show();self.app.processEvents()
    def tearDown(self):
        self.d.close();self.w.close();self.db.engine.dispose();self.tmp.cleanup()
    def test_progressive_disclosure_preserves_real_controls(self):
        d=self.d;v=d.payment_view
        for key in ('payment_date','supplier_name','document','description','amount','bank_name','debit','credit'):self.assertTrue(d.inputs[key].isVisible(),key)
        self.assertFalse(d.inputs['history'].isVisible());self.assertFalse(d.fiscal_name_button.isVisible())
        v.advanced.set_open(True);self.app.processEvents();self.assertTrue(d.history_auto.isVisible());self.assertTrue(d.operation.isVisible())
        v.helpers.set_open(True);self.app.processEvents();self.assertTrue(d.fiscal_name_button.isVisible());self.assertTrue(d.fiscal_lookup.button.isVisible())
        v.open_interest();self.assertEqual(d.entry_tabs.currentIndex(),1);self.assertTrue(v.back.isVisible())
        v.back.click();self.assertEqual(d.entry_tabs.currentIndex(),0)
    def test_summary_distinguishes_empty_missing_and_balanced_accounts(self):
        d=self.d;v=d.payment_view
        self.assertEqual(v.balance.text(),'Informe o valor pago')
        d.inputs['amount'].setText('100,00');self.assertEqual(v.balance.text(),'Selecione as contas');self.assertFalse(v.balance.property('balanced'))
        d.inputs['debit'].setText('81');self.assertIn('100,00',v.balance.text());self.assertFalse(v.balance.property('balanced'))
        d.inputs['credit'].setText('131');self.assertEqual(v.balance.text(),'Valores equilibrados');self.assertTrue(v.balance.property('balanced'))
    def test_saved_multiple_composition_cannot_be_detached_by_presentation(self):
        for code in ('81','131'):self.s.save_account(self.c,self.p,dict(code=code,description=code))
        d=self.d
        for key,value in dict(payment_date='05/10/2026',supplier_name='Fornecedor',amount='100,00',credit='131').items():d.inputs[key].setText(value)
        anchor=self.s.save_multiple_entry(self.c,self.p,d.values(),[dict(document='1',amount='40,00',code='81'),dict(document='2',amount='60,00',code='81')])
        d.close();self.d=d=EntryDialog(self.w,self.s.entry(self.c,anchor));d.show();self.app.processEvents()
        self.assertTrue(d.multiple.enabled.isChecked());self.assertTrue(d.payment_view.remove_detail.isHidden())
        with patch('aden.ui.QMessageBox.question') as question:d.payment_view.remove_composition();question.assert_not_called()
        self.assertTrue(d.multiple.enabled.isChecked());d.save();self.assertEqual(len(self.s.split_entry(self.c,anchor)['rows']),3)
    def test_f9_and_save_new_retention(self):
        d=self.d;d.activateWindow();d.inputs['supplier_name'].setFocus();self.app.processEvents()
        with patch.object(d,'save') as save:QTest.keyClick(d.inputs['supplier_name'],Qt.Key_F9);self.app.processEvents();save.assert_called_once_with(True)
        for key,value in dict(payment_date='05/10/2026',supplier_name='Fornecedor',bank_name='Banco teste',amount='100,00').items():d.inputs[key].setText(value)
        d.save(True);self.assertIsNotNone(d.saved_id);self.assertEqual(d.inputs['bank_name'].text(),'Banco teste');self.assertEqual(d.inputs['payment_date'].text(),'05/10/2026');self.assertEqual(d.inputs['amount'].text(),'');self.assertEqual(d.entry_tabs.currentIndex(),0)
        d.payment_view.retain.setChecked(False);d.inputs['supplier_name'].setText('Outro');d.inputs['amount'].setText('50,00');d.save(True)
        self.assertEqual(len(self.s.entries(self.c)),2);self.assertEqual(d.inputs['bank_name'].text(),'');self.assertFalse(d.inputs['payment_date'].text().strip(' /'));self.assertTrue(d.inputs['payment_date'].hasFocus())

if __name__=='__main__':unittest.main()
