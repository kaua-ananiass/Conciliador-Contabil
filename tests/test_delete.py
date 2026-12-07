import os,sys,tempfile,unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.ui import MainWindow
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import QItemSelectionModel
from unittest.mock import patch

class DeleteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.book=self.s.create_workbook(self.c,self.p,'Teste','2026-10')
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def add(self,**values):return self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.book,**values))
    def test_delete_scope_stale_backup_and_audit(self):
        a=self.add(supplier_name='A');b=self.add(supplier_name='B');preview=self.s.deletion_preview(self.c,self.p,self.book,[a])
        self.s.save_entry(self.c,self.p,{'description':'editado'},a)
        with self.assertRaises(ValueError):self.s.delete_entries(self.c,self.p,self.book,[a],preview)
        self.assertEqual(len(self.s.entries(self.c)),2)
        other=self.s.create_workbook(self.c,self.p,'Outra','2026-10')
        with self.assertRaises(ValueError):self.s.deletion_preview(self.c,self.p,other,[a])
        preview=self.s.deletion_preview(self.c,self.p,self.book,[a]);self.assertEqual(self.s.delete_entries(self.c,self.p,self.book,[a],preview),1)
        self.assertEqual([e.id for e in self.s.entries(self.c)],[b]);self.assertTrue(self.s.entry(self.c,a).deleted)
        self.assertTrue(list(self.db.backups.glob('antes_excluir_lancamentos*')))
        self.assertEqual(next(d for d in self.s.decisions(self.c) if d.field=='__deleted__').entry_id,a)
    def test_deleting_one_interest_line_deletes_whole_group(self):
        identifier=self.s.save_split_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.book,amount='100'),[dict(name='Juros',amount='5',code='')],amount_mode='principal')
        rows=self.s.split_entry(self.c,identifier)['rows'];preview=self.s.deletion_preview(self.c,self.p,self.book,[rows[-1].id]);self.assertEqual(len(preview),3)
        self.assertEqual(self.s.delete_entries(self.c,self.p,self.book,[rows[-1].id],preview),3);self.assertEqual(self.s.entries(self.c),[])
    def test_button_cancel_and_confirm(self):
        a=self.add(supplier_name='Teste');w=MainWindow(self.s);w.show();w.reload_workbooks(selected=self.book);w.refresh();self.app.processEvents()
        self.assertFalse(w.delete_button.isEnabled());w.ledger.selectRow(0);self.assertTrue(w.delete_button.isEnabled())
        with patch('aden.ui.QMessageBox.question',return_value=QMessageBox.No):w.delete_button.click()
        self.assertFalse(self.s.entry(self.c,a).deleted)
        with patch('aden.ui.QMessageBox.question',return_value=QMessageBox.Yes):w.delete_button.click()
        self.assertEqual(w.model.rowCount(),0);self.assertFalse(w.delete_button.isEnabled());w.grab().save(str(Path(__file__).resolve().parents[1]/'audit'/'excluir-lancamentos.png'));w.close()

if __name__=='__main__':unittest.main()
