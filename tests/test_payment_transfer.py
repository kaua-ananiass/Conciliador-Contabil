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

 def overlapping_packages(self,legacy=False):
  self.export(True)
  payload=self.f.payload();payload['form'].update(document='PAGAMENTO-CUMARI',amount='100,00')
  payload['parts']=[dict(side='debit',code='789',amount='100,00'),dict(side='credit',code='131',amount='100,00')]
  self.f.call('save_payment',company=self.f.payer,plan=self.f.payer_plan,workbook=self.f.payer_book,**payload)
  paths=[]
  for name,company,plan in [('goiandira',self.f.c,self.f.p),('cumari',self.f.payer,self.f.payer_plan)]:
   path=Path(self.tmp.name)/(name+'.conciliador')
   self.f.call('payment_transfer_export',company=company,plan=plan,range='month',period='2026-10',path=str(path))
   if legacy:
    data=json.loads(path.read_text(encoding='utf-8'));data['version']=2;data.pop('identities')
    path.write_text(json.dumps(data),encoding='utf-8')
   paths.append(path)
  return paths

 def import_file(self,path,target=None):
  from aden.payment_transfer import read_package,import_payment
  db=Database(target or self.target)
  try:return import_payment(Service(db),dict(path=str(path),digest=read_package(path)[1]))
  finally:db.engine.dispose()

 def assert_single_counterpart(self,result):
  from aden.models import Entry
  from sqlalchemy import select
  from aden.intercompany import peers,opening_destination
  db=Database(self.target)
  try:
   service=Service(db)
   with db.Session() as session:
    entries=list(session.scalars(select(Entry).where(Entry.deleted==False)))
    self.assertEqual(len(entries),6)
    mirrored=[r for r in entries if json.loads(r.formulas_json).get('intercompany_source')]
    self.assertEqual(len(mirrored),1)
    peer=mirrored[0];source=session.get(Entry,json.loads(peer.formulas_json)['intercompany_source'])
    self.assertEqual([r.id for r in peers(session,source)],[peer.id])
    self.assertEqual(opening_destination(service,peer)['id'],source.id)
    self.assertEqual(sum(r.amount_cents for r in entries if r.company_id==peer.company_id and r.credit=='131'),20150)
  finally:db.engine.dispose()

 def test_company_months_reuse_shared_counterpart_in_either_import_order(self):
  paths=self.overlapping_packages()
  for order in (paths,list(reversed(paths))):
   with self.subTest(first=order[0].stem):
    self.target=Path(self.tmp.name)/('destination-'+order[0].stem)
    self.call('create_company',name='Empresa preexistente')
    first=self.import_file(order[0]);second=self.import_file(order[1])
    self.assertEqual(second['reused_parts'],4)
    self.assertEqual(first['imported_parts']+second['imported_parts'],6)
    self.assert_single_counterpart(second)

 def test_old_files_also_reuse_reciprocal_counterpart(self):
  paths=self.overlapping_packages(legacy=True)
  self.import_file(paths[0])
  # Reproduce metadata written by the former importer, which had no stable identities.
  from aden.models import Entry
  from sqlalchemy import select
  first=json.loads(paths[0].read_text(encoding='utf-8'))
  db=Database(self.target)
  try:
   with db.Session.begin() as session:
    for row in session.scalars(select(Entry)):row.original_json=json.dumps({'transfer_package':first['package_id']})
  finally:db.engine.dispose()
  result=self.import_file(paths[1])
  self.assertEqual((result['imported_parts'],result['reused_parts']),(2,4))
  self.assert_single_counterpart(result)

 def test_new_export_of_same_period_reuses_rows_but_identical_independent_payments_remain(self):
  self.export();first=self.import_file(self.file)
  path=Path(self.tmp.name)/'again.conciliador'
  self.f.call('payment_transfer_export',range='month',period='2026-10',path=str(path))
  result=self.import_file(path)
  self.assertEqual(result['id'],first['id']);self.assertEqual((result['imported_parts'],result['reused_parts']),(0,3))
  self.f.call('save_payment',**self.f.payload())
  self.f.call('payment_transfer_export',range='month',period='2026-10',path=str(path))
  result=self.import_file(path)
  self.assertEqual((result['imported_parts'],result['reused_parts']),(3,3))

 def test_reexport_through_another_computer_keeps_original_identity(self):
  self.export(True);first=self.import_file(self.file)
  second_file=Path(self.tmp.name)/'from-second-pc.conciliador'
  self.call('payment_transfer_export',company=first['company'],plan=first['plan'],id=first['id'],path=str(second_file))
  source=json.loads(self.file.read_text(encoding='utf-8'));forwarded=json.loads(second_file.read_text(encoding='utf-8'))
  self.assertEqual(set(source['identities']['entries'].values()),set(forwarded['identities']['entries'].values()))
  result=self.import_file(second_file,self.f.tmp.name)
  self.assertEqual((result['imported_parts'],result['reused_parts']),(0,4))

 def test_changed_existing_entry_blocks_overlap_without_overwrite_or_partial_import(self):
  paths=self.overlapping_packages();self.import_file(paths[0])
  from aden.models import Entry
  from sqlalchemy import select
  db=Database(self.target)
  try:
   with db.Session.begin() as session:
    row=session.scalar(select(Entry).order_by(Entry.id));row.document='EDITADO-NO-DESTINO';identifier=row.id
   with self.assertRaisesRegex(ValueError,'alterado'):self.import_file(paths[1])
   with db.Session() as session:
    self.assertEqual(len(list(session.scalars(select(Entry)))),4)
    self.assertEqual(session.get(Entry,identifier).document,'EDITADO-NO-DESTINO')
  finally:db.engine.dispose()

 def test_restore_deleted_export_into_original_database(self):
  self.export(linked=True)
  preview=self.f.call('delete_month_preview')
  self.f.call('delete_month',revisions=preview['revisions'])
  result=self.f.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'],restore_deleted=True)
  self.assertEqual(result['restored_parts'],4)
  self.assertEqual(result['imported_parts'],0)
  self.assertEqual(len(self.f.s.entries(self.f.c)),3)
  self.assertEqual(len(self.f.s.entries(self.f.payer)),1)

 def test_old_deleted_payment_versions_do_not_block_restore(self):
  from sqlalchemy import select
  from aden.models import Entry
  self.export();first=self.import_file(self.file)
  db=Database(self.target)
  try:
   with db.Session.begin() as session:
    rows=list(session.scalars(select(Entry)))
    for row in rows:
     row.deleted=True;row.original_json='{}'
     values={column.name:getattr(row,column.name) for column in Entry.__table__.columns if column.name!='id'}
     values['group_id']='old-deleted-copy';session.add(Entry(**values))
   restored=self.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'],restore_deleted=True)
   self.assertEqual(restored['restored_parts'],3)
   self.assertEqual(restored['imported_parts'],0)
   self.assertEqual(len(Service(db).entries(first['company'])),3)
   with db.Session() as session:self.assertEqual(len(list(session.scalars(select(Entry)))),6)
  finally:db.engine.dispose()

 def test_deleted_copies_with_same_portable_identity_do_not_block_restore(self):
  from sqlalchemy import select
  from aden.models import Entry
  self.export();first=self.import_file(self.file)
  db=Database(self.target)
  try:
   with db.Session.begin() as session:
    rows=list(session.scalars(select(Entry)))
    for row in rows:
     row.deleted=True
     values={column.name:getattr(row,column.name) for column in Entry.__table__.columns if column.name!='id'}
     values['group_id']='old-deleted-copy';session.add(Entry(**values))
   restored=self.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'],restore_deleted=True)
   self.assertEqual(restored['restored_parts'],3)
   self.assertEqual(restored['imported_parts'],0)
   self.assertEqual(len(Service(db).entries(first['company'])),3)
   with db.Session() as session:self.assertEqual(len(list(session.scalars(select(Entry)))),6)
  finally:db.engine.dispose()

 def test_deleted_month_can_be_restored_from_same_file_without_duplicates(self):
  self.export(linked=True);result=self.import_file(self.file)
  scope=dict(company=result['company'],plan=result['plan'])
  preview=self.call('delete_month_preview',**scope,period='2026-10')
  self.call('delete_month',**scope,period='2026-10',revisions=preview['revisions'])
  db=Database(self.target)
  try:self.assertEqual(Service(db).workbooks(result['company'],result['plan']),[])
  finally:db.engine.dispose()
  restored=self.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'],restore_deleted=True)
  self.assertEqual(restored['restored_parts'],4)
  self.assertEqual(restored['imported_parts'],0)
  opened=self.call('payment',**scope,id=restored['id'])
  self.assertEqual(len(opened['parts']),3)
  with self.assertRaisesRegex(ValueError,'duplicado'):
   self.call('payment_transfer_import',path=str(self.file),digest=self.preview()['digest'],restore_deleted=True)
  self.call('delete',**scope,workbook=restored['workbook'],id=restored['id'],revisions=opened['revisions'])

 def test_deleted_entry_is_not_silently_recreated(self):
  self.export();result=self.import_file(self.file)
  opened=self.call('payment',company=result['company'],plan=result['plan'],id=result['id'])
  self.call('delete',company=result['company'],plan=result['plan'],workbook=result['workbook'],id=result['id'],revisions=opened['revisions'])
  self.f.call('payment_transfer_export',range='month',period='2026-10',path=str(self.file))
  with self.assertRaisesRegex(ValueError,'excluído'):self.import_file(self.file)

 def test_overlapping_installment_exports_do_not_duplicate_schedule(self):
  self.test_installment_schedule_and_fiscal_notes_survive_without_future_payments()
  self.f.call('payment_transfer_export',range='year',period='2026',path=str(self.file))
  result=self.import_file(self.file)
  self.assertEqual((result['imported_parts'],result['reused_parts']),(0,2))
  db=Database(self.target)
  try:self.assertEqual(len(Service(db).installments(result['company'],result['plan'])),3)
  finally:db.engine.dispose()

 def test_local_review_and_comment_are_preserved_on_overlap(self):
  self.export();result=self.import_file(self.file)
  from aden.models import Entry
  db=Database(self.target)
  try:
   with db.Session.begin() as session:
    row=session.get(Entry,result['id']);row.reviewed=False;row.internal_comment='Conferencia local';row.revision+=1
   self.f.call('payment_transfer_export',range='year',period='2026',path=str(self.file))
   repeated=self.import_file(self.file)
   self.assertEqual(repeated['reused_parts'],3)
   with db.Session() as session:
    row=session.get(Entry,result['id']);self.assertFalse(row.reviewed);self.assertEqual(row.internal_comment,'Conferencia local');self.assertEqual(row.revision,2)
  finally:db.engine.dispose()

 def test_new_parts_in_existing_group_roll_back_instead_of_splitting_group(self):
  self.export();self.import_file(self.file)
  source=self.f.call('list')['rows'][0]
  opened=self.f.call('payment',id=source['id'])
  self.f.call('save_payment',id=source['id'],revisions=opened['revisions'],request_id=__import__('uuid').uuid4().hex,
              form=opened['form'],parts=[dict(side='debit',code='81',amount='100,00'),dict(side='debit',code='274',amount='1,50'),dict(side='credit',code='786',amount='100,00'),dict(side='credit',code='786',amount='1,50')])
  self.f.call('payment_transfer_export',range='month',period='2026-10',path=str(self.file))
  with self.assertRaisesRegex(ValueError,'alterado|mudou'):self.import_file(self.file)
