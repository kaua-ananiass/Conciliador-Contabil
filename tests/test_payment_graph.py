import json
from sqlalchemy import select
from aden.models import Entry
from tests.test_intercompany import IntercompanyTests


class PaymentGraphTests(IntercompanyTests):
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
