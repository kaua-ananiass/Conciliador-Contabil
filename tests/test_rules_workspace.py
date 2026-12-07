import json,tempfile,unittest
from aden.database import Database
from aden.service import Service
from aden.desktop_api import handle
from aden.models import BankRule

class RulesWorkspaceTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.db=Database(self.temp.name);self.service=Service(self.db)
  self.company=self.service.create_company('Empresa',seed_rules=False);self.plan=self.service.plans(self.company)[0].id
  self.other=self.service.create_company('Outra',seed_rules=False);self.other_plan=self.service.plans(self.other)[0].id
  for code in ('81','131'):self.service.save_account(self.company,self.plan,dict(code=code,description='Conta '+code,active=True,verified=True,kind='analitica'))
 def tearDown(self):self.db.engine.dispose();self.temp.cleanup()
 def call(self,action,**payload):return handle(self.temp.name,dict(action=action,payload=dict(company=self.company,plan=self.plan,**payload)))
 def data(self,**override):return dict(contains='Empresa Alfa',supplier_name='',debit='81',credit='',**override) if not override else {**self.data(),**override}
 def test_save_edit_and_keep_empty_credit(self):
  row=self.call('guia_rule_save',data=self.data());self.assertTrue(row['active'])
  self.call('guia_rule_save',id=row['id'],data=self.data(contains='Empresa Beta',debit='',credit='131'))
  rules=self.call('guia_rules');self.assertEqual(len(rules),1);self.assertEqual(rules[0]['debit'],'');self.assertEqual(rules[0]['credit'],'131')
 def test_combined_condition_and_pause(self):
  row=self.call('guia_rule_save',data=self.data(supplier_name='Fornecedor Exemplo'))
  self.assertEqual(self.call('guia_rule_values',bank_name='Empresa Alfa',supplier_name='Fornecedor Exemplo')['values']['debit'],'81')
  self.assertEqual(self.call('guia_rule_values',bank_name='Outro',supplier_name='Fornecedor Exemplo')['values'],{})
  self.call('guia_rule_toggle',id=row['id'],active=False)
  self.assertEqual(self.call('guia_rule_values',bank_name='Empresa Alfa',supplier_name='Fornecedor Exemplo')['values'],{})
  self.call('guia_rule_toggle',id=row['id'],active=True);self.call('guia_rule_delete',id=row['id']);self.assertEqual(self.call('guia_rules'),[])
 def test_duplicates_and_invalid_accounts_are_rejected(self):
  self.call('guia_rule_save',data=self.data())
  with self.assertRaises(ValueError):self.call('guia_rule_save',data=self.data())
  with self.assertRaises(ValueError):self.call('guia_rule_save',data=self.data(contains='Outra',debit='999'))
  self.assertEqual(len(self.call('guia_rules')),1)
 def test_other_company_cannot_modify_rule(self):
  row=self.call('guia_rule_save',data=self.data())
  for action in ('guia_rule_delete','guia_rule_toggle','guia_rule_save'):
   with self.assertRaises(ValueError):handle(self.temp.name,dict(action=action,payload=dict(company=self.other,plan=self.other_plan,id=row['id'],active=False,data=self.data())))
  self.assertEqual(len(self.call('guia_rules')),1)
 def test_rules_only_rejects_payments_before_preparing(self):
  with self.assertRaises(ValueError):self.call('guia_prepare',rules_only=True,response=json.dumps(dict(message='Teste',actions=[dict(kind='payment',data={})])))
 def test_contia_validated_rule_is_idempotent(self):
  reply=self.call('guia_prepare',rules_only=True,response=json.dumps(dict(message='Nova regra',actions=[dict(kind='rule',data=self.data())])))
  self.assertEqual(self.call('guia_rules'),[])
  identifier=reply['proposals'][0]['id'];one=self.call('guia_apply',rules_only=True,proposal_id=identifier);two=self.call('guia_apply',rules_only=True,proposal_id=identifier)
  self.assertEqual(one['id'],two['id']);self.assertEqual(len(self.call('guia_rules')),1)
