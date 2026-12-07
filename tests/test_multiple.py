import os,json,unittest
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QMessageBox
from aden.ui import MainWindow,EntryDialog
from aden.domain import br_money
from tests import test_history_suggestions as fixture

class MultipleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.c=self.case.c;self.p=self.case.p
        self.data=dict(period='2026-10',payment_date='02/10/2026',supplier_name='Fornecedor',document='Boleto 123',amount='300,00',bank_name='Banco Brasil',debit='81',credit='131',reviewed=True,history_auto=True)
        self.notes=[dict(document='NF001',amount='100,00',code='81',description='Material'),dict(document='NF002',amount='200,00',code='81',supplier_name='Outro fornecedor')]
    def tearDown(self):self.case.tearDown()
    def test_balanced_payment_and_receipt_preserve_note_details(self):
        for side in ('debit','credit'):
            anchor=self.s.save_multiple_entry(self.c,self.p,self.data,self.notes,side);state=self.s.split_entry(self.c,anchor);rows=state['rows'];self.assertEqual(state['kind'],'multiple');self.assertEqual([r.amount_cents for r in rows],[30000,10000,20000]);self.assertEqual([r.document for r in rows],['Boleto 123','NF001','NF002']);self.assertEqual(rows[2].supplier_name,'Outro fornecedor');self.assertIn('NF001',rows[1].history);self.assertNotIn('Boleto 123',rows[1].history)
            self.assertEqual(sum(r.amount_cents for r in rows if r.debit),sum(r.amount_cents for r in rows if r.credit));self.assertFalse(self.s.validate(self.c,rows));self.assertEqual(getattr(rows[0],side),'');self.assertTrue(all(not getattr(r,'credit' if side=='debit' else 'debit') for r in rows[1:]))
    def test_bad_sum_missing_document_account_and_atomic_rollback(self):
        for notes in (self.notes[:1],[dict(self.notes[0],amount='99,99'),self.notes[1]],[dict(self.notes[0],document=''),self.notes[1]],[dict(self.notes[0],code='xxx'),self.notes[1]]):
            with self.assertRaises(ValueError):self.s.save_multiple_entry(self.c,self.p,self.data,notes)
            self.assertEqual(self.s.entries(self.c),[])
        original=self.s.save_entry;calls=[]
        def fail(*args,**kwargs):
            calls.append(1)
            if len(calls)==3:raise RuntimeError('Falha simulada')
            return original(*args,**kwargs)
        with patch.object(self.s,'save_entry',side_effect=fail):
            with self.assertRaises(RuntimeError):self.s.save_multiple_entry(self.c,self.p,self.data,self.notes)
        self.assertEqual(self.s.entries(self.c),[])
    def test_edit_children_remove_note_stale_guard_and_no_interest_conversion(self):
        notes=self.notes+[dict(document='NF003',amount='50,00',code='81')];anchor=self.s.save_multiple_entry(self.c,self.p,dict(self.data,amount='350,00'),notes);state=self.s.split_entry(self.c,anchor);child=state['principal'];self.s.save_entry_comment(self.c,self.p,child.id,'Conferir nota');fresh=self.s.split_entry(self.c,anchor)
        self.s.save_multiple_entry(self.c,self.p,self.data,self.notes,entry_id=child.id,expected_revisions=fresh['revisions']);updated=self.s.split_entry(self.c,anchor);self.assertEqual(len(updated['rows']),3);self.assertEqual(updated['principal'].internal_comment,'Conferir nota')
        with self.assertRaises(ValueError):self.s.save_multiple_entry(self.c,self.p,self.data,self.notes,entry_id=anchor,expected_revisions=fresh['revisions'])
        with self.assertRaises(ValueError):self.s.save_split_entry(self.c,self.p,self.data,[dict(name='Juros',amount='1,00',code='274')],entry_id=anchor)
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,dict(amount='1,00'),child.id)
        preview=self.s.deletion_preview(self.c,self.p,updated['anchor'].workbook_id,[child.id]);self.assertEqual(len(preview),3)
        second=updated['charges'][0]['entry'];self.s.save_entry_comment(self.c,self.p,second.id,'Lembrete da segunda nota');fresh=self.s.split_entry(self.c,anchor)
        self.s.save_multiple_entry(self.c,self.p,self.data,[dict(self.notes[1],entry_id=second.id),dict(document='NF004',amount='100,00',code='81',entry_id=None)],entry_id=anchor,expected_revisions=fresh['revisions'])
        final=self.s.split_entry(self.c,anchor);self.assertEqual(final['principal'].id,second.id);self.assertEqual(final['principal'].internal_comment,'Lembrete da segunda nota');self.assertTrue(self.s.entry(self.c,child.id).deleted)
    @patch('aden.ui.QMessageBox.warning',side_effect=lambda parent,title,message: (_ for _ in ()).throw(AssertionError(message)))
    def test_ui_save_reopen_from_child_and_reset(self,warning):
        window=MainWindow(self.s);dialog=EntryDialog(window)
        for key,value in self.data.items():
            if key in dialog.inputs:dialog.inputs[key].setText(value)
        dialog.multiple.enabled.setChecked(True);self.assertFalse(dialog.has_interest.isEnabled());self.assertIn('300,00',dialog.multiple.total.text())
        for fields,data in zip(dialog.multiple.rows,self.notes):
            for key,value in data.items():fields[key].setText(value)
        self.assertIn('Soma conferida',dialog.multiple.balance.text());dialog.save();self.assertIsNotNone(dialog.saved_id)
        state=self.s.split_entry(self.c,dialog.saved_id);editor=EntryDialog(window,state['charges'][0]['entry']);self.assertTrue(editor.multiple.enabled.isChecked());self.assertFalse(editor.has_interest.isChecked());self.assertEqual(editor.inputs['amount'].text(),'300,00');self.assertEqual(editor.multiple.rows[1]['document'].text(),'NF002');editor.multiple.rows[0]['description'].setText('Atualizado');editor.save(True);self.assertIsNotNone(editor.saved_id);self.assertFalse(editor.multiple.enabled.isChecked());self.assertEqual(editor.inputs['amount'].text(),'');self.assertEqual(self.s.split_entry(self.c,dialog.saved_id)['principal'].description,'Atualizado');editor.close();dialog.close();window.close()
    def test_export_has_total_and_all_notes_with_group_colors(self):
        from openpyxl import load_workbook
        from pathlib import Path
        anchor=self.s.save_multiple_entry(self.c,self.p,self.data,self.notes);output=Path(self.case.tmp.name)/'multiple.xlsx';self.s.export(self.c,'2026-10',output,True);book=load_workbook(output);sheet=book.worksheets[0]
        self.assertEqual([sheet.cell(r,5).value for r in (2,3,4)],['Boleto 123','NF001','NF002']);self.assertEqual([sheet.cell(r,6).value for r in (2,3,4)],[300,100,200]);self.assertEqual(sheet.cell(2,1).fill.fgColor.rgb,sheet.cell(3,1).fill.fgColor.rgb);self.assertEqual(sheet.cell(3,1).fill.fgColor.rgb,sheet.cell(4,1).fill.fgColor.rgb);book.close()

if __name__=='__main__':unittest.main()
