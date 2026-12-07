import os,sys,tempfile,unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.ui import MainWindow,EntryDialog
from PySide6.QtWidgets import QApplication
from unittest.mock import patch

class InterestUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.s.create_workbook(self.c,self.p,'Outubro','2026-10');self.w=MainWindow(self.s);self.d=EntryDialog(self.w)
    def tearDown(self):self.d.close();self.w.close();self.db.engine.dispose();self.tmp.cleanup()
    def test_difference_is_unallocated_and_exact_distribution_required(self):
        d=self.d;d.inputs['amount'].setText('592,38');d.has_interest.setChecked(True);d.principal_input.setText('579,92')
        self.assertEqual(len(d.charge_widgets),0);self.assertIn('12,46',d.difference_label.text());self.assertIn('12,46',d.charge_preview.text())
        with patch('aden.ui.QMessageBox.warning') as warning:d.save();warning.assert_called_once()
        self.assertEqual(self.s.entries(self.c),[])
        d.add_charge();name,amount,code=d.charge_widgets[0];name.setText('Multa');amount.setText('10,00');d.add_remaining_charge()
        self.assertEqual(d.charge_widgets[1][1].text(),'2,46');self.assertFalse(d.add_balance_button.isEnabled())
        d.save();self.assertIsNotNone(d.saved_id);state=self.s.split_entry(self.c,d.saved_id);self.assertEqual(state['anchor'].amount_cents,59238);self.assertEqual(state['principal'].amount_cents,57992);self.assertEqual(len(state['charges']),2)
        reopened=EntryDialog(self.w,self.s.entry(self.c,d.saved_id));self.assertEqual(reopened.total_input.text(),'592,38');self.assertEqual(reopened.principal_input.text(),'579,92');reopened.close()
    def test_total_sync_excess_principal_validation_and_save_new(self):
        d=self.d;d.inputs['amount'].setText('100,00');d.has_interest.setChecked(True);d.principal_input.setText('90,00');d.add_remaining_charge()
        d.total_input.setText('105,00');self.assertEqual(d.inputs['amount'].text(),'105,00');self.assertEqual(d.charge_widgets[0][1].text(),'10,00');self.assertIn('5,00',d.charge_preview.text())
        d.charge_widgets[0][1].setText('20,00')
        with patch('aden.ui.QMessageBox.warning') as warning:d.save();warning.assert_called_once()
        self.assertEqual(self.s.entries(self.c),[])
        d.principal_input.setText('110,00');self.assertFalse(d.add_balance_button.isEnabled())
        with patch('aden.ui.QMessageBox.warning') as warning:d.save();warning.assert_called_once()
        d.principal_input.setText('90,00');d.charge_widgets[0][1].setText('15,00');d.save(True)
        self.assertIsNotNone(d.saved_id);self.assertEqual(d.principal_input.text(),'');self.assertEqual(d.total_input.text(),'');self.assertEqual(len(d.charge_widgets),0)

if __name__=='__main__':unittest.main()
