"""Comentários locais dos lançamentos, separados dos nove campos do Excel."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTextEdit,QPushButton,QMessageBox

class EntryCommentDialog(QDialog):
    def __init__(self,window,entry):
        super().__init__(window);self.window=window;self.entry=entry;self.saved=False;self.setWindowTitle(f'Comentário interno · Lançamento #{entry.id}');self.resize(600,380)
        root=QVBoxLayout(self);title=QLabel('Comentário da conferência');title.setObjectName('Title');root.addWidget(title)
        context=QLabel(f'{entry.supplier_name or "Lançamento sem fornecedor"} · Documento {entry.document or "não informado"}');context.setTextFormat(Qt.PlainText);context.setWordWrap(True);root.addWidget(context)
        hint=QLabel('Salvo somente no Aden. Não aparece na planilha exportada e não altera a situação da conferência.');hint.setWordWrap(True);root.addWidget(hint)
        self.editor=QTextEdit();self.editor.setObjectName('entryInternalComment');self.editor.setAcceptRichText(False);self.editor.setPlaceholderText('Ex.: Conferir este boleto com o fornecedor na próxima semana…');self.editor.setPlainText(entry.internal_comment or '');root.addWidget(self.editor,1)
        self.counter=QLabel();self.editor.textChanged.connect(self.update_count);root.addWidget(self.counter);self.update_count()
        footer=QHBoxLayout();clear=QPushButton('Limpar texto');clear.clicked.connect(self.editor.clear);footer.addWidget(clear);footer.addStretch();cancel=QPushButton('Cancelar');cancel.clicked.connect(self.reject);footer.addWidget(cancel);save=QPushButton('Salvar comentário');save.setObjectName('Primary');save.clicked.connect(self.save);footer.addWidget(save);root.addLayout(footer)
        for button in self.findChildren(QPushButton):button.setAutoDefault(False)
    def update_count(self):self.counter.setText(f'{len(self.editor.toPlainText())}/10.000 caracteres')
    def save(self):
        try:
            self.window.service.save_entry_comment(self.entry.company_id,self.entry.plan_id,self.entry.id,self.editor.toPlainText(),expected_revision=self.entry.revision);self.saved=True;self.accept()
        except Exception as error:QMessageBox.warning(self,'Comentário não salvo',str(error))
