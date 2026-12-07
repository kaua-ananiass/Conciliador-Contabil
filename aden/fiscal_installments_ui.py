"""Conferência entre nota e boleto, com criação explícita do cadastro de parcelas."""
from PySide6.QtCore import QObject,Qt
from PySide6.QtWidgets import QDialog,QFrame,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,QLineEdit,QSpinBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QMessageBox
from .domain import money,br_money
from .parcelamentos import document_matches,suggest_installment_count,calculated_installments

def note_signature(note):
    return tuple((note or {}).get(key) for key in ('record_key','source_table','id','number','series','issue_date','supplier','supplier_tax_id','amount_cents','fiscal_company_code','cancelled','number_range'))

class FiscalInstallments(QObject):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.note=None
        self.card=QFrame();self.card.setObjectName('Card');layout=QVBoxLayout(self.card);layout.setContentsMargins(10,10,10,10)
        self.status=QLabel('Selecione uma nota no Fiscal para comparar com o valor do boleto.');self.status.setWordWrap(True);self.status.setTextFormat(Qt.PlainText);layout.addWidget(self.status)
        self.button=QPushButton('Criar parcelamento da nota');self.button.setEnabled(False);self.button.setAutoDefault(False);self.button.clicked.connect(self.open);layout.addWidget(self.button)
        for field in (owner.inputs['document'],owner.inputs['amount'],owner.principal_input):field.textChanged.connect(self.refresh)
        owner.has_interest.toggled.connect(self.refresh)
    def boleto_value(self):
        try:return money(self.owner.principal_input.text() if self.owner.has_interest.isChecked() else self.owner.inputs['amount'].text())
        except ValueError:return None
    def set_note(self,note):self.note=dict(note);self.refresh()
    def refresh(self,*args):
        self.button.setEnabled(False)
        if self.note and not document_matches(self.owner.inputs['document'].text(),self.note['number']):self.note=None
        if not self.note:self.status.setText('Selecione uma nota no Fiscal para comparar com o valor do boleto.');return
        note=self.note;invoice=note.get('amount_cents');boleto=self.boleto_value();prefix=f"Nota {note['number']} selecionada: R$ {br_money(invoice)}. "
        if self.owner.installment_id:self.status.setText(prefix+'Uma parcela já está vinculada. Use o cadastro existente.');return
        if note.get('number_range') or str(note.get('cancelled','')).upper() in ('S','TRUE','1'):self.status.setText(prefix+'Confira o registro individual e a situação da nota antes de criar parcelas.');return
        if type(invoice) is not int or invoice<=0:self.status.setText('Nota sem um valor positivo para calcular o parcelamento.');return
        if boleto is None or boleto<=0:self.status.setText(prefix+'Informe o valor do boleto'+(' sem juros' if self.owner.has_interest.isChecked() else '')+' no lançamento.');return
        if boleto==invoice:self.status.setText(prefix+'O boleto coincide com o valor da nota.');return
        if boleto>invoice:self.status.setText(prefix+'O boleto supera a nota; confira juros, acréscimos ou a nota selecionada.');return
        count=suggest_installment_count(invoice,boleto);hint=f'Possível parcelamento em {count} vezes; confira no boleto.' if count else 'Valores diferentes: pode ser parcela, desconto ou outro ajuste. Informe a quantidade após conferir.'
        amount_label='Principal do boleto, sem juros' if self.owner.has_interest.isChecked() else 'Boleto'
        self.status.setText(prefix+f'{amount_label}: R$ {br_money(boleto)}. '+hint);self.button.setEnabled(True)
    def open(self):
        self.refresh()
        if not self.button.isEnabled():return
        dialog=FiscalInstallmentDialog(self)
        if not dialog.exec() or not dialog.created:return
        owner=self.owner;owner.refresh_installments();index=owner.installment_combo.findData(dialog.created['current_id'])
        if index>=0:owner.installment_combo.setCurrentIndex(index);owner.use_installment()
        self.refresh()

class FiscalInstallmentDialog(QDialog):
    def __init__(self,helper):
        super().__init__(helper.owner);self.helper=helper;self.owner=helper.owner;self.note=dict(helper.note);self.boleto_cents=helper.boleto_value();self.created=None;self.setWindowTitle('Criar parcelamento da nota');self.resize(690,590)
        root=QVBoxLayout(self);title=QLabel('Calcular e cadastrar parcelas');title.setObjectName('Title');root.addWidget(title)
        amount_label='Principal do boleto (sem juros)' if self.owner.has_interest.isChecked() else 'Boleto atual'
        info=QLabel(f"Nota {self.note['number']} · {self.note.get('source','Fiscal')}\nTotal da nota: R$ {br_money(self.note['amount_cents'])} · {amount_label}: R$ {br_money(self.boleto_cents)}");info.setTextFormat(Qt.PlainText);info.setWordWrap(True);root.addWidget(info)
        form=QFormLayout();source_supplier=self.note.get('supplier','');self.supplier=QLineEdit(source_supplier if not source_supplier.startswith('Participante sem cadastro') else self.owner.inputs['supplier_name'].text());self.supplier.setReadOnly(bool(source_supplier and not source_supplier.startswith('Participante sem cadastro')));form.addRow('Fornecedor / cliente',self.supplier)
        self.quantity=QSpinBox();self.quantity.setObjectName('fiscalInstallmentQuantity');self.quantity.setRange(0,360);self.quantity.setSpecialValueText('Informe a quantidade');self.quantity.setValue(suggest_installment_count(self.note['amount_cents'],self.boleto_cents) or 0);form.addRow('Quantidade de parcelas',self.quantity)
        self.current=QSpinBox();self.current.setObjectName('fiscalCurrentInstallment');self.current.setRange(1,360);form.addRow('Este boleto é a parcela',self.current);root.addLayout(form)
        hint=QLabel('O boleto atual mantém seu valor. As outras parcelas usam esse valor como base; o saldo é ajustado na última outra parcela. Confira os boletos antes de cadastrar.');hint.setWordWrap(True);root.addWidget(hint)
        self.grid=QTableWidget(0,3);self.grid.setHorizontalHeaderLabels(['Parcela','Valor calculado','Observação']);self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.grid.verticalHeader().hide();self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers);root.addWidget(self.grid,1)
        self.summary=QLabel();self.summary.setTextFormat(Qt.PlainText);self.summary.setWordWrap(True);root.addWidget(self.summary)
        note=QLabel('Cadastra as parcelas como referência e vincula a atual ao formulário. O lançamento só será gravado em Salvar lançamento. Nenhuma data futura ou pagamento é presumido.');note.setWordWrap(True);root.addWidget(note)
        footer=QHBoxLayout();cancel=QPushButton('Cancelar');cancel.clicked.connect(self.reject);footer.addWidget(cancel);footer.addStretch();self.create_button=QPushButton('Criar e usar parcela atual');self.create_button.setObjectName('Primary');self.create_button.clicked.connect(self.create_contract);footer.addWidget(self.create_button);root.addLayout(footer)
        self.quantity.valueChanged.connect(self.refresh);self.current.valueChanged.connect(self.refresh);self.supplier.textChanged.connect(self.refresh)
        for button in self.findChildren(QPushButton):button.setAutoDefault(False)
        self.refresh()
    def refresh(self,*args):
        count=self.quantity.value();self.current.setMaximum(count or 360);self.grid.setRowCount(0);self.create_button.setEnabled(False)
        try:
            amounts=calculated_installments(self.note['amount_cents'],self.boleto_cents,count,self.current.value())
            if not self.supplier.text().strip():raise ValueError('Informe o fornecedor para identificar o parcelamento.')
            self.grid.setRowCount(count)
            for row,amount in enumerate(amounts):
                message='Boleto atual' if row+1==self.current.value() else 'Saldo ajustado' if amount!=self.boleto_cents else 'Calculada — conferir boleto'
                for col,value in enumerate((f'{row+1}/{count}',br_money(amount),message)):self.grid.setItem(row,col,QTableWidgetItem(value))
            self.summary.setText(f'Soma das parcelas: R$ {br_money(sum(amounts))} · Total da nota: R$ {br_money(self.note["amount_cents"])}. Nenhuma diferença pendente.');self.create_button.setEnabled(True)
        except ValueError as error:self.summary.setText('Informe a quantidade de parcelas.' if count<2 else str(error))
    def create_contract(self):
        try:
            self.refresh()
            if not self.create_button.isEnabled():return
            if note_signature(self.helper.note)!=note_signature(self.note) or self.helper.boleto_value()!=self.boleto_cents or not document_matches(self.owner.inputs['document'].text(),self.note['number']):raise ValueError('Os dados do lançamento mudaram. Feche e confira novamente a nota e o boleto.')
            self.created=self.owner.service.create_fiscal_installment_contract(self.owner.company,self.owner.plan,self.note,self.quantity.value(),self.current.value(),self.boleto_cents,self.supplier.text())
            self.accept()
        except Exception as error:QMessageBox.warning(self,'Confira o parcelamento',str(error))
