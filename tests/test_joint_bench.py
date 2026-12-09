"""Seal-time selection and restart audit under the joint evidence contract."""

from aperture_ratio.dispatch.workload import card, load, mount, tender
from support import Lab


CONSTANT = ((2, 2), (2, 2), (2, 2))
RATIO_HALF = ((2, 3), (2, 3), (2, 3))


class TestJointSealSelection(Lab):
    def test_preview_then_external_take_reselects_at_seal(self):
        # Regression: seal must evaluate the signing-site stock instead of
        # reusing the previewed proposal after the first fixture was taken.
        self.supp(load('unit', CONSTANT),
                  mount('a', 'unit', (1, 3)), mount('b', 'unit', (1, 3)),
                  tender('lane', ('a', 'b'), [card('only', (1, 1))], None, 'first'))
        self.assertEqual(self.action('preview')['proposed']['fixture'], 'a')
        self.call('take', fixture='a')
        sealed = self.action('seal')
        self.assertEqual(sealed['state'], 'sealed')
        self.assertEqual(sealed['fixture'], 'b')
        holders = {item['fixture']: item['holder']
                   for item in self.call('inventory')['fixtures']}
        self.assertEqual(holders, {'a': '@external', 'b': 'lane'})

    def test_seal_picks_fixture_qualifying_the_most_checks(self):
        checks = [card('for_da', (1, 1)),
                  card('for_db_one', ('3/2', '3/2')),
                  card('for_db_two', ('4/3', '5/3'))]
        self.supp(load('da', CONSTANT), mount('a', 'da', (1, 3)))
        self.supp(load('db', RATIO_HALF), mount('b', 'db', (1, 3)))
        self.supp(tender('lane', ('a', 'b'), checks, None, 'first'))
        sealed = self.action('seal')
        # a (ratio 1) qualifies 1 check; b (ratio 3/2) qualifies 2.
        self.assertEqual(sealed['fixture'], 'b')
        self.assertEqual([entry['state'] for entry in sealed['checks']],
                         ['held', 'qualified', 'qualified'])
        holders = {item['fixture']: item['holder']
                   for item in self.call('inventory')['fixtures']}
        self.assertEqual(holders, {'a': None, 'b': 'lane'})

    def test_preferred_tied_fixture_is_honored_when_still_claimable(self):
        self.supp(load('unit', CONSTANT),
                  mount('a', 'unit', (1, 3)), mount('b', 'unit', (1, 3)),
                  tender('lane', ('a', 'b'), [card('only', (1, 1))], 'b', 'any'))
        self.assertEqual(self.action('preview')['proposed']['fixture'], 'b')
        self.assertEqual(self.action('seal')['fixture'], 'b')

    def test_disqualifying_revision_keeps_order_open_and_fixture_free(self):
        self.stock(criteria=[card('main', ('3/4', '5/4'))])
        self.action('preview')
        # Correction moves the sole point ratio to 3/2, outside the card.
        self.supp(load('disco', RATIO_HALF, 2))
        reply = self.action('seal')
        self.assertEqual(reply['state'], 'open')
        self.assertEqual(reply['reason'], 'no_qualified_fixture')
        self.assertIsNone(self.call('inventory')['fixtures'][0]['holder'])
        # A later valid correction is evaluated live and can seal.
        self.supp(load('disco', CONSTANT, 3))
        sealed = self.action('seal')
        self.assertEqual(sealed['state'], 'sealed')
        self.assertEqual(sealed['revision'], 3)

    def test_out_of_physical_range_correction_is_pending_at_preview(self):
        self.supp(load('disc', CONSTANT), mount('f', 'disc', (1, 3)),
                  tender('lane', ('f',), [card('main', (0, 2))]))
        self.action('preview')
        # Reference level 4 lies beyond the registered usable interval [1,3].
        self.supp(load('disc', ((4, 5), (4, 5), (4, 5)), 2))
        preview = self.action('preview')
        self.assertIsNone(preview['proposed'])
        entry = preview['fixtures'][0]['checks'][0]
        # The checked band is the fixture's registered [1,3]; the corrected
        # joint point at reference 4 simply has no evidence inside it.
        self.assertEqual(entry['state'], 'pending')
        self.assertEqual(entry['used_reference'], ['1', '3'])
        self.assertEqual(self.action('seal')['state'], 'open')
        self.assertIsNone(self.call('inventory')['fixtures'][0]['holder'])


class TestSealedPaperAndRestartAudit(Lab):
    def test_seal_preserves_revision_and_joint_proof_across_reopen(self):
        self.stock()  # disco revision 1, constant (2,2), card [3/4,5/4]
        self.action('preview')
        self.supp(load('disco', ((3, 3), (3, 3), (3, 3)), 2))
        first = self.action('seal')
        self.assertEqual(first['revision'], 2)
        joint = self.store.db.execute(
            'SELECT joint FROM records WHERE name=?', ('lane',)).fetchone()[0]
        self.assertIsNotNone(joint)
        self.reopen()
        receipt = self.action('receipt')['receipt']
        self.assertEqual(receipt['revision'], 2)
        self.assertEqual(self.action('verify')['state'], 'consistent')
        self.assertEqual(self.action('verify')['evidence'], 'joint')
        # A brand-new threshold is reinterpreted from the preserved proof.
        audit = self.action('audit', ratio=['2', '3'])
        self.assertEqual(audit['state'], 'held')
        # Repeated sealing after restart returns the exact original paper.
        self.assertEqual(self.action('seal'), receipt)

    def test_joint_audit_answers_new_segment_and_threshold(self):
        self.stock(ref=(2, 3))
        self.action('seal')
        # New legal segment [2,2] and threshold [1,2] still contain the
        # rev-1 point (2,2) at the inclusive upper ratio edge.
        audit = self.action('audit', ratio=['1', '2'], reference=[2, 2])
        self.assertEqual(audit['state'], 'qualified')
        self.assertEqual(audit['used_reference'], ['2', '2'])
        # A threshold excluding ratio 1 is a fresh policy -> held, not the
        # copied original verdict.
        fresh = self.action('audit', ratio=['2', '3'])
        self.assertEqual(fresh['state'], 'held')
        # Disjoint new segment has no physical evidence.
        empty = self.action('audit', ratio=['0', '1'], reference=[4, 5])
        self.assertEqual(empty['state'], 'pending')
        self.assertIsNone(empty['used_reference'])

    def test_summary_only_legacy_paper_repeats_exact_but_pends_new_policy(self):
        self.stock(ref=(2, 3))
        old = self.action('seal')
        with self.store.transaction():
            self.store.db.execute('UPDATE records SET joint=NULL WHERE name=?',
                                  ('lane',))
        self.reopen()
        exact = self.action('audit', ratio=['3/4', '5/4'])
        self.assertEqual(exact['state'], old['checks'][0]['state'])
        fresh = self.action('audit', ratio=['1/2', '5/4'], reference=[1, 2])
        self.assertEqual(fresh['state'], 'pending')
        self.assertEqual(fresh['used_reference'], ['2', '2'])
        # The original publication is untouched.
        self.assertEqual(self.action('receipt')['receipt'], old)
