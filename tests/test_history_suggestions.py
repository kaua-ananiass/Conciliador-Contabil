import os,sys,tempfile,unittest,json
from pathlib import Path
from datetime import date
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.models import Company,Plan
from aden.history_suggestions import search_expression
from aden.ui import MainWindow,EntryDialog
from aden.alterdata_ui import AlterdataDialog
from PySide6.QtWidgets import QApplication,QMessageBox,QComboBox,QTableWidget,QDialog
from PySide6.QtCore import QTimer
from unittest.mock import patch

class HistorySuggestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
        with self.db.Session.begin() as s:s.get(Company,self.c).external_code='101';s.get(Plan,self.p).external_id='16'
        for code,description in [('81','Fornecedores'),('131','Banco Brasil'),('274','Juros')]:self.s.save_account(self.c,self.p,dict(code=code,description=description,verified=True))
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def bundle(self):
        rows=[]
        for i,(side,code,history) in enumerate([('debit','81','Pgto NF 123 RENOVADORA DE PNEUS FUTURA LTDA'),('credit','131','Pgto NF 123 RENOVADORA DE PNEUS FUTURA LTDA'),('debit','81','NF 456 - RENOVADORA PNEUS FUTURA'),('debit','274','Juros RENOVADORA PNEUS FUTURA'),('credit','131','Juros RENOVADORA PNEUS FUTURA'),('debit','81','Outro fornecedor')]):
            rows.append(dict(movement_id=str(i),posting_key=str(i),payment_date=date(2026,9,8),amount_cents=10000,side=side,account_code=code,account_description=code,contra_code='',history=history,document='123'))
        return dict(read_only=True,external_company='101',external_plan='16',start_date=date(2026,1,1),end_date=date(2026,10,31),movements=rows)
    def test_search_counts_evidence_sides_and_idempotence(self):
        self.s.sync_alterdata_history(self.c,self.p,self.bundle());result=self.s.suggest_history_accounts(self.c,self.p,'RENOVADORA PNEUS FUTURA LTDA','all')
        self.assertEqual([(x['code'],x['occurrences']) for x in result['debit']],[('81',2),('274',1)]);self.assertEqual(result['credit'][0]['code'],'131');self.assertTrue(result['debit'][0]['can_apply']);self.assertIn('RENOVADORA',result['debit'][0]['examples'][0]['history'])
        self.s.sync_alterdata_history(self.c,self.p,self.bundle());self.assertEqual(self.s.suggest_history_accounts(self.c,self.p,'renovadora pneus futura','all')['debit'][0]['occurrences'],2)
        self.assertEqual(self.s.entries(self.c),[]);self.assertEqual(self.s.suggest_history_accounts(self.c,self.p,'Inexistente')['debit'],[]);self.assertEqual(search_expression('LTDA'), '');self.assertEqual(search_expression('Comercial'),'')
        self.s.save_account(self.c,self.p,dict(code='81',description='Fornecedores',active=False));self.assertFalse(self.s.suggest_history_accounts(self.c,self.p,'renovadora pneus futura')['debit'][0]['can_apply'])
    def test_scope_period_readonly_and_previous_cache_preserved(self):
        self.s.sync_alterdata_history(self.c,self.p,self.bundle())
        for patchdata in [dict(external_company='220'),dict(external_plan='17'),dict(read_only=False),dict(end_date=date(2026,1,2))]:
            with self.assertRaises(ValueError):self.s.sync_alterdata_history(self.c,self.p,dict(self.bundle(),**patchdata))
        self.assertEqual(self.s.suggest_history_accounts(self.c,self.p,'renovadora pneus futura','all')['debit'][0]['occurrences'],2)
        c=self.s.create_company('Outra');p=self.s.plans(c)[0].id;self.assertEqual(self.s.suggest_history_accounts(c,p,'renovadora pneus futura')['debit'],[])
    def test_field_suggestions_do_not_change_accounts_until_clicked(self):
        self.s.sync_alterdata_history(self.c,self.p,self.bundle());w=MainWindow(self.s);d=EntryDialog(w);d.inputs['supplier_name'].setText('RENOVADORA PNEUS FUTURA');d.refresh_history_accounts();self.assertEqual(d.inputs['debit'].text(),'');self.assertEqual(d.inputs['credit'].text(),'')
        self.assertTrue(d.history_account_buttons['debit'].isEnabled());d.use_history_account('debit');self.assertEqual(d.inputs['debit'].text(),'81');self.assertEqual(d.inputs['credit'].text(),'');d.inputs['debit'].setText('274')
        with patch('aden.ui.QMessageBox.question',return_value=QMessageBox.No):d.use_history_account('debit')
        self.assertEqual(d.inputs['debit'].text(),'274')
        with patch('aden.ui.QMessageBox.question',return_value=QMessageBox.Yes):d.use_history_account('debit')
        self.assertEqual(d.inputs['debit'].text(),'81');d.inputs['supplier_name'].setText('Outro fornecedor');self.assertFalse(d.history_account_buttons['debit'].isEnabled());self.assertEqual(d.inputs['debit'].text(),'81');d.close();w.close()
    def test_connection_dialog_separates_history_mode_and_clears_password(self):
        w=MainWindow(self.s);d=AlterdataDialog(w,history=True);self.assertEqual(d.mode.currentIndex(),1);self.assertTrue(d.start_date.isEnabled());d.password.setText('segredo-teste');d.reject();self.assertEqual(d.password.text(),'');d.close();w.close()

    def test_changed_external_binding_hides_old_cache(self):
        self.s.sync_alterdata_history(self.c,self.p,self.bundle())
        with self.db.Session.begin() as session:session.get(Plan,self.p).external_id='17'
        result=self.s.suggest_history_accounts(self.c,self.p,'renovadora pneus futura');self.assertIsNone(result['sync']);self.assertEqual(result['debit'],[])

    def test_operation_filter_preserves_source_sides_and_filtered_evidence(self):
        self.s.save_account(self.c,self.p,dict(code='332',description='Combustíveis',verified=True))
        self.s.save_account(self.c,self.p,dict(code='786',description='Empréstimos entre Partes Relacionadas',verified=True))
        bundle=self.bundle();bundle['movements']=[]
        for i,(side,code,contra,history) in enumerate([
            ('debit','81','131','NF 123 - FUTURA PNEUS - Parc 2/8'),
            ('credit','131','81','NF 123 - FUTURA PNEUS - Parc 2/8'),
            ('debit','81','786','NF 124 - FUTURA PNEUS'),
            ('credit','786','81','NF 124 - FUTURA PNEUS'),
            ('debit','332','81','Compra conf NF 125 FUTURA PNEUS'),
            ('credit','81','332','Compra conf NF 125 FUTURA PNEUS'),
            ('credit','332','131','Vlr ref PIS FUTURA PNEUS'),
            ('debit','81','','NF 126 FUTURA PNEUS'),
            ('debit','81','131','Estorno pagamento FUTURA PNEUS'),
        ]):bundle['movements'].append(dict(movement_id=str(i),posting_key=str(i),payment_date=date(2026,9,8),amount_cents=10000,side=side,account_code=code,account_description=code,contra_code=contra,history=history,document='123'))
        self.s.sync_alterdata_history(self.c,self.p,bundle)
        payments=self.s.suggest_history_accounts(self.c,self.p,'FUTURA PNEUS')
        self.assertEqual([(r['code'],r['occurrences']) for r in payments['debit']],[('81',2)])
        self.assertEqual({r['code'] for r in payments['credit']},{'131','786'})
        self.assertEqual(len(payments['debit'][0]['examples']),2)
        purchases=self.s.suggest_history_accounts(self.c,self.p,'FUTURA PNEUS','purchases')
        self.assertEqual(purchases['debit'][0]['code'],'332');self.assertEqual(purchases['credit'][0]['code'],'81')
        self.assertEqual(sum(r['occurrences'] for side in ('debit','credit') for r in self.s.suggest_history_accounts(self.c,self.p,'FUTURA PNEUS','all')[side]),9)
        self.assertEqual(sum(r['occurrences'] for side in ('debit','credit') for r in self.s.suggest_history_accounts(self.c,self.p,'FUTURA PNEUS','unknown')[side]),3)
        with self.assertRaises(ValueError):self.s.suggest_history_accounts(self.c,self.p,'FUTURA PNEUS','invalid')
        self.assertEqual(self.s.entries(self.c),[])

    def test_empty_payments_can_switch_filter_without_applying(self):
        bundle=self.bundle();bundle['movements']=bundle['movements'][2:3];self.s.sync_alterdata_history(self.c,self.p,bundle)
        w=MainWindow(self.s);d=EntryDialog(w);d.inputs['supplier_name'].setText('RENOVADORA PNEUS FUTURA');d.refresh_history_accounts()
        self.assertEqual(d.history_accounts_result['debit'],[]);self.assertTrue(d.history_account_buttons['debit'].isEnabled())
        observed=[]
        def inspect():
            popup=QApplication.activeModalWidget()
            try:
                selector=popup.findChild(QComboBox,'historyOperationFilter');grid=popup.findChild(QTableWidget,'historySuggestionsTable')
                observed.append((selector.currentData(),grid.rowCount()));selector.setCurrentIndex(selector.findData('all'));observed.append((selector.currentData(),grid.rowCount()));observed.append(d.inputs['debit'].text())
            finally:popup.reject()
        QTimer.singleShot(0,inspect);d.open_history_suggestions('debit');self.assertEqual(observed,[('payments',0),('all',1),'']);d.close();w.close()

    def test_history_import_runs_in_worker_and_keeps_dialog_open(self):
        w=MainWindow(self.s);d=AlterdataDialog(w,history=True);d.bundle=dict(self.bundle(),company_name='Teste');d.import_button.setEnabled(True)
        with patch('aden.alterdata_ui.QMessageBox.question',return_value=QMessageBox.Yes),patch('aden.alterdata_ui.HistoryImport.start'):
            d.import_plan()
        self.assertFalse(d.mode.isEnabled());self.assertFalse(d.import_button.isEnabled());d.worker.run();d.worker.finished.emit();self.assertTrue(d.mode.isEnabled());self.assertFalse(d.import_button.isEnabled());self.assertEqual(self.s.alterdata_history_status(self.c,self.p).count,6);d.close();w.close()

if __name__=='__main__':unittest.main()
