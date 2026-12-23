import json
from datetime import date
from pathlib import Path
import unittest
from openpyxl import Workbook
from sqlalchemy import select
from aden.database import Database
from aden.models import Entry,Installment
from aden.service import Service
from aden.payment_transfer import read_package
import tests.test_payment_transfer as fixtures


class CompanyInstallmentsTransferTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.PaymentTransferTests();self.fixture.setUp()
        self.f=self.fixture.f
        self.sheet=Path(self.fixture.tmp.name)/'parcelas-ficticias.xlsx'
        book=Workbook();sheet=book.active;sheet.title='Parcelamentos'
        sheet.append(['Data Emissao NF','Numero','Fornecedor','Valor NF','Qnt Parcela','Valor Parcela','Pagamento Boleto','Descricao'])
        for number,paid in [(1,date(2026,9,5)),(2,date(2026,10,5)),(3,None)]:
            sheet.append([date(2026,8,1),'000123','Fornecedor Exemplo',300,f'{number}/3',100,paid,'Contrato exemplo'])
        for number in (1,2):sheet.append([date(2026,12,1),'000999','Outro Fornecedor',400,f'{number}/2',200,None,'Ainda sem lancamento'])
        book.save(self.sheet);book.close()
        self.f.s.import_installments(self.f.c,self.f.p,self.sheet)
        self.schedule=self.f.s.installments(self.f.c,self.f.p)
        with self.f.db.Session.begin() as session:
            for row in session.scalars(select(Installment)):
                meta=json.loads(row.raw_json)
                if row.document=='000999':meta['scheduled_date']=f'2027-0{row.number}-05'
                elif row.number==3:meta['scheduled_date']='2026-11-05'
                row.raw_json=json.dumps(meta)
        for part in self.schedule:
            if part.document=='000123' and part.number<3:
                period=f'2026-{8+part.number:02}'
                book_id=self.f.b if period=='2026-10' else self.f.s.create_workbook(self.f.c,self.f.p,'Setembro',period)
                self.f.s.save_entry(self.f.c,self.f.p,dict(workbook_id=book_id,period=period,payment_date=part.paid_date,
                    supplier_name=part.supplier_name,document=part.document,amount='100,00',debit='81',credit='786',installment_id=part.id))

    def tearDown(self):self.fixture.tearDown()

    def export(self,include=True,**values):
        return self.f.call('payment_transfer_export',range='all',path=str(self.fixture.file),include_company_installments=include,**values)

    def test_all_months_option_includes_unlinked_schedules_and_existing_payment_months(self):
        result=self.export();package,_=read_package(self.fixture.file)
        self.assertEqual(result['installments'],5)
        self.assertTrue(package['include_company_installments'])
        self.assertEqual({r['period'] for r in package['data']['entries']},{'2026-09','2026-10'})
        restored=self.fixture.import_file(self.fixture.file)
        self.assertEqual(restored['imported_installments'],5)
        db=Database(self.fixture.target)
        try:
            service=Service(db);parts=service.installments(restored['company'],restored['plan'])
            self.assertEqual(len(parts),5);self.assertEqual(sum(p.paid_date is not None for p in parts),2)
            self.assertEqual({json.loads(p.raw_json).get('scheduled_date') for p in parts if p.document=='000999'},{'2027-01-05','2027-02-05'})
            entries=service.entries(restored['company'])
            self.assertEqual(len(entries),2)
            self.assertEqual({next(p.number for p in parts if p.id==e.installment_id) for e in entries},{1,2})
        finally:db.engine.dispose()

    def test_old_schedule_shared_identity_restores_deleted_payments(self):
        self.export();first=self.fixture.import_file(self.fixture.file)
        package,_=read_package(self.fixture.file)
        identity=next(iter(package['identities']['installments'].values()))
        db=Database(self.fixture.target)
        try:
            with db.Session.begin() as session:
                for row in session.scalars(select(Installment)):
                    meta=json.loads(row.raw_json);meta['portable_aliases']=[identity];row.raw_json=json.dumps(meta)
            for period in ('2026-09','2026-10'):
                scope=dict(company=first['company'],plan=first['plan'],period=period)
                preview=self.fixture.call('delete_month_preview',**scope)
                self.fixture.call('delete_month',**scope,revisions=preview['revisions'])
            result=self.fixture.call('payment_transfer_import',path=str(self.fixture.file),digest=self.fixture.preview()['digest'],restore_deleted=True)
            self.assertEqual(result['imported_installments'],0)
            self.assertEqual(result['reused_installments'],5)
            self.assertEqual(result['restored_parts'],2)
            self.assertEqual(len(Service(db).installments(first['company'],first['plan'])),5)
        finally:db.engine.dispose()

    def test_existing_equivalent_duplicate_does_not_block_or_create_more(self):
        self.export();first=self.fixture.import_file(self.fixture.file)
        db=Database(self.fixture.target)
        try:
            with db.Session.begin() as session:
                row=session.scalar(select(Installment).where(Installment.number==1))
                values={column.name:getattr(row,column.name) for column in Installment.__table__.columns if column.name!='id'}
                values['record_key']='old-duplicate-key'
                session.add(Installment(**values))
            self.export();result=self.fixture.import_file(self.fixture.file)
            self.assertEqual(result['imported_installments'],0)
            self.assertEqual(result['reused_installments'],5)
            self.assertEqual(result['reused_parts'],2)
            self.assertEqual(len(Service(db).installments(first['company'],first['plan'])),6)
        finally:db.engine.dispose()

    def test_disabled_option_still_includes_linked_contract_only(self):
        result=self.export(False);package,_=read_package(self.fixture.file)
        self.assertEqual(result['installments'],3)
        self.assertFalse(package['include_company_installments'])
        self.assertEqual({r['document'] for r in package['data']['installments']},{'000123'})

    def test_option_is_restricted_to_all_months(self):
        with self.assertRaisesRegex(ValueError,'todos os meses'):
            self.f.call('payment_transfer_export',range='month',period='2026-10',path=str(self.fixture.file),include_company_installments=True)

    def test_target_spreadsheet_and_repeated_exports_reuse_every_installment(self):
        db=Database(self.fixture.target)
        try:
            service=Service(db);company=service.create_company('Empresa teste',seed_rules=False);plan=service.plans(company)[0].id
            service.import_installments(company,plan,self.sheet)
        finally:db.engine.dispose()
        self.export();first=self.fixture.import_file(self.fixture.file)
        self.assertEqual((first['imported_installments'],first['reused_installments']),(0,5))
        self.export();second=self.fixture.import_file(self.fixture.file)
        self.assertEqual((second['imported_parts'],second['reused_parts']),(0,2))
        self.assertEqual((second['imported_installments'],second['reused_installments']),(0,5))
        db=Database(self.fixture.target)
        try:
            service=Service(db);report=service.import_installments(first['company'],first['plan'],self.sheet)
            self.assertEqual(report['imported'],0)
            self.assertEqual(len(service.installments(first['company'],first['plan'])),5)
        finally:db.engine.dispose()

    def test_spreadsheet_refresh_preserves_portable_identity_and_future_dates(self):
        self.export();before=json.loads(self.fixture.file.read_text(encoding='utf-8'))['identities']['installments']
        self.fixture.import_file(self.fixture.file)
        self.f.s.import_installments(self.f.c,self.f.p,self.sheet)
        self.export();after=json.loads(self.fixture.file.read_text(encoding='utf-8'))['identities']['installments']
        self.assertEqual(before,after)
        repeated=self.fixture.import_file(self.fixture.file)
        self.assertEqual(repeated['reused_installments'],5)

    def test_conflicting_installment_rolls_back_without_partial_entries(self):
        self.export();first=self.fixture.import_file(self.fixture.file)
        db=Database(self.fixture.target)
        try:
            with db.Session.begin() as session:
                row=session.scalar(select(Installment).where(Installment.document=='000999'));row.amount_cents+=100
            self.export()
            with self.assertRaisesRegex(ValueError,'alterada'):self.fixture.import_file(self.fixture.file)
            with db.Session() as session:
                self.assertEqual(len(list(session.scalars(select(Installment)))),5)
                self.assertEqual(len(list(session.scalars(select(Entry)))),2)
        finally:db.engine.dispose()

    def test_other_companies_are_excluded_and_same_company_other_plan_is_complete(self):
        other=self.f.s.create_company('Outra empresa',seed_rules=False);other_plan=self.f.s.plans(other)[0].id
        self.f.s.import_installments(other,other_plan,self.sheet)
        from aden.models import Plan
        with self.f.db.Session.begin() as session:
            plan=Plan(company_id=self.f.c,name='Plano adicional');session.add(plan);session.flush();extra=plan.id
        self.f.s.import_installments(self.f.c,extra,self.sheet)
        for code in ('81','786'):self.f.s.save_account(self.f.c,extra,dict(code=code,description='Conta '+code,verified=True,kind='analitica'))
        book=self.f.s.create_workbook(self.f.c,extra,'Setembro adicional','2026-09')
        part=next(p for p in self.f.s.installments(self.f.c,extra) if p.document=='000123' and p.number==1)
        self.f.s.save_entry(self.f.c,extra,dict(workbook_id=book,period='2026-09',payment_date=part.paid_date,supplier_name=part.supplier_name,document=part.document,amount='100,00',debit='81',credit='786',installment_id=part.id))
        self.export();package,_=read_package(self.fixture.file)
        self.assertEqual(len(package['data']['installments']),10)
        self.assertEqual({r['company_id'] for r in package['data']['installments']},{self.f.c})
        self.assertEqual({r['plan_id'] for r in package['data']['installments']},{self.f.p,extra})
        self.assertEqual(len(package['data']['entries']),3)
        self.assertEqual({r['plan_id'] for r in package['data']['entries']},{self.f.p,extra})
        self.fixture.import_file(self.fixture.file)


if __name__=='__main__':unittest.main()
