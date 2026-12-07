import os,unittest,json,sqlite3,zipfile
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from aden.database import Database
from aden.ui import MainWindow
from aden.comments_ui import EntryCommentDialog
from tests import test_history_suggestions as fixture

class CommentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=fixture.HistorySuggestionTests();self.case.setUp();self.s=self.case.s;self.db=self.case.db;self.c=self.case.c;self.p=self.case.p
        self.identifier=self.s.save_entry(self.c,self.p,dict(period='2026-10',supplier_name='Fornecedor',document='123',amount='304,49',description='Pagamento',reviewed=True))
    def tearDown(self):self.case.tearDown()
    def test_comment_persists_and_undo_does_not_change_review_or_financial_data(self):
        before=self.s.entry(self.c,self.identifier);self.s.save_entry_comment(self.c,self.p,self.identifier,'Lembrar de conferir\ncom o fornecedor.',before.revision)
        after=self.s.entry(self.c,self.identifier);self.assertEqual(after.internal_comment,'Lembrar de conferir\ncom o fornecedor.');self.assertTrue(after.reviewed);self.assertEqual((after.amount_cents,after.description,after.history,after.formulas_json),(before.amount_cents,before.description,before.history,before.formulas_json))
        with self.assertRaises(ValueError):self.s.save_entry_comment(self.c,self.p,self.identifier,'Outro',before.revision)
        decision=next(d for d in self.s.decisions(self.c) if d.field=='internal_comment');self.s.undo(self.c,decision.id);self.assertEqual(self.s.entry(self.c,self.identifier).internal_comment,'');self.assertTrue(self.s.entry(self.c,self.identifier).reviewed)
        self.s.save_entry_comment(self.c,self.p,self.identifier,'Persistente');directory=self.db.directory;self.db.engine.dispose();reopened=Database(directory)
        try:
            with reopened.engine.connect() as con:self.assertEqual(con.exec_driver_sql('SELECT internal_comment FROM entries WHERE id=?',(self.identifier,)).scalar(),'Persistente')
        finally:reopened.engine.dispose()
    def test_no_comment_in_excel_or_export_report(self):
        marker='ADEN_MEMO_PRIVADO_987654';self.s.save_entry_comment(self.c,self.p,self.identifier,marker+'\nSó no Aden')
        output=Path(self.case.tmp.name)/'exportacao.xlsx';self.s.export(self.c,'2026-10',output,True)
        with zipfile.ZipFile(output) as archive:self.assertFalse(any(marker.encode() in archive.read(name) for name in archive.namelist()))
        self.assertNotIn(marker,output.with_suffix('.conferencia.json').read_text(encoding='utf-8'))
    def test_company_plan_deleted_and_length_guards(self):
        other=self.s.create_company('Outra');other_plan=self.s.plans(other)[0].id
        with self.assertRaises(ValueError):self.s.save_entry_comment(other,other_plan,self.identifier,'Não pode')
        with self.assertRaises(ValueError):self.s.save_entry_comment(self.c,other_plan,self.identifier,'Não pode')
        with self.assertRaises(ValueError):self.s.save_entry_comment(self.c,self.p,self.identifier,'x'*10001)
        with self.db.Session.begin() as session:session.execute(__import__('sqlalchemy').text('UPDATE entries SET deleted=1 WHERE id=:id'),{'id':self.identifier})
        with self.assertRaises(ValueError):self.s.save_entry_comment(self.c,self.p,self.identifier,'Excluído')
    def test_comments_on_interest_children_preserve_entire_split(self):
        # O fluxo existente recebe o principal explícito no payload.
        from aden.ui import EntryDialog
        window=MainWindow(self.s);dialog=EntryDialog(window);dialog.inputs['document'].setText('456');dialog.inputs['amount'].setText('105,00');dialog.has_interest.setChecked(True);dialog.principal_input.setText('100,00');dialog.add_remaining_charge();dialog.save();state=self.s.split_entry(self.c,dialog.saved_id);child=state['charges'][0]['entry'];before=[(e.id,e.amount_cents,e.group_id) for e in state['rows']]
        self.s.save_entry_comment(self.c,self.p,child.id,'Juros para conferir',child.revision);after=self.s.split_entry(self.c,dialog.saved_id);self.assertEqual([(e.id,e.amount_cents,e.group_id) for e in after['rows']],before);self.assertEqual(self.s.entry(self.c,child.id).internal_comment,'Juros para conferir');dialog.close();window.close()
    def test_ui_conference_editor_cancel_clear_and_copy_excludes_comment(self):
        window=MainWindow(self.s);window.show();QApplication.processEvents();observed=[]
        def write():
            dialog=QApplication.activeModalWidget();observed.append(isinstance(dialog,EntryCommentDialog));dialog.editor.setPlainText('MEMO_APENAS_ADEN\nSegunda linha');dialog.save()
        QTimer.singleShot(0,write);window.ledger.doubleClicked.emit(window.model.index(0,9));self.assertEqual(observed,[True]);entry=self.s.entry(self.c,self.identifier);self.assertEqual(entry.internal_comment,'MEMO_APENAS_ADEN\nSegunda linha');self.assertIn('MEMO_APENAS_ADEN',window.model.data(window.model.index(0,9)));self.assertIn('Segunda linha',window.model.data(window.model.index(0,9),Qt.ToolTipRole))
        window.ledger.selectAll();QTest.keySequence(window.ledger,QKeySequence.Copy);self.assertNotIn('MEMO_APENAS_ADEN',QApplication.clipboard().text())
        editor=EntryCommentDialog(window,entry);editor.editor.setPlainText('Cancelado');editor.reject();self.assertEqual(self.s.entry(self.c,self.identifier).internal_comment,entry.internal_comment)
        editor=EntryCommentDialog(window,self.s.entry(self.c,self.identifier));editor.editor.clear();editor.save();self.assertEqual(self.s.entry(self.c,self.identifier).internal_comment,'');window.close()
    def test_migration_from_v6_preserves_existing_rows_and_creates_backup(self):
        before=self.s.entry(self.c,self.identifier);self.db.engine.dispose();connection=sqlite3.connect(self.db.path);connection.execute('ALTER TABLE entries DROP COLUMN internal_comment');connection.execute('PRAGMA user_version=6');connection.commit();connection.close();migrated=Database(self.db.directory)
        try:
            with migrated.engine.connect() as con:
                self.assertEqual(con.exec_driver_sql('PRAGMA user_version').scalar(),8);row=con.exec_driver_sql('SELECT amount_cents,reviewed,revision,internal_comment FROM entries WHERE id=?',(self.identifier,)).one();self.assertEqual(tuple(row),(before.amount_cents,1,before.revision,''))
            self.assertTrue(list(migrated.backups.glob('antes_migracao_v8*')))
        finally:migrated.engine.dispose()

if __name__=='__main__':unittest.main()
