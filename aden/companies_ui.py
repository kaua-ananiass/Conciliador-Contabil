"""Troca rápida de empresa, com busca e cadastro independente."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLineEdit,QListWidget,QListWidgetItem,QPushButton,QLabel,QMessageBox,QFormLayout
from .domain import normalize

class CompanyPicker(QDialog):
    def __init__(self,window):
        super().__init__(window);self.window=window;self.setWindowTitle('Trocar empresa');self.resize(620,470);root=QVBoxLayout(self)
        title=QLabel('Escolha a empresa para trabalhar');title.setObjectName('Title');root.addWidget(title)
        self.search=QLineEdit();self.search.setPlaceholderText('Buscar por nome, CNPJ ou código Alterdata…');root.addWidget(self.search)
        self.list=QListWidget();root.addWidget(self.list,1);hint=QLabel('Cada empresa tem seus próprios lançamentos, planos, parcelamentos, contas e regras.');hint.setWordWrap(True);root.addWidget(hint)
        actions=QHBoxLayout();new=QPushButton('+ Nova empresa');new.clicked.connect(self.create);actions.addWidget(new);actions.addStretch();cancel=QPushButton('Cancelar');cancel.clicked.connect(self.reject);actions.addWidget(cancel);choose=QPushButton('Usar empresa');choose.setObjectName('Primary');choose.clicked.connect(self.choose);actions.addWidget(choose);root.addLayout(actions)
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        self.search.textChanged.connect(self.refresh);self.search.returnPressed.connect(self.choose);self.list.itemDoubleClicked.connect(self.choose);self.refresh();self.search.setFocus()
    def refresh(self):
        query=normalize(self.search.text());self.list.clear()
        for company in self.window.service.companies():
            if query not in normalize(' '.join([company.name,company.tax_id or '',company.external_code or ''])):continue
            details=' · '.join(filter(None,[company.tax_id,'Alterdata '+company.external_code if company.external_code else '']))
            item=QListWidgetItem(company.name+('  ✓' if company.id==self.window.company else '')+ ('\n'+details if details else ''));item.setData(Qt.UserRole,company.id);self.list.addItem(item)
            if company.id==self.window.company:self.list.setCurrentItem(item)
        if self.list.currentRow()<0 and self.list.count():self.list.setCurrentRow(0)
    def choose(self,*args):
        item=self.list.currentItem()
        if item:self.window.company_combo.setCurrentIndex(self.window.company_combo.findData(item.data(Qt.UserRole)));self.accept()
    def create(self):
        identifier=create_company(self.window,self)
        if identifier:self.window.reload_companies(selected=identifier);self.accept()

def create_company(window,parent=None):
    dialog=QDialog(parent or window);dialog.setWindowTitle('Nova empresa');dialog.resize(520,240);root=QVBoxLayout(dialog);form=QFormLayout();name=QLineEdit();tax_id=QLineEdit();form.addRow('Razão social',name);form.addRow('CNPJ (opcional)',tax_id);root.addLayout(form)
    hint=QLabel('A empresa começa vazia. Importe o plano contábil, os parcelamentos e os históricos próprios dela em Configurações.');hint.setWordWrap(True);root.addWidget(hint)
    actions=QHBoxLayout();actions.addStretch();cancel=QPushButton('Cancelar');cancel.clicked.connect(dialog.reject);actions.addWidget(cancel);save=QPushButton('Criar empresa');save.setObjectName('Primary');actions.addWidget(save);root.addLayout(actions);result=[]
    def create():
        try:result.append(window.service.create_company(name.text(),tax_id.text(),seed_rules=False));dialog.accept()
        except Exception as error:QMessageBox.warning(dialog,'Confira a empresa',str(error))
    save.clicked.connect(create)
    for b in dialog.findChildren(QPushButton):b.setAutoDefault(False)
    if dialog.exec():return result[0]
