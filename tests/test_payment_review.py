import json
import unittest
from tests.test_desktop_api import DesktopAPITests


class PaymentReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=DesktopAPITests()
        self.fixture.setUp()

    def tearDown(self):
        self.fixture.tearDown()

    def test_review_and_reopen_updates_every_part_without_changing_accounting(self):
        f=self.fixture
        payload=f.payload();payload['form']['reviewed']=False
        created=f.call('save_payment',**payload)
        rows=f.s.entries(f.c)
        before=[(r.id,r.debit,r.credit,r.amount_cents,r.document,r.formulas_json) for r in rows]
        anchor=f.s.entry(f.c,created['id'])
        result=f.call('payment_review',id=anchor.id,revision=anchor.revision,reviewed=True)
        self.assertEqual(set(result['ids']),{r.id for r in rows})
        self.assertTrue(all(r.reviewed for r in f.s.entries(f.c)))
        self.assertTrue(f.call('payment',id=anchor.id)['form']['reviewed'])
        self.assertEqual(before,[(r.id,r.debit,r.credit,r.amount_cents,r.document,r.formulas_json) for r in f.s.entries(f.c)])
        f.call('payment_review',id=anchor.id,revision=result['revisions'][anchor.id],reviewed=False)
        self.assertFalse(any(r.reviewed for r in f.s.entries(f.c)))

    def test_stale_revision_invalid_state_and_wrong_scope_do_not_write(self):
        f=self.fixture
        created=f.call('save_payment',**f.payload());anchor=f.s.entry(f.c,created['id'])
        before=[(r.id,r.revision,r.reviewed) for r in f.s.entries(f.c)]
        for extra in ({'revision':anchor.revision-1,'reviewed':False},{'revision':anchor.revision,'reviewed':'false'},{'revision':anchor.revision,'reviewed':False,'plan':999999}):
            with self.assertRaises(ValueError):f.call('payment_review',id=anchor.id,**extra)
        other=f.s.create_company('Outra empresa',seed_rules=False)
        with self.assertRaises(ValueError):f.call('payment_review',id=anchor.id,company=other,plan=f.s.plans(other)[0].id,revision=anchor.revision,reviewed=False)
        self.assertEqual(before,[(r.id,r.revision,r.reviewed) for r in f.s.entries(f.c)])
