"""Campos brasileiros de data e dinheiro, sem converter valores para float."""
import re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit,QStyledItemDelegate
from .domain import money,br_money,parse_date

class DateInput(QLineEdit):
    def __init__(self,value='',parent=None):
        super().__init__(parent)
        self.setInputMask('00/00/0000;_')
        self._select_on_click=False
        self.setToolTip('Digite apenas os 8 números: 30092026 vira 30/09/2026.')
        self.setText(value)
    def setText(self,value):
        raw=str(value or '').strip()
        if len(raw)==10 and raw[4]=='-':
            try:raw=parse_date(raw).strftime('%d/%m/%Y')
            except ValueError:pass
        super().setText(raw)
        self.setCursorPosition(0)
    def clear(self):
        super().clear();self.setCursorPosition(0)
    def prepare_entry(self):
        first_empty=self.displayText().find('_')
        if not self.text():self.setCursorPosition(0)
        elif first_empty>=0:self.setCursorPosition(first_empty)
        else:self.selectAll()
    def focusInEvent(self,event):
        super().focusInEvent(event)
        self._select_on_click=event.reason()==Qt.MouseFocusReason
        self.prepare_entry()
    def mousePressEvent(self,event):
        was_focused=self.hasFocus()
        super().mousePressEvent(event)
        if event.button()==Qt.LeftButton:
            if not self.text():self.setCursorPosition(0)
            elif not was_focused or self._select_on_click:self.prepare_entry()
            self._select_on_click=False
    def text(self):
        raw=super().text()
        return raw if any(c.isdigit() for c in raw) else ''

class MoneyInput(QLineEdit):
    def __init__(self,value='',parent=None):
        super().__init__(str(value or ''),parent)
        self.setAlignment(Qt.AlignRight)
        self.setPlaceholderText('0,00')
        self.setToolTip('Digite pelos centavos: 1 → 0,01; 12 → 0,12; 123456 → 1.234,56. Pontos e vírgula são automáticos.')
        self._last_display=self.text()
        self.textEdited.connect(self.format_live)
    def setText(self,value):
        super().setText(str(value or ''))
        self._last_display=self.text()
    def clear(self):self.setText('')
    def format_live(self,raw):
        cleaned=raw.replace('R$','').strip()
        if not re.fullmatch(r'-?[0-9.,\s]*',cleaned):
            self.setText(self._last_display);return
        digits=''.join(c for c in cleaned if c.isdigit())
        if not digits:
            self.setText('-' if cleaned=='-' else '');return
        if len(digits.lstrip('0'))>18:
            self.setText(self._last_display);return
        suffix=sum(c.isdigit() for c in raw[self.cursorPosition():])
        cents=int(digits.lstrip('0') or '0')*(-1 if cleaned.startswith('-') else 1)
        formatted=('-' if cleaned.startswith('-') and cents==0 else '')+br_money(cents);self.setText(formatted)
        position=len(formatted)
        while position>0 and suffix:
            position-=1
            if formatted[position].isdigit():suffix-=1
        self.setCursorPosition(position)
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Comma,Qt.Key_Period) and not event.modifiers():
            return  # Separadores já fazem parte da máscara fixa de centavos.
        if not self.hasSelectedText() and event.key() in (Qt.Key_Backspace,Qt.Key_Delete):
            position=self.cursorPosition();raw=self.text()
            if event.key()==Qt.Key_Backspace:
                while position>0 and raw[position-1] in '.,':position-=1
            else:
                while position<len(raw) and raw[position] in '.,':position+=1
            self.setCursorPosition(position)
        super().keyPressEvent(event)
    def format_value(self):
        raw=self.text().strip()
        if not raw:return
        try:self.setText(br_money(money(raw)))
        except ValueError:pass  # Mantém a entrada para o operador corrigir; o salvamento valida.

class LedgerInputDelegate(QStyledItemDelegate):
    def createEditor(self,parent,option,index):
        if index.column()==0:return DateInput(parent=parent)
        if index.column()==5:return MoneyInput(parent=parent)
        return super().createEditor(parent,option,index)
    def setEditorData(self,editor,index):
        if isinstance(editor,(DateInput,MoneyInput)):
            editor.setText(index.data(Qt.EditRole) or '');editor.selectAll();return
        super().setEditorData(editor,index)
    def setModelData(self,editor,model,index):
        if isinstance(editor,(DateInput,MoneyInput)):
            if isinstance(editor,MoneyInput):editor.format_value()
            model.setData(index,editor.text(),Qt.EditRole);return
        super().setModelData(editor,model,index)
