import os,json,tempfile,unittest
from pathlib import Path
from datetime import date,datetime
from unittest.mock import MagicMock,patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QPushButton,QMessageBox,QTableWidget
from PySide6.QtCore import QEventLoop,QTimer
from aden.fiscal import find_fiscal_notes,invoice_number,similar_suppliers
from aden.fiscal_ui import FiscalConnectionDialog,FiscalNameDialog
from tests import test_history_suggestions as history_fixture
from aden.ui import MainWindow,EntryDialog

def fiscal_catalog():
    return [(table,column) for table,columns in {
        'fornec':'cdfornecedor nmnome cdcgc',
        'cl00219':'cdcliente nmnome cdcgc',
        'isstomador':'idisstomador idempresa numero idfornecedor data valordocumento serie data_emissao dtpagamento valor_liquido issretido vrpisret vrcofinsret vrcsret vrirrf vrinssret stcancelada cdsitdocumento nmdiscrserv obs tipo',
        'm00219':'cdnota sttipo idcodforcli nmnumero dtescrituracao vlcontabil nmserie dtemissao stcancelada cdsitdocumento nmobservacao',
        'is00219':'cdautoinc nmnumeroinicial nmnumerofinal dtdata vlvalor idcodcli tipo'
    }.items() for column in columns.split()]

class FiscalProviderTests(unittest.TestCase):
    def test_explicit_sort_is_global_stable_and_validated_before_connecting(self):
        expected={'date_asc':'COALESCE(issue_date,reference_date) ASC NULLS LAST',
                  'date_desc':'COALESCE(issue_date,reference_date) DESC NULLS LAST',
                  'amount_asc':'amount ASC NULLS LAST', 'amount_desc':'amount DESC NULLS LAST'}
        for order,fragment in expected.items():
            connect,connection,cursor=self.name_fixture()
            find_fiscal_notes({},'pw',219,connect=connect,supplier_name='Fornecedor',sort=order,offset=100)
            statement,params=cursor.execute.call_args.args
            statement=str(statement)
            self.assertIn(fragment,statement)
            self.assertLess(statement.index(fragment),statement.index('OFFSET %s'))
            self.assertNotIn('array_position',statement)
            self.assertIn('source_table,id',statement)
            self.assertEqual(params[-1],100)
            self.assertEqual(sum(isinstance(p,list) for p in params),1,'Supplier IDs must only bind the filter, not a removed relevance sort')
            connection.commit.assert_not_called()
        connect=MagicMock()
        for order in ('date; DROP TABLE','amount','',None,True,{}):
            with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,'10',connect=connect,sort=order)
        connect.assert_not_called()

    def test_company_period_only_query_has_inclusive_end_and_bound_parameters(self):
        connect,connection,cursor=self.fixture()
        result=find_fiscal_notes({},'pw',219,connect=connect,direction='outgoing',date_start='2020-01-01',date_end='2026-11-30')
        query,params=cursor.execute.call_args.args
        self.assertIn('reference_date >= %s',str(query))
        self.assertIn("reference_date < %s::date + INTERVAL '1 day'",str(query))
        self.assertEqual(params,[date(2020,1,1),date(2026,11,30),0])
        self.assertEqual(result['date_start'],'2020-01-01')
        self.assertEqual(result['date_end'],'2026-11-30')
        connection.commit.assert_not_called()

    def test_period_is_intersected_with_exact_number_including_number_ranges(self):
        connect,connection,cursor=self.fixture()
        find_fiscal_notes({},'pw',219,'10',connect=connect,date_start='2026-01-01',date_end='2026-01-31')
        query,params=cursor.execute.call_args.args
        self.assertEqual(params,[219,'10','10',date(2026,1,1),date(2026,1,31),0])
        self.assertIn('ELSE FALSE END',str(query))
        self.assertIn('AND',str(query))

    def test_invalid_period_never_connects(self):
        connect=MagicMock()
        for start,end in [('2020-01-01',''),('2026-11-30','2020-01-01'),('2026-02-30','2026-03-01')]:
            with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,connect=connect,date_start=start,date_end=end)
        connect.assert_not_called()

    def test_empty_page_keeps_the_total_for_same_period(self):
        connect,connection,cursor=self.fixture()
        rows=list(cursor.fetchall.side_effect)
        cursor.fetchall.side_effect=[rows[0],rows[1],[]]
        cursor.fetchone.side_effect=[('on',),(235,)]
        result=find_fiscal_notes({},'pw',219,connect=connect,offset=300,date_start='2020-01-01',date_end='2026-11-30')
        self.assertEqual(result['total_count'],235)
        self.assertEqual(result['notes'],[])
        self.assertFalse(result['has_more'])
        self.assertIn('SELECT COUNT(*)',str(cursor.execute.call_args.args[0]))

    def test_document_prefix_is_parameterized_and_company_scoped(self):
        connect,connection,cursor=self.fixture()
        find_fiscal_notes({},'pw',219,'001542',connect=connect,document_prefix=True)
        query,params=cursor.execute.call_args.args
        self.assertIn('LIKE %s',str(query))
        self.assertEqual(params,[219,'1542%',0])
        connection.commit.assert_not_called()
    def test_supplier_name_is_parameterized_scoped_and_ignores_accents(self):
        connect,connection,cursor=self.name_fixture('RENOVADORA PNEUS LTDA')
        result=find_fiscal_notes({},'pw',219,tax_id='12345678000190',connect=connect,supplier_name='RENOVADÓRA Pneus')
        query,params=cursor.execute.call_args.args
        self.assertIn('n.idempresa=%s',str(query));self.assertIn('party_key=ANY',str(query));self.assertNotIn('RENOVAD',str(query));self.assertEqual(params,[219,['F:10'],['F:10'],0]);self.assertEqual(result['supplier_query'],'RENOVADÓRA Pneus');self.assertEqual(result['document'],'');connection.commit.assert_not_called()
        for name in ('','ab','a'*151):
            unused=MagicMock()
            with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,connect=unused,supplier_name=name)
            unused.assert_not_called()
    def name_fixture(self,name='Fornecedor'):
        connect,connection,cursor=self.fixture();company,catalog,notes=list(cursor.fetchall.side_effect)
        notes=[row[:7]+(name,)+row[8:] for row in notes]
        cursor.fetchall.side_effect=[company,catalog,[('F:10',name,'123')],notes]
        return connect,connection,cursor
    def test_similar_names_preserve_distinctive_brand_and_rank(self):
        candidates=[('1','PODIUM COMERCIAL DE PRODUTOS AUTOMOTIVOS LTDA','1'),('2','PODIUM LTDA','2'),('3','OUTRA COMERCIAL DE PRODUTOS LTDA','3')]
        ranked=similar_suppliers('PODIUM COMERCIAL DE PRODUTOS',candidates)
        self.assertEqual([r['code'] for r in ranked],['1','2']);self.assertEqual(ranked[1]['kind'],'Nome semelhante')
        self.assertEqual([r['code'] for r in similar_suppliers('PODIUN COMERCIAL DE PRODUTOS',candidates)],['1','2'])
        self.assertEqual(similar_suppliers('PODIUM COM PROD',candidates)[0]['code'],'1')
        self.assertEqual(similar_suppliers('RENOVADORA PNEUS FUTURA',[('4','RENOVADORA FUTURA LTDA','4')])[0]['code'],'4')
        self.assertEqual(similar_suppliers('PODIUM',[('3','OUTRA COMERCIAL DE PRODUTOS','3')]),[])
    def test_no_similar_supplier_never_queries_all_company_notes(self):
        connect,connection,cursor=self.fixture();company,catalog,notes=list(cursor.fetchall.side_effect);cursor.fetchall.side_effect=[company,catalog,[('F:9','OUTRO FORNECEDOR','9')],[]]
        result=find_fiscal_notes({},'pw',219,connect=connect,supplier_name='PODIUM')
        self.assertEqual(result['notes'],[]);self.assertEqual(cursor.execute.call_count,5);self.assertEqual(cursor.execute.call_args.args[1],[219,0]);self.assertIn('FALSE',str(cursor.execute.call_args.args[0]))
    def fixture(self):
        connect=MagicMock();connection=connect.return_value;cursor=connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value=('on',)
        note=(1,'000010','A',datetime(2026,10,30),date(2026,10,29),None,'10','Fornecedor','123',23770.0,None,0,1.08,2.10,3.20,4.30,5.40,'N','00','Serviço','Observação')
        extra=('ISS, Receitas e Deduções · ISS Tomador','wfiscal.isstomador','',None,'F:10',2)
        cursor.fetchall.side_effect=[[(219,'Empresa atual','12.345.678/0001-90')],fiscal_catalog(),[note+extra,note[:2]+('B',)+note[3:]+extra]]
        return connect,connection,cursor
    def test_exact_number_and_company_readonly_multiple_series(self):
        connect,connection,cursor=self.fixture()
        result=find_fiscal_notes(dict(host='server',dbname='db',user='user'),'test-password','219','00010','12345678000190',connect)
        self.assertEqual(result['document'],'10');self.assertEqual(len(result['notes']),2);self.assertEqual([n['series'] for n in result['notes']],['A','B']);self.assertEqual(result['notes'][0]['amount_cents'],2377000);self.assertIsNone(result['notes'][0]['net_cents']);self.assertTrue(result['read_only'])
        self.assertEqual(cursor.execute.call_args.args[1],[219,'10','10',0]);self.assertIn('m00219',str(cursor.execute.call_args.args[0]));self.assertIn('is00219',str(cursor.execute.call_args.args[0]));self.assertEqual(len(result['sources']),3)
        connection.set_session.assert_called_once_with(readonly=True,autocommit=False);connection.commit.assert_not_called();connection.rollback.assert_called_once();connection.close.assert_called_once()
        self.assertIn('default_transaction_read_only=on',connect.call_args.kwargs['options'])
        self.assertFalse(any(word in str(call.args[0]).upper() for call in cursor.execute.call_args_list for word in ('INSERT ','UPDATE ','DELETE ','DROP ')))
    def test_invalid_identifiers_never_connect(self):
        connect=MagicMock()
        for document in ['10 OR 1=1','10/2','NF 10','1;DROP','１２３']:
            with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,document,connect=connect)
        for company in ['219;DROP','0','100000','']:
            with self.assertRaises(ValueError):find_fiscal_notes({},'pw',company,'10',connect=connect)
        connect.assert_not_called();self.assertEqual(invoice_number('00000'),'0');self.assertEqual(invoice_number(''),'')
    def test_company_mismatch_and_missing_company_do_not_query_notes(self):
        for matches in [[(219,'Empresa','outro CNPJ')],[]]:
            connect,connection,cursor=self.fixture();cursor.fetchall.side_effect=[matches]
            with self.assertRaises(ValueError):find_fiscal_notes(dict(host='server',dbname='db',user='user'),'pw',219,'10','12345678000190',connect)
            self.assertEqual(cursor.execute.call_count,2);connection.close.assert_called_once()
    def test_readonly_required_and_password_scrubbed(self):
        connect,connection,cursor=self.fixture();cursor.fetchone.return_value=('off',)
        with self.assertRaises(ValueError):find_fiscal_notes({},'secret',219,'10',connect=connect)
        self.assertEqual(cursor.execute.call_count,1);connection.close.assert_called_once()
        with self.assertRaises(ValueError) as caught:find_fiscal_notes({},'secret',219,'10',connect=MagicMock(side_effect=ValueError('falhou secret')))
        self.assertNotIn('secret',str(caught.exception))
    def test_blank_number_validates_connection_without_unbounded_query(self):
        connect,connection,cursor=self.fixture();cursor.fetchall.side_effect=[[(219,'Empresa','')],fiscal_catalog(),[]]
        result=find_fiscal_notes({},'pw',219,'',connect=connect)
        self.assertEqual(result['notes'],[]);self.assertEqual(cursor.execute.call_args.args[1],[219,0]);self.assertIn('FALSE',str(cursor.execute.call_args.args[0]))
    def test_truncation_is_visible_and_cancelled_preserved(self):
        connect,connection,cursor=self.fixture();original=cursor.fetchall.side_effect
        rows=list(original);note=rows[2][0];cancelled=note[:17]+('S','02')+note[19:-1]+(101,);cursor.fetchall.side_effect=[rows[0],rows[1],[cancelled]*101]
        result=find_fiscal_notes({},'pw',219,'10',connect=connect)
        self.assertTrue(result['truncated']);self.assertEqual(len(result['notes']),100);self.assertEqual(result['notes'][0]['cancelled'],'S');self.assertEqual(result['notes'][0]['status'],'02')
    def test_incoming_cross_source_records_are_not_collapsed(self):
        connect,connection,cursor=self.fixture();company,catalog,rows=list(cursor.fetchall.side_effect);iss=rows[0][:-1]+(2,);nf=iss[:21]+('Notas Fiscais e Produtos · Entrada','wfiscal.m00219','E',None,'F:10',2)
        cursor.fetchall.side_effect=[company,catalog,[iss,nf]];result=find_fiscal_notes({},'pw',219,'10',connect=connect)
        self.assertEqual(len(result['notes']),2);self.assertEqual(len({n['record_key'] for n in result['notes']}),2);self.assertEqual(result['total_count'],2)
    def test_all_note_search_modes_include_outgoing_sources_by_default(self):
        for query in ({'document':'10'},{'document':'10','document_prefix':True},{'supplier_name':'Fornecedor'}):
            connect,connection,cursor=self.name_fixture() if 'supplier_name' in query else self.fixture()
            result=find_fiscal_notes({},'pw',219,connect=connect,**query)
            catalog_names=cursor.execute.call_args_list[2].args[1][1]
            self.assertEqual(catalog_names,['isstomador','m00219','is00219','cl00219','fornec'])
            for call in cursor.execute.call_args_list[3:]:
                statement=str(call.args[0])
                self.assertIn("n.sttipo IN ('E','S')",statement)
                self.assertIn('cl00219',statement)
                self.assertIn('is00219',statement)
            self.assertEqual([s['table'] for s in result['sources']],['wfiscal.isstomador','wfiscal.m00219','wfiscal.is00219'])
            self.assertEqual(result['warnings'],[])
    def test_pagination_and_missing_source_are_explicit(self):
        connect,connection,cursor=self.fixture();company,catalog,rows=list(cursor.fetchall.side_effect);catalog=[r for r in catalog if not r[0].startswith(('m00','is00'))];cursor.fetchall.side_effect=[company,catalog,rows]
        result=find_fiscal_notes({},'pw',219,'10',connect=connect,offset=100);self.assertEqual(result['offset'],100);self.assertEqual(cursor.execute.call_args.args[1][-1],100);self.assertEqual(len(result['unavailable_sources']),2)
        with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,'10',connect=connect,offset=-1)
    def test_changed_source_layout_does_not_return_partial_results(self):
        connect,connection,cursor=self.fixture();company,catalog,rows=list(cursor.fetchall.side_effect);catalog=[r for r in catalog if r!=('m00219','cdnota')];cursor.fetchall.side_effect=[company,catalog]
        with self.assertRaisesRegex(ValueError,'leiaute'):find_fiscal_notes({},'pw',219,'10',connect=connect)
        connection.commit.assert_not_called();connection.close.assert_called_once()

    def test_explicit_incoming_filter_excludes_outgoing_and_client_tables(self):
        connect,connection,cursor=self.fixture()
        result=find_fiscal_notes({},'pw',219,'10',connect=connect,direction='incoming')
        statement=str(cursor.execute.call_args.args[0])
        self.assertIn("n.sttipo='E'",statement)
        self.assertNotIn('cl00219',statement);self.assertNotIn('is00219',statement)
        self.assertEqual(len(result['sources']),2)

    def test_explicit_outgoing_filter_uses_client_and_excludes_iss_tomador(self):
        connect,connection,cursor=self.fixture();company,catalog,rows=list(cursor.fetchall.side_effect)
        cursor.fetchall.side_effect=[company,catalog,[]]
        result=find_fiscal_notes({},'pw',219,'10',connect=connect,direction='outgoing')
        statement=str(cursor.execute.call_args.args[0])
        self.assertIn("n.sttipo='S'",statement);self.assertIn('cl00219',statement)
        self.assertNotIn('isstomador',statement)
        self.assertEqual(cursor.execute.call_args.args[1],['10','10',0])
        self.assertEqual([s['table'] for s in result['sources']],['wfiscal.m00219','wfiscal.is00219'])

    def test_invalid_direction_never_connects(self):
        connect=MagicMock()
        with self.assertRaises(ValueError):find_fiscal_notes({},'pw',219,'10',connect=connect,direction='invalid')
        connect.assert_not_called()

class FiscalUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):history_fixture.HistorySuggestionTests.setUpClass()
    def setUp(self):
        self.case=history_fixture.HistorySuggestionTests();self.case.setUp();self.window=MainWindow(self.case.s);self.dialog=EntryDialog(self.window);self.lookup=self.dialog.fiscal_lookup
        self.window.fiscal_session=dict(settings=dict(host='server',dbname='db',user='me'),password='test-only')
    def tearDown(self):
        self.dialog.close();self.window.close();self.case.tearDown()
    def test_connection_password_is_session_only(self):
        dialog=FiscalConnectionDialog(self.dialog);dialog.password.setText('test-only');dialog.connect()
        self.assertEqual(dialog.password.text(),'');self.assertEqual(dialog.session['password'],'test-only');self.assertFalse(dialog.profile.exists());dialog.session=None;dialog.close()
    def test_name_search_prefills_supplier_and_only_applies_selected_number(self):
        self.dialog.inputs['supplier_name'].setText('Fornecedor Exemplo');self.dialog.inputs['document'].setText('123');self.lookup.timer.stop()
        dialog=FiscalNameDialog(self.lookup);self.assertEqual(dialog.name.text(),'Fornecedor Exemplo');before={k:w.text() for k,w in self.dialog.inputs.items()}
        dialog.result={'notes':[]};dialog.request_key=dialog.key()
        with patch.object(self.lookup,'show_results',return_value=None):dialog.show_results()
        self.assertEqual(before,{k:w.text() for k,w in self.dialog.inputs.items()})
        with patch.object(self.lookup,'show_results',return_value='456'):dialog.show_results()
        self.assertEqual(self.dialog.inputs['document'].text(),'456')
        # Complemento automático segue a alteração normal do documento; demais campos intactos.
        self.assertEqual(self.dialog.inputs['supplier_name'].text(),before['supplier_name']);self.assertEqual(self.dialog.inputs['amount'].text(),before['amount']);self.assertEqual(self.dialog.inputs['debit'].text(),before['debit'])
    def test_name_dialog_ignores_old_responses_after_edit_or_close(self):
        dialog=FiscalNameDialog(self.lookup);dialog.name.setText('Fornecedor Exemplo');dialog.request_key=dialog.key();dialog.name.setText('Outro fornecedor')
        dialog.succeeded(dict(notes=[{}],truncated=False));self.assertIsNone(dialog.result)
        dialog.request_key=dialog.key();dialog.reject();dialog.succeeded(dict(notes=[{}],truncated=False));self.assertIsNone(dialog.result)
    def test_selecting_a_fiscal_number_requires_confirmation_to_replace(self):
        connect,connection,cursor=FiscalProviderTests().name_fixture()
        result=find_fiscal_notes({},'pw',219,connect=connect,supplier_name='Fornecedor');self.dialog.inputs['document'].setText('123');self.lookup.timer.stop()
        for answer,expected in ((QMessageBox.No,None),(QMessageBox.Yes,'000010')):
            def choose():
                popup=QApplication.activeModalWidget();next(b for b in popup.findChildren(QPushButton) if b.text()=='Usar número selecionado').click()
                if answer==QMessageBox.No:popup.reject()
            QTimer.singleShot(0,choose)
            with patch('aden.fiscal_ui.QMessageBox.question',return_value=answer):chosen=self.lookup.show_results(result,allow_use=True)
            self.assertEqual(chosen,expected);self.assertEqual(self.dialog.inputs['document'].text(),expected or '123')
            if expected:self.assertIsNotNone(self.dialog.fiscal_installments.note)
    def test_stale_query_and_closed_dialog_do_not_update_result(self):
        self.dialog.inputs['document'].setText('10');self.lookup.timer.stop()
        with patch('aden.fiscal_ui.start_query'):
            self.lookup.search();old_worker=self.lookup.worker
            self.assertEqual(old_worker.document,'10');self.dialog.inputs['document'].setText('11');self.lookup.timer.stop();self.lookup.search();self.assertTrue(self.lookup.pending)
            self.lookup.succeeded(dict(document='10',notes=[{}]));self.assertIsNone(self.lookup.result)
            self.lookup.finished();self.lookup.timer.stop();self.lookup.search();self.assertEqual(self.lookup.worker.document,'11');self.lookup.worker.deleteLater();old_worker.deleteLater();self.lookup.worker=None
        self.lookup.request_key=self.lookup.key();before={k:w.text() for k,w in self.dialog.inputs.items()}
        result=dict(document='11',company_code='219',notes=[dict(number='11',amount_cents=10000)],truncated=False)
        self.lookup.succeeded(result);self.assertIs(self.lookup.result,result);self.assertEqual(before,{k:w.text() for k,w in self.dialog.inputs.items()})
        self.lookup.stop();self.lookup.succeeded(dict(document='11',notes=[]));self.assertIsNone(self.lookup.result)
    def test_unique_number_result_compares_boleto_without_creating_contract(self):
        connect,connection,cursor=FiscalProviderTests().fixture();result=find_fiscal_notes({},'pw',219,'10',connect=connect);result['notes']=result['notes'][:1];result['total_count']=1
        self.dialog.inputs['document'].setText('10');self.dialog.inputs['amount'].setText('5.942,50');self.lookup.timer.stop();self.lookup.request_key=self.lookup.key();self.lookup.succeeded(result)
        self.assertTrue(self.dialog.fiscal_installments.button.isEnabled());self.assertIn('4 vezes',self.dialog.fiscal_installments.status.text());self.assertEqual(self.case.s.installments(self.case.c,self.case.p),[])
    def test_no_binding_or_invalid_document_does_not_start_worker(self):
        self.dialog.inputs['document'].setText('08/2026');self.lookup.timer.stop()
        with patch('aden.fiscal_ui.start_query') as start:
            self.lookup.search();start.assert_not_called()
        self.assertIn('somente',self.lookup.status.text())
        self.dialog.inputs['document'].setText('10');self.lookup.timer.stop()
        from aden.models import Company
        with self.case.db.Session.begin() as session:session.get(Company,self.case.c).external_code=''
        with patch('aden.fiscal_ui.start_query') as start:self.lookup.search();start.assert_not_called()
        self.assertIn('sem vínculo',self.lookup.status.text())

    def test_background_query_keeps_ui_responsive_and_finishes_cleanly(self):
        from threading import Event
        release=Event();ticks=[]
        def query(*args):
            release.wait(2)
            return dict(company_code='219',company_name='Teste',document='10',notes=[],truncated=False,read_only=True)
        self.dialog.inputs['document'].setText('10');self.lookup.timer.stop();loop=QEventLoop()
        with patch('aden.fiscal_ui.find_fiscal_notes',side_effect=query):
            self.lookup.search();worker=self.lookup.worker;worker.finished.connect(loop.quit)
            QTimer.singleShot(20,lambda:(ticks.append('interface livre'),release.set()))
            safety=QTimer();safety.setSingleShot(True);safety.timeout.connect(loop.quit);safety.start(5000);loop.exec();safety.stop();worker.wait()
        QApplication.processEvents();self.assertEqual(ticks,['interface livre']);self.assertIsNone(self.lookup.worker);self.assertEqual(self.lookup.result['document'],'10');self.assertIn('não encontrado',self.lookup.status.text());self.assertEqual(self.dialog.inputs['supplier_name'].text(),'')
    def test_name_search_real_qt_worker_does_not_collide_with_dialog_finished_signal(self):
        dialog=FiscalNameDialog(self.lookup);dialog.name.setText('PODIUM COMERCIAL DE PRODUTOS');loop=QEventLoop();closed=[];dialog.finished.connect(closed.append)
        payload=dict(document='',supplier_query=dialog.name.text(),company_code='219',company_name='Teste',notes=[],truncated=False,read_only=True)
        with patch('aden.fiscal_ui.find_fiscal_notes',return_value=payload) as query,patch.object(dialog,'show_results'):
            dialog.search();worker=dialog.worker;worker.finished.connect(loop.quit);safety=QTimer();safety.setSingleShot(True);safety.timeout.connect(loop.quit);safety.start(5000);loop.exec();safety.stop();worker.wait();QApplication.processEvents()
        self.assertIsNone(dialog.worker);self.assertTrue(dialog.search_button.isEnabled());self.assertEqual(dialog.result,payload);self.assertEqual(query.call_args.kwargs['supplier_name'],'PODIUM COMERCIAL DE PRODUTOS');dialog.reject();self.assertEqual(closed,[0])
    def test_result_origin_column_and_next_page_use_real_qt_worker(self):
        connect,connection,cursor=FiscalProviderTests().fixture();base=find_fiscal_notes({},'pw',219,'10',connect=connect)
        note=base['notes'][0];first=dict(base,notes=[dict(note,id=str(i)) for i in range(100)],total_count=101,has_more=True,truncated=True)
        last=dict(base,notes=[dict(note,id='last',number='999',source='Notas Fiscais e Produtos · Entrada')],offset=100,total_count=101,has_more=False,truncated=False)
        observed=[]
        def inspect():
            popup=QApplication.activeModalWidget();grid=popup.findChild(QTableWidget,'fiscalNotesTable');observed.append((grid.columnCount(),grid.horizontalHeaderItem(6).text(),grid.item(0,0).text(),grid.item(0,6).text(),popup.findChild(QPushButton,'fiscalPreviousPage').isEnabled(),popup.findChild(QPushButton,'fiscalNextPage').isEnabled()));popup.reject()
        def advance():
            popup=QApplication.activeModalWidget();popup.findChild(QPushButton,'fiscalNextPage').click();QTimer.singleShot(100,inspect)
        with patch('aden.fiscal_ui.find_fiscal_notes',return_value=last) as query:
            QTimer.singleShot(0,advance);self.lookup.show_results(first)
        self.assertEqual(observed,[(7,'Origem','999','Notas Fiscais e Produtos · Entrada',True,False)]);self.assertEqual(query.call_args.kwargs['offset'],100)

if __name__=='__main__':unittest.main()
