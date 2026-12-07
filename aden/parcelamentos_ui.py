"""Telas do cadastro de parcelamentos e seleção explícita no lançamento."""
import json
from pathlib import Path
from PySide6.QtCore import Qt,QEvent
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,QSpinBox,QDialogButtonBox,QFileDialog,QMessageBox,QCompleter,QPushButton,QTextEdit,QInputDialog
from .ui import button,label,table,populate
from .inputs import DateInput,MoneyInput
from .domain import br_money,money

def build_page(w):
    v=w.pages[11][1];v.addWidget(label('Referência para identificar parcelas pelo documento. Datas importadas representam pagamentos já realizados.','Muted'))
    h=QHBoxLayout();w.installment_search=QLineEdit();w.installment_search.setPlaceholderText('Buscar documento ou fornecedor…');w.installment_search.textChanged.connect(lambda:refresh_page(w));h.addWidget(w.installment_search,1)
    h.addWidget(button('Importar / atualizar Excel…',lambda:import_file(w)));h.addWidget(button('Vincular Excel',lambda:link_excel(w)));h.addWidget(button('Sincronizar Excel',lambda:refresh_page(w)));h.addWidget(button('+ Novo parcelamento',lambda:new_contract(w),True));v.addLayout(h)
    w.installment_table=table(['Documento','Fornecedor','Parcela','Valor da parcela','Pago em (fonte)','Observação']);v.addWidget(w.installment_table,1)
    h=QHBoxLayout();h.addWidget(button('Editar parcela selecionada',lambda:edit_part(w)));h.addWidget(button('Atualizar lista',lambda:refresh_page(w)));h.addWidget(button('Conferência da fonte',lambda:show_import_report(w)));v.addLayout(h)
    w.installment_summary=label('','Muted');v.addWidget(w.installment_summary)
    w.installment_excel_status=label('','Muted');v.addWidget(w.installment_excel_status)
    v.addWidget(label('O Excel vinculado recebe pagamentos e novos parcelamentos, com backup. Reimportar preserva edições locais. Nenhum lançamento futuro é criado.','Muted'))

def refresh_page(w):
    if not w.company or not w.plan:return
    try:w.installment_excel_status.setText(w.service.sync_installment_excel(w.company,w.plan))
    except Exception as error:
        message='Sincronização de parcelamentos pendente: '+str(error);w.installment_excel_status.setText(message);w.statusBar().showMessage(message)
    w.installment_rows=w.service.installments(w.company,w.plan,w.installment_search.text())
    populate(w.installment_table,[(r.document,r.supplier_name,f'{r.number}/{r.total}',br_money(r.amount_cents),r.paid_date.strftime('%d/%m/%Y') if r.paid_date else 'Sem pagamento registrado',r.notes) for r in w.installment_rows])
    w.installment_summary.setText(f'{len(w.installment_rows)} parcelas no filtro. Cadastre um parcelamento novo ou informe o documento no lançamento para consultar as parcelas.')

def link_excel(w):
    path,_=QFileDialog.getOpenFileName(w,'Vincular Excel de parcelamentos','','Excel (*.xlsx)')
    if not path:return
    from .parcelamentos import installment_sheets
    sheets=w.guard(lambda:installment_sheets(path))
    if not sheets:return
    sheet,ok=QInputDialog.getItem(w,'Aba de destino','Empresa: '+w.company_combo.currentText()+'\nAba que será atualizada automaticamente:',sheets,0,False)
    if not ok:return
    if QMessageBox.question(w,'Vincular Excel',f'O Aden atualizará pagamentos e acrescentará parcelas na aba “{sheet}” de {path}.\nEmpresa: {w.company_combo.currentText()}\nSerá criado backup antes de alterar. Continuar?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
    if w.guard(lambda:w.service.bind_installment_excel(w.company,w.plan,path,sheet)):refresh_page(w)

def show_import_report(w):
    path=w.service.db.directory/f'parcelamentos_importacao-{w.company}-{w.plan}.json'
    if not path.exists():QMessageBox.information(w,'Conferência','Ainda não há importação de parcelamentos para esta empresa/plano.');return
    report=json.loads(path.read_text(encoding='utf-8'));d=QDialog(w);d.setWindowTitle('Conferência da referência importada');d.resize(850,500);v=QVBoxLayout(d);v.addWidget(label(report['source_name'],'Subtitle'));text=QTextEdit();text.setReadOnly(True);text.setPlainText(f"{report['rows']} parcelas · {report['documents']} documentos.\n\n"+'\n'.join(report['issues'] or ['Nenhuma divergência detectada entre os valores da fonte.']));v.addWidget(text,1);v.addWidget(label('Os dados originais foram preservados. Estas diferenças não são corrigidas automaticamente.','Muted'));v.addWidget(button('Fechar',d.accept));d.exec()

def import_file(w):
    path,_=QFileDialog.getOpenFileName(w,'Importar referência de parcelamentos','','Excel (*.xlsx)')
    if not path:return
    from .parcelamentos import installment_sheets
    sheets=w.guard(lambda:installment_sheets(path))
    if sheets is None:return
    if not sheets:QMessageBox.warning(w,'Parcelamentos','Não encontrei uma aba com os oito cabeçalhos da planilha de referência.');return
    sheet=sheets[0]
    if len(sheets)>1:
        sheet,ok=QInputDialog.getItem(w,'Escolher aba de parcelamentos','Empresa de destino: '+w.company_combo.currentText()+'\nEscolha somente a aba dessa empresa:',sheets,0,False)
        if not ok:return
        if QMessageBox.question(w,'Confirmar empresa e aba',f'Importar a aba “{sheet}” para a empresa “{w.company_combo.currentText()}”?\nAs demais abas não serão importadas.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
    result=w.guard(lambda:w.service.import_installments(w.company,w.plan,path,sheet_name=sheet))
    if result:
        config=w.service.installment_excel_config(w.company,w.plan)
        if config and Path(config['path']).resolve()==Path(path).resolve() and config['sheet']==sheet:w.guard(lambda:w.service.bind_installment_excel(w.company,w.plan,path,sheet))
        refresh_page(w)
        message=f"Aba: {result['source_sheet']}\n{result['imported']} parcelas novas; {result['updated']} atualizadas; {result['preserved']} edições locais preservadas."
        if result['issues']:message+='\n\nObservações da fonte (sem correções automáticas):\n'+'\n'.join(result['issues'])
        QMessageBox.information(w,'Parcelamentos importados',message)

class PartDialog(QDialog):
    def __init__(self,w,part=None):
        super().__init__(w);self.w=w;self.part=part;self.setWindowTitle('Editar parcela' if part else 'Novo parcelamento');self.resize(680,530);root=QVBoxLayout(self);root.addWidget(label('Dados da parcela' if part else 'Cadastrar novo parcelamento','Title'));form=QFormLayout();self.inputs={}
        values={'document':part.document if part else '', 'supplier_name':part.supplier_name if part else '', 'issue_date':part.issue_date.strftime('%d/%m/%Y') if part and part.issue_date else '', 'invoice':br_money(part.invoice_cents) if part else '', 'amount':br_money(part.amount_cents) if part else '', 'paid_date':part.paid_date.strftime('%d/%m/%Y') if part and part.paid_date else '', 'notes':part.notes if part else ''}
        for key,caption in [('document','Número do documento'),('supplier_name','Fornecedor'),('issue_date','Data de emissão da NF'),('invoice','Valor total da NF (opcional)'),('amount','Valor desta parcela' if part else 'Valor de cada parcela')]:
            field=DateInput(values[key]) if key=='issue_date' else MoneyInput(values[key]) if key in ('amount','invoice') else QLineEdit(values[key]);self.inputs[key]=field;form.addRow(caption,field)
            if part and key in ('document','supplier_name','issue_date'):field.setReadOnly(True)
        self.total=QSpinBox();self.total.setRange(part.number if part else 2,360);self.total.setValue(part.total if part else 2);form.addRow('Total de parcelas',self.total)
        if part:
            form.addRow('Parcela',label(f'{part.number}/{part.total}'));paid=DateInput(values['paid_date']);self.inputs['paid_date']=paid;form.addRow('Data em que foi paga (opcional)',paid);self.inputs['notes']=QLineEdit(values['notes']);form.addRow('Observações',self.inputs['notes'])
        else:root.addWidget(label('As parcelas serão criadas sem data de pagamento. Você poderá ajustar o valor e a data de cada uma depois, sem inventar vencimentos.','Muted'))
        root.addLayout(form);self.preview=label('','Muted');root.addWidget(self.preview);self.total.valueChanged.connect(self.update_preview);self.inputs['amount'].textChanged.connect(self.update_preview);self.inputs['invoice'].textChanged.connect(self.update_preview);self.update_preview()
        box=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);box.accepted.connect(self.save);box.rejected.connect(self.reject);root.addWidget(box)
        for control in self.findChildren(QPushButton):control.setAutoDefault(False)
        for field in self.inputs.values():field.installEventFilter(self)
    def eventFilter(self,watched,event):
        if event.type()==QEvent.KeyPress and event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Up):
            self.focusNextPrevChild(event.key()!=Qt.Key_Up);return True
        return super().eventFilter(watched,event)
    def update_preview(self):
        amount=money(self.inputs['amount'].text());invoice=money(self.inputs['invoice'].text())
        message=f'Soma prevista: R$ {br_money((amount or 0)*self.total.value())}.'
        if invoice is not None and amount is not None and invoice!=amount*self.total.value():message+=' Difere do valor da NF; confira e ajuste as parcelas individualmente se necessário.'
        self.preview.setText(message)
    def save(self):
        try:
            data={k:v.text() for k,v in self.inputs.items()};data['total']=self.total.value()
            if self.part:data['number']=self.part.number;self.w.service.save_installment(self.w.company,self.w.plan,data,self.part.id)
            else:self.w.service.create_installment_contract(self.w.company,self.w.plan,data['document'],data['supplier_name'],data['total'],data['amount'],data['issue_date'],data['invoice'])
            self.accept()
        except Exception as error:QMessageBox.warning(self,'Confira o parcelamento',str(error))

def new_contract(w):
    PartDialog(w).exec();refresh_page(w)
def edit_part(w):
    row=w.installment_table.currentRow()
    if row<0:return
    PartDialog(w,w.installment_rows[row]).exec();refresh_page(w)
