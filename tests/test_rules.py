import os,sys,tempfile,sqlite3,unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aden.database import Database
from aden.service import Service
from aden.ui import MainWindow,EntryDialog,RuleEditor
from PySide6.QtWidgets import QApplication
from unittest.mock import patch

class RulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'qa');self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Teste');self.p=self.s.plans(self.c)[0].id;self.supplier=self.s.save_supplier(self.c,'Energia',aliases='Equatorial')
    def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
    def rule(self,**kw):return self.s.save_bank_rule(self.c,self.p,kw)
    def test_supplier_both_sides_and_combined_priority(self):
        self.rule(supplier_id=self.supplier,debit='251',credit='81')
        self.assertEqual(self.s.rule_accounts(self.c,self.p,'','Equatorial')['values'],dict(debit='251',credit='81'))
        result=self.s.rule_accounts(self.c,self.p,'Empresa Alfa','Energia');self.assertEqual(result['conflicts'],['debit']);self.assertEqual(result['values'],{'credit':'81'})
        self.rule(supplier_id=self.supplier,contains='Empresa Alfa',debit='252')
        result=self.s.rule_accounts(self.c,self.p,'Empresa Alfa','Energia');self.assertEqual(result['values'],dict(debit='252',credit='81'));self.assertEqual(result['conflicts'],[])
        self.assertEqual(self.s.rule_accounts(self.c,self.p,'Empresa Alfa','Outro')['values'],{'debit':'786'})
    def test_credit_only_edit_disable_validation_and_scope(self):
        r=self.rule(contains='Itaú',credit='130')
        self.assertEqual(self.s.rule_accounts(self.c,self.p,'Banco Itau')['values'],{'credit':'130'})
        self.s.save_bank_rule(self.c,self.p,dict(contains='Itaú',debit='12',credit='13',active=False),r)
        self.assertEqual(self.s.rule_accounts(self.c,self.p,'Banco Itau')['values'],{})
        for data in [dict(debit='1'),dict(contains='Banco'),dict(supplier_id=999,debit='1'),dict(contains='EMPRESA ALFA',credit='1')]:
            with self.assertRaises(ValueError):self.rule(**data)
        c2=self.s.create_company('Outra');p2=self.s.plans(c2)[0].id
        with self.assertRaises(ValueError):self.s.save_bank_rule(c2,p2,dict(supplier_id=self.supplier,debit='1'))
        with self.assertRaises(ValueError):self.s.save_bank_rule(self.c,p2,dict(contains='Banco',debit='1'))
    def test_real_rule_editor_and_form_save_new_manual_and_existing(self):
        w=MainWindow(self.s);editor=RuleEditor(w);editor.supplier.setCurrentIndex(editor.supplier.findData(self.supplier));editor.codes['debit'].setText('251');editor.codes['credit'].setText('81');editor.save();self.assertEqual(editor.result(),1)
        d=EntryDialog(w);d.inputs['supplier_name'].setText('Energia');self.assertEqual(d.inputs['debit'].text(),'251');self.assertEqual(d.inputs['credit'].text(),'81')
        d.inputs['debit'].clear();d.inputs['bank_name'].setText('Outro banco');self.assertEqual(d.inputs['debit'].text(),'');self.assertEqual(d.inputs['credit'].text(),'81')
        d.inputs['credit'].setText('999');d.inputs['supplier_name'].setText('Outro');self.assertEqual(d.inputs['credit'].text(),'999')
        d.inputs['bank_name'].setText('Empresa Beta');d.save(True);self.assertIsNotNone(d.saved_id);self.assertEqual(d.inputs['debit'].text(),'131');self.assertEqual(d.inputs['credit'].text(),'')
        stored=self.s.entry(self.c,d.saved_id);self.assertEqual(stored.debit,'');self.assertEqual(stored.credit,'999')
        existing=EntryDialog(w,stored);self.assertEqual(existing.inputs['debit'].text(),'');self.assertEqual(existing.inputs['credit'].text(),'999')
        existing.close();d.close();editor.close();w.close()
    def test_migrate_v3_preserves_rules_and_entries_once(self):
        identifier=self.s.save_entry(self.c,self.p,dict(period='2026-10',debit='55',credit='66'));self.db.engine.dispose()
        with sqlite3.connect(Path(self.tmp.name)/'aden.sqlite3') as con:
            con.executescript("DROP TABLE bank_rules; CREATE TABLE bank_rules(id INTEGER PRIMARY KEY,company_id INTEGER NOT NULL,plan_id INTEGER NOT NULL,contains VARCHAR NOT NULL,debit VARCHAR NOT NULL,active BOOLEAN, UNIQUE(company_id,plan_id,contains)); INSERT INTO bank_rules VALUES(1,1,1,'Empresa Alfa','786',1); PRAGMA user_version=3;")
        con.close();self.db=Database(self.tmp.name);self.s=Service(self.db)
        r=self.s.bank_rules(self.c,self.p)[0];self.assertEqual((r.contains,r.debit,r.credit,r.supplier_id),('Empresa Alfa','786','',None))
        e=self.s.entry(self.c,identifier);self.assertEqual((e.debit,e.credit),('55','66'))
        self.rule(contains='Empresa Alfa',supplier_id=self.supplier,credit='81')
        self.db.engine.dispose();self.db=Database(self.tmp.name);self.s=Service(self.db);self.assertEqual(len(self.s.bank_rules(self.c,self.p)),2)

if __name__=='__main__':unittest.main()
