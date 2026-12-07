import os,json,tempfile,unittest
from pathlib import Path
from openpyxl import load_workbook
from aden.domain import compose_history
from aden.database import Database
from aden.service import Service

class HistoryTests(unittest.TestCase):
    def test_conditional_parts_like_excel(self):
        for supplier,document,description,expected in [
            ('Fornecedor Exemplo Distribuidora','157629','1/4','NF 157629 - Fornecedor Exemplo Distribuidora - 1/4'),
            ('Fornecedor Exemplo Distribuidora','157629','','NF 157629 - Fornecedor Exemplo Distribuidora'),
            ('Energia','','Conta - 0283312106','Energia - Conta - 0283312106'),
            ('Fornecedor','','','Fornecedor'),('','00001','','NF 00001'),('','','Descrição','Descrição'),('','12','Parcela','NF 12 - Parcela'),('','','',''),
            ('  Fornecedor Exemplo   Distribuidora  ',' 00012 ','  1/4  ','NF 00012 - Fornecedor Exemplo Distribuidora - 1/4')]:
            self.assertEqual(compose_history(supplier,document,description),expected)
    def test_persistence_manual_mode_batch_undo_and_export(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa') as root:
            db=Database(root);s=Service(db);c=s.create_company('Empresa teste');p=s.plans(c)[0].id
            identifier=s.save_entry(c,p,dict(period='2026-10',supplier_name='Fornecedor Exemplo',document='00012',description='1/4',history_auto=True))
            self.assertEqual(s.entry(c,identifier).history,'NF 00012 - Fornecedor Exemplo - 1/4')
            s.save_entry(c,p,{'document':'00099'},identifier);self.assertEqual(s.entry(c,identifier).history,'NF 00099 - Fornecedor Exemplo - 1/4')
            change=next(d for d in s.decisions(c) if d.field=='document' and json.loads(d.after)=='00099');s.undo(c,change.id);self.assertEqual(s.entry(c,identifier).history,'NF 00012 - Fornecedor Exemplo - 1/4')
            s.batch_update(c,p,[identifier],{'description':''});self.assertEqual(s.entry(c,identifier).history,'NF 00012 - Fornecedor Exemplo')
            s.paste_entries(c,p,[(identifier,{'document':'','supplier_name':'Energia','description':'Conta - 0283312106'})]);self.assertEqual(s.entry(c,identifier).history,'Energia - Conta - 0283312106')
            output=Path(root)/'auto.xlsx';s.export(c,'2026-10',output,True);w=load_workbook(output,data_only=False);formula=w.active['D2'].value;self.assertTrue(formula.startswith('=TRIM(IF('));self.assertIn('B2',formula);self.assertIn('C2',formula);self.assertIn('E2',formula);w.close()
            s.save_entry(c,p,{'history':'Texto manual','history_auto':False},identifier);s.save_entry(c,p,{'document':'42'},identifier);self.assertEqual(s.entry(c,identifier).history,'Texto manual')
            output=Path(root)/'manual.xlsx';s.export(c,'2026-10',output,True);w=load_workbook(output);self.assertEqual(w.active['D2'].value,'Texto manual');self.assertEqual(w.active['D2'].data_type,'s');w.close()
            s.save_entry(c,p,{'history_auto':True},identifier);self.assertEqual(s.entry(c,identifier).history,'NF 42 - Energia - Conta - 0283312106');db.engine.dispose()
