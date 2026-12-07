import tempfile,unittest
from unittest.mock import MagicMock,patch
from sqlalchemy import select
from aden.alterdata import read_company_catalog
from aden.company_catalog import register
from aden.database import Database
from aden.service import Service
from aden.models import Company,Plan,Account,Entry,Workbook
from aden.desktop_api import handle


class CompanyCatalogTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.db=Database(self.folder.name);self.service=Service(self.db)
    def tearDown(self):self.db.engine.dispose();self.folder.cleanup()
    def bundle(self):return dict(read_only=True,companies=[dict(external_company='101',company_name='Empresa A',tax_id='123',plans=[dict(external_plan='10',plan_name='Comércio')]),dict(external_company='202',company_name='Empresa B',tax_id='456',plans=[dict(external_plan='10',plan_name='Comércio')])])
    def test_remote_catalog_reads_accounting_registration_without_movements(self):
        connect=MagicMock();connection=connect.return_value;cursor=connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value=('on',);cursor.fetchall.return_value=[(101,'Empresa A','123',10,'Comércio'),(202,'Empresa B','456',None,None)]
        result=read_company_catalog({},'secret',connect)
        self.assertEqual(len(result['companies']),2);self.assertEqual(result['companies'][1]['plans'],[])
        self.assertTrue(all(call.args[0].lstrip().startswith('SELECT') for call in cursor.execute.call_args_list))
        self.assertNotIn('mv00',cursor.execute.call_args.args[0]);connection.commit.assert_not_called();connection.close.assert_called_once()
        cursor.fetchone.return_value=('off',)
        with self.assertRaises(ValueError):read_company_catalog({},'secret',connect)
    def test_registration_is_idempotent_and_does_not_import_accounts_entries_or_workbooks(self):
        first=register(self.service,self.bundle());second=register(self.service,self.bundle())
        self.assertEqual(first['created'],2);self.assertEqual(second['created'],0)
        with self.db.Session() as session:
            self.assertEqual(len(list(session.scalars(select(Company)))),2)
            plans=list(session.scalars(select(Plan)));self.assertEqual(len(plans),2)
            self.assertNotEqual(plans[0].company_id,plans[1].company_id)
            for model in (Account,Entry,Workbook):self.assertEqual(list(session.scalars(select(model))),[])
    def test_existing_company_is_linked_by_unique_tax_id_and_conflicts_are_preserved(self):
        local=self.service.create_company('Nome local','123',seed_rules=False)
        register(self.service,self.bundle())
        with self.db.Session() as session:
            self.assertEqual(session.get(Company,local).external_code,'101')
            self.assertEqual(session.get(Company,local).name,'Nome local')
        changed=self.bundle();changed['companies'][0]['tax_id']='999'
        result=register(self.service,changed)
        self.assertTrue(result['warnings'])
        with self.db.Session() as session:self.assertEqual(session.get(Company,local).tax_id,'123')
    def test_lazy_plan_load_is_scoped_and_cached_without_creating_workbooks(self):
        result=register(self.service,self.bundle());company=self.service.companies()[0];plan=next(p for p in self.service.plans(company.id) if p.external_id=='10')
        account=dict(code='81',description='Fornecedores',classification='2',kind='analitica',nature='Credora',cost_center='',external_id='100',source_json='{}',active=True)
        remote=dict(read_only=True,external_company=company.external_code,company_name=company.name,tax_id=company.tax_id,external_plan='10',plan_name='Comércio',accounts=[account])
        request=dict(action='ensure_company_plan',payload=dict(company=company.id,plan=plan.id,password='secret'))
        with patch('aden.alterdata.read_company_plan',return_value=remote) as read:
            handle(self.folder.name,request);again=handle(self.folder.name,request)
            self.assertEqual(read.call_count,1);self.assertEqual(read.call_args.kwargs['external_plan'],'10')
            self.assertTrue(again['cached'])
        self.assertEqual(len(self.service.account_search(company.id,plan.id)),1)
        self.assertEqual(self.service.workbooks(company.id,plan.id),[])
        self.assertEqual(self.service.entries(company.id),[])
        self.assertFalse(any(p.name.startswith('antes_sincronizacao') for p in self.db.backups.iterdir()))
        self.assertLessEqual(len(list(self.db.backups.iterdir())),1)
    def test_password_is_not_returned_when_catalog_connection_fails(self):
        with self.assertRaises(ValueError) as caught:read_company_catalog({},'secret',MagicMock(side_effect=RuntimeError('secret failed')))
        self.assertNotIn('secret',str(caught.exception))
    def test_distinct_remote_codes_with_same_tax_id_are_not_merged(self):
        bundle=self.bundle();bundle['companies'][1]['tax_id']='123'
        register(self.service,bundle);register(self.service,bundle)
        companies=self.service.companies()
        self.assertEqual(len(companies),2)
        self.assertEqual({c.external_code for c in companies},{'101','202'})
