"""Compact payment presentation; accounting and persistence stay in Service."""
import os
from PySide6.QtCore import QObject, QEvent, Qt, QPropertyAnimation, QEasingCurve, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QFrame, QFormLayout, QGraphicsOpacityEffect, QMenu, QCheckBox, QApplication)
from .domain import money, br_money


def motion_enabled():
    if os.environ.get('ADEN_REDUCED_MOTION') == '1': return False
    if os.name == 'nt':
        try:
            import ctypes
            enabled=ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(enabled),0):return bool(enabled.value)
        except Exception: pass
    return True


def text(value, name='PaymentMuted'):
    label=QLabel(value);label.setObjectName(name);label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    return label


class Disclosure(QWidget):
    """A keyboard-accessible reveal without a separate, competing sidebar."""
    def __init__(self,title,body,parent=None):
        super().__init__(parent);self.opened=False;self.body=body
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        self.toggle=QPushButton('\u203a  '+title);self.toggle.setObjectName('PaymentDisclosure')
        self.title=title;self.toggle.setCheckable(True);self.toggle.setAutoDefault(False)
        self.toggle.setAccessibleName(title);self.toggle.toggled.connect(self.set_open)
        self.reveal=QWidget();inner=QVBoxLayout(self.reveal);inner.setContentsMargins(0,8,0,12);inner.addWidget(body)
        self.reveal.setMaximumHeight(0);self.reveal.hide();layout.addWidget(self.toggle);layout.addWidget(self.reveal)
        self.animation=QPropertyAnimation(self.reveal,b'maximumHeight',self)
        self.animation.setEasingCurve(QEasingCurve.OutCubic);self.animation.setDuration(220)
        self.animation.finished.connect(self.finished)
    def set_open(self,opened):
        self.opened=bool(opened);self.toggle.setChecked(self.opened)
        self.toggle.setText(('\u2304' if self.opened else '\u203a')+'  '+self.title)
        self.animation.stop();height=max(1,self.reveal.sizeHint().height())
        if not motion_enabled():
            self.reveal.setVisible(self.opened);self.reveal.setMaximumHeight(16777215 if self.opened else 0);return
        current=self.reveal.height() if self.reveal.isVisible() else 0
        self.reveal.show();self.animation.setStartValue(current);self.animation.setEndValue(height if self.opened else 0);self.animation.start()
    def finished(self):
        if self.opened:self.reveal.setMaximumHeight(16777215)
        else:self.reveal.hide()


class PaymentPresentation(QObject):
    def __init__(self,owner,left,side,columns):
        super().__init__(owner);self.owner=owner;d=owner
        d.setObjectName('PaymentDialog');d.setWindowTitle('Novo pagamento' if not d.entry or d.duplicate else 'Editar pagamento')
        screen=d.screen().availableGeometry()
        d.resize(min(1040,screen.width()-40),min(840,screen.height()-64));d.setMinimumSize(820,600)
        root=d.layout();root.setContentsMargins(28,22,28,20);root.setSpacing(14)
        for _ in range(2):
            item=root.takeAt(0)
            if item.widget():item.widget().hide()
        self.title=text('Novo pagamento' if not d.entry or d.duplicate else 'Editar pagamento','PaymentTitle')
        self.back=QPushButton('\u2190 Pagamento');self.back.setObjectName('PaymentLink');self.back.setAutoDefault(False)
        self.back.clicked.connect(lambda:d.entry_tabs.setCurrentIndex(0))
        header=QHBoxLayout();header.addWidget(self.back);header.addWidget(self.title,1)
        company=next((c.name for c in d.service.companies() if c.id==d.company),'Empresa atual')
        self.context=text(company+'  \u00b7  '+d.period.text(),'PaymentContext');self.context.setMinimumWidth(220);self.context.setMaximumWidth(420)
        header.addWidget(self.context);root.insertLayout(0,header)
        self.subtitle=text('Registre o pagamento. Complete a composi\u00e7\u00e3o quando precisar.');root.insertWidget(1,self.subtitle)
        d.entry_tabs.tabBar().hide();d.data_layout.setContentsMargins(0,0,0,0);d.data_layout.setSpacing(14)
        d.data_layout.removeItem(columns);columns.removeItem(side);side.setParent(None);left.hide()
        self.old_columns=columns;self.old_left=left
        self.help_body=QWidget();self.help_body.setLayout(side);side.setContentsMargins(12,10,12,12);side.setSpacing(9)
        d.suggestion.setMaximumHeight(130);d.suggestion.setMinimumHeight(90)
        d.fiscal_name_button.setParent(self.help_body);side.insertWidget(0,d.fiscal_name_button)
        d.fiscal_lookup.button.setParent(self.help_body);side.insertWidget(0,d.fiscal_lookup.button)
        d.fiscal_lookup.status.setParent(self.help_body);side.insertWidget(1,d.fiscal_lookup.status)
        self.form=QWidget();self.form.setObjectName('PaymentForm');grid=QGridLayout(self.form)
        grid.setContentsMargins(0,0,0,0);grid.setHorizontalSpacing(16);grid.setVerticalSpacing(14)
        grid.setColumnStretch(0,1);grid.setColumnStretch(1,1);grid.setColumnStretch(2,1)
        def field(key,title,row,column,span=1):
            box=QWidget();v=QVBoxLayout(box);v.setContentsMargins(0,0,0,0);v.setSpacing(6)
            caption=text(title,'PaymentFieldLabel');v.addWidget(caption);v.addWidget(d.inputs[key]);grid.addWidget(box,row,column,1,span)
            if key=='amount':d.amount_label=caption
        field('payment_date','Data do pagamento',0,0)
        field('supplier_name','Fornecedor',0,1,2)
        field('document','Documento',1,0)
        field('description','Descri\u00e7\u00e3o complementar',1,1,2)
        field('bank_name','Conta pagadora',2,0,2)
        field('amount','Total efetivamente pago',2,2)
        d.data_layout.addWidget(self.form)
        composition=QHBoxLayout();composition.addWidget(text('Composi\u00e7\u00e3o','PaymentSection'),1)
        self.add_detail=QPushButton('+ Adicionar detalhe');self.add_detail.setObjectName('PaymentLink');self.add_detail.setAutoDefault(False)
        self.menu=QMenu(self.add_detail);self.interest_action=self.menu.addAction('Juros e acr\u00e9scimos',self.open_interest)
        self.notes_action=self.menu.addAction('V\u00e1rias notas no mesmo pagamento',self.open_notes)
        self.menu.aboutToShow.connect(self.menu_state);self.add_detail.setMenu(self.menu);composition.addWidget(self.add_detail)
        d.data_layout.addLayout(composition)
        self.accounts=QWidget();account_grid=QHBoxLayout(self.accounts);account_grid.setContentsMargins(0,0,0,0);account_grid.setSpacing(16)
        self.account_names={}
        for key,caption in [('debit','D\u00e9bito'),('credit','Cr\u00e9dito')]:
            box=QFrame();box.setObjectName('PaymentAccount');v=QVBoxLayout(box);v.setContentsMargins(14,12,14,12);v.setSpacing(6)
            v.addWidget(text(caption,'PaymentFieldLabel'));line=QHBoxLayout();line.setSpacing(6);line.addWidget(d.inputs[key],1)
            pick=QPushButton('Pesquisar');pick.setObjectName('PaymentLink');pick.setAutoDefault(False);pick.clicked.connect(lambda checked=False,k=key:d.pick(k));line.addWidget(pick)
            line.addWidget(d.history_account_buttons[key]);v.addLayout(line)
            self.account_names[key]=text('Selecione uma conta','PaymentAccountName');v.addWidget(self.account_names[key]);account_grid.addWidget(box,1)
        d.data_layout.addWidget(self.accounts)
        self.preview=text('','PaymentHistoryPreview');d.data_layout.addWidget(self.preview)
        advanced=QWidget();av=QFormLayout(advanced);av.setContentsMargins(12,6,12,8);av.setSpacing(10)
        av.addRow('Complemento hist\u00f3rico',d.inputs['history']);av.addRow(d.history_auto)
        av.addRow('Tipo de opera\u00e7\u00e3o',d.operation);av.addRow('Grupo existente',d.group)
        av.addRow(d.has_interest);av.addRow(d.rule_feedback)
        self.advanced=Disclosure('Hist\u00f3rico e op\u00e7\u00f5es avan\u00e7adas',advanced)
        self.helpers=Disclosure('Notas fiscais, parcelas e sugest\u00f5es',self.help_body)
        d.data_layout.addWidget(self.advanced);d.data_layout.addWidget(self.helpers);d.data_layout.addWidget(d.reviewed);d.data_layout.addStretch(1)
        d.period.hide();d.account_info.hide();d.reviewed.setObjectName('PaymentReviewed')
        self.summary=QFrame();self.summary.setObjectName('PaymentSummary');bar=QHBoxLayout(self.summary);bar.setContentsMargins(16,12,16,12);bar.setSpacing(24)
        self.debit_total=text('','PaymentTotal');self.credit_total=text('','PaymentTotal');self.balance=text('','PaymentBalance')
        bar.addWidget(self.debit_total);bar.addWidget(self.credit_total);bar.addStretch();bar.addWidget(self.balance)
        root.insertWidget(root.count()-1,self.summary)
        footer=root.itemAt(root.count()-1).layout();self.save_next=None
        for i in range(footer.count()):
            item=footer.itemAt(i);b=item.widget()
            if not isinstance(b,QPushButton):continue
            b.setMinimumHeight(22)
            if b.text()=='Salvar e novo':b.setText('Salvar e novo  \u00b7  F9');b.setObjectName('PaymentPrimary');self.save_next=b
            elif b.text()=='Salvar lan\u00e7amento':b.setText('Salvar');b.setObjectName('PaymentSecondary')
            else:b.setObjectName('PaymentLink')
        self.retain=QCheckBox('Manter data e banco');self.retain.setChecked(True);self.retain.setToolTip('Aplica-se a Salvar e novo. A empresa continua sendo a selecionada.');footer.insertWidget(1,self.retain)
        self.remove_detail=QPushButton('Remover detalhamento');self.remove_detail.setObjectName('PaymentLink');self.remove_detail.setAutoDefault(False);self.remove_detail.clicked.connect(self.remove_composition);footer.insertWidget(2,self.remove_detail)
        self.catalog={a.code:a for a in d.service.account_search(d.company,d.plan)}
        for control in d.inputs.values():control.textChanged.connect(self.refresh)
        for control in (d.principal_input,d.total_input):control.textChanged.connect(self.refresh)
        d.charge_table.cellChanged.connect(self.refresh);d.multiple.table.cellChanged.connect(self.refresh)
        d.has_interest.toggled.connect(self.refresh);d.multiple.enabled.toggled.connect(self.refresh)
        d.entry_tabs.currentChanged.connect(self.page_changed);d.installEventFilter(self)
        from PySide6.QtGui import QShortcut,QKeySequence
        self.save_shortcut=QShortcut(QKeySequence('F9'),d);self.save_shortcut.activated.connect(lambda:d.save(True))
        self.refresh();self.page_changed(d.entry_tabs.currentIndex())
        for b in d.findChildren(QPushButton):
            b.setAutoDefault(False);b.setDefault(False);b.style().unpolish(b);b.style().polish(b)
        d.entry_fields=[d.inputs[k] for k in ('payment_date','supplier_name','document','description','bank_name','amount','debit','credit','history')]+[d.operation,d.group,d.reviewed]
        for previous,next_field in zip(d.entry_fields,d.entry_fields[1:]):d.setTabOrder(previous,next_field)
    def menu_state(self):
        self.interest_action.setEnabled(self.owner.has_interest.isEnabled());self.notes_action.setEnabled(self.owner.entry_tabs.isTabEnabled(self.owner.multiple.index))
    def open_interest(self):
        self.owner.has_interest.setChecked(True);self.owner.entry_tabs.setCurrentIndex(1)
    def open_notes(self):
        self.owner.multiple.enabled.setChecked(True);self.owner.entry_tabs.setCurrentIndex(self.owner.multiple.index)
    def remove_composition(self):
        if self.owner.multiple_state and self.owner.entry and not self.owner.duplicate:return
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(self.owner,'Remover detalhamento','Voltar ao pagamento simples? A altera\u00e7\u00e3o s\u00f3 ser\u00e1 gravada ao salvar.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        if self.owner.multiple.enabled.isChecked():self.owner.multiple.enabled.setChecked(False)
        if self.owner.has_interest.isChecked():self.owner.has_interest.setChecked(False)
        self.owner.entry_tabs.setCurrentIndex(0);self.refresh()
    def page_changed(self,index):
        self.back.setVisible(index!=0);self.remove_detail.setVisible(index!=0 and not (self.owner.multiple_state and self.owner.entry and not self.owner.duplicate))
        self.title.setText('Compor juros e acr\u00e9scimos' if index==1 else 'Compor notas do pagamento' if index==self.owner.multiple.index else 'Editar pagamento' if self.owner.entry and not self.owner.duplicate else 'Novo pagamento')
        self.refresh()
    def refresh(self,*args):
        d=self.owner
        self.preview.setText('Hist\u00f3rico  \u00b7  '+(d.inputs['history'].text() or 'Ser\u00e1 montado com os dados do pagamento.'))
        for key,label in self.account_names.items():
            code=d.inputs[key].text().strip();account=self.catalog.get(code)
            label.setText(account.description if account else 'Conta pendente de confer\u00eancia' if code else 'Selecione uma conta')
        try:
            total=money(d.inputs['amount'].text()) or 0
            if d.multiple.enabled.isChecked():
                side=d.multiple.side.currentData();parts=sum(money(row['amount'].text()) or 0 for row in d.multiple.rows)
                debits,credits=(parts,total) if side=='debit' else (total,parts)
            elif d.has_interest.isChecked():
                _,principal,extra=d.interest_amounts();parts=(principal or 0)+extra
                debits,credits=(parts,total) if d.charge_side.currentData()=='debit' else (total,parts)
            else:debits=total if d.inputs['debit'].text().strip() else 0;credits=total if d.inputs['credit'].text().strip() else 0
            self.debit_total.setText('D\u00e9bitos  '+br_money(debits));self.credit_total.setText('Cr\u00e9ditos  '+br_money(credits))
            difference=debits-credits
            self.balance.setText('Diferen\u00e7a  '+br_money(abs(difference)) if difference else 'Valores equilibrados' if total and (debits or credits) else 'Selecione as contas' if total else 'Informe o valor pago')
            self.balance.setProperty('balanced',bool(total and (debits or credits) and not difference));self.balance.style().unpolish(self.balance);self.balance.style().polish(self.balance)
        except ValueError:self.balance.setText('Confira os valores');self.balance.setProperty('balanced',False)
    def eventFilter(self,watched,event):
        if watched is self.owner and event.type()==QEvent.Show and motion_enabled():
            effect=QGraphicsOpacityEffect(self.owner.entry_tabs);self.owner.entry_tabs.setGraphicsEffect(effect)
            self.appear=QPropertyAnimation(effect,b'opacity',self);self.appear.setDuration(180);self.appear.setStartValue(.25);self.appear.setEndValue(1);self.appear.setEasingCurve(QEasingCurve.OutCubic);self.appear.start()
        return False
