import os,sys,tempfile,unittest,hashlib,json,sqlite3
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.parcelamentos import read_installments,document_matches
from aden.models import Installment
from aden.ui import MainWindow,EntryDialog
from aden.parcelamentos_ui import PartDialog
from PySide6.QtWidgets import QApplication
from sqlalchemy import select
from unittest.mock import patch
from openpyxl import Workbook

def installment_fixture(path):
    book=Workbook();sheet=book.active
    sheet.append(['Data Emissao NF','Numero','Fornecedor','Valor NF','Qnt Parcela','Valor Parcela','Pagamento Boleto','Descricao'])
    for doc,total,month in [('1001',4,10),('1002',3,9),('1003',2,9)]:
        for number in range(1,total+1):
            paid=f'02/{month+number-1:02d}/2026' if number<total else None
            if doc=='1003':paid='02/09/2026'
            sheet.append(['01/09/2026',doc,'Fornecedor fictício '+doc,total*100,f'{number}/{total}',100,paid,''])
    book.save(path);book.close();return path

class InstallmentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.book=self.s.create_workbook(self.c,self.p,'Outubro','2026-10');self.source=installment_fixture(Path(self.tmp.name)/'fixture.xlsx')
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def new(self,document='00123',supplier='Fornecedor',total=3):return self.s.create_installment_contract(self.c,self.p,document,supplier,total,'100,00','01/10/2026','300,00')
    def test_fictional_import_idempotence_snapshot_and_pending(self):
        before=hashlib.sha256(self.source.read_bytes()).hexdigest();data=read_installments(self.source);self.assertEqual(len(data),9);self.assertEqual(sum(r['paid_date'] is None for r in data),2)
        first=self.s.import_installments(self.c,self.p,self.source);second=self.s.import_installments(self.c,self.p,self.source);self.assertEqual(first['imported'],9);self.assertEqual(first['documents'],3);self.assertEqual(second['imported'],0);self.assertEqual(len(self.s.installments(self.c,self.p)),9)
        m=self.s.installment_matches(self.c,self.p,'1001','02/10/2026','2026-10');part=next(r for r in m['rows'] if r.id==m['suggested']);self.assertEqual((part.number,part.total,part.amount_cents),(1,4,10000))
        self.assertTrue(document_matches('4477','5672_4477'));self.assertFalse(document_matches('477','5672_4477'));self.assertTrue(document_matches('000123','123'));self.assertTrue(document_matches('3990-2/0','3990'));self.assertFalse(document_matches('39901-2/0','3990'))
        hint=self.s.installment_matches(self.c,self.p,'1002','02/10/2026','2026-10');self.assertEqual(next(r.number for r in hint['rows'] if r.id==hint['suggested']),2)
        self.assertEqual(before,hashlib.sha256(self.source.read_bytes()).hexdigest());self.assertTrue(list(self.db.sources.glob('parcelamentos_*')));self.assertEqual(self.s.entries(self.c),[])
    def test_link_duplicate_released_by_delete_and_scope(self):
        ids=self.new();data=dict(period='2026-10',workbook_id=self.book,document='00123',amount='100,00',installment_id=ids[0])
        entry=self.s.save_entry(self.c,self.p,data);m=self.s.installment_matches(self.c,self.p,'123');self.assertEqual(m['suggested'],ids[1]);self.assertIn(ids[0],m['linked'])
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,data)
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,dict(data,document='999'))
        self.s.save_entry(self.c,self.p,{'description':'1/3','installment_id':ids[0]},entry)
        preview=self.s.deletion_preview(self.c,self.p,self.book,[entry]);self.s.delete_entries(self.c,self.p,self.book,[entry],preview);self.assertEqual(self.s.installment_matches(self.c,self.p,'123')['suggested'],ids[0])
        c2=self.s.create_company('Outra');p2=self.s.plans(c2)[0].id
        with self.assertRaises(ValueError):self.s.save_entry(c2,p2,dict(period='2026-10',document='123',installment_id=ids[0]))
    def test_ui_explicit_selection_preserves_total_and_split_link(self):
        ids=self.new();w=MainWindow(self.s);w.reload_workbooks(selected=self.book)
        interest=EntryDialog(w);interest.inputs['document'].setText('123');interest.has_interest.setChecked(True);interest.refresh_installments();interest.use_installment();self.assertEqual(interest.inputs['amount'].text(),'');self.assertEqual(interest.principal_input.text(),'100,00');interest.close()
        d=EntryDialog(w);d.inputs['document'].setText('123');d.inputs['amount'].setText('105,00');d.refresh_installments();self.assertIsNone(d.installment_id);d.use_installment();self.assertEqual(d.installment_id,ids[0]);self.assertEqual(d.inputs['description'].text(),'Parcelamento 1/3');self.assertEqual(d.inputs['amount'].text(),'105,00');self.assertIn('1/3',d.inputs['history'].text())
        d.has_interest.setChecked(True);d.principal_input.setText('100,00');d.add_remaining_charge();d.save();self.assertIsNotNone(d.saved_id);state=self.s.split_entry(self.c,d.saved_id);self.assertTrue(all(e.installment_id==ids[0] for e in state['rows']))
        reopened=EntryDialog(w,self.s.entry(self.c,d.saved_id));reopened.refresh_installments();self.assertEqual(reopened.installment_id,ids[0]);reopened.save();self.assertEqual(len(self.s.entries(self.c)),3);reopened.close();d.close();w.close()
    def test_ambiguous_document_and_multiple_payments_in_month(self):
        a=self.new('123','Primeiro');b=self.new('123','Segundo');m=self.s.installment_matches(self.c,self.p,'123');self.assertIsNone(m['suggested']);self.assertEqual(len(m['rows']),6)
        self.assertEqual(self.s.installment_matches(self.c,self.p,'123',supplier_name='Primeiro')['suggested'],a[0])
        self.s.import_installments(self.c,self.p,self.source);m=self.s.installment_matches(self.c,self.p,'1003','','2026-09');self.assertIsNone(m['suggested']);self.assertIn('mais de uma',m['reason'])
    def test_manual_contract_editor_and_import_preserves_local_edits(self):
        w=MainWindow(self.s);d=PartDialog(w);d.inputs['document'].setText('ABC');d.inputs['supplier_name'].setText('Fornecedor');d.inputs['amount'].setText('10,00');d.total.setValue(3);d.save();self.assertEqual(d.result(),1);self.assertEqual(len(self.s.installments(self.c,self.p)),3);d.close();w.close()
        self.s.import_installments(self.c,self.p,self.source);part=next(r for r in self.s.installments(self.c,self.p) if r.document=='1001' and r.number==2)
        self.s.save_installment(self.c,self.p,dict(document=part.document,supplier_name=part.supplier_name,issue_date=str(part.issue_date),number=part.number,total=part.total,amount='580,00',invoice='2319,67',paid_date='02/11/2026',notes='Editada'),part.id)
        report=self.s.import_installments(self.c,self.p,self.source);self.assertEqual(report['preserved'],1);edited=next(r for r in self.s.installments(self.c,self.p) if r.id==part.id);self.assertEqual(edited.amount_cents,58000);self.assertEqual(edited.notes,'Editada')

    def test_editing_document_detaches_old_reference(self):
        ids=self.new();entry=self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.book,document='123',installment_id=ids[0]))
        self.s.batch_update(self.c,self.p,[entry],{'document':'999'});self.assertIsNone(self.s.entry(self.c,entry).installment_id)
        self.s.save_entry(self.c,self.p,{'document':'123','installment_id':ids[0]},entry)
        self.s.paste_entries(self.c,self.p,[(entry,{'document':'888'})]);self.assertIsNone(self.s.entry(self.c,entry).installment_id)

    def test_undo_cannot_restore_a_reference_now_used_by_another_entry(self):
        ids=self.new();data=dict(period='2026-10',workbook_id=self.book,document='123',installment_id=ids[0]);first=self.s.save_entry(self.c,self.p,data)
        self.s.save_entry(self.c,self.p,{'installment_id':None},first)
        decision=next(d for d in self.s.decisions(self.c) if d.entry_id==first and d.field=='installment_id' and d.after=='null')
        second=self.s.save_entry(self.c,self.p,data)
        with self.assertRaises(ValueError):self.s.undo(self.c,decision.id)
        self.assertIsNone(self.s.entry(self.c,first).installment_id);self.assertEqual(self.s.entry(self.c,second).installment_id,ids[0])

if __name__=='__main__':unittest.main()
