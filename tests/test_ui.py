import os,sys,tempfile,unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from unittest.mock import patch
from aden.database import Database
from aden.service import Service
from aden.ui import MainWindow,EntryDialog,AccountPicker

class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for font in ['segoeui.ttf','segoeuib.ttf','seguisb.ttf']:QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
    def test_form_table_accounts_and_pages(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa') as root:
            db=Database(root);s=Service(db);company=s.create_company('Empresa teste');plan=s.plans(company)[0].id
            s.save_account(company,plan,dict(code='0001',description='Serviços bancários'))
            w=MainWindow(s);w.show();self.app.processEvents()
            self.assertEqual(len(w.nav_buttons),3)
            w.new_book_name.setText('Planilha independente');w.new_book_period.setText('2026-10');w.create_workbook();book_id=w.workbook_id
            d=EntryDialog(w)
            d.show();d.activateWindow();self.app.processEvents()
            with patch.object(d,'pick') as search,patch.object(d,'save') as save:
                for start,expected in [('payment_date','supplier_name'),('supplier_name','document'),('document','description'),('description','bank_name'),('bank_name','amount'),('amount','debit'),('debit','credit')]:
                    d.inputs[start].setFocus();QTest.keyClick(d.inputs[start],Qt.Key_Return);self.app.processEvents();self.assertTrue(d.inputs[expected].hasFocus(),start)
                d.inputs['credit'].setFocus();QTest.keyClick(d.inputs['credit'],Qt.Key_Enter);self.assertTrue(d.reviewed.hasFocus())
                QTest.keyClick(d.reviewed,Qt.Key_Up);self.assertTrue(d.inputs['credit'].hasFocus())
                for start,expected in [('credit','debit'),('debit','amount'),('amount','bank_name'),('bank_name','description'),('description','document'),('document','supplier_name'),('supplier_name','payment_date')]:
                    d.inputs[start].setFocus();QTest.keyClick(d.inputs[start],Qt.Key_Up);self.assertTrue(d.inputs[expected].hasFocus(),start)
                QTest.keyClick(d.inputs['payment_date'],Qt.Key_Up);self.assertTrue(d.inputs['payment_date'].hasFocus())
                d.payment_view.advanced.set_open(True);self.app.processEvents();d.history_auto.setChecked(False);d.inputs['credit'].setFocus();QTest.keyClick(d.inputs['credit'],Qt.Key_Return);self.assertTrue(d.inputs['history'].hasFocus())
                d.operation.setFocus();QTest.keyClick(d.operation,Qt.Key_Up);self.assertTrue(d.inputs['history'].hasFocus())
                search.assert_not_called();save.assert_not_called();self.assertIsNone(d.saved_id)
            supplier=d.inputs['supplier_name'];supplier.setFocus();supplier.setText('Fornecedor')
            completer=supplier.completer();completer.model().setStringList(['Fornecedor sugerido']);completer.setCompletionPrefix('Fornecedor');completer.complete();self.app.processEvents();completer.popup().setCurrentIndex(completer.completionModel().index(0,0))
            QTest.keyClick(supplier,Qt.Key_Return);self.app.processEvents();self.assertEqual(supplier.text(),'Fornecedor sugerido');self.assertTrue(d.inputs['document'].hasFocus())
            d.history_auto.setChecked(True)
            d.inputs['supplier_name'].setText('Fornecedor Exemplo');d.inputs['document'].setText('157629');d.inputs['description'].setText('1/4');self.assertEqual(d.inputs['history'].text(),'NF 157629 - Fornecedor Exemplo - 1/4')
            d.inputs['description'].clear();self.assertEqual(d.inputs['history'].text(),'NF 157629 - Fornecedor Exemplo')
            d.history_auto.setChecked(False);d.inputs['history'].setText('Personalizado');d.inputs['document'].setText('99');self.assertEqual(d.inputs['history'].text(),'Personalizado')
            values=dict(payment_date='05/10/2026',supplier_name='Fornecedor teste',description='Tarifa',history='Histórico manual',document='00012',amount='123,45',bank_name='Banco',debit='0001',credit='0002')
            self.assertEqual(set(d.inputs),set(values))
            for key,value in values.items():d.inputs[key].setText(value)
            d.save();self.assertIsNotNone(d.saved_id);w.refresh();self.assertEqual(w.model.rowCount(),1);self.assertEqual(w.model.data(w.model.index(0,5)),'123,45')
            picker=AccountPicker(w,s,company,plan);picker.search.setText('servicos');self.assertEqual(len(picker.rows),1);picker.t.selectRow(0);picker.choose();self.assertEqual(picker.code,'0001')
            index=w.model.index(0,4);self.assertTrue(w.model.setData(index,'00099'));self.assertEqual(s.entry(company,d.saved_id).document,'00099')
            w.model.setData(w.model.index(0,5),'1.234,56');self.assertEqual(s.entry(company,d.saved_id).amount_cents,123456)
            for page in [0,1,2]:w.navigate(page);self.app.processEvents();self.assertEqual(w.stack.currentIndex(),page)
            for index in range(w.settings_select.count()):w.settings_select.setCurrentIndex(index);self.app.processEvents();self.assertEqual(w.settings_stack.currentIndex(),index)
            w.new_book_name.setText('Outra no mesmo mês');w.create_workbook();self.assertNotEqual(w.workbook_id,book_id);self.assertEqual(w.model.rowCount(),0)
            w.workbook_combo.setCurrentIndex(w.workbook_combo.findData(book_id));self.assertEqual(w.model.rowCount(),1)
            second=s.create_company('Outra empresa');w.reload_companies();w.company_combo.setCurrentIndex(w.company_combo.findData(second));self.assertEqual(w.model.rowCount(),0)
            w.close();picker.close();d.close();db.engine.dispose()
    def test_interest_form_preview_save_and_reopen(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa') as root:
            db=Database(root);s=Service(db);c=s.create_company('Teste');p=s.plans(c)[0].id;s.create_workbook(c,p,'Outubro','2026-10')
            for code,name in [('81','Fornecedor'),('274','Juros'),('786','Banco')]:s.save_account(c,p,dict(code=code,description=name))
            w=MainWindow(s);w.show();d=EntryDialog(w);d.show();self.app.processEvents()
            for key,value in dict(supplier_name='EP',document='396144',description='1/4',payment_date='02/10/2026',amount='592,38',bank_name='Banco',debit='81',credit='786').items():d.inputs[key].setText(value)
            d.has_interest.setChecked(True);self.assertEqual(len(d.charge_widgets),0);self.assertEqual(d.inputs['amount'].text(),'592,38');self.assertEqual(d.entry_tabs.currentIndex(),1)
            d.principal_input.setFocus();QTest.keyClicks(d.principal_input,'57992');self.assertEqual(d.principal_input.text(),'579,92');self.assertEqual(d.inputs['amount'].text(),'592,38');self.assertEqual(len(d.charge_widgets),0);self.assertIn('12,46',d.difference_label.text());d.add_balance_button.click();self.assertEqual(len(d.charge_widgets),1)
            name,amount,code=d.charge_widgets[0];amount.setText('12,46');code.setText('274');self.assertIn('579,92',d.charge_preview.text());self.assertIn('592,38',d.charge_preview.text());self.assertNotIn('1.171',d.charge_preview.text())
            d.entry_tabs.setCurrentIndex(0);self.assertTrue(d.inputs['debit'].isVisible());d.entry_tabs.setCurrentIndex(1);self.assertTrue(d.charge_table.isVisible())
            d.save();self.assertIsNotNone(d.saved_id);self.assertEqual(len(s.entries(c)),3);w.refresh();self.assertIn('592,38',w.ledger_summary.text())
            reopened=EntryDialog(w,s.entry(c,d.saved_id));self.assertTrue(reopened.has_interest.isChecked());self.assertEqual(reopened.inputs['debit'].text(),'81');self.assertEqual(reopened.inputs['credit'].text(),'786');self.assertEqual(reopened.principal_input.text(),'579,92');self.assertEqual(reopened.charge_widgets[0][1].text(),'12,46');reopened.save();self.assertEqual(len(s.entries(c)),3);self.assertEqual(s.split_entry(c,d.saved_id)['anchor'].amount_cents,59238)
            blank=EntryDialog(w,s.entry(c,d.saved_id));blank.inputs['credit'].clear();blank.save();self.assertIsNotNone(blank.saved_id);self.assertEqual(s.split_entry(c,d.saved_id)['anchor'].credit,'');blank.close()
            reopened.close();d.close();w.close();db.engine.dispose()


    def test_bank_rules_fill_debit_and_keep_manual_choices(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa') as root:
            db=Database(root);s=Service(db);company=s.create_company('Teste');plan=s.plans(company)[0].id
            w=MainWindow(s);d=EntryDialog(w)
            d.inputs['bank_name'].setText('Banco do Brasil - 90001-4 - Empresa Alfa')
            self.assertEqual(d.inputs['debit'].text(),'786');self.assertEqual(d.inputs['credit'].text(),'')
            d.inputs['bank_name'].setText('Banco do Brasil - Empresa Beta')
            self.assertEqual(d.inputs['debit'].text(),'131')
            d.inputs['debit'].clear();d.inputs['supplier_name'].setText('Outro fornecedor')
            self.assertEqual(d.inputs['debit'].text(),'')
            d.inputs['debit'].setText('999');d.inputs['bank_name'].setText('Empresa Alfa')
            self.assertEqual(d.inputs['debit'].text(),'999')
            self.assertEqual(s.bank_debit(company,plan,'Empresa Betax'),'')
            self.assertEqual(s.bank_debit(company,plan,'Empresa Alfa / Empresa Beta'),'')
            r=s.bank_rules(company,plan)[0];s.save_bank_rule(company,plan,dict(contains=r.contains,debit=r.debit,active=False),r.id)
            self.assertEqual(s.bank_debit(company,plan,'Empresa Alfa'),'')
            self.assertEqual(len(s.bank_rules(company,plan)),2)
            d.close();w.close();db.engine.dispose()

    def test_migration_archives_previous_rules_without_editing_entries(self):
        import sqlite3
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa') as root:
            db=Database(root);s=Service(db);c=s.create_company('Teste');p=s.plans(c)[0].id
            supplier=s.save_supplier(c,'Fornecedor');s.save_rule(c,p,dict(supplier_id=supplier,operation='principal',debit='99',approved=True,active=True))
            identifier=s.save_entry(c,p,dict(period='2026-10',bank_name='Empresa Alfa',debit='55'))
            db.engine.dispose()
            with sqlite3.connect(Path(root)/'aden.sqlite3') as con:con.executescript('DROP TABLE bank_rules; PRAGMA user_version=2;')
            con.close()
            db=Database(root);s=Service(db)
            self.assertEqual(s.entry(c,identifier).debit,'55');self.assertFalse(s.rules(c,p)[0].active)
            self.assertEqual([(r.contains,r.debit) for r in s.bank_rules(c,p)],[('Empresa Alfa','786'),('Empresa Beta','131')])
            db.engine.dispose();db=Database(root);self.assertEqual(len(Service(db).bank_rules(c,p)),2);db.engine.dispose()

if __name__=='__main__':unittest.main()
