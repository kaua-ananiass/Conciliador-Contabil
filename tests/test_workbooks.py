import json,sqlite3,tempfile,unittest
from pathlib import Path
from aden.database import Database
from aden.service import Service

class WorkbookTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Empresa teste');self.p=self.s.plans(self.c)[0].id
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def test_insertion_order_survives_dates_edits_filters_and_export(self):
        w=self.s.create_workbook(self.c,self.p,'Ordem de inclusão','2026-10');ids=[]
        for day,document in [('30/10/2026','primeiro'),('02/10/2026','segundo'),('','terceiro')]:
            ids.append(self.s.save_entry(self.c,self.p,dict(period='2026-10',workbook_id=w,payment_date=day,document=document,supplier_name='Teste',amount='10,00')))
        self.assertEqual([e.id for e in self.s.entries(self.c,workbook_id=w)],ids)
        self.s.save_entry(self.c,self.p,{'payment_date':'01/10/2026'},ids[2]);self.s.save_entry(self.c,self.p,{'payment_date':'31/10/2026'},ids[1])
        self.assertEqual([e.id for e in self.s.entries(self.c,workbook_id=w)],ids);self.assertEqual([e.id for e in self.s.entries(self.c,search='Teste',workbook_id=w)],ids)
        output=Path(self.tmp.name)/'ordem.xlsx';self.s.export(self.c,'2026-10',output,True,entry_ids=ids)
        from openpyxl import load_workbook
        book=load_workbook(output);self.assertEqual([book.active.cell(r,5).value for r in range(2,5)],['primeiro','segundo','terceiro']);book.close()
    def test_same_month_isolation_and_export(self):
        first=self.s.create_workbook(self.c,self.p,'Primeira','2026-10');second=self.s.create_workbook(self.c,self.p,'Segunda','2026-10')
        a=self.s.save_entry(self.c,self.p,{'period':'2026-10','workbook_id':first,'supplier_name':'A','document':'0001','amount':'10,00'})
        b=self.s.save_entry(self.c,self.p,{'period':'2026-10','workbook_id':second,'supplier_name':'B','document':'0002','amount':'20,00'})
        self.assertEqual([e.id for e in self.s.entries(self.c,workbook_id=first)],[a]);self.assertEqual([e.id for e in self.s.entries(self.c,workbook_id=second)],[b])
        dest=Path(self.tmp.name)/'isolada.xlsx';self.s.export(self.c,'2026-10',dest,True,entry_ids=[a])
        from aden.excel_io import read_ledger
        rows=read_ledger(dest,'2026-10')['rows'];self.assertEqual(len(rows),1);self.assertEqual(rows[0]['supplier_name'],'A')
    def test_wrong_month_and_company_rejected(self):
        book=self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
        with self.assertRaises(ValueError):self.s.save_entry(self.c,self.p,{'period':'2026-09','workbook_id':book})
        c2=self.s.create_company('Outra');p2=self.s.plans(c2)[0].id
        with self.assertRaises(ValueError):self.s.save_entry(c2,p2,{'period':'2026-10','workbook_id':book})
    def test_full_account_payload_and_scope(self):
        bundle={'read_only':True,'external_company':'101','company_name':'Empresa teste','tax_id':'123','external_plan':'16','plan_name':'Plano real','accounts':[dict(code='00131',description='Banco Brasil',classification='1.1.02',kind='analitica',nature='Devedora',cost_center='',external_id='5523',source_json='{"cdbanco": 1}',active=True)]}
        self.assertEqual(self.s.sync_alterdata(self.c,self.p,bundle),1);a=self.s.account_search(self.c,self.p,'brasil')[0];self.assertEqual(a.code,'00131');self.assertEqual(a.external_id,'5523');self.assertEqual(json.loads(a.source_json)['cdbanco'],1);self.assertTrue(a.verified)
        with self.assertRaises(ValueError):self.s.sync_alterdata(self.c,self.p,dict(bundle,external_company='300'))
        self.assertEqual(self.s.account_search(self.c,self.p)[0].description,'Banco Brasil')
    def test_schema_v1_migration_preserves_rows(self):
        # Reproduz o esquema anterior sem tocar em bancos reais.
        path=Path(self.tmp.name)/'old';path.mkdir();con=sqlite3.connect(path/'aden.sqlite3')
        con.executescript('''CREATE TABLE companies(id INTEGER PRIMARY KEY,name VARCHAR); CREATE TABLE suppliers(id INTEGER PRIMARY KEY,company_id INTEGER,name VARCHAR); CREATE TABLE plans(id INTEGER PRIMARY KEY,company_id INTEGER,name VARCHAR,synced_at DATETIME); CREATE TABLE accounts(id INTEGER PRIMARY KEY,company_id INTEGER,plan_id INTEGER,code VARCHAR); CREATE TABLE entries(id INTEGER PRIMARY KEY,company_id INTEGER,plan_id INTEGER,period VARCHAR,import_id INTEGER); INSERT INTO companies VALUES(1,'Empresa'); INSERT INTO plans VALUES(1,1,'Plano',NULL); INSERT INTO entries VALUES(1,1,1,'2026-01',NULL); PRAGMA user_version=1;''');con.close()
        migrated=Database(path)
        with migrated.engine.connect() as c:
            self.assertEqual(c.exec_driver_sql('PRAGMA user_version').scalar(),8);self.assertIsNotNone(c.exec_driver_sql('SELECT workbook_id FROM entries').scalar());self.assertEqual(c.exec_driver_sql('SELECT COUNT(*) FROM entries').scalar(),1)
        self.assertTrue(list((path/'backups').glob('antes_migracao_v8*')));migrated.engine.dispose()

