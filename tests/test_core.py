import os,sys,json,hashlib,tempfile,unittest
from pathlib import Path
from datetime import date
from openpyxl import Workbook,load_workbook
from sqlalchemy import select
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.domain import HEADERS,money,parse_date
from aden.models import Entry,Alias,ImportBatch
from aden.excel_io import read_ledger,write_ledger

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.root=Path(self.tmp.name);self.db=Database(self.root/'data');self.s=Service(self.db);self.c=self.s.create_company('Empresa teste');self.p=self.s.plans(self.c)[0].id
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def fixture(self,name='10.2026.xlsx',rows=None):
        path=self.root/name;w=Workbook();ws=w.active;ws.append(HEADERS)
        for row in rows or [[date(2026,10,2),'Fornecedor','principal','','00012',1234.56,'Banco','001','002']]:ws.append(row)
        w.save(path);w.close();return path
    def create(self,**kwargs):
        values=dict(payment_date='02/10/2026',supplier_name='Fornecedor',description='',document='00012',amount='100,00',bank_name='Banco',debit='001',credit='002',period='2026-10',reviewed=True);values.update(kwargs);return self.s.save_entry(self.c,self.p,values)
    def accounts(self):
        for code,name in [('001','Despesa verificada'),('002','Banco verificado')]:self.s.save_account(self.c,self.p,dict(code=code,description=name,active=True))
    def test_brazilian_values_and_date(self):
        self.assertEqual(money('1.234,56'),123456);self.assertEqual(money('1.234'),123400);self.assertEqual(money(1.234),123);self.assertEqual(money('0,01'),1);self.assertIsNone(money(''));self.assertEqual(parse_date('31/10/2026'),date(2026,10,31))
        for bad in ['NaN','abc','1,234']:
            with self.assertRaises(ValueError):money(bad)
    def test_import_idempotent_source_unchanged(self):
        path=self.fixture();before=path.read_bytes();first=self.s.import_ledger(self.c,self.p,path);second=self.s.import_ledger(self.c,self.p,path)
        self.assertEqual(first['imported'],1);self.assertTrue(second['already_imported']);self.assertEqual(len(self.s.entries(self.c)),1);self.assertEqual(before,path.read_bytes());self.assertEqual(self.s.entries(self.c)[0].document,'00012')
    def test_scoping_and_same_account_code(self):
        c2=self.s.create_company('Outra');p2=self.s.plans(c2)[0].id;self.accounts();self.s.save_account(c2,p2,dict(code='001',description='Outro significado'))
        self.assertEqual(self.s.account_search(self.c,self.p,'despesa')[0].description,'Despesa verificada');self.assertEqual(self.s.account_search(c2,p2,'001')[0].description,'Outro significado')
        e=self.create()
        with self.assertRaises(ValueError):self.s.save_entry(c2,p2,{'description':'não pode'},e)
        with self.assertRaises(ValueError):self.s.save_entry(self.c,p2,{'period':'2026-10'})
    def test_partial_rows_preserved(self):
        p=self.fixture(rows=[[date(2026,10,2),'Fornecedor','','','',100,'Banco','001','002'],[None,None,None,None,None,10,'Banco','003',None]])
        self.s.import_ledger(self.c,self.p,p);rows=self.s.entries(self.c);self.assertEqual(len(rows),2);self.assertEqual(rows[0].payment_date,date(2026,10,2));self.assertIsNone(rows[1].payment_date);self.assertFalse(rows[1].supplier_name);self.assertIn(rows[1].id,self.s.validate(self.c,rows))
    def test_aliases_explicit_and_ambiguous_blocked(self):
        one=self.s.save_supplier(self.c,'Fornecedor Alpha',aliases='F. Alpha');two=self.s.save_supplier(self.c,'Fornecedor Beta')
        self.assertEqual(self.s.supplier_search(self.c,'F. Alpha')[0].id,one)
        with self.assertRaises(ValueError):self.s.save_supplier(self.c,'Fornecedor Beta',aliases='F. Alpha',supplier_id=two)
    def test_suggestions_no_variable_values_or_overwrite(self):
        for i in range(3):self.create(document=str(i))
        data=dict(supplier_name='Fornecedor',operation='principal',bank_name='Banco',document='999')
        result=self.s.suggest(self.c,self.p,data);self.assertEqual(result['level'],'Provável');self.assertEqual(set(result['values']),{'debit','credit'})
        identifier=self.create(debit='999',credit='');self.s.apply_suggestion(self.c,identifier);self.assertEqual(self.s.entry(self.c,identifier).debit,'999')
    def test_insufficient_and_conflicting_history(self):
        self.create();data=dict(supplier_name='Fornecedor',operation='principal',bank_name='Banco');self.assertEqual(self.s.suggest(self.c,self.p,data)['level'],'Sem sugestão')
        self.create(debit='777');self.assertEqual(self.s.suggest(self.c,self.p,data)['level'],'Revisão necessária')
    def test_approved_rule_context_and_conflict(self):
        supplier=self.s.save_supplier(self.c,'Fornecedor');r=dict(supplier_id=supplier,operation='juros',bank_name='Banco',debit='003',credit='002',approved=True)
        self.s.save_rule(self.c,self.p,r);query=dict(supplier_name='Fornecedor',operation='juros',bank_name='Banco');self.assertEqual(self.s.suggest(self.c,self.p,query)['level'],'Confirmado');self.assertEqual(self.s.suggest(self.c,self.p,dict(query,bank_name='Outro'))['level'],'Sem sugestão')
        self.s.save_rule(self.c,self.p,dict(r,debit='004'));self.assertEqual(self.s.suggest(self.c,self.p,query)['level'],'Revisão necessária')
    def test_rule_never_learned_automatically(self):self.create();self.assertEqual(self.s.rules(self.c,self.p),[])
    def test_validation_catalog_and_inactive(self):
        e=self.create();self.assertIn('inexistente',' '.join(self.s.validate(self.c,self.s.entries(self.c))[e]));self.accounts();self.assertFalse(self.s.validate(self.c,self.s.entries(self.c)))
        self.s.save_account(self.c,self.p,dict(code='001',active=False));self.assertIn('inativa',' '.join(self.s.validate(self.c,self.s.entries(self.c))[e]))
    def test_group_balances_whole_operation(self):
        self.accounts();self.create(debit='001',credit='',group_id='g',amount='100,00');self.create(debit='',credit='002',group_id='g',amount='100,00',document='other')
        self.assertFalse(self.s.validate(self.c,self.s.entries(self.c)))
        third=self.create(debit='001',credit='',group_id='g',amount='5,00',document='third');self.assertIn('desequilibrado',' '.join(self.s.validate(self.c,self.s.entries(self.c))[third]))
    def test_empty_group_not_balanced(self):
        identifier=self.create(debit='',credit='',group_id='fake');self.assertIn('incompleto',' '.join(self.s.validate(self.c,self.s.entries(self.c))[identifier]))
    def test_duplicate_kept_and_flagged(self):
        self.create();self.create();self.assertEqual(len(self.s.entries(self.c)),2);self.assertEqual(len(self.s.duplicates(self.c)),2)
    def test_audit_undo_revision_and_persistence(self):
        identifier=self.create();entry=self.s.entry(self.c,identifier);self.s.save_entry(self.c,self.p,{'description':'Corrigido'},identifier,expected_revision=entry.revision)
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,{'description':'Antigo'},identifier,expected_revision=entry.revision)
        decision=next(d for d in self.s.decisions(self.c) if d.field=='description' and json.loads(d.after)=='Corrigido');self.s.undo(self.c,decision.id);self.assertEqual(self.s.entry(self.c,identifier).description,'')
        self.db.engine.dispose();reopened=Database(self.db.directory);self.assertEqual(len(Service(reopened).entries(self.c)),1);reopened.engine.dispose()
    def test_atomic_paste_and_batch(self):
        a=self.create();b=self.create(document='other')
        with self.assertRaises(ValueError):self.s.paste_entries(self.c,self.p,[(a,{'description':'Novo'}),(b,{'amount':'inválido'})])
        self.assertEqual(self.s.entry(self.c,a).description,'');self.s.paste_entries(self.c,self.p,[(a,{'description':'Novo'}),(b,{'document':'00099'})]);self.assertEqual(self.s.entry(self.c,b).document,'00099')
        c2=self.s.create_company('Outra');p2=self.s.plans(c2)[0].id;e2=self.s.save_entry(c2,p2,{'period':'2026-10'})
        with self.assertRaises(ValueError):self.s.batch_update(self.c,self.p,[a,e2],{'description':'Não'})
        self.assertEqual(self.s.entry(self.c,a).description,'Novo')
    def test_backup_restore(self):
        self.create();backup=self.db.backup();self.create(document='another');self.db.restore(backup);self.assertEqual(len(self.s.entries(self.c)),1)
    def test_export_exact_and_pending_explicit(self):
        path=self.fixture();self.s.import_ledger(self.c,self.p,path);dest=self.root/'saida.xlsx'
        with self.assertRaises(ValueError):self.s.export(self.c,'2026-10',dest)
        self.s.export(self.c,'2026-10',dest,True);w=load_workbook(dest);ws=w.active;self.assertEqual(tuple(c.value for c in ws[1]),HEADERS);self.assertEqual(ws.max_column,9);self.assertEqual(ws['E2'].value,'00012');self.assertEqual(ws['E2'].data_type,'s');w.close()
        with self.assertRaises(ValueError):self.s.export(self.c,'2026-10',path,True)
    def test_formula_input_not_executed(self):
        self.create(document='=WEBSERVICE("https://example.com")');dest=self.root/'safe.xlsx';self.s.export(self.c,'2026-10',dest,True);w=load_workbook(dest);self.assertEqual(w.active['E2'].data_type,'s');w.close()
    def test_catalog_leading_zero_and_accent_search(self):
        p=self.root/'plano.csv';p.write_text('Código reduzido;Descrição;Classificação;Natureza\n00001;Serviços bancários;1.1;Devedora\n',encoding='utf-8-sig');self.s.import_accounts(self.c,self.p,p)
        a=self.s.account_search(self.c,self.p,'servicos')[0];self.assertEqual(a.code,'00001');self.assertTrue(a.verified)
    def test_catalog_cannot_silently_mix_plans(self):
        p=self.root/'mixed.csv';p.write_text('Código;Descrição;Plano\n001;Despesa;A\n001;Receita;B\n',encoding='utf-8-sig')
        with self.assertRaises(ValueError):self.s.import_accounts(self.c,self.p,p)
        self.assertEqual(self.s.account_search(self.c,self.p),[])

class GeneratedWorkbooksTests(unittest.TestCase):
    setUp=CoreTests.setUp
    tearDown=CoreTests.tearDown
    def fixture(self,name,rows):
        from openpyxl.worksheet.datavalidation import DataValidation
        path=CoreTests.fixture(self,name,rows);book=load_workbook(path);sheet=book.active;sheet.title='Plan1';sheet['D2']='=B2'
        book.create_sheet('Cad_Bancos').append(['Banco demonstração'])
        validation=DataValidation(type='list',formula1='"Banco demonstração"');sheet.add_data_validation(validation);validation.add('G2:G100')
        book.save(path);book.close();return path
    def test_generated_nine_files_roundtrip(self):
        sources=[self.fixture(f'Pagamentos {month:02d}.2026.xlsx',[[date(2026,month,2),f'Fornecedor fictício {month}','principal','',f'{month:05d}',100.0,'Banco demonstração','001','002']]) for month in range(1,10)]
        hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        for p in sources:self.s.import_ledger(self.c,self.p,p)
        rows=self.s.entries(self.c);self.assertEqual(len(rows),9);self.assertEqual(len({e.supplier_name for e in rows if e.supplier_name}),9)
        for p in sources:self.assertTrue(self.s.import_ledger(self.c,self.p,p)['already_imported'])
        self.assertEqual(len(self.s.entries(self.c)),9)
        for month in ['01','07','09']:
            dest=self.root/f'export-{month}.xlsx';period='2026-'+month;self.s.export(self.c,period,dest,True);w=load_workbook(dest,data_only=False);ws=w['Plan1'];self.assertEqual(ws.max_column,9);self.assertEqual(tuple(ws.cell(1,c).value for c in range(1,10)),HEADERS);self.assertIn('Cad_Bancos',w.sheetnames);self.assertGreater(len(ws.data_validations.dataValidation),0)
            exported=read_ledger(dest,period)['rows'];expected=self.s.entries(self.c,period);self.assertEqual(len(exported),len(expected))
            for actual,entry in zip(exported,expected):
                for key in ['payment_date','supplier_name','description','document','amount_cents','bank_name','debit','credit']:self.assertEqual(actual[key],getattr(entry,key))
            self.assertTrue(any(ws.cell(r,4).data_type=='f' for r in range(2,ws.max_row+1)));w.close()
        self.assertEqual(hashes,{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})

if __name__=='__main__':unittest.main(verbosity=2)
