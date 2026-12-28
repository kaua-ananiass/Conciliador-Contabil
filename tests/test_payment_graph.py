import json
from sqlalchemy import select
from aden.models import Entry
from tests.test_intercompany import IntercompanyTests


class PaymentGraphTests(IntercompanyTests):
    def test_long_card_contents_expand_without_overlapping_other_nodes(self):
        from aden.models import Company, Account
        data=self.relation_payload()
        data['form']['supplier_name']='Fornecedor fictício com razão social extensa para conferência do mapa ' * 2
        data['form']['bank_name']='Banco fictício - Conta de pagamento com identificação completa ' * 2
        data['form']['document']='000001234567890 / 000009876543210 / 000001111111111'
        with self.db.Session.begin() as session:
            session.get(Company,self.payer).name='Empresa pagadora fictícia com identificação extensa ' * 2
            for account in session.scalars(select(Account).where(Account.company_id==self.payer)):
                account.description='Empréstimos entre partes relacionadas - descrição completa da conta contábil ' * 2
        saved=self.call('save_payment',**data)
        graph=self.call('payment_graph',ids=[saved['id']],group_suppliers=True)
        peer=next(node for node in graph['nodes'] if node['kind']=='linked-payment')
        vendor=next(node for node in graph['nodes'] if node['kind']=='supplier')
        self.assertGreater(peer['height'],350)
        self.assertGreaterEqual(vendor['height'],peer['y']-vendor['y']+peer['height'])
        detailed=self.call('payment_graph',id=saved['id'])
        for index,a in enumerate(detailed['nodes']):
            for b in detailed['nodes'][index+1:]:
                self.assertTrue(a['x']+320<=b['x'] or b['x']+320<=a['x'] or a['y']+a.get('height',145)<=b['y'] or b['y']+b.get('height',145)<=a['y'])

    def test_supplier_group_keeps_invoices_and_counterparties_separate(self):
        first=self.call('save_payment',**self.relation_payload())
        second=self.call('save_payment',**self.relation_payload())
        graph=self.call('payment_graph',ids=[first['id'],second['id']],group_suppliers=True)
        self.assertEqual(graph['suppliers'],1)
        self.assertEqual(graph['groups'],2)
        self.assertEqual(len(graph['nodes']),3)
        vendor=next(node for node in graph['nodes'] if node['kind']=='supplier')
        self.assertEqual({row['entry'] for row in vendor['invoices']},{first['id'],second['id']})
        self.assertEqual(vendor['amount'],20300)
        self.assertEqual(len(graph['edges']),2)
        self.assertNotEqual(graph['edges'][0]['source_offset'],graph['edges'][1]['source_offset'])
        self.assertTrue(all(len(row['lines'])==3 for row in vendor['invoices']))
        self.assertTrue(all(node['y']+node.get('height',145)<=vendor['y']+vendor['height'] for node in graph['nodes'] if node['kind']=='linked-payment'))

    def test_supplier_group_does_not_merge_distinct_tax_ids(self):
        import copy
        from aden.payment_graph import supplier_groups
        saved=self.call('save_payment',**self.relation_payload())
        original=self.call('payment_graph',id=saved['id'])
        first=copy.deepcopy(original);second=copy.deepcopy(original)
        first['nodes'][0]['supplier_tax_id']='11111111000111'
        second['nodes'][0]['supplier_tax_id']='22222222000122'
        graph=supplier_groups([first,second],0)
        self.assertEqual(graph['suppliers'],2)
        vendors=[node for node in graph['nodes'] if node['kind']=='supplier']
        self.assertGreaterEqual(vendors[1]['y'],vendors[0]['y']+vendors[0]['height'])

    def test_all_links_respects_selection_and_places_trees_without_overlap(self):
        first=self.call('save_payment',**self.relation_payload())
        second=self.call('save_payment',**self.relation_payload())
        ordinary=self.call('save_payment',**self.payload())
        graph=self.call('payment_graph',ids=[first['id'],second['id'],ordinary['id'],first['id']])
        self.assertEqual(graph['groups'],2)
        self.assertEqual(graph['unlinked'],1)
        self.assertEqual(len(graph['nodes']),12)
        self.assertEqual(len({n['id'] for n in graph['nodes']}),12)
        for index,a in enumerate(graph['nodes']):
            for b in graph['nodes'][index+1:]:
                self.assertTrue(a['x']+320<=b['x'] or b['x']+320<=a['x'] or a['y']+145<=b['y'] or b['y']+145<=a['y'])
        subset=self.call('payment_graph',ids=[second['id']])
        self.assertEqual(subset['groups'],1)
        self.assertEqual(subset['nodes'][0]['entry'],second['id'])

    def test_all_links_empty_and_scope_validation(self):
        self.assertEqual(self.call('payment_graph',ids=[])['nodes'],[])
        saved=self.call('save_payment',**self.relation_payload())
        with self.assertRaises(ValueError):self.call('payment_graph',ids=[saved['id']],company=self.payer,plan=self.payer_plan)

    def test_graph_includes_origin_parts_counterpart_and_descriptions(self):
        saved=self.call('save_payment',**self.relation_payload())
        before=[(r.id,r.revision) for r in self.s.entries(self.c)]
        graph=self.call('payment_graph',id=saved['id'])
        self.assertTrue(graph['linked'])
        self.assertEqual(graph['warnings'],[])
        self.assertEqual(len(graph['nodes']),6)
        self.assertEqual(len(graph['edges']),5)
        self.assertTrue(all(e['state']=='ok' for e in graph['edges']))
        self.assertEqual([(r.id,r.revision) for r in self.s.entries(self.c)],before)
        peer=self.s.entries(self.payer)[0]
        reverse=self.call('payment_graph',company=self.payer,plan=self.payer_plan,id=peer.id)
        self.assertEqual(graph,reverse)

    def test_missing_counterpart_is_shown_not_hidden(self):
        saved=self.call('save_payment',**self.relation_payload())
        with self.db.Session.begin() as session:
            peer=session.scalar(select(Entry).where(Entry.company_id==self.payer));peer.deleted=True
        graph=self.call('payment_graph',id=saved['id'])
        self.assertTrue(any(n['kind']=='missing' for n in graph['nodes']))
        self.assertTrue(any(e['state']=='error' for e in graph['edges']))

    def test_unlinked_payment_does_not_invent_counterpart(self):
        saved=self.call('save_payment',**self.payload())
        graph=self.call('payment_graph',id=saved['id'])
        self.assertFalse(graph['linked'])
        self.assertEqual(len(graph['nodes']),4)

    def test_graph_rejects_other_company(self):
        saved=self.call('save_payment',**self.relation_payload())
        with self.assertRaises(ValueError):self.call('payment_graph',company=self.payer,plan=self.payer_plan,id=saved['id'])
