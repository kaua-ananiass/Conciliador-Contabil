"""Interface desktop independente. Todas as gravações passam pelo serviço local."""
import csv,io,json,uuid
from types import SimpleNamespace
from datetime import date
from pathlib import Path
from PySide6.QtCore import Qt,QAbstractTableModel,QModelIndex,QUrl,QEvent,QTimer
from PySide6.QtGui import QColor,QKeySequence,QShortcut,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,QLabel,QPushButton,QComboBox,QLineEdit,QTextEdit,QCheckBox,QDialog,QDialogButtonBox,QTableView,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QFileDialog,QMessageBox,QInputDialog,QStackedWidget,QScrollArea,QSplitter,QCompleter,QFrame,QTabWidget)
from .domain import HEADERS,FIELDS,br_money,operation_type,normalize,validate_period,compose_history,money
from .excel_io import read_ledger
from .theme import STYLE
from .row_colors import entry_color_styles
from .inputs import DateInput,MoneyInput,LedgerInputDelegate

def button(text,fn,primary=False):
    b=QPushButton(text);b.setCursor(Qt.PointingHandCursor)
    if primary:b.setObjectName('Primary')
    b.clicked.connect(fn);return b

def label(text,kind=None):
    w=QLabel(text);w.setWordWrap(True)
    if kind:w.setObjectName(kind)
    return w

def account_kind(value):return {'analitica':'Analítica','sintetica':'Sintética'}.get(value,value)

def table(headers):
    t=QTableWidget(0,len(headers));t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows);t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive);t.horizontalHeader().setStretchLastSection(True)
    t.verticalHeader().hide();t.setAlternatingRowColors(True);return t

def populate(t,rows):
    t.setRowCount(len(rows))
    for i,row in enumerate(rows):
        for j,value in enumerate(row):
            item=QTableWidgetItem('' if value is None else str(value));t.setItem(i,j,item)
    t.resizeColumnsToContents()

class RecordDialog(QDialog):
    """Pequeno editor de cadastros com campos explícitos, sem gravação implícita."""
    def __init__(self,parent,title,fields,values=None):
        super().__init__(parent);self.setWindowTitle(title);self.resize(620,460);layout=QVBoxLayout(self);form=QFormLayout();self.inputs={}
        for key,caption,kind in fields:
            old=(values or {}).get(key,'')
            if kind=='bool':w=QCheckBox();w.setChecked(bool(old))
            elif kind=='multiline':w=QTextEdit();w.setPlainText(str(old or ''));w.setMaximumHeight(100)
            else:w=QLineEdit(str(old or ''))
            self.inputs[key]=w;form.addRow(caption,w)
        layout.addLayout(form)
        box=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);box.accepted.connect(self.accept);box.rejected.connect(self.reject);layout.addWidget(box)
    def values(self):
        return {k:w.isChecked() if isinstance(w,QCheckBox) else w.toPlainText() if isinstance(w,QTextEdit) else w.text().strip() for k,w in self.inputs.items()}

class AccountPicker(QDialog):
    def __init__(self,parent,service,company,plan):
        super().__init__(parent);self.service=service;self.company=company;self.plan=plan;self.code=None
        self.setWindowTitle('Pesquisar conta contábil');self.resize(880,550);v=QVBoxLayout(self)
        v.addWidget(label('Pesquise pelo código, classificação ou descrição.','Title'))
        self.search=QLineEdit();self.search.setPlaceholderText('Ex.: 00123 ou despesas bancárias');v.addWidget(self.search)
        self.t=table(['Chamada','Classificação','Descrição','Tipo','Centro de custo','Origem','Situação']);v.addWidget(self.t)
        v.addWidget(label('Sem descrição = código encontrado no histórico, ainda não confirmado no plano.','Muted'))
        v.addWidget(button('Usar conta selecionada',self.choose,True));self.search.textChanged.connect(self.refresh);self.t.doubleClicked.connect(self.choose)
        self.refresh()
    def refresh(self):
        self.rows=self.service.account_search(self.company,self.plan,self.search.text())
        populate(self.t,[(a.code,a.classification,a.description or 'Descrição não cadastrada',account_kind(a.kind),a.cost_center,a.nature,'Inativa' if not a.active else 'Confirmada' if a.verified else 'A conferir') for a in self.rows])
    def choose(self,*args):
        row=self.t.currentRow()
        if row<0:return
        account=self.rows[row]
        if not account.active:QMessageBox.warning(self,'Conta inativa','Selecione uma conta ativa.');return
        self.code=account.code;self.accept()

class RuleEditor(QDialog):
    def __init__(self,parent,record=None):
        super().__init__(parent);self.window=parent;self.record=record;self.setWindowTitle('Regra de preenchimento');self.resize(680,480)
        root=QVBoxLayout(self);root.addWidget(label('Quando aplicar','Title'))
        root.addWidget(label('Escolha uma condição ou combine as duas. Com ambas preenchidas, a regra exige as duas.','Muted'))
        form=QFormLayout();self.contains=QLineEdit(record.contains if record else '');self.contains.setPlaceholderText('Ex.: Empresa Alfa. Vazio = qualquer conta');form.addRow('Conta contém',self.contains)
        complete=QCompleter([b.name for b in parent.service.banks(parent.company,parent.plan)],self);complete.setCaseSensitivity(Qt.CaseInsensitive);complete.setFilterMode(Qt.MatchContains);self.contains.setCompleter(complete)
        self.supplier=QComboBox();self.supplier.addItem('Qualquer fornecedor',None)
        for item in parent.service.supplier_search(parent.company):
            if item.active or record and item.id==record.supplier_id:self.supplier.addItem(item.name,item.id)
        self.supplier.setCurrentIndex(max(0,self.supplier.findData(record.supplier_id if record else None)));form.addRow('Fornecedor',self.supplier);root.addLayout(form)
        root.addWidget(label('O que preencher','Subtitle'));root.addWidget(label('Informe só débito, só crédito ou os dois. Deixe vazio o lado que a regra não deve preencher.','Muted'))
        targets=QFormLayout();self.codes={}
        for field,caption in (('debit','Conta Débito'),('credit','Conta Crédito')):
            code=QLineEdit(getattr(record,field) if record else '');code.setPlaceholderText('Não preencher este lado');code.setClearButtonEnabled(True);self.codes[field]=code
            row=QWidget();layout=QHBoxLayout(row);layout.setContentsMargins(0,0,0,0);layout.addWidget(code,1);layout.addWidget(button('Pesquisar',lambda checked=False,k=field:self.pick(k)));targets.addRow(caption,row)
        root.addLayout(targets);self.active=QCheckBox('Regra ativa');self.active.setChecked(record.active if record else True);root.addWidget(self.active)
        box=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);box.accepted.connect(self.save);box.rejected.connect(self.reject);root.addWidget(box)
        for control in self.findChildren(QPushButton):control.setAutoDefault(False)
    def pick(self,field):
        w=self.window;d=AccountPicker(self,w.service,w.company,w.plan)
        if d.exec():self.codes[field].setText(d.code)
    def save(self):
        try:
            w=self.window;w.service.save_bank_rule(w.company,w.plan,dict(contains=self.contains.text(),supplier_id=self.supplier.currentData(),debit=self.codes['debit'].text(),credit=self.codes['credit'].text(),active=self.active.isChecked()),self.record.id if self.record else None)
            self.accept()
        except Exception as error:QMessageBox.warning(self,'Confira a regra',str(error))

class EntryDialog(QDialog):
    def __init__(self,parent,entry=None,duplicate=False):
        super().__init__(parent);self.window=parent;self.service=parent.service;self.company=parent.company;self.plan=parent.plan;self.entry=entry;self.duplicate=duplicate;self.saved_id=None
        self.split_state=self.service.split_entry(self.company,entry.id) if entry else None
        self.multiple_state=self.split_state if self.split_state and self.split_state['kind']=='multiple' else None
        if self.multiple_state:entry=self.multiple_state['anchor'];self.entry=entry;self.split_state=None
        if self.split_state:
            state=self.split_state;principal=state['principal'];anchor=state['anchor'];side=state['side'];other='credit' if side=='debit' else 'debit'
            data={k:v for k,v in principal.__dict__.items() if not k.startswith('_')};data.update(id=anchor.id,revision=anchor.revision,amount_cents=anchor.amount_cents,**{side:getattr(principal,side),other:getattr(anchor,other)})
            entry=SimpleNamespace(**data);self.entry=entry
        self.setWindowTitle('Novo lançamento' if not entry or duplicate else f'Lançamento #{entry.id}');self.resize(1120,900)
        root=QVBoxLayout(self);root.addWidget(label('Preparar lançamento','Title'))
        root.addWidget(label('Os nove campos do Excel. As sugestões só preenchem campos vazios após você aceitar.','Muted'))
        self.entry_tabs=QTabWidget();self.data_page=QWidget();self.data_layout=QVBoxLayout(self.data_page);self.data_layout.setContentsMargins(0,8,0,0);self.data_scroll=QScrollArea();self.data_scroll.setWidgetResizable(True);self.data_scroll.setFrameShape(QFrame.NoFrame);self.data_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.data_scroll.setWidget(self.data_page);self.entry_tabs.addTab(self.data_scroll,'Dados do lançamento');root.addWidget(self.entry_tabs,1)
        cols=QHBoxLayout();form=QFormLayout();self.inputs={};self.history_account_buttons={}
        for key,caption in zip(FIELDS,HEADERS):
            value=br_money(entry.amount_cents) if key=='amount' and entry else getattr(entry,key,'') if entry else ''
            if key=='payment_date' and value:value=value.strftime('%d/%m/%Y')
            w=DateInput(value) if key=='payment_date' else MoneyInput(value) if key=='amount' else QLineEdit(str(value or ''));self.inputs[key]=w
            if key=='payment_date':w.setPlaceholderText('DD/MM/AAAA — deixe vazio se desconhecida')
            if key=='amount':w.setPlaceholderText('0,00')
            if key in ('debit','credit'):
                w.setPlaceholderText('Opcional — pode deixar em branco');w.setClearButtonEnabled(True)
                row=QWidget();h=QHBoxLayout(row);h.setContentsMargins(0,0,0,0);h.addWidget(w,1);h.addWidget(button('Pesquisar',lambda checked=False,k=key:self.pick(k)));suggest=button('Sugestões',lambda checked=False,k=key:self.open_history_suggestions(k));suggest.setEnabled(False);suggest.setToolTip('Informe o fornecedor para consultar as sugestões do Alterdata.');h.addWidget(suggest);self.history_account_buttons[key]=suggest;form.addRow(caption,row)
            elif key=='history':
                row=QWidget();h=QVBoxLayout(row);h.setContentsMargins(0,0,0,0);h.setSpacing(2);h.addWidget(w);self.history_auto=QCheckBox('Montar automaticamente');self.history_auto.setToolTip('NF + documento - fornecedor - descrição. Omite partes vazias. Desmarque para escrever livremente.');self.history_auto.setChecked(not entry or not (entry.history or '').strip() or bool(json.loads(entry.formulas_json or '{}').get('history_auto')));h.addWidget(self.history_auto);form.addRow(caption,row)
            elif key=='document':
                from .fiscal_ui import FiscalLookup
                self.fiscal_lookup=FiscalLookup(self);row=QWidget();layout=QVBoxLayout(row);layout.setContentsMargins(0,0,0,0);layout.setSpacing(3);line=QHBoxLayout();line.addWidget(w,1);line.addWidget(self.fiscal_lookup.button);layout.addLayout(line);layout.addWidget(self.fiscal_lookup.status);form.addRow(caption,row)
            elif key=='supplier_name':
                row=QWidget();layout=QHBoxLayout(row);layout.setContentsMargins(0,0,0,0);layout.addWidget(w,1);self.fiscal_name_button=button('Notas por nome',lambda:self.fiscal_lookup.open_name());self.fiscal_name_button.setToolTip('Pesquisar pelo nome do fornecedor ou cliente nas duas áreas fiscais, dentro da empresa atual.');layout.addWidget(self.fiscal_name_button);form.addRow(caption,row)
            else:form.addRow(caption,w)
        self.history_auto.toggled.connect(self.update_history)
        for key in ('supplier_name','document','description'):self.inputs[key].textChanged.connect(self.update_history)
        self.update_history()
        suppliers=[s.name for s in self.service.supplier_search(self.company) if s.active]
        complete=QCompleter(suppliers,self);complete.setCaseSensitivity(Qt.CaseInsensitive);complete.setFilterMode(Qt.MatchContains);self.inputs['supplier_name'].setCompleter(complete)
        banks=QCompleter([b.name for b in self.service.banks(self.company,self.plan)],self);banks.setCaseSensitivity(Qt.CaseInsensitive);self.inputs['bank_name'].setCompleter(banks)
        self.history_accounts_info=label('','Muted')
        self.period=QLineEdit(entry.period if entry else parent.period() or '2026-10');form.addRow('Competência (AAAA-MM)',self.period)
        self.period.setReadOnly(True)
        self.amount_label=form.labelForField(self.inputs['amount'])
        self.has_interest=QCheckBox('Possui juros ou acréscimos?');form.insertRow(6,self.has_interest)
        self.operation=QLineEdit(entry.operation if entry else '');self.operation.setPlaceholderText('Inferida da descrição se vazio');form.addRow('Tipo de operação',self.operation)
        self.group=QLineEdit(entry.group_id or '' if entry and not duplicate else '');form.addRow('Grupo de desdobramento',self.group)
        self.reviewed=QCheckBox('Conferi os dados e a classificação deste lançamento');self.reviewed.setChecked(bool(entry and entry.reviewed and not duplicate));form.addRow(self.reviewed)
        left=QWidget();left.setLayout(form);cols.addWidget(left,3)
        side=QVBoxLayout();self.charge_widgets=[];self.interest_panel=QFrame();self.interest_panel.setObjectName('Card');iv=QVBoxLayout(self.interest_panel);iv.setContentsMargins(22,18,22,18);iv.setSpacing(12);iv.addWidget(label('Separar juros do total pago','Title'))
        self.previous_amount=label('Informe o total pago e o valor sem juros. A diferença só entra nos acréscimos quando você adicionar uma linha.','Muted');iv.addWidget(self.previous_amount)
        principal_form=QFormLayout();self.total_input=MoneyInput(self.inputs['amount'].text());principal_form.addRow('1. Total pago — COM juros',self.total_input);self.principal_input=MoneyInput(br_money(self.split_state['principal'].amount_cents) if self.split_state else '');principal_form.addRow('2. Valor principal — SEM juros',self.principal_input);iv.addLayout(principal_form)
        self.difference_label=label('','Subtitle');iv.addWidget(self.difference_label);iv.addWidget(label('3. Distribua a diferença','Eyebrow'));iv.addWidget(label('Use o saldo inteiro em uma linha ou adicione linhas para separar juros, multa e outros acréscimos.','Muted'))
        self.charge_side=QComboBox();self.charge_side.addItem('Pagamento: juros no débito','debit');self.charge_side.addItem('Recebimento: juros no crédito','credit');iv.addWidget(self.charge_side)
        self.charge_table=QTableWidget(0,3);self.charge_table.setHorizontalHeaderLabels(['Nome do acréscimo','Só o valor dos juros / acréscimo','Conta contábil do acréscimo']);self.charge_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.charge_table.verticalHeader().hide();self.charge_table.setMinimumHeight(175);iv.addWidget(self.charge_table,1)
        charge_actions=QHBoxLayout();self.add_balance_button=button('Adicionar saldo em uma linha',self.add_remaining_charge);charge_actions.addWidget(self.add_balance_button);charge_actions.addWidget(button('+ Separar acréscimo',self.add_charge));charge_actions.addWidget(button('Remover selecionado',self.remove_charge));iv.addLayout(charge_actions)
        self.charge_hint=label('','Muted');iv.addWidget(self.charge_hint);self.charge_preview=label('','Subtitle');iv.addWidget(self.charge_preview);self.entry_tabs.addTab(self.interest_panel,'Juros e acréscimos');self.entry_tabs.setTabEnabled(1,False)
        self._interest_initialized=bool(self.split_state);self.has_interest.toggled.connect(self.toggle_interest);self.inputs['amount'].textChanged.connect(lambda value:self.sync_total(self.inputs['amount']));self.total_input.textChanged.connect(lambda value:self.sync_total(self.total_input));self.principal_input.textChanged.connect(self.update_charge_preview);self.principal_input.installEventFilter(self);self.total_input.installEventFilter(self);self.charge_side.currentIndexChanged.connect(self.update_charge_preview)
        if self.split_state:
            self.charge_side.setCurrentIndex(self.charge_side.findData(self.split_state['side']))
            for charge in self.split_state['charges']:self.add_charge(charge)
            self.has_interest.setChecked(True)
        self.installment_id=entry.installment_id if entry and not duplicate else None
        from .fiscal_installments_ui import FiscalInstallments
        self.fiscal_installments=FiscalInstallments(self);side.addWidget(self.fiscal_installments.card)
        side.addWidget(label('Parcelas deste documento','Eyebrow'));self.installment_info=label('Informe o número do documento para consultar o cadastro.','Muted');side.addWidget(self.installment_info)
        self.installment_combo=QComboBox();side.addWidget(self.installment_combo);self.use_installment_button=button('Usar parcela selecionada',self.use_installment);part_actions=QHBoxLayout();part_actions.addWidget(self.use_installment_button);self.clear_installment_button=button('Desvincular',self.clear_installment);part_actions.addWidget(self.clear_installment_button);side.addLayout(part_actions);side.addWidget(button('Ver todas as parcelas do documento',self.show_installments))
        self.installment_timer=QTimer(self);self.installment_timer.setSingleShot(True);self.installment_timer.setInterval(250);self.installment_timer.timeout.connect(self.refresh_installments)
        for key in ('document','payment_date','supplier_name'):self.inputs[key].textChanged.connect(lambda *args:self.installment_timer.start())
        self.period.textChanged.connect(lambda *args:self.installment_timer.start())
        side.addWidget(label('Históricos e sugestões','Eyebrow'));side.addWidget(self.history_accounts_info);side.addWidget(button('Atualizar históricos do Alterdata…',self.sync_history_accounts))
        self.suggestion=QTextEdit();self.suggestion.setReadOnly(True);side.addWidget(self.suggestion,1)
        side.addWidget(button('Analisar este lançamento',self.analyze));side.addWidget(button('Aplicar apenas nos campos vazios',self.apply))
        side.addWidget(button('Ver histórico do fornecedor',self.history));side.addWidget(button('Cadastrar fornecedor',self.new_supplier));side.addWidget(button('Ver regras de preenchimento',self.learn))
        side.addWidget(label('Confirmado: regra aprovada.\nProvável: padrão repetido.\nRevisão: classificações conflitantes.\nSem sugestão: evidência insuficiente.','Muted'))
        cols.addLayout(side,2);self.data_layout.addLayout(cols,1)
        self.account_info=label('','Muted');root.addWidget(self.account_info)
        for key in ('debit','credit'):self.inputs[key].textChanged.connect(self.account_labels)
        footer=QHBoxLayout();footer.addWidget(button('Cancelar',self.reject));footer.addStretch();footer.addWidget(button('Salvar e novo',lambda:self.save(True)));footer.addWidget(button('Salvar lançamento',self.save,True));root.addLayout(footer)
        self.entry_fields=[*self.inputs.values(),self.period,self.operation,self.group,self.reviewed]
        for field in self.entry_fields:field.installEventFilter(self)
        # QDialog escolhia o primeiro Pesquisar como botão padrão ao receber Enter.
        for control in self.findChildren(QPushButton):control.setAutoDefault(False);control.setDefault(False)
        self._auto_accounts={'debit':'','credit':''};self._manual_accounts=set();self._setting_rule=False
        self.rule_feedback=label('','Muted');root.insertWidget(root.count()-1,self.rule_feedback)
        for field in ('debit','credit'):self.inputs[field].textChanged.connect(lambda value,k=field:self.mark_manual_account(k))
        for field in ('bank_name','supplier_name'):self.inputs[field].textChanged.connect(self.apply_bank_rule)
        self.history_accounts_timer=QTimer(self);self.history_accounts_timer.setSingleShot(True);self.history_accounts_timer.setInterval(400);self.history_accounts_timer.timeout.connect(self.refresh_history_accounts)
        self.inputs['supplier_name'].textChanged.connect(self.schedule_history_accounts)
        from .multiple_ui import MultipleEntries
        self.multiple=MultipleEntries(self)
        self.current_suggestion=None;self.account_labels();self.analyze();self.refresh_installments();self.refresh_history_accounts();self.fiscal_lookup.changed()
        from .payment_ui import PaymentPresentation
        self.payment_view=PaymentPresentation(self,left,side,cols)
    def closeEvent(self,event):
        if hasattr(self,'fiscal_lookup'):self.fiscal_lookup.stop()
        if hasattr(self,'installment_timer'):self.installment_timer.stop()
        if hasattr(self,'history_accounts_timer'):self.history_accounts_timer.stop()
        super().closeEvent(event)
    def done(self,result):
        if hasattr(self,'fiscal_lookup'):self.fiscal_lookup.stop()
        if hasattr(self,'installment_timer'):self.installment_timer.stop()
        if hasattr(self,'history_accounts_timer'):self.history_accounts_timer.stop()
        super().done(result)
    def sync_history_accounts(self):
        from .alterdata_ui import AlterdataDialog
        AlterdataDialog(self,history=True).exec();self.refresh_history_accounts()
    def schedule_history_accounts(self,*args):
        self.history_accounts_result={'debit':[],'credit':[]}
        for control in self.history_account_buttons.values():control.setEnabled(False)
        self.history_accounts_info.setText('Consultando históricos deste fornecedor…')
        self.history_accounts_timer.start()
    def refresh_history_accounts(self):
        self.history_accounts_result={'debit':[],'credit':[]}
        for control in self.history_account_buttons.values():control.setEnabled(False)
        try:result=self.service.suggest_history_accounts(self.company,self.plan,self.inputs['supplier_name'].text(),getattr(self,'history_operation','payments'))
        except Exception as error:
            self.history_accounts_info.setText('Não foi possível consultar os históricos locais: '+str(error));return
        self.history_accounts_result=result
        for side,control in self.history_account_buttons.items():
            control.setEnabled(result['available_sides'][side]);control.setToolTip(f"{len(result[side])} sugestão(ões) no filtro atual. Clique para escolher o tipo de operação e consultar os históricos.")
        sync=result['sync']
        if not sync:self.history_accounts_info.setText('Sugestões Alterdata: sincronize os históricos desta empresa/plano uma vez para consultar aqui.');return
        from .history_suggestions import OPERATION_LABELS
        context=f"Alterdata: {sync.start_date.strftime('%d/%m/%Y')} a {sync.end_date.strftime('%d/%m/%Y')} · atualizado {sync.synced_at.strftime('%d/%m/%Y %H:%M')}. Filtro: {OPERATION_LABELS[result['operation']]}. "
        if result['debit'] or result['credit']:context+=f"{len(result['debit'])} alternativa(s) de débito e {len(result['credit'])} de crédito nos botões Sugestões. Confira os exemplos antes de usar."
        elif not result['expression']:context+='Informe um nome de fornecedor específico.'
        elif any(result['available_sides'].values()):context+='Nenhum resultado neste filtro. Abra Sugestões para consultar outras operações.'
        else:context+='Nenhum histórico correspondente encontrado no período sincronizado.'
        self.history_accounts_info.setText(context)
    def open_history_suggestions(self,side):
        self.history_accounts_timer.stop();self.refresh_history_accounts();items=self.history_accounts_result.get(side,[])
        if not self.history_accounts_result.get('available_sides',{}).get(side):return
        d=QDialog(self);d.setWindowTitle('Sugestões de Conta Débito' if side=='debit' else 'Sugestões de Conta Crédito');d.resize(780,440);v=QVBoxLayout(d)
        v.addWidget(label('Sugestões de débito' if side=='debit' else 'Sugestões de crédito','Title'));v.addWidget(label(self.inputs['supplier_name'].text()+' · Escolha uma conta ou consulte os históricos antes de usar.','Muted'))
        from .history_suggestions import OPERATION_LABELS
        filters=QComboBox();filters.setObjectName('historyOperationFilter')
        for key,title in OPERATION_LABELS.items():filters.addItem(title,key)
        filters.setCurrentIndex(filters.findData(getattr(self,'history_operation','payments')));v.addWidget(filters)
        hint=label('Filtro indicativo pelo histórico e pelas contas vinculadas. Confira os exemplos: o mesmo código pode existir nos dois lados.','Muted');hint.setWordWrap(True);v.addWidget(hint)
        t=table(['Conta','Descrição','Ocorrências','Último uso']);t.setObjectName('historySuggestionsTable');t.setColumnWidth(0,65);t.setColumnWidth(1,370);t.setColumnWidth(2,100);t.setSelectionMode(QAbstractItemView.SingleSelection);v.addWidget(t,1)
        empty=label('Sem resultados neste filtro. Escolha outro tipo de operação.','Muted');v.addWidget(empty)
        def selected():
            row=t.currentRow();return items[row] if 0<=row<len(items) else None
        def use():
            item=selected()
            if item and self.use_history_account(side,item['code']):d.accept()
        def evidence():
            item=selected()
            if item:self.show_history_accounts(side,item['code'],d)
        evidence_button=button('Ver histórico',evidence);use_button=button('Usar conta selecionada',use,True)
        def reload(*args):
            nonlocal items
            self.history_operation=filters.currentData();self.refresh_history_accounts();items=self.history_accounts_result.get(side,[])
            populate(t,[(item['code'],item['description'],item['occurrences'],item['last_date']) for item in items])
            for row,item in enumerate(items):t.item(row,1).setToolTip(item['description']+('' if item['can_apply'] else ' — Conta não ativa/confirmada no plano atual.'))
            if items:t.selectRow(0)
            empty.setVisible(not items);evidence_button.setEnabled(bool(items));use_button.setEnabled(bool(items))
        filters.currentIndexChanged.connect(reload);reload()
        footer=QHBoxLayout();footer.addWidget(evidence_button);footer.addStretch();footer.addWidget(button('Fechar',d.reject));footer.addWidget(use_button);v.addLayout(footer);t.doubleClicked.connect(lambda *args:use())
        for control in d.findChildren(QPushButton):control.setAutoDefault(False)
        d.exec()
    def use_history_account(self,side,code=None):
        items=self.history_accounts_result.get(side,[]);code=code or (items[0]['code'] if items else None);item=next((r for r in items if r['code']==code),None)
        if not item:return False
        if not item['can_apply']:QMessageBox.warning(self,'Confira a conta','A conta histórica não está ativa e confirmada neste plano. Atualize o plano de contas antes de usar.');return False
        current=self.inputs[side].text().strip()
        if current and current!=code and QMessageBox.question(self,'Substituir conta',f'Substituir a conta {current} pela sugestão {code}?')!=QMessageBox.Yes:return False
        self.inputs[side].setText(code);return True
    def show_history_accounts(self,side,code=None,parent=None):
        items=self.history_accounts_result.get(side,[]);code=code or (items[0]['code'] if items else None);item=next((r for r in items if r['code']==code),None)
        if not item:return
        from .history_suggestions import OPERATION_LABELS
        operation_label=OPERATION_LABELS[self.history_accounts_result.get('operation','payments')]
        d=QDialog(parent or self);d.setWindowTitle('Históricos que justificam a sugestão');d.resize(1100,520);v=QVBoxLayout(d);v.addWidget(label(f"{'Débito' if side=='debit' else 'Crédito'} {code} — {item['description']}",'Subtitle'));v.addWidget(label(f"{item['occurrences']} ocorrência(s) neste filtro: {operation_label}. Confira o histórico original antes de aplicar.",'Muted'));t=table(['Data','Histórico original','Documento','Valor','Contrapartida informada na fonte']);populate(t,[(r['payment_date'],r['history'],r['document'],br_money(r['amount_cents']),r['contra_code'] or 'Não informada / desdobramento') for r in item['examples']]);t.setColumnWidth(1,520);t.resizeRowsToContents()
        for row,example in enumerate(item['examples']):t.item(row,1).setToolTip(example['history'])
        v.addWidget(t,1);v.addWidget(button('Fechar',d.accept));d.exec()
    def refresh_installments(self):
        from .parcelamentos import document_matches
        result=self.service.installment_matches(self.company,self.plan,self.inputs['document'].text(),self.inputs['payment_date'].text(),self.period.text(),self.inputs['supplier_name'].text(),self.entry.id if self.entry and not self.duplicate else None)
        self.installment_result=result;self.installment_combo.clear()
        if self.installment_id:
            selected=next((r for r in result['rows'] if r.id==self.installment_id),None)
            if not selected:self.installment_id=None
        ambiguous=len({(r.document,r.supplier_name,r.issue_date) for r in result['rows']})>1
        for part in result['rows']:
            status='Já vinculada no Aden' if part.id in result['linked'] else 'Pago na fonte: '+part.paid_date.strftime('%d/%m/%Y') if part.paid_date else 'Sem pagamento registrado'
            self.installment_combo.addItem(f'{part.number}/{part.total} · R$ {br_money(part.amount_cents)} · {status}'+(f' · {part.supplier_name} · Emissão {part.issue_date or "não informada"}' if ambiguous else ''),part.id)
            self.installment_combo.setItemData(self.installment_combo.count()-1,f'Documento {part.document} · {part.supplier_name} · Emissão {part.issue_date or "não informada"}',Qt.ToolTipRole)
        current=self.installment_id or result['suggested']
        if current:self.installment_combo.setCurrentIndex(self.installment_combo.findData(current))
        self.use_installment_button.setEnabled(bool(result['rows']));self.clear_installment_button.setEnabled(bool(self.installment_id))
        prefix=f'{len(result["rows"])} parcela(s) encontrada(s). ' if result['rows'] else 'Nenhum parcelamento cadastrado para este documento. '
        if self.installment_id:prefix+='Vínculo escolhido mantido. '
        self.installment_info.setText(prefix+result['reason'])
        if hasattr(self,'fiscal_installments'):self.fiscal_installments.refresh()
    def clear_installment(self):
        self.installment_id=None;self.refresh_installments()
    def use_installment(self):
        selected=self.installment_combo.currentData();result=self.installment_result
        part=next((r for r in result['rows'] if r.id==selected),None)
        if not part:return
        if part.id in result['linked']:QMessageBox.warning(self,'Parcela já vinculada','Esta parcela já possui lançamento vinculado no Aden. Confira o lançamento existente.');return
        self.installment_id=part.id
        if not self.inputs['supplier_name'].text():self.inputs['supplier_name'].setText(part.supplier_name)
        if self.has_interest.isChecked():
            if not self.principal_input.text():self.principal_input.setText(br_money(part.amount_cents))
        elif not self.inputs['amount'].text():self.inputs['amount'].setText(br_money(part.amount_cents))
        if not self.inputs['payment_date'].text() and part.paid_date:self.inputs['payment_date'].setText(part.paid_date.strftime('%d/%m/%Y'))
        fraction=f'{part.number}/{part.total}';tag='Parcelamento '+fraction;description=self.inputs['description'].text().strip()
        import re
        if not description or re.fullmatch(r'(?:(?:Parcela|Parcelamento)\s+)?\d+\s*/\s*\d+',description,re.I):description=tag
        elif tag.lower() not in description.lower():description+=' - '+tag
        self.inputs['description'].setText(description);self.update_history();self.refresh_installments()
    def show_installments(self):
        self.refresh_installments();result=self.installment_result;d=QDialog(self);d.setWindowTitle('Parcelas do documento');d.resize(1000,540);v=QVBoxLayout(d);v.addWidget(label('Selecione a parcela no formulário para vincular. A data abaixo é de pagamento realizado.','Muted'));t=table(['Fornecedor','Documento','Parcela','Valor','Pago em (fonte)','Observação','Vínculo Aden'])
        populate(t,[(r.supplier_name,r.document,f'{r.number}/{r.total}',br_money(r.amount_cents),r.paid_date.strftime('%d/%m/%Y') if r.paid_date else '',r.notes,', '.join(map(str,result['linked'].get(r.id,[])))) for r in result['rows']]);v.addWidget(t,1);v.addWidget(button('Fechar',d.accept));d.exec()
    def mark_manual_account(self,field):
        if not self._setting_rule:self._manual_accounts.add(field)
    def apply_bank_rule(self):
        result=self.service.rule_accounts(self.company,self.plan,self.inputs['bank_name'].text(),self.inputs['supplier_name'].text())
        applied=[];self._setting_rule=True
        try:
            for field in ('debit','credit'):
                control=self.inputs[field];current=control.text()
                if field in self._manual_accounts or current and current!=self._auto_accounts[field]:continue
                code=result['values'].get(field,'');self._auto_accounts[field]=code;control.setText(code)
                if code:applied.append(('Débito' if field=='debit' else 'Crédito')+' '+code)
        finally:self._setting_rule=False
        if result['conflicts']:
            self.rule_feedback.setText('Regras conflitantes para '+', '.join('débito' if f=='debit' else 'crédito' for f in result['conflicts'])+'. Revise em Configurações → Regras.')
        else:self.rule_feedback.setText('Preenchido por regra: '+' · '.join(applied) if applied else '')
    def add_charge(self,charge=None):
        charge=charge if isinstance(charge,dict) else {};row=self.charge_table.rowCount();self.charge_table.insertRow(row)
        name=QLineEdit(charge.get('name','Juros'));amount=MoneyInput(br_money(charge.get('amount_cents')));code=QLineEdit(charge.get('code',''));code.setPlaceholderText('Opcional');code.setClearButtonEnabled(True);account=QWidget();h=QHBoxLayout(account);h.setContentsMargins(4,4,4,4);h.addWidget(code,1);pick=button('Pesquisar',lambda:self.pick_charge(code));pick.setToolTip('Pesquisar conta do acréscimo');pick.setAutoDefault(False);h.addWidget(pick)
        self.charge_table.setCellWidget(row,0,name);self.charge_table.setCellWidget(row,1,amount);self.charge_table.setCellWidget(row,2,account);self.charge_table.setRowHeight(row,54);self.charge_widgets.append((name,amount,code));self.charge_table.selectRow(row)
        for field in (name,amount,code):field.textChanged.connect(self.update_charge_preview);field.installEventFilter(self)
        self.update_charge_preview()
    def remove_charge(self):
        row=self.charge_table.currentRow()
        if row<0:return
        self.charge_table.removeRow(row);self.charge_widgets.pop(row);self.update_charge_preview()
    def pick_charge(self,code):
        dialog=AccountPicker(self,self.service,self.company,self.plan)
        if dialog.exec():code.setText(dialog.code)
    def toggle_interest(self,enabled):
        self.entry_tabs.setTabEnabled(1,enabled);self.group.setReadOnly(enabled)
        self.entry_tabs.setCurrentIndex(1 if enabled else 0)
        if enabled:self.principal_input.setFocus()
        self.update_charge_preview()
    def sync_total(self,source):
        target=self.total_input if source is self.inputs['amount'] else self.inputs['amount']
        blocked=target.blockSignals(True);target.setText(source.text());target.blockSignals(blocked);self.update_charge_preview()
    def charges(self):return [dict(name=name.text().strip(),amount=value.text(),code=code.text().strip()) for name,value,code in self.charge_widgets]
    def interest_amounts(self):
        total=money(self.inputs['amount'].text());principal=money(self.principal_input.text());extra=sum(money(w.text()) or 0 for _,w,_ in self.charge_widgets)
        return total,principal,extra
    def add_remaining_charge(self):
        total,principal,extra=self.interest_amounts()
        if total is not None and principal is not None and 0<principal<=total and total-principal-extra>0:
            self.add_charge(dict(name='Juros',amount_cents=total-principal-extra))
    def update_charge_preview(self,*args):
        if hasattr(self,'payment_view'):self.payment_view.refresh()
        enabled=self.has_interest.isChecked();side=self.charge_side.currentData()
        self.amount_label.setText('Valor total pago (com juros)' if enabled else 'Total efetivamente pago')
        self.charge_hint.setText('No pagamento: Conta Débito = principal; Conta Crédito = banco/contrapartida.' if side=='debit' else 'No pagamento: Conta Crédito = principal; Conta Débito = banco/contrapartida.')
        self.add_balance_button.setEnabled(False)
        try:
            total,principal,extra=self.interest_amounts()
            if total is None or principal is None:
                self.difference_label.setText('Diferença: informe o total pago e o principal sem juros.');self.charge_preview.setText('Nenhum acréscimo é preenchido automaticamente.');return
            if total<=0 or principal<=0 or principal>total:
                self.difference_label.setText('O principal deve ser maior que zero e não pode superar o total pago.');self.charge_preview.setText('Confira os valores acima.');return
            difference=total-principal;remaining=difference-extra
            self.difference_label.setText(f'Diferença encontrada: R$ {br_money(difference)}')
            status=f'Falta distribuir: R$ {br_money(remaining)}' if remaining>0 else f'Acima da diferença: R$ {br_money(-remaining)}' if remaining<0 else 'Distribuição completa.'
            self.charge_preview.setText(f'Total pago: R$ {br_money(total)} · Sem juros: R$ {br_money(principal)}\nDistribuído nos acréscimos: R$ {br_money(extra)} · {status}')
            self.add_balance_button.setEnabled(remaining>0)
        except ValueError:self.charge_preview.setText('Confira os valores dos acréscimos.')
    def eventFilter(self,watched,event):
        if event.type()!=QEvent.KeyPress or event.key() not in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Up):return super().eventFilter(watched,event)
        backwards=event.key()==Qt.Key_Up
        if backwards and event.modifiers():return super().eventFilter(watched,event)
        entry_fields=self.entry_fields if hasattr(self,'entry_fields') else []
        if hasattr(self,'multiple') and self.multiple.enabled.isChecked():entry_fields=[*entry_fields,self.multiple.total,self.multiple.account,*(w for row in self.multiple.rows for w in row.values())]
        if self.has_interest.isChecked():entry_fields=[*entry_fields,self.total_input,self.principal_input,*(w for row in self.charge_widgets for w in row)]
        if watched in entry_fields:
            if isinstance(watched,QLineEdit) and watched.completer():
                completer=watched.completer();popup=completer.popup()
                if popup.isVisible():
                    if backwards:return super().eventFilter(watched,event)
                    index=popup.currentIndex()
                    if index.isValid():watched.setText(str(index.data(completer.completionRole()) or index.data(Qt.DisplayRole) or watched.text()))
                    popup.hide()
            position=entry_fields.index(watched)
            positions=range(position-1,-1,-1) if backwards else ((position+step)%len(entry_fields) for step in range(1,len(entry_fields)+1))
            for index in positions:
                target=entry_fields[index]
                if target.isEnabled() and target.isVisible() and not (isinstance(target,QLineEdit) and target.isReadOnly()):
                    target.setFocus(Qt.BacktabFocusReason if backwards else Qt.TabFocusReason)
                    if isinstance(target,QLineEdit) and not isinstance(target,DateInput):target.selectAll()
                    break
            return True
        return super().eventFilter(watched,event)
    def values(self):
        data={k:w.text().strip() for k,w in self.inputs.items()};data.update(installment_id=self.installment_id,history_auto=self.history_auto.isChecked(),period=self.period.text().strip(),workbook_id=self.entry.workbook_id if self.entry and not self.duplicate else self.window.workbook_id,group_id=self.group.text().strip(),reviewed=self.reviewed.isChecked(),operation=self.operation.text().strip() or operation_type(data['description']));return data
    def update_history(self,*args):
        automatic=self.history_auto.isChecked();self.inputs['history'].setReadOnly(automatic)
        if automatic:self.inputs['history'].setText(compose_history(*(self.inputs[k].text() for k in ('supplier_name','document','description'))))
    def pick(self,key):
        dialog=AccountPicker(self,self.service,self.company,self.plan)
        if dialog.exec():self.inputs[key].setText(dialog.code)
    def account_labels(self):
        accounts={a.code:a for a in self.service.account_search(self.company,self.plan)}
        descriptions=[]
        for key,name in [('debit','Débito'),('credit','Crédito')]:
            code=self.inputs[key].text();a=accounts.get(code)
            if code:descriptions.append(f'{name} {code}: '+(a.description if a and a.description else 'descrição não confirmada no cadastro'))
        self.account_info.setText('   •   '.join(descriptions))
    def analyze(self):
        try:
            result=self.service.suggest(self.company,self.plan,self.values());self.current_suggestion=result
            lines=['Histórico local (Excel/Aden)',result['level'],result['reason'],'']+[f'{HEADERS[FIELDS.index(k)]}: {v}' for k,v in result['values'].items() if k in FIELDS]
            self.suggestion.setPlainText('\n'.join(lines))
        except Exception as error:self.suggestion.setPlainText(str(error))
    def apply(self):
        self.analyze()
        if self.current_suggestion:
            for key,value in self.current_suggestion['values'].items():
                if key=='history' and self.history_auto.isChecked():continue
                if key in self.inputs and not self.inputs[key].text():self.inputs[key].setText(str(value))
    def history(self):
        matches=self.service.supplier_search(self.company,self.inputs['supplier_name'].text())
        exact=next((s for s in matches if normalize(s.name)==normalize(self.inputs['supplier_name'].text())),None)
        if not exact:QMessageBox.information(self,'Histórico','Selecione um fornecedor cadastrado.');return
        d=QDialog(self);d.setWindowTitle('Histórico de '+exact.name);d.resize(1000,480);v=QVBoxLayout(d);t=table(['Data','Descrição','Documento','Valor','Banco','Débito','Crédito','Origem'])
        populate(t,[(e.payment_date,e.description,e.document,br_money(e.amount_cents),e.bank_name,e.debit,e.credit,f'{e.source_sheet or e.origin}:{e.source_row or e.id}') for e in self.service.supplier_history(self.company,exact.id)]);v.addWidget(t);d.exec()
    def new_supplier(self):self.window.supplier_dialog(self.inputs['supplier_name'].text())
    def learn(self):
        d=QDialog(self);d.setWindowTitle('Regras de preenchimento');v=QVBoxLayout(d)
        suppliers={s.id:s.name for s in self.service.supplier_search(self.company)}
        for r in self.service.bank_rules(self.company,self.plan):
            condition=' + '.join(filter(None,[('Conta contém '+r.contains) if r.contains else '',suppliers.get(r.supplier_id,'')]))
            actions=' · '.join(filter(None,[('Débito '+r.debit) if r.debit else '',('Crédito '+r.credit) if r.credit else '']))
            v.addWidget(label(condition+' → '+actions+' — '+('Ativa' if r.active else 'Desativada')))
        v.addWidget(label('Gerencie em Configurações → Regras de classificação.','Muted'));v.addWidget(button('Fechar',d.accept));d.exec()
    def save(self,new=False):
        try:
            existing=self.entry if self.entry and not self.duplicate else None
            if self.multiple.enabled.isChecked():
                identifier=self.service.save_multiple_entry(self.company,self.plan,self.values(),self.multiple.payload(),self.multiple.side.currentData(),existing.id if existing else None,expected_revisions=self.multiple_state['revisions'] if existing and self.multiple_state else None,expected_revision=existing.revision if existing else None)
            elif self.has_interest.isChecked() or (self.split_state and not self.duplicate):
                charges=self.charges() if self.has_interest.isChecked() else []
                if self.has_interest.isChecked():
                    total,principal,extra=self.interest_amounts()
                    if total is None or principal is None or total<=0 or principal<=0 or principal>total:raise ValueError('Informe o total pago e um principal sem juros válido, até o valor total.')
                    if principal+extra!=total:raise ValueError('Distribua exatamente a diferença entre o total pago e o principal nas linhas de acréscimo antes de salvar.')
                identifier=self.service.save_split_entry(self.company,self.plan,self.values(),charges,'total',self.charge_side.currentData(),existing.id if existing else None,expected_revisions=self.split_state['revisions'] if existing and self.split_state else None,expected_revision=existing.revision if existing else None)
            else:identifier=self.service.save_entry(self.company,self.plan,self.values(),existing.id if existing else None,expected_revision=existing.revision if existing else None)
            self.saved_id=identifier
            if new:
                self.entry=None;self.duplicate=False;self.split_state=None;self.multiple_state=None;self.multiple.reset();self.installment_id=None;self.has_interest.setChecked(False)
                self.principal_input.clear()
                self.charge_widgets=[];self.charge_table.setRowCount(0)
                self.history_auto.setChecked(True)
                for key in ('supplier_name','description','history','document','amount','debit','credit'):self.inputs[key].clear()
                self._auto_accounts={'debit':'','credit':''};self._manual_accounts.clear();self.apply_bank_rule();self.update_history();self.group.clear();self.reviewed.setChecked(False);self.operation.clear();self.analyze();self.refresh_installments();self.refresh_history_accounts()
                if hasattr(self,'payment_view'):
                    if not self.payment_view.retain.isChecked():
                        self.inputs['payment_date'].clear();self.inputs['bank_name'].clear()
                    self.entry_tabs.setCurrentIndex(0);self.payment_view.refresh()
                    self.inputs['supplier_name' if self.inputs['payment_date'].text() else 'payment_date'].setFocus()
            else:self.accept()
        except Exception as error:QMessageBox.warning(self,'Confira o lançamento',str(error))

class LedgerModel(QAbstractTableModel):
    def __init__(self,window):super().__init__();self.window=window;self.rows=[];self.issues={};self.color_styles={}
    def rowCount(self,parent=QModelIndex()):return 0 if parent.isValid() else len(self.rows)
    def columnCount(self,parent=QModelIndex()):return 10
    def conference_status(self,row):
        entry=self.rows[row]
        return f'{len(self.issues[entry.id])} pendência(s)' if entry.id in self.issues else 'Conferido'
    def headerData(self,section,orientation,role=Qt.DisplayRole):
        if role==Qt.DisplayRole:return (HEADERS+('Conferência',))[section] if orientation==Qt.Horizontal else self.rows[section].id
    def data(self,index,role=Qt.DisplayRole):
        if not index.isValid():return None
        e=self.rows[index.row()];col=index.column()
        meta=json.loads(e.formulas_json or '{}');split_role=meta.get('split_role')
        colors=self.color_styles.get(e.id)
        # A paleta clara é do Excel. Na interface, preserve o tema escuro anterior.
        if colors and role==Qt.BackgroundRole:return QColor('#173833' if split_role=='total' else '#142a30')
        if role==Qt.ToolTipRole:return '\n'.join(self.issues.get(e.id,['Conferência aprovada']))+f'\nOrigem: {e.origin} • {e.source_sheet or "manual"} / linha {e.source_row or "—"}\nCompetência: {e.period} • Grupo: {e.group_id or "—"}'+ ('\n'+{'total':'Total pago','principal':('Nota fiscal' if meta.get('split_kind')=='multiple' else 'Principal'),'charge':meta.get('split_name','Acréscimo')}.get(split_role,'') if split_role else '')+(('\n\nComentário interno (somente Aden):\n'+e.internal_comment if e.internal_comment else '\n\nDuplo clique para adicionar comentário interno.') if col==9 else '')
        if role==Qt.ForegroundRole and col==9:return QColor('#ffba78' if e.id in self.issues else '#62dac1')
        if role in (Qt.DisplayRole,Qt.EditRole):
            if col==9:return self.conference_status(index.row())+'\n'+('Comentário: '+e.internal_comment.splitlines()[0] if e.internal_comment else '+ Comentário')
            key=FIELDS[col]
            if key=='amount':return br_money(e.amount_cents)
            value=getattr(e,key)
            if key=='payment_date':return value.strftime('%d/%m/%Y') if value else ''
            return value or ''
    def flags(self,index):return super().flags(index)|(Qt.ItemIsEditable if index.column()<9 else Qt.NoItemFlags)
    def setData(self,index,value,role=Qt.EditRole):
        if role!=Qt.EditRole or index.column()>8:return False
        e=self.rows[index.row()]
        try:self.window.service.save_entry(self.window.company,self.window.plan,{FIELDS[index.column()]:value},e.id,expected_revision=e.revision);self.window.refresh();return True
        except Exception as error:QMessageBox.warning(self.window,'Edição não salva',str(error));return False

class LedgerView(QTableView):
    def keyPressEvent(self,event):
        if event.matches(QKeySequence.Copy):
            indexes=self.selectedIndexes()
            if indexes:
                rs=sorted({i.row() for i in indexes});cs=sorted({i.column() for i in indexes});stream=io.StringIO();writer=csv.writer(stream,delimiter='\t',lineterminator='\n');writer.writerows([[self.model().conference_status(r) if c==9 else self.model().data(self.model().index(r,c)) for c in cs] for r in rs]);QApplication.clipboard().setText(stream.getvalue())
            return
        if event.matches(QKeySequence.Paste):
            self.window.paste();return
        super().keyPressEvent(event)

class MainWindow(QMainWindow):
    def __init__(self,service):
        super().__init__();self.service=service;self.company=None;self.plan=None;self.workbook_id=None;self._company_views={};self._loading=False;self.setWindowTitle('Aden • Mapeador Contábil');self.resize(1480,900);self.setMinimumSize(1100,700)
        QApplication.instance().setStyleSheet(STYLE)
        root=QWidget();self.setCentralWidget(root);main=QVBoxLayout(root);main.setContentsMargins(28,18,28,18);main.setSpacing(16)
        header=QHBoxLayout();header.addWidget(label('ADEN','Brand'));header.addSpacing(30);self.nav_buttons=[]
        for i,name in enumerate(['Lançamentos','Novo lançamento','Configurações']):
            b=button(name,lambda checked=False,index=i:self.navigate(index));b.setCheckable(True);b.setObjectName('TopNavigation');self.nav_buttons.append(b);header.addWidget(b)
        header.addStretch();header.addWidget(label('Empresa','Muted'));self.company_combo=QComboBox();self.company_combo.setMinimumWidth(230);self.company_combo.setMaximumWidth(350);self.company_combo.setToolTip('Troca todos os dados para a empresa selecionada.');header.addWidget(self.company_combo);header.addWidget(button('Trocar / buscar',self.choose_company));header.addWidget(button('+ Empresa',self.add_company));main.addLayout(header)
        names=['Visão geral','Lançamentos','Novo lançamento','Histórico configurado','Fornecedores','Contas do Alterdata','Bancos e contas','Regras','Histórico','Exportar','Backup e recuperação','Parcelamentos']
        self.plan_combo=QComboBox();self.plan_combo.setMinimumWidth(240);self.period_combo=QComboBox();self.period_combo.setEditable(True);self.period_combo.addItems(['2026-10']+[f'2026-{i:02d}' for i in range(9,0,-1)]);self.workbook_combo=QComboBox();self.workbook_combo.setMinimumWidth(330)
        self.stack=QStackedWidget();main.addWidget(self.stack,1);self.pages=[]
        for name in names:
            page=QWidget();v=QVBoxLayout(page);v.setContentsMargins(0,6,0,0);v.addWidget(label(name,'Title'));self.pages.append((page,v))
        self.build_ledger();self.build_new_workbook()
        self.build_import();self.build_catalogs();self.build_history();self.build_export();self.build_settings()
        from .parcelamentos_ui import build_page
        build_page(self)
        self.stack.addWidget(self.pages[1][0]);self.stack.addWidget(self.pages[2][0])
        settings=QWidget();sv=QVBoxLayout(settings);sv.setContentsMargins(0,0,0,0);toolbar=QHBoxLayout();self.settings_select=QComboBox();self.settings_sections=[3,5,4,6,7,11,8,10];self.settings_select.addItems(['Histórico configurado','Contas do Alterdata','Fornecedores','Bancos e contas','Regras de classificação','Parcelamentos','Alterações realizadas','Backup e recuperação']);toolbar.addWidget(self.settings_select);toolbar.addStretch();toolbar.addWidget(label('Plano contábil:','Muted'));toolbar.addWidget(self.plan_combo);toolbar.addWidget(button('+ Empresa',self.add_company));toolbar.addWidget(button('+ Plano',self.add_plan));sv.addLayout(toolbar)
        self.settings_stack=QStackedWidget()
        for index in self.settings_sections:self.settings_stack.addWidget(self.pages[index][0])
        sv.addWidget(self.settings_stack,1);self.stack.addWidget(settings);self.settings_select.currentIndexChanged.connect(self.settings_stack.setCurrentIndex)
        self.company_combo.currentIndexChanged.connect(self.company_changed);self.plan_combo.currentIndexChanged.connect(self.plan_changed);self.period_combo.currentTextChanged.connect(self.reload_workbooks);self.workbook_combo.currentIndexChanged.connect(self.workbook_changed)
        self.reload_companies();self.navigate(0);self.statusBar().showMessage('Aden • Planilhas independentes • Dados salvos neste computador')
    def period(self):
        value=self.period_combo.currentText().strip();return value if len(value)==7 and value[4]=='-' else None
    def reload_companies(self,selected=None):
        previous=selected or self.company
        self.company_combo.blockSignals(True);self.company_combo.clear()
        for c in self.service.companies():self.company_combo.addItem(c.name,c.id)
        index=self.company_combo.findData(previous)
        if index>=0:self.company_combo.setCurrentIndex(index)
        self.company_combo.blockSignals(False);self.company_changed()
    def choose_company(self):
        from .companies_ui import CompanyPicker
        CompanyPicker(self).exec()
    def company_changed(self,*args):
        if self.company:self._company_views[self.company]=(self.plan,self.period(),self.workbook_id)
        self.company=self.company_combo.currentData();self.plan_combo.blockSignals(True);self.plan_combo.clear()
        self.workbook_id=None
        saved=self._company_views.get(self.company)
        if self.company:
            for p in self.service.plans(self.company):self.plan_combo.addItem(p.name,p.id)
        if saved:
            index=self.plan_combo.findData(saved[0])
            if index>=0:self.plan_combo.setCurrentIndex(index)
            self.period_combo.blockSignals(True);self.period_combo.setCurrentText(saved[1] or '');self.period_combo.blockSignals(False);self.workbook_id=saved[2]
        for control in [self.search,self.installment_search,*self.catalog_search.values()]:
            control.blockSignals(True);control.clear();control.blockSignals(False)
        self.status_filter.blockSignals(True);self.status_filter.setCurrentIndex(0);self.status_filter.blockSignals(False);self.allow_pending.setChecked(False);self.new_book_name.clear()
        self.plan_combo.blockSignals(False);self.plan_changed()
        self.statusBar().showMessage('Empresa atual: '+self.company_combo.currentText()+' • Dados separados por empresa')
    def plan_changed(self,*args):
        self.plan=self.plan_combo.currentData()
        books=self.service.workbooks(self.company,self.plan) if self.company and self.plan else []
        if books and self.period() not in {w.period for w in books}:
            self.period_combo.blockSignals(True);self.period_combo.setCurrentText(books[0].period);self.period_combo.blockSignals(False)
        self.reload_workbooks()
    def reload_workbooks(self,*args,selected=None):
        if not self.company or not self.plan:return
        self._loading=True;previous=selected or self.workbook_id;books=self.service.workbooks(self.company,self.plan,self.period());self.workbook_combo.blockSignals(True);self.workbook_combo.clear()
        for w in books:self.workbook_combo.addItem(w.name,w.id)
        if not books:self.workbook_combo.addItem('Nenhuma planilha neste mês',None)
        index=self.workbook_combo.findData(previous)
        if index>=0:self.workbook_combo.setCurrentIndex(index)
        self.workbook_combo.blockSignals(False);self.workbook_id=self.workbook_combo.currentData();self._loading=False;self.refresh()
    def workbook_changed(self,*args):
        if self._loading:return
        self.workbook_id=self.workbook_combo.currentData();self.refresh()
    def add_company(self):
        from .companies_ui import create_company
        identifier=create_company(self)
        if identifier:self.reload_companies(selected=identifier)
    def add_plan(self):
        name,ok=QInputDialog.getText(self,'Novo plano','Nome do plano:')
        if ok and name:self.guard(lambda:self.service.add_plan(self.company,name));self.company_changed()
    def guard(self,fn):
        try:return fn()
        except Exception as error:QMessageBox.warning(self,'Não foi possível concluir',str(error));return None
    def navigate(self,index):
        for i,b in enumerate(self.nav_buttons):b.setChecked(i==index)
        self.stack.setCurrentIndex(index)
        self.refresh()
    def scoped_entries(self,period=True):
        if self.workbook_id is None:return []
        return [e for e in self.service.entries(self.company,self.period() if period else None,workbook_id=self.workbook_id) if e.plan_id==self.plan]
    def build_new_workbook(self):
        v=self.pages[2][1];v.addWidget(label('Comece uma planilha vazia. Os lançamentos ficarão separados das demais planilhas, mesmo quando o mês for igual.','Subtitle'))
        card=QFrame();card.setObjectName('Card');form=QFormLayout(card);form.setContentsMargins(24,24,24,24);self.new_book_name=QLineEdit();self.new_book_name.setPlaceholderText('Ex.: Pagamentos de outubro');self.new_book_period=QLineEdit('2026-10');form.addRow('Nome da nova planilha',self.new_book_name);form.addRow('Mês / competência (AAAA-MM)',self.new_book_period);v.addWidget(card);v.addWidget(button('Criar planilha e começar',self.create_workbook,True));v.addWidget(label('Os cadastros de contas e as sugestões do histórico continuam disponíveis. Nenhum lançamento anterior é copiado.','Muted'));v.addStretch()
    def create_workbook(self):
        identifier=self.guard(lambda:self.service.create_workbook(self.company,self.plan,self.new_book_name.text(),self.new_book_period.text()))
        if identifier:
            self.period_combo.blockSignals(True);self.period_combo.setCurrentText(self.new_book_period.text());self.period_combo.blockSignals(False);self.reload_workbooks(selected=identifier);self.navigate(0);self.new_book_name.clear()
    def build_dashboard(self):
        v=self.pages[0][1];v.addWidget(label('Seu fechamento, com rastreabilidade.','Subtitle'));h=QHBoxLayout();self.metrics=[]
        for title in ['Lançamentos','Fornecedores','Contas confirmadas','A revisar']:
            card=QFrame();card.setObjectName('Card');cv=QVBoxLayout(card);cv.addWidget(label(title,'Muted'));value=label('—','Metric');self.metrics.append(value);cv.addWidget(value);h.addWidget(card)
        v.addLayout(h);self.overview=label('','Subtitle');v.addWidget(self.overview);v.addWidget(label('Histórico sugere. Você decide.','Title'))
        v.addWidget(label('1   Importe a planilha mensal ou cadastre os pagamentos.\n\n2   Confira as sugestões e confirme as contas no plano contábil.\n\n3   Revise as pendências e exporte as nove colunas do escritório.','Subtitle'))
        row=QHBoxLayout();row.addWidget(button('Preparar lançamento',self.new_entry,True));row.addWidget(button('Importar uma planilha',lambda:self.navigate(3)));row.addStretch();v.addLayout(row);v.addStretch()
        v.addWidget(label('As descrições de contas precisam vir do cadastro real. Códigos presentes no histórico não são automaticamente considerados contas confirmadas.','Muted'))
    def build_ledger(self):
        self.pages[1][0].setObjectName('PaymentsLedger')
        v=self.pages[1][1];filters=QHBoxLayout();filters.addWidget(label('Mês','Muted'));filters.addWidget(self.period_combo);filters.addSpacing(18);filters.addWidget(label('Planilha','Muted'));filters.addWidget(self.workbook_combo,1);filters.addWidget(button('Exportar planilha…',self.show_export));v.addLayout(filters)
        toolbar=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('Buscar fornecedor, documento, banco, código ou grupo…');self.search.textChanged.connect(self.refresh)
        self.status_filter=QComboBox();self.status_filter.addItems(['Todos','Com pendências','Conferidos']);self.status_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.search,1);toolbar.addWidget(self.status_filter);self.delete_button=button('Excluir selecionados',self.delete_selected);self.delete_button.setObjectName('Danger');self.delete_button.setEnabled(False);toolbar.addWidget(self.delete_button);toolbar.addWidget(button('+ Novo pagamento',self.new_entry,True));v.addLayout(toolbar)
        self.model=LedgerModel(self);self.ledger=LedgerView();self.ledger.window=self;self.ledger.setModel(self.model);self.ledger.setAlternatingRowColors(True);self.ledger.setSelectionMode(QAbstractItemView.ExtendedSelection);self.ledger.setEditTriggers(QAbstractItemView.DoubleClicked|QAbstractItemView.EditKeyPressed);self.ledger.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for i,width in enumerate([95,175,130,210,110,115,190,90,90,140]):self.ledger.setColumnWidth(i,width)
        self.ledger.horizontalHeader().setStretchLastSection(True)
        self.ledger.verticalHeader().setDefaultSectionSize(39);v.addWidget(self.ledger,1)
        self.ledger.setItemDelegate(LedgerInputDelegate(self.ledger))
        self.ledger.doubleClicked.connect(self.edit_comment)
        self.ledger.selectionModel().selectionChanged.connect(lambda *args:self.delete_button.setEnabled(bool(self.selected())))
        actions=QHBoxLayout()
        actions.addWidget(button('Abrir selecionado',self.edit_selected))
        from PySide6.QtWidgets import QMenu
        more=button('Mais ações',lambda:None);menu=QMenu(more)
        for name,fn in [('Duplicar',self.duplicate_selected),('Alterar seleção…',self.batch),('Vincular desdobramento',self.group_selected),('Conferir seleção',self.review_selected)]:menu.addAction(name,fn)
        more.setMenu(menu);actions.addWidget(more);actions.addStretch()
        v.addLayout(actions);self.ledger_summary=label('','Muted');v.addWidget(self.ledger_summary);v.addWidget(label('Duplo clique edita a célula • Em Conferência, abre o comentário interno • Passe o mouse para ver pendências e comentário • Comentários não vão para o Excel.','Muted'))
    def edit_comment(self,index):
        if not index.isValid() or index.column()!=9 or not 0<=index.row()<len(self.model.rows):return
        from .comments_ui import EntryCommentDialog
        identifier=self.model.rows[index.row()].id;entry=self.guard(lambda:self.service.entry(self.company,identifier))
        if not entry:return
        scroll=self.ledger.verticalScrollBar().value();dialog=EntryCommentDialog(self,entry)
        if dialog.exec() and dialog.saved:
            self.refresh()
            for row,item in enumerate(self.model.rows):
                if item.id==identifier:self.ledger.setCurrentIndex(self.model.index(row,9));break
            self.ledger.verticalScrollBar().setValue(scroll)
    def selected(self):return sorted({i.row() for i in self.ledger.selectedIndexes()})
    def delete_selected(self):
        ids=[self.model.rows[r].id for r in self.selected()]
        if not ids:return
        revisions=self.guard(lambda:self.service.deletion_preview(self.company,self.plan,self.workbook_id,ids))
        if not revisions:return
        message=f'Excluir {len(revisions)} lançamento(s) desta planilha?'
        if len(revisions)>len(ids) or any(self.model.rows[r].group_id for r in self.selected()):message+='\n\nAs linhas do mesmo desdobramento também serão excluídas, incluindo principal e juros, quando houver.'
        message+='\n\nSerá criado um backup antes da exclusão.'
        if QMessageBox.question(self,'Excluir lançamentos',message,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        count=self.guard(lambda:self.service.delete_entries(self.company,self.plan,self.workbook_id,ids,revisions))
        self.refresh()
        if count:self.statusBar().showMessage(f'{count} lançamento(s) excluído(s).',6000)
    def new_entry(self):
        if not self.company or not self.plan:return
        if self.workbook_id is None:self.navigate(1);return
        EntryDialog(self).exec();self.refresh()
    def show_export(self):
        d=QDialog(self);d.setWindowTitle('Exportar esta planilha');d.resize(1000,650);v=QVBoxLayout(d);v.addWidget(self.pages[9][0]);d.exec();v.removeWidget(self.pages[9][0]);self.pages[9][0].setParent(None);self.pages[9][0].hide()
    def edit_selected(self):
        if self.selected():EntryDialog(self,self.model.rows[self.selected()[0]]).exec();self.refresh()
    def duplicate_selected(self):
        if self.selected():EntryDialog(self,self.model.rows[self.selected()[0]],True).exec();self.refresh()
    def batch(self):
        ids=[self.model.rows[r].id for r in self.selected()]
        if not ids:return
        name,ok=QInputDialog.getItem(self,'Alterar seleção','Campo (todos os valores selecionados serão substituídos):',list(HEADERS),0,False)
        if not ok:return
        value,ok=QInputDialog.getText(self,'Alterar seleção',f'Novo valor de {name} para {len(ids)} lançamento(s):')
        if ok and QMessageBox.question(self,'Confirmar substituição',f'Substituir {name} em {len(ids)} lançamento(s)?')==QMessageBox.Yes:self.guard(lambda:self.service.batch_update(self.company,self.plan,ids,{FIELDS[HEADERS.index(name)]:value}));self.refresh()
    def paste(self):
        index=self.ledger.currentIndex()
        if not index.isValid():return
        rows=list(csv.reader(io.StringIO(QApplication.clipboard().text()),delimiter='\t'))
        if not rows:return
        if index.row()+len(rows)>len(self.model.rows) or any(index.column()+len(r)>9 for r in rows):QMessageBox.warning(self,'Colagem','A seleção ultrapassa as nove colunas ou as linhas existentes.');return
        if QMessageBox.question(self,'Colar valores',f'Substituir os campos correspondentes em {len(rows)} linha(s)?')!=QMessageBox.Yes:return
        changes=[(self.model.rows[index.row()+i].id,{FIELDS[index.column()+j]:value for j,value in enumerate(row)}) for i,row in enumerate(rows)]
        self.guard(lambda:self.service.paste_entries(self.company,self.plan,changes));self.refresh()
    def group_selected(self):
        ids=[self.model.rows[r].id for r in self.selected()]
        if len(ids)<2:QMessageBox.information(self,'Desdobramento','Selecione pelo menos duas linhas da mesma operação.');return
        if QMessageBox.question(self,'Desdobramento','Vincular estas linhas como uma única operação? A validação somará débitos e créditos do grupo inteiro.')==QMessageBox.Yes:self.guard(lambda:self.service.batch_update(self.company,self.plan,ids,{'group_id':uuid.uuid4().hex[:12]}));self.refresh()
    def review_selected(self):
        ids=[self.model.rows[r].id for r in self.selected()]
        if ids and QMessageBox.question(self,'Conferência',f'Você conferiu os dados de {len(ids)} lançamento(s)? As demais validações continuarão ativas.')==QMessageBox.Yes:self.guard(lambda:self.service.batch_update(self.company,self.plan,ids,{'reviewed':True}));self.refresh()
    def build_import(self):
        v=self.pages[3][1];v.addWidget(label('Históricos usados nas sugestões. Adicione arquivos anteriores sem alterar os originais.','Subtitle'));self.history_books=table(['Planilha configurada','Mês','Origem','Lançamentos']);self.history_books.setMaximumHeight(230);v.addWidget(self.history_books);h=QHBoxLayout();self.import_mode=QComboBox();self.import_mode.addItems(['Histórico de aprendizado','Movimento mensal']);h.addWidget(self.import_mode);h.addWidget(button('Adicionar histórico Excel…',self.choose_import,True));h.addStretch();v.addLayout(h)
        self.import_preview=table(['Arquivo','Competência','Aba','Linha','Fornecedor','Documento','Valor','Débito','Crédito']);v.addWidget(self.import_preview,1);self.import_preview.hide();self.import_summary=label('Selecione um ou mais arquivos. A competência é lida do nome MM.AAAA ou da data.','Muted');v.addWidget(self.import_summary);self.import_commit=button('Confirmar importação da prévia',self.commit_import,True);v.addWidget(self.import_commit);self.import_commit.hide();v.addStretch();self.import_files=[]
    def choose_import(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Planilhas de lançamentos','F:/BASE','Excel (*.xlsx)')
        if not paths:return
        loaded=[];items=[]
        for path in paths:
            data=self.guard(lambda p=path:read_ledger(p))
            if data is None:return
            loaded.append((path,data))
            for e in data['rows']:items.append([Path(path).name,e['period'],e['source_sheet'],e['source_row'],e['supplier_name'],e['document'],br_money(e['amount_cents']),e['debit'],e['credit']])
        self.import_files=loaded;populate(self.import_preview,items);self.import_preview.show();self.import_commit.show();self.import_summary.setText(f'{len(paths)} arquivo(s) • {len(items)} lançamentos • Importações repetidas do mesmo arquivo não duplicam dados.')
    def commit_import(self):
        if not self.import_files:return
        total=0
        for path,data in self.import_files:
            result=self.guard(lambda p=path:self.service.import_ledger(self.company,self.plan,p,'historico' if self.import_mode.currentIndex()==0 else 'mensal'))
            if result is None:return
            total+=result['imported']
        self.import_summary.setText(f'{total} novos lançamentos importados. Arquivos já importados foram ignorados.');self.import_files=[];self.import_preview.hide();self.import_commit.hide();self.reload_workbooks()
    def build_catalogs(self):
        configs={4:('supplier_table',['Nome','CPF/CNPJ','Ativo','Observações'],self.supplier_dialog),5:('account_table',['Chamada','Classificação','Descrição','Tipo','Centro de custo','Origem','Cadastro'],self.account_dialog),6:('bank_table',['Nome na planilha','Banco','Agência','Número','Conta crédito'],self.bank_dialog),7:('rule_table',['Regra','Conta contém','Fornecedor','Débito','Crédito','Situação'],self.rule_dialog)}
        self.catalog_search={}
        for index,(attr,headers,fn) in configs.items():
            v=self.pages[index][1];h=QHBoxLayout();search=QLineEdit();search.setPlaceholderText('Pesquisar neste cadastro…');search.textChanged.connect(self.refresh);self.catalog_search[index]=search;h.addWidget(search,1);h.addWidget(button('+ Cadastrar',lambda checked=False,f=fn:f()))
            if index==5:
                h.addWidget(button('Conectar ao banco Alterdata…',self.alterdata))
                h.addWidget(button('Importar plano CSV / Excel…',self.import_plan,True))
            v.addLayout(h);t=table(headers);setattr(self,attr,t);v.addWidget(t,1)
            if index!=7:v.addWidget(button('Editar selecionado',lambda checked=False,i=index:self.edit_catalog(i)))
            else:
                v.addWidget(button('Editar regra selecionada',self.edit_bank_rule));v.addWidget(button('Ativar / desativar regra',self.toggle_rule))
        self.account_summary=label('','Muted');self.pages[5][1].addWidget(self.account_summary)
        self.pages[7][1].addWidget(label('Escolha Conta, fornecedor ou ambos como condição. Preencha débito, crédito ou os dois. Campos de destino vazios não serão alterados. Regras com ambas as condições têm prioridade; conflitos são sinalizados.','Muted'))
    def supplier_dialog(self,name='',record=None):
        if isinstance(name,bool):name=''
        fields=[('name','Nome','text'),('tax_id','CPF/CNPJ','text'),('aliases','Outros nomes — um por linha','multiline'),('notes','Observações','multiline'),('active','Ativo','bool')]
        values={k:getattr(record,k,'') for k,_,_ in fields} if record else {'name':name,'active':True}
        d=RecordDialog(self,'Fornecedor',fields,values)
        if d.exec():self.guard(lambda:self.service.save_supplier(self.company,**d.values(),supplier_id=record.id if record else None));self.refresh()
    def account_dialog(self,record=None):
        if isinstance(record,bool):record=None
        fields=[('code','Código reduzido (texto)','text'),('classification','Classificação','text'),('description','Descrição do plano real','text'),('nature','Natureza','text'),('active','Ativa','bool'),('favorite','Favorita','bool')]
        d=RecordDialog(self,'Conta contábil',fields,{k:getattr(record,k,'') for k,_,_ in fields} if record else {'active':True})
        if record and record.source_json and record.source_json!='{}':
            details=QTextEdit();details.setReadOnly(True);details.setPlainText(json.dumps(json.loads(record.source_json),ensure_ascii=False,indent=2));details.setMaximumHeight(170);d.layout().insertWidget(1,label('Dados completos recebidos do Alterdata','Muted'));d.layout().insertWidget(2,details)
        if record:d.inputs['code'].setReadOnly(True)
        if d.exec():self.guard(lambda:self.service.save_account(self.company,self.plan,d.values()));self.refresh()
    def bank_dialog(self,record=None):
        if isinstance(record,bool):record=None
        fields=[('name','Nome na coluna Conta','text'),('bank','Banco','text'),('agency','Agência','text'),('number','Número da conta','text'),('credit','Código contábil de crédito','text'),('notes','Observações','multiline'),('active','Ativa','bool')]
        d=RecordDialog(self,'Banco / conta',fields,{k:getattr(record,k,'') for k,_,_ in fields} if record else {'active':True})
        if d.exec():self.guard(lambda:self.service.save_bank(self.company,self.plan,d.values(),record.id if record else None));self.refresh()
    def rule_dialog(self,values=None,record=None):
        d=RuleEditor(self,record)
        d.exec();self.refresh()
    def edit_bank_rule(self):
        row=self.rule_table.currentRow()
        if row>=0:self.rule_dialog(record=self.rule_rows[row])
    def edit_catalog(self,index):
        t={4:self.supplier_table,5:self.account_table,6:self.bank_table}[index];r=t.currentRow()
        if r<0:return
        items={4:self.supplier_rows,5:self.account_rows,6:self.bank_rows}[index];record=items[r]
        if index==4:self.supplier_dialog(record=record)
        elif index==5:self.account_dialog(record)
        else:self.bank_dialog(record)
    def toggle_rule(self):
        row=self.rule_table.currentRow()
        if row<0:return
        r=self.rule_rows[row]
        self.guard(lambda:self.service.save_bank_rule(self.company,self.plan,dict(contains=r.contains,supplier_id=r.supplier_id,debit=r.debit,credit=r.credit,active=not r.active),r.id));self.refresh()
    def import_plan(self):
        path,_=QFileDialog.getOpenFileName(self,'Plano exportado do sistema contábil','','Cadastros (*.xlsx *.csv *.txt)')
        if not path:return
        result=self.guard(lambda:self.service.import_accounts(self.company,self.plan,path))
        if result:QMessageBox.information(self,'Plano importado',f"{result['count']} contas importadas.\n"+'\n'.join(result['changes'][:10]))
        self.refresh()
    def alterdata(self):
        from .alterdata_ui import AlterdataDialog
        AlterdataDialog(self).exec()
        self.company_changed()
    def build_history(self):
        v=self.pages[8][1];v.addWidget(label('Cada edição mostra o valor anterior, o novo valor, o usuário e a origem.','Muted'));self.history_table=table(['ID','Data','Lançamento','Campo','Antes','Depois','Motivo','Usuário','Estado']);v.addWidget(self.history_table,1);v.addWidget(button('Desfazer alteração selecionada',self.undo))
    def undo(self):
        row=self.history_table.currentRow()
        if row<0:return
        if QMessageBox.question(self,'Desfazer','Restaurar o valor anterior desta alteração? Será criado um backup antes da operação.')==QMessageBox.Yes:self.guard(lambda:self.service.undo(self.company,self.history_rows[row].id));self.refresh()
    def build_export(self):
        v=self.pages[9][1];v.addWidget(label('Excel do escritório, nas nove colunas originais.','Subtitle'));v.addWidget(label('Exporta somente a planilha selecionada. O filtro de busca não limita as linhas exportadas.','Muted'))
        self.validation=QTextEdit();self.validation.setReadOnly(True);v.addWidget(self.validation,1)
        self.allow_pending=QCheckBox('Autorizo exportar com as pendências listadas, para conferência.');v.addWidget(self.allow_pending)
        h=QHBoxLayout();h.addWidget(button('Atualizar validação',self.refresh));h.addWidget(button('Gerar Excel…',self.export,True));h.addStretch();v.addLayout(h)
    def export(self):
        if not self.period():QMessageBox.warning(self,'Competência','Selecione uma competência específica no topo.');return
        path,_=QFileDialog.getSaveFileName(self,'Exportar lançamentos',f'Baixa de Boletos - {self.period()}.xlsx','Excel (*.xlsx)')
        if not path:return
        rows=self.scoped_entries();result=self.guard(lambda:self.service.export(self.company,self.period(),path,allow_pending=self.allow_pending.isChecked(),entry_ids=[e.id for e in rows]))
        if result:QMessageBox.information(self,'Exportado',f'Arquivo criado:\n{result}\n\nO relatório de conferência fica ao lado do Excel. As fórmulas de histórico são recalculadas ao abrir no Excel.')
    def build_settings(self):
        v=self.pages[10][1];v.addWidget(label('Dados locais e cópias de segurança','Subtitle'));v.addWidget(label(str(self.service.db.directory),'Muted'));v.addWidget(button('Criar backup agora',self.backup));v.addWidget(button('Abrir pasta de dados',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.service.db.directory)))));v.addWidget(button('Restaurar backup…',self.restore));v.addStretch();v.addWidget(label('O backup SQLite contém os cadastros e lançamentos. Para mover o aplicativo, copie a pasta de dados inteira: ela inclui as planilhas originais preservadas. Não há conexão de escrita com o Alterdata.','Muted'))
    def backup(self):
        result=self.guard(lambda:self.service.db.backup())
        if result:QMessageBox.information(self,'Backup criado',str(result))
    def restore(self):
        path,_=QFileDialog.getOpenFileName(self,'Restaurar banco',str(self.service.db.backups),'Backup (*.sqlite3)')
        if path and QMessageBox.warning(self,'Restaurar','Substituir os dados atuais por este backup? O estado atual será guardado em outro backup.',QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes:
            result=self.guard(lambda:self.service.db.restore(path))
            if result:self.reload_companies()
    def refresh(self,*args):
        if not self.company or not self.plan:return
        rows=self.scoped_entries();issues=self.service.validate(self.company,rows)
        shown=[e for e in rows if not self.search.text() or normalize(self.search.text()) in normalize(' '.join(str(getattr(e,k) or '') for k in ('supplier_name','document','description','bank_name','debit','credit','group_id')))]
        if self.status_filter.currentIndex()==1:shown=[e for e in shown if e.id in issues]
        if self.status_filter.currentIndex()==2:shown=[e for e in shown if e.id not in issues]
        display_total=sum(e.amount_cents or 0 for e in shown if json.loads(e.formulas_json or '{}').get('split_role') not in ('principal','charge'))
        self.model.beginResetModel();self.model.rows=shown;self.model.issues=issues;self.model.color_styles=entry_color_styles(rows);self.model.endResetModel();self.ledger.clearSelection();self.delete_button.setEnabled(False);self.ledger_summary.setText(f'{len(shown)} de {len(rows)} linhas • Total lançado: R$ {br_money(display_total)} • {len(issues)} com pendências')
        self.supplier_rows=self.service.supplier_search(self.company,self.catalog_search[4].text());populate(self.supplier_table,[(s.name,s.tax_id,'Sim' if s.active else 'Não',s.notes) for s in self.supplier_rows])
        self.account_rows=sorted(self.service.account_search(self.company,self.plan,self.catalog_search[5].text()),key=lambda a:(a.classification or '~',a.code));populate(self.account_table,[(a.code,a.classification,a.description or 'Descrição não cadastrada',account_kind(a.kind),a.cost_center,a.nature,a.origin) for a in self.account_rows]);self.account_summary.setText(f'{len(self.account_rows)} contas nesta pesquisa • Chamada é o código utilizado em débito e crédito. Abra um cadastro para ver todos os dados recebidos do Alterdata.')
        self.bank_rows=[b for b in self.service.banks(self.company,self.plan) if normalize(self.catalog_search[6].text()) in normalize(b.name+' '+b.bank)];populate(self.bank_table,[(b.name,b.bank,b.agency,b.number,b.credit) for b in self.bank_rows])
        suppliers={s.id:s.name for s in self.service.supplier_search(self.company)}
        self.rule_rows=[r for r in self.service.bank_rules(self.company,self.plan) if normalize(self.catalog_search[7].text()) in normalize(' '.join([r.contains,suppliers.get(r.supplier_id,''),r.debit,r.credit]))];populate(self.rule_table,[(r.id,r.contains or 'Qualquer conta',suppliers.get(r.supplier_id,'Qualquer fornecedor'),r.debit or '—',r.credit or '—','Ativa' if r.active else 'Desativada') for r in self.rule_rows])
        self.history_rows=self.service.decisions(self.company);populate(self.history_table,[(d.id,d.created_at.strftime('%d/%m %H:%M'),d.entry_id,d.field,d.before,d.after,d.reason,d.user,'Desfeita' if d.undone else 'Registrada') for d in self.history_rows])
        configured=[w for w in self.service.workbooks(self.company,self.plan) if w.mode!='manual'];all_rows=self.service.entries(self.company);counts={}
        for e in all_rows:counts[e.workbook_id]=counts.get(e.workbook_id,0)+1
        populate(self.history_books,[(w.name,w.period,w.mode,counts.get(w.id,0)) for w in configured])
        lines=[f'{len(rows)} lançamentos • {len(issues)} com pendências.','']
        for e in rows:
            if e.id in issues:lines.append(f'#{e.id} — {e.supplier_name or "Sem fornecedor"}: '+ '; '.join(issues[e.id]))
        if not issues:lines.append('Nenhuma pendência encontrada.' if rows else 'Nenhum lançamento nesta competência.')
        self.validation.setPlainText('\n'.join(lines))
        from .parcelamentos_ui import refresh_page
        refresh_page(self)
