import os,tempfile,unittest,uuid,json
from pathlib import Path
from unittest.mock import patch
from aden.database import Database
from aden.service import Service
from aden.desktop_api import handle
class DesktopAPITests(unittest.TestCase):
 def test_inline_preview_returns_all_parts_without_writing(self):
  saved=self.call('save_payment',**self.payload())
  before=[(e.id,e.revision,e.formulas_json) for e in self.s.entries(self.c)]
  preview=self.call('payment_preview',id=saved['id'])
  self.assertEqual(len(preview['parts']),3)
  self.assertEqual([p['code'] for p in preview['parts']],['81','274','786'])
  self.assertEqual(preview['form']['amount'],'101,50')
  self.assertEqual([(e.id,e.revision,e.formulas_json) for e in self.s.entries(self.c)],before)
  other=self.s.create_company('Outra empresa',seed_rules=False);other_plan=self.s.plans(other)[0].id
  with self.assertRaises(ValueError):self.call('payment_preview',company=other,plan=other_plan,id=saved['id'])
 def test_delete_month_atomic_and_scoped(self):
  self.call('save_payment',**self.payload())
  other=self.s.create_workbook(self.c,self.p,'Novembro','2026-11')
  data=self.payload();data['form']['payment_date']='2026-11-10'
  self.call('save_payment',**{**data,'workbook':other,'period':'2026-11'})
  preview=self.call('delete_month_preview')
  self.assertEqual(preview['parts'],3)
  with self.assertRaises(ValueError):self.call('delete_month',revisions={})
  self.assertEqual(len(self.s.entries(self.c)),6)
  self.call('delete_month',revisions=preview['revisions'])
  self.assertEqual(len(self.s.entries(self.c)),3)
  self.assertTrue(all(e.period=='2026-11' for e in self.s.entries(self.c)))
  self.assertEqual(self.call('delete_month_preview')['parts'],0)
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.db=Database(self.tmp.name);self.s=Service(self.db);self.c=self.s.create_company('Empresa teste',seed_rules=False);self.p=self.s.plans(self.c)[0].id;self.b=self.s.create_workbook(self.c,self.p,'Outubro','2026-10')
  for code in ('81','274','786'):self.s.save_account(self.c,self.p,dict(code=code,description='Conta '+code,verified=True,kind='analitica'))
  self.scope=dict(company=self.c,plan=self.p,workbook=self.b,period='2026-10')
 def tearDown(self):self.db.engine.dispose();self.tmp.cleanup()
 def call(self,action,**payload):return handle(self.tmp.name,dict(action=action,payload={**self.scope,**payload}))
 def payload(self):return dict(request_id=str(uuid.uuid4()),form=dict(payment_date='14/10/2026',supplier_name='Fornecedor Exemplo',document='158247',description='Parcela 1/3',bank_name='BB Empresa Alfa',amount='101,50',reviewed=True,internal_comment='Só Aden'),parts=[dict(side='debit',code='81',amount='100,00',name=''),dict(side='debit',code='274',amount='1,50',name='Juros'),dict(side='credit',code='786',amount='101,50',name='')])
 def test_atomic_composition_roundtrip_export_and_delete(self):
  data=self.payload();result=self.call('save_payment',**data);self.assertEqual(len(self.s.entries(self.c)),3);self.assertFalse(self.s.validate(self.c,self.s.entries(self.c)))
  loaded=self.call('payment',id=result['id']);self.assertEqual(loaded['form']['description'],'Parcela 1/3');self.assertEqual(loaded['parts'][1]['name'],'Juros');self.assertEqual(loaded['parts'][0]['document'],'');self.assertEqual(loaded['form']['internal_comment'],'Só Aden')
  listing=self.call('list');self.assertEqual(len(listing['rows']),1);self.assertEqual(listing['rows'][0]['amount_cents'],10150)
  path=Path(self.tmp.name)/'out.xlsx';self.call('export',path=str(path));from openpyxl import load_workbook
  book=load_workbook(path);self.assertEqual(book.active.max_row,4);self.assertEqual(book.active.cell(3,6).value,1.5);book.close()
  removed=self.call('delete',id=loaded['id'],revisions=loaded['revisions']);self.assertEqual(removed,3);self.assertEqual(self.call('list')['rows'],[])
 def test_idempotency_and_concurrent_revisions(self):
  data=self.payload();first=self.call('save_payment',**data);again=self.call('save_payment',**data);self.assertEqual(first['id'],again['id']);self.assertTrue(again['replayed']);self.assertEqual(len(self.s.entries(self.c)),3)
  loaded=self.call('payment',id=first['id']);data['id']=loaded['id'];data['revisions']=loaded['revisions'];data['request_id']=str(uuid.uuid4());data['form']['document']='999';self.call('save_payment',**data)
  reopened=self.call('payment',id=first['id']);self.assertEqual(reopened['form']['document'],'999');self.assertEqual(reopened['parts'][0]['document'],'')
  with self.assertRaisesRegex(ValueError,'mudou'):self.call('save_payment',**data)
 def test_mismatch_wrong_account_and_company_do_not_write(self):
  data=self.payload();data['parts'][0]['amount']='99,00'
  with self.assertRaises(ValueError):self.call('save_payment',**data)
  self.assertEqual(self.s.entries(self.c),[]);data=self.payload();data['parts'][0]['code']='99'
  with self.assertRaisesRegex(ValueError,'analítica'):self.call('save_payment',**data)
  other=self.s.create_company('Outra');otherplan=self.s.plans(other)[0].id
  with self.assertRaises(ValueError):self.call('save_payment',company=other,plan=otherplan,**self.payload())
  self.assertEqual(self.s.entries(self.c),[])
 def test_failed_line_rolls_back_all_rows(self):
  original=Service.save_entry;calls=[]
  def fail(instance,*args,**kwargs):
   calls.append(1)
   if len(calls)==2:raise RuntimeError('Falha simulada')
   return original(instance,*args,**kwargs)
  with patch.object(Service,'save_entry',fail):
   with self.assertRaises(RuntimeError):self.call('save_payment',**self.payload())
  self.assertEqual(self.s.entries(self.c),[])
 def test_fiscal_uses_bound_company_and_session_password(self):
  from aden.models import Company
  with self.db.Session.begin() as session:session.get(Company,self.c).external_code='219'
  with patch('aden.fiscal.find_fiscal_notes',return_value={'notes':[]}) as find:self.call('fiscal',document='158247',password='secret');self.assertEqual(find.call_args.args[2],'219');self.assertEqual(find.call_args.args[1],'secret')
  self.assertFalse(any('secret' in p.read_text(encoding='utf-8') for p in Path(self.tmp.name).glob('*.json')))
 def test_profile_never_persists_password_and_company_scope(self):
  with patch('aden.alterdata.diagnose',return_value={'database':'TEST','read_only':True}):self.call('connection_test',kind='fiscal',settings={'host':'localhost','port':5432,'dbname':'TEST','user':'tester','password':'secret'},password='secret')
  profile=json.loads((Path(self.tmp.name)/'fiscal_conexao.json').read_text());self.assertNotIn('password',profile)
  with self.assertRaises(ValueError):self.call('context',company=999)
 def test_supplier_autocomplete_scope_and_password_not_in_catalog(self):
  from aden.models import Company
  with self.db.Session.begin() as session:session.get(Company,self.c).external_code='219'
  self.s.save_supplier(self.c,'Fornecedor local');other=self.s.create_company('Outra');self.s.save_supplier(other,'Fornecedor da outra empresa')
  self.assertEqual([x['name'] for x in self.call('local_suppliers')],['Fornecedor local'])
  with patch('aden.fiscal.fiscal_supplier_catalog',return_value={'suppliers':[],'read_only':True}) as catalog:
   result=self.call('fiscal_suppliers',password='secret');self.assertTrue(result['read_only']);self.assertEqual(catalog.call_args.args[2],'219');self.assertEqual(catalog.call_args.args[1],'secret')
  with self.assertRaisesRegex(ValueError,'senha'):self.call('fiscal_suppliers')
 def test_legacy_october_group_opens_and_saves_without_losing_parts(self):
  e=self.s.save_split_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.b,supplier_name='EP',payment_date='14/10/2026',document='123',bank_name='Banco antigo',amount='101,50',debit='81',credit='786'),[dict(name='Juros',amount='1,50',code='274')]);loaded=self.call('payment',id=e);self.assertTrue(loaded['editable']);self.assertTrue(loaded['legacy_group'])
  before={row.id:row.formulas_json for row in self.s.entries(self.c)}
  self.assertEqual(len(loaded['parts']),3);self.assertEqual({row.id:row.formulas_json for row in self.s.entries(self.c)},before,'Opening must not change the original rows')
  data=self.payload();data.update(id=e,revisions=loaded['revisions'],form=loaded['form'],parts=loaded['parts']);data['form']['bank_name']='Banco corrigido'
  saved=self.call('save_payment',**data);self.assertEqual(saved['id'],e)
  reopened=self.call('payment',id=e);self.assertEqual(reopened['form']['bank_name'],'Banco corrigido');self.assertEqual(len(reopened['parts']),3);self.assertEqual(self.call('list')['rows'][0]['id'],e)
  rows=self.s.entries(self.c);self.assertEqual(len(rows),3);self.assertEqual(set(before),{row.id for row in rows});self.assertTrue(all('legacy_split' in json.loads(row.formulas_json) for row in rows))
 def test_legacy_multiple_notes_open_and_keep_their_documents(self):
  e=self.s.save_multiple_entry(self.c,self.p,dict(period='2026-10',workbook_id=self.b,supplier_name='EP',payment_date='14/10/2026',document='123 / 456',amount='101,50',credit='786'),[dict(document='123',amount='100,00',code='81'),dict(document='456',amount='1,50',code='274')])
  loaded=self.call('payment',id=e);self.assertTrue(loaded['editable']);self.assertEqual([p['document'] for p in loaded['parts'] if p['side']=='debit'],['123','456'])
  data=self.payload();data.update(id=e,revisions=loaded['revisions'],form=loaded['form'],parts=loaded['parts']);self.call('save_payment',**data)
  self.assertEqual(len(self.call('list')['rows']),1);self.assertEqual([p['document'] for p in self.call('payment',id=e)['parts'] if p['side']=='debit'],['123','456'])
 def test_multiple_fiscal_notes_survive_save_edit_and_reload(self):
  payload=self.payload();payload['form']['document']='00123 / 00456'
  notes=[dict(record_key='source:1',number='00123',supplier='Fornecedor Exemplo',amount_cents=10000,source='Entrada',password='never-save-this'),dict(record_key='source:2',number='00456',supplier='Fornecedor Exemplo',amount_cents=150,source='Entrada')]
  payload['fiscal_notes']=notes;saved=self.call('save_payment',**payload)
  loaded=self.call('payment',id=saved['id']);self.assertEqual([n['number'] for n in loaded['fiscal_notes']],['00123','00456']);self.assertEqual(loaded['form']['document'],'00123 / 00456');self.assertNotIn('password',loaded['fiscal_notes'][0])
  payload.update(id=saved['id'],revisions=loaded['revisions']);payload.pop('fiscal_notes');self.call('save_payment',**payload)
  self.assertEqual(len(self.call('payment',id=saved['id'])['fiscal_notes']),2)
  payload['fiscal_notes']=[];payload['revisions']=self.call('payment',id=saved['id'])['revisions'];self.call('save_payment',**payload);self.assertEqual(self.call('payment',id=saved['id'])['fiscal_notes'],[])
 def test_duplicate_and_cancelled_note_selection_is_rejected(self):
  payload=self.payload();note=dict(record_key='source:1',number='123',amount_cents=10150)
  for notes in [[note,note],[dict(note,cancelled='S')]]:
   with self.assertRaises(ValueError):self.call('save_payment',**{**payload,'fiscal_notes':notes})
  self.assertEqual(self.s.entries(self.c),[])
if __name__=='__main__':unittest.main()
