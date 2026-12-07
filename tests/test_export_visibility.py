import os,sys,tempfile,unittest,hashlib,json
from pathlib import Path
from datetime import date
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from openpyxl import Workbook,load_workbook
from openpyxl.styles import PatternFill,Font
from openpyxl.worksheet.table import Table,TableStyleInfo
from openpyxl.worksheet.filters import AutoFilter,FilterColumn,Filters
from aden.database import Database
from aden.service import Service
from aden.domain import HEADERS
from aden.ui import MainWindow
from PySide6.QtWidgets import QApplication
from unittest.mock import patch

class ExportVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.root=Path(self.tmp.name);self.db=Database(self.root/'data');self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.book=self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def add(self,**kw):return self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.book,**kw))
    def template(self):
        p=self.root/'modelo.xlsx';b=Workbook();ws=b.active;ws.title='Plan1';ws.append(HEADERS)
        for n in range(2,35):
            ws.append([date(2026,10,1),'Antigo','','','0001',1,'Banco','',''])
            ws.row_dimensions[n].hidden=True
        for cell in ws[2]:cell.fill=PatternFill('solid',fgColor='FFE699');cell.font=Font(name='Calibri',size=10)
        ws.column_dimensions['B'].width=34;ws['A1'].fill=PatternFill('solid',fgColor='1F4E78')
        t=Table(displayName='Tabela3',ref='A1:I34');t.autoFilter=AutoFilter(ref=t.ref,filterColumn=[FilterColumn(colId=6,filters=Filters(filter=['Só uma conta']))]);t.tableStyleInfo=TableStyleInfo(name='TableStyleLight9',showRowStripes=True);ws.add_table(t)
        ws.auto_filter=AutoFilter(ref=t.ref,filterColumn=[FilterColumn(colId=1,filters=Filters(filter=['Antigo']))]);ws.sheet_properties.filterMode=True;b.save(p);b.close();return p
    def test_template_filters_hidden_rows_and_fill_do_not_hide_new_entries(self):
        template=self.template();before=hashlib.sha256(template.read_bytes()).hexdigest();normal=self.add(supplier_name='Fornecedor',document='00012',amount='20,00')
        self.s.save_split_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.book,amount='105,00'),[dict(name='Juros',amount='5,00',code='')],amount_mode='total')
        self.add(supplier_name='Último',document='00099',amount='30,00');rows=self.s.entries(self.c,workbook_id=self.book);out=self.root/'resultado.xlsx';self.s.export(self.c,'2026-10',out,True,template=template,entry_ids=[e.id for e in rows])
        b=load_workbook(out);ws=b['Plan1'];self.assertEqual(ws.max_row,len(rows)+1);self.assertFalse(ws.auto_filter.filterColumn);self.assertFalse(ws.sheet_properties.filterMode)
        t=next(iter(ws.tables.values()));self.assertEqual(t.ref,f'A1:I{len(rows)+1}');self.assertFalse(t.autoFilter.filterColumn)
        for index,e in enumerate(rows,2):
            self.assertFalse(ws.row_dimensions[index].hidden);self.assertEqual(ws.cell(index,6).value,e.amount_cents/100)
            color='9DC3E6' if e.group_id else 'FFFFFF'
            self.assertEqual({ws.cell(index,col).fill.fgColor.rgb[-6:] for col in range(1,10)},{color})
        self.assertEqual(ws['A1'].fill.fgColor.rgb[-6:],'1F4E78');self.assertEqual(ws.column_dimensions['B'].width,34);self.assertEqual(ws['A2'].font.name,'Calibri');self.assertEqual(ws['A2'].font.sz,10);self.assertEqual(ws['E2'].value,'00012');b.close()
        self.assertEqual(before,hashlib.sha256(template.read_bytes()).hexdigest())
    def test_ui_search_and_status_filter_never_limit_export(self):
        ids=[self.add(supplier_name=name,document=str(n),amount='10,00') for n,name in enumerate(['Um','Dois','Três'])]
        w=MainWindow(self.s);w.reload_workbooks(selected=self.book);w.search.setText('Um');w.refresh();self.assertEqual(w.model.rowCount(),1);w.allow_pending.setChecked(True);out=self.root/'todos.xlsx'
        with patch('aden.ui.QFileDialog.getSaveFileName',return_value=(str(out),'Excel')),patch('aden.ui.QMessageBox.information'):w.export()
        report=json.loads(out.with_suffix('.conferencia.json').read_text(encoding='utf-8'));self.assertEqual(report['rows'],3);b=load_workbook(out);self.assertEqual([b.active.cell(i,5).value for i in range(2,5)],['0','1','2']);b.close();w.close()

if __name__=='__main__':unittest.main()
