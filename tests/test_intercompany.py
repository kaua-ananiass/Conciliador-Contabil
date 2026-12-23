import json
import uuid
from unittest.mock import patch
from tests.test_desktop_api import DesktopAPITests
from aden.service import Service


class IntercompanyTests(DesktopAPITests):
    def test_counterpart_can_navigate_to_origin_without_changing_rows(self):
        created=self.call('save_payment',**self.relation_payload())
        peer=self.s.entries(self.payer)[0]
        before=[(row.id,row.revision,row.formulas_json) for company in (self.c,self.payer) for row in self.s.entries(company)]
        result=self.call('payment',company=self.payer,plan=self.payer_plan,id=peer.id,_open_origin=True)
        self.assertFalse(result['editable'])
        self.assertEqual(result['redirect']['id'],created['id'])
        self.assertEqual((result['redirect']['company'],result['redirect']['plan'],result['redirect']['workbook']),(self.c,self.p,self.b))
        after=[(row.id,row.revision,row.formulas_json) for company in (self.c,self.payer) for row in self.s.entries(company)]
        self.assertEqual(before,after)
        with self.assertRaisesRegex(ValueError,'origem'):self.call('payment',company=self.payer,plan=self.payer_plan,id=peer.id)
        preview=self.call('payment_preview',company=self.payer,plan=self.payer_plan,id=peer.id,_open_origin=True)
        self.assertNotIn('redirect',preview)
        self.assertEqual(preview['id'],peer.id)

    def test_counterpart_navigation_requires_reciprocal_link(self):
        created=self.call('save_payment',**self.relation_payload());peer=self.s.entries(self.payer)[0]
        from aden.models import Entry
        with self.db.Session.begin() as session:
            source=session.get(Entry,created['id']);metadata=json.loads(source.formulas_json);metadata.pop('intercompany_link');source.formulas_json=json.dumps(metadata)
        with self.assertRaisesRegex(ValueError,'vínculo'):
            self.call('payment',company=self.payer,plan=self.payer_plan,id=peer.id,_open_origin=True)

    def test_counterpart_navigation_rejects_deleted_origin(self):
        created=self.call('save_payment',**self.relation_payload());peer=self.s.entries(self.payer)[0]
        from aden.models import Entry
        with self.db.Session.begin() as session:session.get(Entry,created['id']).deleted=True
        with self.assertRaisesRegex(ValueError,'origem'):
            self.call('payment',company=self.payer,plan=self.payer_plan,id=peer.id,_open_origin=True)

    def test_delete_month_from_counterpart_removes_full_payment(self):
        self.call('save_payment',**self.relation_payload())
        scope=dict(company=self.payer,plan=self.payer_plan,workbook=self.payer_book)
        preview=self.call('delete_month_preview',**scope)
        self.assertEqual(preview['parts'],4)
        self.assertEqual(preview['external_parts'],3)
        self.call('delete_month',**scope,revisions=preview['revisions'])
        self.assertEqual(self.s.entries(self.c),[])
        self.assertEqual(self.s.entries(self.payer),[])

    def relation_payload(self):
        self.payer=self.s.create_company('Empresa Alfa',seed_rules=False)
        self.payer_plan=self.s.plans(self.payer)[0].id
        self.payer_book=self.s.create_workbook(self.payer,self.payer_plan,'Outubro pagadora','2026-10')
        for code in ('789','131'):
            self.s.save_account(self.payer,self.payer_plan,dict(code=code,description='Conta '+code,verified=True,kind='analitica'))
        data=self.payload()
        data['intercompany']=dict(company=self.payer,plan=self.payer_plan,workbook=self.payer_book,current_credit='786',debit='789',credit='131')
        return data

    def test_linked_save_replay_edit_export_and_delete(self):
        data=self.relation_payload()
        created=self.call('save_payment',**data)
        self.call('save_payment',**data)
        self.assertEqual(len(self.s.entries(self.c)),3)
        payer=self.s.entries(self.payer)
        self.assertEqual(len(payer),1)
        self.assertEqual({(e.debit,e.credit,e.amount_cents) for e in payer},{('789','131',10150)})
        self.assertEqual({e.workbook_id for e in payer},{self.payer_book})
        loaded=self.call('payment',id=created['id'])
        self.assertEqual(loaded['intercompany'],data['intercompany'])
        self.assertEqual(self.call('intercompany_rule',bank_name='BB Empresa Alfa'),data['intercompany'])
        self.assertIsNone(self.call('intercompany_rule',bank_name='Outro banco'))
        data.update(id=loaded['id'],revisions=loaded['revisions'],request_id=str(uuid.uuid4()))
        data['form']['document']='999'
        self.call('save_payment',**data)
        self.assertEqual(len(self.s.entries(self.payer)),1)
        self.assertEqual({e.document for e in self.s.entries(self.payer)},{'999'})
        from pathlib import Path
        from openpyxl import load_workbook
        export=Path(self.tmp.name)/'pagadora.xlsx'
        self.call('export',company=self.payer,plan=self.payer_plan,workbook=self.payer_book,path=str(export))
        workbook=load_workbook(export)
        self.assertEqual(workbook.active.max_row,2)
        workbook.close()
        updated=self.call('payment',id=created['id'])
        self.assertEqual(self.call('delete',id=updated['id'],revisions=updated['revisions']),4)
        self.assertEqual(self.s.entries(self.c),[])
        self.assertEqual(self.s.entries(self.payer),[])

    def test_invalid_target_account_period_and_source_credit_write_nothing(self):
        data=self.relation_payload()
        for key,value in [('company',self.c),('debit','81'),('workbook',self.b),('current_credit','131')]:
            original=data['intercompany'][key];data['intercompany'][key]=value
            with self.assertRaises(ValueError):self.call('save_payment',**data)
            self.assertEqual(self.s.entries(self.c),[])
            self.assertEqual(self.s.entries(self.payer),[])
            data['intercompany'][key]=original

    def test_peer_failure_rolls_back_both_companies(self):
        data=self.relation_payload();save=Service.save_entry
        def fail(service,company,*args,**kwargs):
            if company==self.payer:raise ValueError('Falha simulada na pagadora')
            return save(service,company,*args,**kwargs)
        with patch.object(Service,'save_entry',fail),self.assertRaises(ValueError):self.call('save_payment',**data)
        self.assertEqual(self.s.entries(self.c),[])
        self.assertEqual(self.s.entries(self.payer),[])

    def test_independent_peer_edit_delete_and_stale_link_are_rejected(self):
        data=self.relation_payload();created=self.call('save_payment',**data)
        peer=self.s.entries(self.payer)[0]
        with self.assertRaisesRegex(ValueError,'origem'):
            self.call('payment',company=self.payer,plan=self.payer_plan,id=peer.id)
        with self.assertRaisesRegex(ValueError,'origem'):
            self.call('delete',company=self.payer,plan=self.payer_plan,workbook=self.payer_book,id=peer.id)
        loaded=self.call('payment',id=created['id'])
        from aden.models import Entry
        with self.db.Session.begin() as session:session.get(Entry,peer.id).revision+=1
        data.update(id=loaded['id'],revisions=loaded['revisions'])
        with self.assertRaisesRegex(ValueError,'alterada'):self.call('save_payment',**data)
        with self.assertRaisesRegex(ValueError,'alterada'):self.call('delete',id=loaded['id'],revisions=loaded['revisions'])
        self.assertEqual(len(self.s.entries(self.c)),3)
        self.assertEqual(len(self.s.entries(self.payer)),1)

    def test_disabling_relation_retires_old_counterpart(self):
        data=self.relation_payload();created=self.call('save_payment',**data)
        loaded=self.call('payment',id=created['id'])
        data.update(id=loaded['id'],revisions=loaded['revisions'],intercompany=None)
        self.call('save_payment',**data)
        self.assertEqual(len(self.s.entries(self.c)),3)
        self.assertEqual(self.s.entries(self.payer),[])
