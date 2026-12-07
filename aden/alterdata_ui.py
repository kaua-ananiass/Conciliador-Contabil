import json
from datetime import date
from PySide6.QtCore import QThread,Signal
from PySide6.QtWidgets import QDialog,QVBoxLayout,QFormLayout,QLineEdit,QComboBox,QPushButton,QLabel,QTextEdit,QFileDialog,QMessageBox
from .alterdata import diagnose,save_profile,read_company_plan,read_company_history
from .inputs import DateInput

class Probe(QThread):
    succeeded=Signal(object)
    failed=Signal(str)
    def __init__(self,settings,password,parent,company_code=None,history_period=None):super().__init__(parent);self.settings=settings;self.password=password;self.company_code=company_code;self.history_period=history_period
    def run(self):
        try:self.succeeded.emit(read_company_history(self.settings,self.password,self.company_code,*self.history_period) if self.history_period else read_company_plan(self.settings,self.password,self.company_code) if self.company_code else diagnose(self.settings,self.password))
        except Exception as error:self.failed.emit(str(error))
        finally:self.password=''

class HistoryImport(QThread):
    succeeded=Signal(int)
    failed=Signal(str)
    def __init__(self,service,company,plan,bundle,parent):super().__init__(parent);self.service=service;self.company=company;self.plan=plan;self.bundle=bundle
    def run(self):
        try:self.succeeded.emit(self.service.sync_alterdata_history(self.company,self.plan,self.bundle))
        except Exception as error:self.failed.emit(str(error))
        finally:self.bundle=None

class AlterdataDialog(QDialog):
    def __init__(self,parent,history=False):
        super().__init__(parent);self.owner=parent;self.setWindowTitle('Alterdata • Contas e históricos');self.resize(850,730);self.profile=parent.service.db.directory/'alterdata_conexao.json';self.worker=None;self.report=None;self.bundle=None
        settings={'host':'127.0.0.1','port':5432,'dbname':'ALTERDATA_PACK','user':'conciliador_leitura','sslmode':'prefer'}
        if self.profile.exists():
            try:settings.update(json.loads(self.profile.read_text(encoding='utf-8')))
            except (ValueError,OSError):pass
        v=QVBoxLayout(self);title=QLabel('Contas e históricos do Alterdata');title.setObjectName('Title');title.setWordWrap(True);v.addWidget(title)
        hint=QLabel('Importe o plano completo vinculado à empresa: chamada, classificação, descrição, tipo, centro de custo, origem e os demais dados cadastrais. O Alterdata é consultado em modo de leitura.');hint.setWordWrap(True);v.addWidget(hint)
        form=QFormLayout();self.fields={}
        for key,caption in [('host','Servidor / IP'),('port','Porta PostgreSQL'),('dbname','Banco'),('user','Usuário')]:
            w=QLineEdit(str(settings[key]));self.fields[key]=w;form.addRow(caption,w)
        self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password);self.password.setPlaceholderText('Somente nesta conexão; não será salva');form.addRow('Senha',self.password)
        self.ssl=QComboBox();self.ssl.addItems(['prefer','require','verify-full','disable']);self.ssl.setCurrentText(settings.get('sslmode','prefer'));form.addRow('SSL',self.ssl);v.addLayout(form)
        local=next((c for c in parent.service.companies() if c.id==parent.company),None);self.company_code=QLineEdit(local.external_code if local and local.external_code else '');self.company_code.setPlaceholderText('Código da empresa no Alterdata — ex.: 219');form.addRow('Empresa no Alterdata',self.company_code)
        self.mode=QComboBox();self.mode.addItems(['Plano de contas','Históricos para sugestões de débito e crédito']);self.mode.setCurrentIndex(1 if history else 0);form.addRow('O que consultar',self.mode)
        today=date.today();self.start_date=DateInput(f'01/01/{today.year-1}');self.end_date=DateInput(today.strftime('%d/%m/%Y'));form.addRow('Histórico a partir de',self.start_date);form.addRow('Histórico até',self.end_date)
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.test=QPushButton('Buscar dados da empresa');self.test.setObjectName('Primary');self.test.clicked.connect(self.start);v.addWidget(self.test)
        self.status=QLabel('Porta padrão do PostgreSQL: 5432. O diagnóstico precisa de um login autorizado neste servidor.');self.status.setWordWrap(True);v.addWidget(self.status)
        self.output=QTextEdit();self.output.setReadOnly(True);self.output.setPlaceholderText('O resultado mostrará a versão do servidor e as colunas do catálogo. Nenhuma tabela será escolhida por suposição.');v.addWidget(self.output,1)
        self.import_button=QPushButton('Importar este plano completo para o Aden');self.import_button.setEnabled(False);self.import_button.clicked.connect(self.import_plan);v.addWidget(self.import_button)
        self.export=QPushButton('Salvar diagnóstico sem senha…');self.export.setEnabled(False);self.export.clicked.connect(self.save);v.addWidget(self.export);self.update_mode()
    def update_mode(self,*args):
        historical=self.mode.currentIndex()==1
        self.start_date.setEnabled(historical);self.end_date.setEnabled(historical)
        self.test.setText('Consultar históricos da empresa' if historical else 'Buscar todas as contas da empresa')
        self.report=None;self.bundle=None;self.import_button.setEnabled(False)
        self.import_button.setText('Sincronizar históricos no Aden' if historical else 'Importar este plano completo para o Aden')
    def start(self):
        settings={k:w.text().strip() for k,w in self.fields.items()};settings['sslmode']=self.ssl.currentText()
        try:settings['port']=int(settings['port']);save_profile(self.profile,settings)
        except Exception as error:QMessageBox.warning(self,'Configuração',str(error));return
        if not self.company_code.text().isdigit():QMessageBox.warning(self,'Empresa','Informe o código da empresa no Alterdata.');return
        password=self.password.text();self.password.clear();self.report=None;self.bundle=None;self.import_button.setEnabled(False);self.export.setEnabled(False);self.test.setEnabled(False);self.status.setText('Consultando os dados da empresa em modo de leitura…');self.output.clear()
        self.worker=Probe(settings,password,self,self.company_code.text(),(self.start_date.text(),self.end_date.text()) if self.mode.currentIndex()==1 else None);self.worker.succeeded.connect(self.complete);self.worker.failed.connect(self.failure);self.mode.setEnabled(False);self.worker.finished.connect(lambda:(self.test.setEnabled(True),self.mode.setEnabled(True)));self.worker.start()
    def complete(self,result):
        if 'movements' in result:
            self.bundle=result;self.report={k:v for k,v in result.items() if k!='movements'};self.report['count']=len(result['movements']);self.export.setEnabled(True);self.import_button.setEnabled(True)
            self.status.setText(f"{len(result['movements'])} movimentos com histórico • {result['company_name']} • Leitura confirmada")
            lines=[result['company_name'],result['plan_name'],f"Período: {result['start_date']} a {result['end_date']}",'','Exemplos da fonte (nenhum lançamento será criado):']
            lines.extend(f"{m['payment_date']} | {'Débito' if m['side']=='debit' else 'Crédito'} {m['account_code']} | {m['history']}" for m in result['movements'][-40:]);self.output.setPlainText('\n'.join(lines));return
        if 'accounts' in result:
            self.bundle=result;self.report={k:v for k,v in result.items() if k!='accounts'};self.report['count']=len(result['accounts']);self.export.setEnabled(True);self.import_button.setEnabled(True)
            self.status.setText(f"{len(result['accounts'])} contas encontradas • Plano {result['external_plan']} • Leitura confirmada")
            lines=[result['company_name'],result['plan_name'],'','Chamada | Classificação | Descrição | Tipo | Centro de custo | Origem']
            lines.extend(' | '.join(str(a[k]) for k in ('code','classification','description','kind','cost_center','nature')) for a in result['accounts']);self.output.setPlainText('\n'.join(lines));return
        self.report=result;self.export.setEnabled(True);self.status.setText(f"Conectado • PostgreSQL {result['server_version']} • Transação somente leitura confirmada")
        lines=[f"Banco: {result['database']} • Usuário: {result['user']}",'','Estrutura encontrada — o vínculo empresa/plano ainda precisa ser validado:','']
        lines.extend(f"{c['schema']}.{c['table']} | {c['column']} | {c['type']}" for c in result['columns'])
        if not result['columns']:lines.append('Nenhuma coluna candidata visível com as permissões deste usuário.')
        if result['truncated']:lines.append('Resultado limitado às primeiras 2.500 colunas.')
        self.output.setPlainText('\n'.join(lines))
    def failure(self,message):self.status.setText('Conexão não concluída. Confira servidor, banco, porta, usuário e permissão de acesso.');self.output.setPlainText(message)
    def import_plan(self):
        if not self.bundle:return
        if 'movements' in self.bundle:
            if QMessageBox.question(self,'Sincronizar históricos',f"Usar {len(self.bundle['movements'])} movimentos de {self.bundle['company_name']} como referência de sugestões? Os lançamentos locais não serão alterados.")!=QMessageBox.Yes:return
            self.history_import_ok=False;self.test.setEnabled(False);self.mode.setEnabled(False);self.import_button.setEnabled(False);self.status.setText('Sincronizando e indexando os históricos no Aden… Aguarde a conclusão.')
            self.worker=HistoryImport(self.owner.service,self.owner.company,self.owner.plan,self.bundle,self);self.worker.succeeded.connect(self.history_imported);self.worker.failed.connect(self.failure);self.worker.finished.connect(lambda:(self.test.setEnabled(True),self.mode.setEnabled(True),self.import_button.setEnabled(not self.history_import_ok)));self.worker.start()
            return
        if QMessageBox.question(self,'Importar plano',f"Importar {len(self.bundle['accounts'])} contas de {self.bundle['company_name']} para a empresa selecionada no Aden? Um backup local será criado.")!=QMessageBox.Yes:return
        try:
            count=self.owner.service.sync_alterdata(self.owner.company,self.owner.plan,self.bundle);self.status.setText(f'{count} contas importadas. Os códigos já podem ser pesquisados em débito e crédito.');self.import_button.setEnabled(False)
        except Exception as error:QMessageBox.warning(self,'Importação não concluída',str(error))
    def history_imported(self,count):
        self.history_import_ok=True;self.status.setText(f'{count} movimentos sincronizados. Informe o fornecedor no lançamento para ver as sugestões abaixo das contas.')
    def save(self):
        path,_=QFileDialog.getSaveFileName(self,'Salvar diagnóstico','alterdata-estrutura.json','Diagnóstico (*.json)')
        if path:
            from pathlib import Path
            try:Path(path).write_text(json.dumps(self.report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
            except OSError as error:QMessageBox.warning(self,'Não foi possível salvar',str(error))
    def reject(self):
        if self.worker and self.worker.isRunning():self.status.setText('Aguarde o diagnóstico terminar (conexão e consulta têm limite de tempo).');return
        self.password.clear();self.bundle=None;super().reject()
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():event.ignore();return
        self.password.clear();self.bundle=None;event.accept()
