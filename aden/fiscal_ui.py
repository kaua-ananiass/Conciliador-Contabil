"""Pesquisa fiscal em segundo plano; credenciais apenas na sessão do aplicativo."""
import json
from PySide6.QtCore import QObject,QThread,Signal,QTimer,Qt
from PySide6.QtWidgets import QApplication,QDialog,QVBoxLayout,QFormLayout,QHBoxLayout,QLineEdit,QComboBox,QLabel,QPushButton,QDialogButtonBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QTextEdit,QMessageBox
from .fiscal import find_fiscal_notes,invoice_number,supplier_terms
from .domain import br_money
from .alterdata import save_profile

_workers=set()
_shutdown_connected=False

def wait_for_queries():
    # PostgreSQL limita cada consulta a 15s; mantém os QThreads vivos ao fechar a janela.
    for worker in tuple(_workers):worker.wait()

class FiscalQuery(QThread):
    succeeded=Signal(object)
    failed=Signal(str)
    def __init__(self,session,company,document,supplier_name=None,offset=0):
        super().__init__();self.settings=dict(session['settings']);self.password=session['password'];self.company=company;self.document=document;self.supplier_name=supplier_name;self.offset=offset
    def run(self):
        try:
            options={'supplier_name':self.supplier_name} if self.supplier_name is not None else {}
            if self.offset:options['offset']=self.offset
            self.succeeded.emit(find_fiscal_notes(self.settings,self.password,self.company.external_code,self.document,self.company.tax_id,**options))
        except Exception as error:self.failed.emit(str(error))
        finally:self.password=''

def start_query(worker):
    global _shutdown_connected
    if not _shutdown_connected:
        QApplication.instance().aboutToQuit.connect(wait_for_queries);_shutdown_connected=True
    _workers.add(worker)
    def release():_workers.discard(worker);worker.deleteLater()
    worker.finished.connect(release);worker.start()

class FiscalConnectionDialog(QDialog):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.session=None;self.setWindowTitle('Conectar fiscal do Alterdata');self.resize(560,430)
        v=QVBoxLayout(self);title=QLabel('Consultar notas do fiscal');title.setObjectName('Title');v.addWidget(title)
        hint=QLabel('Busca somente na empresa atual. A senha fica na memória até fechar o Aden. Nenhum dado será gravado no Alterdata.');hint.setWordWrap(True);v.addWidget(hint)
        settings=dict(host='127.0.0.1',port=5432,dbname='ALTERDATA_PACK',user='conciliador_leitura',sslmode='prefer')
        self.profile=owner.service.db.directory/'fiscal_conexao.json'
        source=self.profile if self.profile.exists() else owner.service.db.directory/'alterdata_conexao.json'
        try:settings.update(json.loads(source.read_text(encoding='utf-8')))
        except (ValueError,OSError):pass
        form=QFormLayout();self.fields={}
        for key,caption in [('host','Servidor'),('port','Porta'),('dbname','Banco'),('user','Usuário')]:
            field=QLineEdit(str(settings[key]));self.fields[key]=field;form.addRow(caption,field)
        self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password);form.addRow('Senha',self.password)
        self.ssl=QComboBox();self.ssl.addItems(['prefer','require','verify-full','disable']);self.ssl.setCurrentText(settings.get('sslmode','prefer'));form.addRow('SSL',self.ssl);v.addLayout(form)
        self.error=QLabel('');self.error.setWordWrap(True);self.error.setTextFormat(Qt.PlainText);v.addWidget(self.error)
        box=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);box.button(QDialogButtonBox.Ok).setText('Conectar e consultar');box.accepted.connect(self.connect);box.rejected.connect(self.reject);v.addWidget(box)
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
    def connect(self):
        try:
            settings={k:w.text().strip() for k,w in self.fields.items()};settings['port']=int(settings['port']);settings['sslmode']=self.ssl.currentText()
            if not 1<=settings['port']<=65535 or any(not settings[k] for k in ('host','dbname','user')):raise ValueError('Preencha servidor, banco, usuário e uma porta válida.')
            if not self.password.text():raise ValueError('Informe a senha de conexão.')
            self.session=dict(settings=settings,password=self.password.text());self.accept()
        except (ValueError,OSError) as error:self.error.setText(str(error))
    def done(self,result):self.password.clear();super().done(result)

class FiscalLookup(QObject):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.window=owner.window;self.worker=None;self.pending=False;self.closed=False;self.result=None;self.request_key=None;self.popup_requested=False
        self.status=QLabel('Fiscal: conecte para pesquisar notas desta empresa.');self.status.setWordWrap(True);self.status.setObjectName('Muted');self.status.setTextFormat(Qt.PlainText)
        self.button=QPushButton('Fiscal');self.button.setToolTip('Consulta por número nas duas áreas fiscais, dentro da empresa atual.');self.button.clicked.connect(self.open)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(550);self.timer.timeout.connect(self.search)
        owner.inputs['document'].textChanged.connect(self.changed)
    def company(self):return next((c for c in self.owner.service.companies() if c.id==self.owner.company),None)
    def key(self):
        company=self.company();session=getattr(self.window,'fiscal_session',None)
        return (self.owner.inputs['document'].text().strip(),str(company.external_code) if company else '',str(company.tax_id) if company else '',id(session))
    def changed(self,*args):
        self.result=None;self.popup_requested=False;self.pending=False
        if self.closed:return
        session=getattr(self.window,'fiscal_session',None)
        if not session:self.status.setText('Fiscal: conecte para pesquisar notas desta empresa.');return
        self.status.setText('Fiscal: aguardando o número da nota…');self.timer.start()
    def stop(self):
        self.closed=True;self.pending=False;self.result=None;self.timer.stop()
    def open(self):
        if self.closed:return
        if self.result and self.request_key==self.key():self.show_results();return
        if not self.ensure_connection():return
        self.popup_requested=True;self.timer.stop();self.search()
    def ensure_connection(self):
        company=self.company()
        if not company or not company.external_code:self.status.setText('Fiscal: vincule a empresa ao Alterdata em Configurações → Plano de contas.');return False
        if not getattr(self.window,'fiscal_session',None):
            dialog=FiscalConnectionDialog(self.owner)
            if not dialog.exec():return False
            self.window.fiscal_session=dialog.session;dialog.session=None
        return True
    def open_name(self):
        if self.closed or not self.ensure_connection():return
        FiscalNameDialog(self).exec()
    def search(self):
        if self.closed:return
        session=getattr(self.window,'fiscal_session',None)
        if not session:return
        company=self.company()
        if not company or not company.external_code:self.status.setText('Fiscal: empresa sem vínculo no Alterdata.');return
        raw=self.owner.inputs['document'].text().strip()
        try:invoice_number(raw)
        except ValueError as error:self.status.setText('Fiscal: '+str(error));return
        if self.worker:self.pending=True;return
        self.result=None;self.pending=False;self.request_key=self.key();self.status.setText('Fiscal: consultando as fontes da empresa '+str(company.external_code)+'…')
        self.worker=FiscalQuery(session,company,raw);self.worker.succeeded.connect(self.succeeded);self.worker.failed.connect(self.failed);self.worker.finished.connect(self.finished);start_query(self.worker)
    def current(self):return not self.closed and self.request_key==self.key()
    def succeeded(self,result):
        if not self.current():return
        self.result=result
        session=getattr(self.window,'fiscal_session',None)
        if session:
            try:save_profile(self.owner.service.db.directory/'fiscal_conexao.json',session['settings'])
            except OSError:pass
        count=len(result['notes'])
        if result.get('document') and count==1 and not result.get('has_more',False) and hasattr(self.owner,'fiscal_installments'):
            note=result['notes'][0]
            self.owner.fiscal_installments.set_note(dict(note,fiscal_company_code=result['company_code']))
        if not result['document']:self.status.setText('Fiscal conectado: digite o número da nota para consultar as duas áreas.')
        elif count:self.status.setText(f"Fiscal: {result.get('total_count',count)} registro(s) encontrado(s). Clique em Fiscal para conferir a origem.")
        else:self.status.setText('Fiscal: número não encontrado nas fontes disponíveis desta empresa.')
        if self.popup_requested and result['document']:
            self.popup_requested=False;QTimer.singleShot(0,self.show_results)
    def failed(self,error):
        if not self.current():return
        self.result=None;self.popup_requested=False;self.status.setText('Fiscal: '+error+' Use Fiscal para tentar novamente ou reconectar.')
        # Não conserva uma credencial que falhou; o próximo clique permite corrigi-la.
        self.window.fiscal_session=None
    def finished(self):
        self.worker=None
        if not self.closed and self.pending:self.pending=False;self.timer.start(0)
    def show_results(self,result=None,parent=None,allow_use=True):
        if result is None:
            if not self.result or not self.current():return
            result=self.result
        chosen=[];chosen_notes=[];state={'result':result,'worker':None,'alive':True};d=QDialog(parent or self.owner);d.setWindowTitle('Notas no fiscal · Todas as fontes');d.resize(1240,700);v=QVBoxLayout(d)
        query='Fornecedor: '+result['supplier_query'] if result.get('supplier_query') else 'Nota '+result['document']
        heading=QLabel(f"{query} · Empresa {result['company_code']} — {result['company_name']}");heading.setTextFormat(Qt.PlainText);heading.setWordWrap(True);heading.setObjectName('Subtitle');v.addWidget(heading)
        hint=QLabel('Notas de entrada, saída e ISS, em todas as datas. Confira fornecedor/cliente, CPF/CNPJ, série, situação e origem antes de usar. Nomes semelhantes não confirmam identidade.');hint.setWordWrap(True);v.addWidget(hint)
        warnings=QLabel('\n'.join(result.get('warnings',[])+result.get('unavailable_sources',[])));warnings.setWordWrap(True);warnings.setTextFormat(Qt.PlainText);warnings.setVisible(bool(warnings.text()));v.addWidget(warnings)
        navigation=QHBoxLayout();previous=QPushButton('← Anterior');previous.setObjectName('fiscalPreviousPage');next_page=QPushButton('Próxima →');next_page.setObjectName('fiscalNextPage');page_info=QLabel();page_info.setTextFormat(Qt.PlainText);navigation.addWidget(previous);navigation.addWidget(page_info,1);navigation.addWidget(next_page);v.addLayout(navigation)
        grid=QTableWidget(0,7);grid.setObjectName('fiscalNotesTable');grid.setHorizontalHeaderLabels(['Número','Série','Referência','Fornecedor / cliente','Valor documento','Situação na fonte','Origem']);grid.setSelectionBehavior(QAbstractItemView.SelectRows);grid.setSelectionMode(QAbstractItemView.SingleSelection);grid.setEditTriggers(QAbstractItemView.NoEditTriggers);grid.verticalHeader().hide();grid.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        for column,width in ((0,90),(1,60),(2,100),(4,125),(5,150),(6,275)):grid.setColumnWidth(column,width)
        day=lambda value:value.strftime('%d/%m/%Y') if value else 'Não informada'
        def situation(note):return 'Cancelada: '+(note['cancelled'] or 'não informado')+' · Cód.: '+(note['status'] or 'não informado')
        v.addWidget(grid,1);detail=QTextEdit();detail.setReadOnly(True);v.addWidget(detail,1)
        def selected():
            current=state['result'];index=grid.currentRow()
            if not 0<=index<len(current['notes']):detail.setPlainText('Nenhum registro correspondente nas fontes disponíveis desta empresa. Confira os avisos acima caso alguma fonte não esteja disponível.');return
            n=current['notes'][index];value=lambda key:br_money(n[key]) if n[key] is not None else 'Não informado'
            interval=' a '+n['number_end']+' (intervalo consolidado; não representa uma nota individual)' if n.get('number_range') else ''
            detail.setPlainText(f"{n['supplier']}\nCPF/CNPJ: {n['supplier_tax_id']} · Código fiscal: {n['supplier_code']}\nNúmero: {n['number']}{interval} · Série: {n['series']} · Registro: {n['id']}\nReferência: {day(n['reference_date'])} · Emissão: {day(n['issue_date'])}\nPagamento registrado no fiscal: {day(n['payment_date'])}\nDocumento: {value('amount_cents')} · Líquido informado: {value('net_cents')}\nRetenções: ISS {value('iss_cents')} · PIS {value('pis_cents')} · COFINS {value('cofins_cents')} · CSLL {value('csll_cents')} · IRRF {value('irrf_cents')} · INSS {value('inss_cents')}\n{situation(n)}\nOrigem: {n.get('source',current['source'])} · Tipo na fonte: {n.get('source_type','Não informado')}\n\nDescrição:\n{n['description']}\n\nObservações:\n{n['observation']}")
        grid.itemSelectionChanged.connect(selected)
        footer=QHBoxLayout();reconnect=QPushButton('Desconectar fiscal');close=QPushButton('Fechar')
        def disconnect():
            self.window.fiscal_session=None;self.result=None;self.changed();d.accept()
        reconnect.clicked.connect(disconnect);close.clicked.connect(d.accept);footer.addWidget(reconnect);footer.addStretch();footer.addWidget(close);v.addLayout(footer)
        use=None
        if allow_use:
            use=QPushButton('Usar número selecionado');footer.addWidget(use)
            def choose():
                current=state['result'];index=grid.currentRow()
                if not 0<=index<len(current['notes']):return
                note=current['notes'][index]
                if note.get('number_range'):QMessageBox.warning(d,'Registro consolidado','Este registro representa um intervalo de notas. Informe o número individual manualmente, após conferir no fiscal.');return
                number=note['number'].strip()
                try:invoice_number(number)
                except ValueError as error:QMessageBox.warning(d,'Número da nota',str(error));return
                if not number:return
                current_document=self.owner.inputs['document'].text().strip()
                if current_document and current_document!=number and QMessageBox.question(d,'Substituir documento',f'Substituir o documento {current_document} pelo número {number}?')!=QMessageBox.Yes:return
                chosen.append(number);chosen_notes.append(dict(note,fiscal_company_code=current['company_code']));d.accept()
            use.clicked.connect(choose)
        def controls():
            current=state['result'];busy=state['worker'] is not None;offset=current.get('offset',0)
            previous.setEnabled(not busy and offset>0);next_page.setEnabled(not busy and current.get('has_more',False));reconnect.setEnabled(not busy)
            if use:use.setEnabled(not busy and bool(current['notes']))
        def render(current):
            state['result']=current;grid.blockSignals(True);grid.setRowCount(len(current['notes']))
            for row,note in enumerate(current['notes']):
                number=note['number']+(' a '+note['number_end'] if note.get('number_range') else '')
                values=(number,note['series'],day(note['reference_date']),note['supplier'],br_money(note['amount_cents']),situation(note),note.get('source',current['source']))
                for col,value in enumerate(values):item=QTableWidgetItem(value);item.setToolTip(value);grid.setItem(row,col,item)
            grid.blockSignals(False)
            if current['notes']:grid.selectRow(0)
            offset=current.get('offset',0);count=len(current['notes']);total=current.get('total_count',count);page_info.setText(f'{offset+1 if count else 0}–{offset+count} de {total} registros · 100 por página');selected();controls()
        initial_company=self.company();identity=(str(initial_company.external_code),str(initial_company.tax_id),id(getattr(self.window,'fiscal_session',None)))
        def page_current():
            if not state['alive'] or self.closed:return False
            company=self.company()
            return state['alive'] and company and identity==(str(company.external_code),str(company.tax_id),id(getattr(self.window,'fiscal_session',None)))
        def load_page(offset):
            if state['worker'] or not page_current():return
            session=getattr(self.window,'fiscal_session',None)
            if not session:return
            worker=FiscalQuery(session,self.company(),result.get('document',''),result.get('supplier_query') or None,offset);state['worker']=worker;controls();page_info.setText('Carregando página…')
            def loaded(payload):
                if page_current():render(payload)
            def failed(error):
                if page_current():page_info.setText('Não foi possível carregar a página: '+error)
            def finished():
                state['worker']=None
                if state['alive']:controls()
            worker.succeeded.connect(loaded);worker.failed.connect(failed);worker.finished.connect(finished);start_query(worker)
        previous.clicked.connect(lambda:load_page(max(0,state['result'].get('offset',0)-100)));next_page.clicked.connect(lambda:load_page(state['result'].get('offset',0)+100))
        d.finished.connect(lambda *_:state.update(alive=False));render(result)
        for b in d.findChildren(QPushButton):b.setAutoDefault(False)
        d.exec()
        if chosen:
            self.owner.inputs['document'].setText(chosen[0])
            if hasattr(self.owner,'fiscal_installments'):self.owner.fiscal_installments.set_note(chosen_notes[0])
        return chosen[0] if chosen else None

class FiscalNameDialog(QDialog):
    def __init__(self,lookup):
        super().__init__(lookup.owner);self.lookup=lookup;self.closed=False;self.worker=None;self.result=None;self.request_key=None;self.setWindowTitle('Pesquisar notas por fornecedor');self.resize(660,270)
        v=QVBoxLayout(self);title=QLabel('Notas por nome do fornecedor');title.setObjectName('Title');v.addWidget(title)
        company=lookup.company();hint=QLabel(f'Todas as fontes fiscais · Empresa {company.external_code} — {company.name}. Digite parte do nome do fornecedor ou cliente. A busca considera abreviações e pequenas diferenças. Confira o participante encontrado.');hint.setTextFormat(Qt.PlainText);hint.setWordWrap(True);v.addWidget(hint)
        row=QHBoxLayout();self.name=QLineEdit(lookup.owner.inputs['supplier_name'].text());self.name.setPlaceholderText('Ex.: Renovadora Pneus Futura');self.name.setMaxLength(150);row.addWidget(self.name,1);self.search_button=QPushButton('Pesquisar');row.addWidget(self.search_button);v.addLayout(row)
        self.status=QLabel('Informe pelo menos 3 caracteres e clique em Pesquisar.');self.status.setTextFormat(Qt.PlainText);self.status.setWordWrap(True);v.addWidget(self.status)
        footer=QHBoxLayout();self.view=QPushButton('Ver notas encontradas');self.view.setEnabled(False);footer.addWidget(self.view);footer.addStretch();close=QPushButton('Fechar');footer.addWidget(close);v.addLayout(footer)
        self.search_button.clicked.connect(self.search);self.name.returnPressed.connect(self.search);self.name.textChanged.connect(self.changed);self.view.clicked.connect(self.show_results);close.clicked.connect(self.reject)
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
    def key(self):
        company=self.lookup.company()
        return (self.name.text().strip(),str(company.external_code) if company else '',str(company.tax_id) if company else '',id(getattr(self.lookup.window,'fiscal_session',None)))
    def changed(self):
        self.result=None;self.view.setEnabled(False);self.status.setText('Nome alterado. Clique em Pesquisar para atualizar as notas.')
    def search(self):
        if self.closed or self.worker:return
        try:supplier_terms(self.name.text())
        except ValueError as error:self.status.setText(str(error));return
        company=self.lookup.company();session=getattr(self.lookup.window,'fiscal_session',None)
        if not company or not company.external_code or not session:self.status.setText('Reconecte o fiscal pelo formulário do lançamento.');return
        self.request_key=self.key();self.result=None;self.view.setEnabled(False);self.search_button.setEnabled(False);self.status.setText('Pesquisando notas por fornecedor…')
        self.worker=FiscalQuery(session,company,'',self.name.text().strip());self.worker.succeeded.connect(self.succeeded);self.worker.failed.connect(self.failed);self.worker.finished.connect(self.query_finished);start_query(self.worker)
    def succeeded(self,result):
        if self.closed or self.request_key!=self.key():return
        self.result=result;self.view.setEnabled(True);count=len(result['notes']);self.status.setText(f"{result.get('total_count',count)} registro(s) encontrado(s). Confira participante, CPF/CNPJ e origem antes de usar." if count else 'Nenhum registro encontrado para nomes semelhantes nas fontes fiscais disponíveis desta empresa.')
        session=getattr(self.lookup.window,'fiscal_session',None)
        if session:
            try:save_profile(self.lookup.owner.service.db.directory/'fiscal_conexao.json',session['settings'])
            except OSError:pass
        QTimer.singleShot(0,self.show_results)
    def failed(self,error):
        if self.closed or self.request_key!=self.key():return
        self.status.setText('Não foi possível consultar: '+error+' Feche esta janela e reconecte o fiscal.');self.lookup.window.fiscal_session=None
    def query_finished(self):
        self.worker=None
        if not self.closed:self.search_button.setEnabled(True)
    def show_results(self):
        if self.closed or not self.result or self.request_key!=self.key():return
        number=self.lookup.show_results(self.result,self,True)
        if number and not self.closed:
            self.lookup.owner.inputs['document'].setText(number);self.accept()
    def done(self,result):self.closed=True;super().done(result)
