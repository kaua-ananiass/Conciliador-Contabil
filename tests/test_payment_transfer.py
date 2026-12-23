import json
import tempfile
import unittest
from pathlib import Path
from aden.database import Database
from aden.desktop_api import handle
from aden.service import Service
from tests.test_intercompany import IntercompanyTests


class PaymentTransferTests(unittest.TestCase):
 def setUp(self):
  self.f=IntercompanyTests();self.f.setUp();self.tmp=tempfile.TemporaryDirectory();self.target=Path(self.tmp.name)/'target';self.file=Path(self.tmp.name)/'payment.conciliador'
 def tearDown(self):self.f.tearDown();self.tmp.cleanup()
 def call(self,action,**p):return handle(self.target,dict(action=action,payload=p))
 def export(self,linked=False):
  payload=self.f.relation_payload() if linked else self.f.payload()
  saved=self.f.call('save_payment',**payload)
  self.f.call('payment_transfer_export',id=saved['id'],path=str(self.file));return saved
 def preview(self):return self.call('payment_transfer_preview',path=str(self.file))
 def test_roundtrip_clean_database_preserves_all_parts_accounts_and_history(self):
  saved=self.export();preview=self.preview()
  result=self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
  opened=self.call('payment',company=result['company'],plan=result['plan'],id=result['id'])
  source=self.f.call('payment',id=saved['id'])
  self.assertEqual(opened['form'],source['form']);self.assertEqual(opened['parts'],source['parts'])
  edited={'company':result['company'],'plan':result['plan'],'workbook':result['workbook'],'period':'2026-10','id':result['id'],'revisions':opened['revisions'],'form':opened['form'],'parts':opened['parts'],'request_id':__import__('uuid').uuid4().hex}
  self.call('save_payment',**edited)
  db=Database(self.target)
  try:
   service=Service(db);self.assertEqual({a.code for a in service.account_search(result['company'],result['plan'])},{'81','274','786'})
   self.assertEqual(len(service.supplier_search(result['company'])),1)
   with self.assertRaisesRegex(ValueError,'já foi importado'):self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
   self.assertEqual(len(service.entries(result['company'])),3)
  finally:db.engine.dispose()
 def test_linked_companies_remap_ids_and_remain_editable(self):
  self.export(True)
  self.call('create_company',name='Empresa que já existia')
  preview=self.preview();self.assertEqual(len(preview['companies']),2)
  result=self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
  opened=self.call('payment',company=result['company'],plan=result['plan'],id=result['id'])
  relation=opened['intercompany'];self.assertNotEqual(relation['company'],result['company'])
  listing=self.call('list',company=relation['company'],plan=relation['plan'],workbook=relation['workbook'])
  peer=listing['rows'][0]
  redirect=self.call('payment',company=relation['company'],plan=relation['plan'],id=peer['id'],_open_origin=True)['redirect']
  self.assertEqual(redirect['id'],result['id'])
  from aden.intercompany import peers
  db=Database(self.target)
  try:
   with db.Session() as session:
    from aden.models import Entry
    self.assertEqual(len(peers(session,session.get(Entry,result['id']))),1)
  finally:db.engine.dispose()
 def test_changed_or_invalid_file_rejected_without_entries(self):
  self.export();preview=self.preview();data=json.loads(self.file.read_text(encoding='utf-8'));data['data']['entries'][0]['plan_id']=999
  self.file.write_text(json.dumps(data),encoding='utf-8')
  with self.assertRaises(ValueError):self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
  self.assertEqual(self.call('bootstrap')['companies'],[])
 def test_account_conflict_rolls_back_import(self):
  self.export();preview=self.preview();result=self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
  db=Database(self.target)
  try:
   from aden.models import Account,Entry
   from sqlalchemy import select
   with db.Session.begin() as session:
    account=session.scalar(select(Account).where(Account.code=='81'));account.description='Outra conta'
   package=json.loads(self.file.read_text(encoding='utf-8'));import uuid;package['package_id']=str(uuid.uuid4());self.file.write_text(json.dumps(package),encoding='utf-8')
   newpreview=self.preview()
   with self.assertRaisesRegex(ValueError,'diferente'):self.call('payment_transfer_import',path=str(self.file),digest=newpreview['digest'])
   with db.Session() as session:self.assertEqual(len(list(session.scalars(select(Entry)))),3)
  finally:db.engine.dispose()
 def test_installment_schedule_and_fiscal_notes_survive_without_future_payments(self):
  from aden.models import Company
  f=self.f
  with f.db.Session.begin() as session:session.get(Company,f.c).external_code='101'
  note=dict(number='123',supplier='Fornecedor Exemplo',amount_cents=30000,issue_date='2026-01-01',source_table='wfiscal.m00101',source='Entrada',id='42',record_key='wfiscal.m00101:42',fiscal_company_code='101',cancelled='N')
  payload=f.payload();payload['form'].update(document='123',amount='100,00',payment_date='14/10/2026')
  payload['parts']=[dict(side='debit',code='81',amount='100,00'),dict(side='credit',code='786',amount='100,00')]
  payload['installment']=dict(note=note,total=3,current=2,boleto_cents=10000,current_date='14/10/2026')
  payload['fiscal_notes']=[note]
  saved=f.call('save_payment',**payload);f.call('payment_transfer_export',id=saved['id'],path=str(self.file))
  preview=self.preview();self.assertEqual(preview['installments'],3)
  imported=self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])
  opened=self.call('payment',company=imported['company'],plan=imported['plan'],id=imported['id'])
  self.assertEqual(opened['installment']['number'],2);self.assertEqual(opened['fiscal_notes'],f.call('payment',id=saved['id'])['fiscal_notes'])
  db=Database(self.target)
  try:
   service=Service(db);self.assertEqual(len(service.entries(imported['company'])),2)
   self.assertEqual(len(service.installments(imported['company'],imported['plan'])),3)
   self.assertTrue(service.account_search(imported['company'],imported['plan'],'Conta 81'))
  finally:db.engine.dispose()
 def test_preview_does_not_import_and_source_remains_unchanged(self):
  saved=self.export();before=[(e.id,e.revision,e.formulas_json) for e in self.f.s.entries(self.f.c)]
  self.preview();self.assertEqual(self.call('bootstrap')['companies'],[])
  self.assertEqual(before,[(e.id,e.revision,e.formulas_json) for e in self.f.s.entries(self.f.c)])
 def create_periods(self):
  import uuid
  for period in ('2025-12','2026-10','2026-11'):
   book=self.f.s.create_workbook(self.f.c,self.f.p,period,period)
   payload=self.f.payload();payload['request_id']=str(uuid.uuid4());payload['form']['payment_date']=period+'-14';payload['form']['document']=period
   self.f.call('save_payment',workbook=book,period=period,**payload)
 def test_month_year_and_all_packages_include_every_payment(self):
  self.create_periods()
  for mode,period,count in [('month','2026-10',1),('year','2026',2),('all','',3)]:
   result=self.f.call('payment_transfer_export',range=mode,period=period,path=str(self.file))
   self.assertEqual(result['payments'],count);self.assertEqual(result['parts'],count*3)
   self.assertEqual(self.preview()['payments'],count)
  imported=self.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'])
  self.assertEqual(imported['payments'],3)
  listing=self.call('list',company=imported['company'],plan=imported['plan'],workbook=imported['workbook'],all_months=True)
  self.assertEqual(len(listing['rows']),3);self.assertEqual({r['period'] for r in listing['rows']},{'2025-12','2026-10','2026-11'})
 def test_annual_excel_has_every_month_and_period_validation(self):
  self.create_periods();path=Path(self.tmp.name)/'annual.xlsx'
  result=self.f.call('payment_export_excel',range='year',period='2026',path=str(path),allow_pending=True)
  self.assertEqual(result['rows'],6)
  from openpyxl import load_workbook
  workbook=load_workbook(path,read_only=True,data_only=True)
  try:self.assertEqual(workbook.active.max_row,7)
  finally:workbook.close()
  for mode,period in [('year','26'),('month','2026-13'),('month','2024-01'),('bad','2026')]:
   with self.assertRaises(ValueError):self.f.call('payment_transfer_export',range=mode,period=period,path=str(self.file))
 def test_version_one_single_payment_remains_importable(self):
  self.export();data=json.loads(self.file.read_text(encoding='utf-8'));data['version']=1;data.pop('roots',None);self.file.write_text(json.dumps(data),encoding='utf-8')
  preview=self.preview();self.assertEqual(preview['payments'],1)
  self.assertEqual(self.call('payment_transfer_import',path=str(self.file),digest=preview['digest'])['payments'],1)
