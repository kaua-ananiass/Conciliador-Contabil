"""Editor das notas que compõem um único boleto."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,QCheckBox,QComboBox,QTableWidget,QHeaderView,QAbstractItemView
from .inputs import MoneyInput
from .domain import money,br_money

class MultipleEntries:
    def __init__(self,owner):
        from .ui import label,button
        self.owner=owner;self.rows=[];self.ids=[];self.page=QWidget();layout=QVBoxLayout(self.page)
        layout.addWidget(label('Um boleto, várias notas','Title'))
        layout.addWidget(label('Informe o total em Dados do lançamento ou abaixo. O Aden cria uma linha do total e uma por nota, no mesmo grupo. Data, banco e competência são compartilhados.','Muted'))
        self.enabled=QCheckBox('Dividir o total entre várias notas');layout.addWidget(self.enabled)
        self.content=QWidget();body=QVBoxLayout(self.content);body.setContentsMargins(0,4,0,0);layout.addWidget(self.content,1)
        form=QFormLayout();self.total=MoneyInput(owner.inputs['amount'].text());form.addRow('Total do boleto',self.total)
        self.side=QComboBox();self.side.addItem('Pagamento: notas no débito, total no crédito','debit');self.side.addItem('Recebimento: notas no crédito, total no débito','credit');form.addRow('Tipo',self.side)
        self.account=QLineEdit();self.account.setPlaceholderText('Opcional — banco / contrapartida do total');account_row=QWidget();line=QHBoxLayout(account_row);line.setContentsMargins(0,0,0,0);line.addWidget(self.account,1);line.addWidget(button('Pesquisar',lambda:owner.pick_charge(self.account)));form.addRow('Conta do total',account_row);body.addLayout(form)
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Número da nota','Fornecedor (opcional)','Descrição (opcional)','Valor da nota','Conta da nota']);self.table.verticalHeader().hide();self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setMinimumHeight(230);body.addWidget(self.table,1)
        actions=QHBoxLayout();actions.addWidget(button('+ Adicionar nota',self.add));actions.addWidget(button('Remover nota selecionada',self.remove));actions.addStretch();body.addLayout(actions)
        self.balance=label('','Subtitle');body.addWidget(self.balance);body.addWidget(label('Fornecedor vazio usa o fornecedor do boleto. Cada nota terá seu próprio histórico automático. Contas vazias ficam pendentes para conferência.','Muted'))
        self.index=owner.entry_tabs.addTab(self.page,'Lançamentos múltiplos')
        self.total.textChanged.connect(self.sync_total);owner.inputs['amount'].textChanged.connect(self.from_total)
        self.side.currentIndexChanged.connect(self.sync_account);self.account.textChanged.connect(self.write_account)
        for key in ('debit','credit'):owner.inputs[key].textChanged.connect(self.read_account)
        self.enabled.toggled.connect(self.toggle);owner.has_interest.toggled.connect(self.interest_changed)
        state=owner.multiple_state
        if state:
            self.side.setCurrentIndex(self.side.findData(state['side']))
            for entry in [state['principal']]+[n['entry'] for n in state['charges']]:
                self.add(dict(entry_id=entry.id,document=entry.document,supplier_name=entry.supplier_name,description=entry.description,amount=br_money(entry.amount_cents),code=getattr(entry,state['side'])))
            self.enabled.setChecked(True);self.enabled.setEnabled(False)
        else:self.add();self.add();self.toggle(False)
        self.sync_account();self.interest_changed(owner.has_interest.isChecked());self.update()
        if state:owner.entry_tabs.setCurrentIndex(self.index)

    def add(self,data=None):
        from .ui import button
        data=data if isinstance(data,dict) else {};row=self.table.rowCount();self.table.insertRow(row)
        fields={key:MoneyInput(data.get(key,'')) if key=='amount' else QLineEdit(data.get(key,'')) for key in ('document','supplier_name','description','amount','code')}
        fields['supplier_name'].setPlaceholderText('Mesmo do boleto');fields['code'].setPlaceholderText('Opcional')
        for column,key in enumerate(('document','supplier_name','description','amount','code')):
            field=fields[key];field.installEventFilter(self.owner)
            if key=='code':
                cell=QWidget();line=QHBoxLayout(cell);line.setContentsMargins(3,3,3,3);line.addWidget(field,1);pick=button('…',lambda checked=False,c=field:self.owner.pick_charge(c));pick.setFixedWidth(34);pick.setToolTip('Pesquisar conta da nota');pick.setAutoDefault(False);line.addWidget(pick);self.table.setCellWidget(row,column,cell)
            else:self.table.setCellWidget(row,column,field)
            field.textChanged.connect(self.update)
        self.table.setRowHeight(row,52);self.rows.append(fields);self.ids.append(data.get('entry_id'));self.table.selectRow(row);self.update()

    def remove(self):
        row=self.table.currentRow()
        if row<0:return
        self.rows.pop(row);self.ids.pop(row);self.table.removeRow(row);self.update()

    def payload(self):return [dict({key:control.text().strip() for key,control in row.items()},entry_id=None if self.owner.duplicate else identifier) for row,identifier in zip(self.rows,self.ids)]
    def toggle(self,enabled):
        self.content.setEnabled(enabled);self.owner.has_interest.setEnabled(not enabled);self.owner.group.setReadOnly(enabled or self.owner.has_interest.isChecked())
        if enabled:self.owner.amount_label.setText('Valor total do boleto')
        else:self.owner.update_charge_preview()
        if enabled:
            self.owner.has_interest.setChecked(False);self.owner.entry_tabs.setTabEnabled(1,False)
        self.update()
    def interest_changed(self,enabled):self.owner.entry_tabs.setTabEnabled(self.index,not enabled)
    def from_total(self):
        self.total.blockSignals(True);self.total.setText(self.owner.inputs['amount'].text());self.total.blockSignals(False);self.update()
    def sync_total(self):self.owner.inputs['amount'].setText(self.total.text());self.update()
    def read_account(self):
        key='credit' if self.side.currentData()=='debit' else 'debit';self.account.blockSignals(True);self.account.setText(self.owner.inputs[key].text());self.account.blockSignals(False)
    def sync_account(self):self.read_account()
    def write_account(self):
        key='credit' if self.side.currentData()=='debit' else 'debit';self.owner.inputs[key].setText(self.account.text())
    def update(self,*args):
        if not hasattr(self,'balance'):return
        try:
            total=money(self.total.text()) or 0;distributed=sum(money(row['amount'].text()) or 0 for row in self.rows);remaining=total-distributed
            status='Soma conferida' if remaining==0 and total>0 else ('Falta distribuir: R$ '+br_money(remaining) if remaining>=0 else 'Acima do total: R$ '+br_money(-remaining))
            self.balance.setText(f"Total: R$ {br_money(total)}  ·  Notas: R$ {br_money(distributed)}  ·  {status}\nAo salvar: 1 lançamento do total + {len(self.rows)} lançamento(s) de notas.")
        except ValueError:self.balance.setText('Confira os valores das notas.')
        if hasattr(self.owner,'payment_view'):self.owner.payment_view.refresh()
    def reset(self):
        self.enabled.setEnabled(True);self.enabled.setChecked(False);self.rows=[];self.ids=[];self.table.setRowCount(0);self.add();self.add()
