import os,unittest
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout,QLineEdit,QStyleOptionViewItem
from PySide6.QtGui import QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt,QPoint
from aden.inputs import DateInput,MoneyInput,LedgerInputDelegate
from aden.domain import parse_date,money

class InputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_date_separators_typing_paste_and_empty(self):
        field=DateInput();field.show();field.setFocus();field.setCursorPosition(0)
        QTest.keyClicks(field,'30092026');self.assertEqual(field.text(),'30/09/2026');self.assertEqual(parse_date(field.text()).day,30)
        field.clear();self.assertEqual(field.text(),'')
        field.setText('2026-10-05');self.assertEqual(field.text(),'05/10/2026')
        field.selectAll();QApplication.clipboard().setText('15112026');field.paste();self.assertEqual(field.text(),'15/11/2026');field.close()
    def test_currency_preserves_meaning(self):
        field=MoneyInput()
        for raw,expected in [('1234','1.234,00'),('1234,56','1.234,56'),('1.234,56','1.234,56'),('1234.56','1.234,56'),('0,1','0,10'),('0','0,00'),('-12,5','-12,50'),('R$ 12,34','12,34')]:
            field.setText(raw);before=money(raw);field.format_value();self.assertEqual(field.text(),expected);self.assertEqual(money(field.text()),before)
        field.clear();field.format_value();self.assertEqual(field.text(),'')
        field.setText('inválido');field.format_value();self.assertEqual(field.text(),'inválido');field.close()
    def test_click_blank_date_at_right_starts_at_day(self):
        host=QWidget();v=QVBoxLayout(host);other=QLineEdit();field=DateInput();field.setMinimumWidth(400);v.addWidget(other);v.addWidget(field);host.show();host.activateWindow();other.setFocus();self.app.processEvents()
        QTest.mouseClick(field,Qt.LeftButton,pos=QPoint(field.width()-8,field.height()//2));QTest.keyClicks(field,'30092026');self.assertEqual(field.text(),'30/09/2026')
        field.clear();QTest.mouseClick(field,Qt.LeftButton,pos=QPoint(field.width()-8,field.height()//2));QTest.keyClicks(field,'01102026');self.assertEqual(field.text(),'01/10/2026');host.close()
    def test_enter_existing_date_replaces_and_partial_resumes(self):
        host=QWidget();v=QVBoxLayout(host);other=QLineEdit();field=DateInput('01/01/2026');field.setMinimumWidth(400);v.addWidget(other);v.addWidget(field);host.show();host.activateWindow();other.setFocus();self.app.processEvents()
        QTest.mouseClick(field,Qt.LeftButton,pos=QPoint(field.width()-8,field.height()//2));self.assertTrue(field.hasSelectedText());QTest.keyClicks(field,'15112026');self.assertEqual(field.text(),'15/11/2026')
        field.clear();QTest.keyClicks(field,'30');other.setFocus();self.app.processEvents();QTest.mouseClick(field,Qt.LeftButton,pos=QPoint(field.width()-8,field.height()//2));QTest.keyClicks(field,'092026');self.assertEqual(field.text(),'30/09/2026');host.close()
    def test_currency_formats_each_key_before_losing_focus(self):
        field=MoneyInput();field.show();field.setFocus()
        for key,expected in zip('123456',['0,01','0,12','1,23','12,34','123,45','1.234,56']):
            QTest.keyClicks(field,key);self.assertEqual(field.text(),expected)
        QTest.keyClick(field,Qt.Key_Backspace);self.assertEqual(field.text(),'123,45')
        field.selectAll();QTest.keyClicks(field,'9876');self.assertEqual(field.text(),'98,76')
        field.selectAll();QTest.keyClick(field,Qt.Key_Delete);self.assertEqual(field.text(),'');field.close()
    def test_currency_paste_and_edit_middle(self):
        field=MoneyInput();field.show();field.setFocus();QApplication.clipboard().setText('1.234,56');field.paste();self.assertEqual(field.text(),'1.234,56')
        field.setCursorPosition(2);QTest.keyClicks(field,'9');self.assertEqual(field.text(),'19.234,56');self.assertEqual(field.cursorPosition(),3)
        field.setText('123,45');field.setCursorPosition(4);QTest.keyClick(field,Qt.Key_Backspace);self.assertEqual(field.text(),'12,45')
        field.setText('123,45');field.setCursorPosition(3);QTest.keyClick(field,Qt.Key_Delete);self.assertEqual(field.text(),'12,35');field.close()
    def test_table_editors_commit_formatted_values_and_blank_date(self):
        parent=QWidget();model=QStandardItemModel(1,9);delegate=LedgerInputDelegate(parent)
        index=model.index(0,0);editor=delegate.createEditor(parent,QStyleOptionViewItem(),index);editor.setText('30092026');delegate.setModelData(editor,model,index);self.assertEqual(index.data(),'30/09/2026');editor.clear();delegate.setModelData(editor,model,index);self.assertEqual(index.data(),'')
        index=model.index(0,5);editor=delegate.createEditor(parent,QStyleOptionViewItem(),index);editor.setText('1234,5');delegate.setModelData(editor,model,index);self.assertEqual(index.data(),'1.234,50');parent.close()
