from aperture_ratio.dispatch.workload import card, load, mount, tender
from aperture_ratio.meter import Rejected
from support import CONSTANT, Lab


class TestWarehouse(Lab):
    def test_identical_raw_data_are_idempotent_and_conflicts_preserve_source(self):
        p=load('disc',CONSTANT,2)
        first,again=self.supp(p,p)
        self.assertEqual(first,again)
        with self.assertRaisesRegex(Rejected,'capture_conflict'):
            self.supp(load('disc',((3,3),(2,2)),2))
        self.assertEqual(self.store.sample('disc').pairs,CONSTANT)
        self.assertEqual(self.store.sample('disc').revision,2)

    def test_latest_and_history_are_versioned_by_revision_number(self):
        first=load('disc',CONSTANT,3)
        older=load('disc',((1,1),(1,1)),1)
        self.supp(first,older)
        self.assertEqual(self.store.sample('disc').revision,3)
        self.assertEqual(self.store.sample('disc',1).pairs,((1,1),(1,1)))
        history=self.call('revisions',disc='disc')
        self.assertEqual(history['latest_revision'],3)
        self.assertEqual([row['revision'] for row in history['revisions']],[3,1])
        with self.assertRaisesRegex(Rejected,'unknown_capture'):
            self.store.sample('disc',2)

    def test_holder_cannot_be_changed_after_external_adoption(self):
        self.supp(load('disc',CONSTANT),mount('f','disc',(1,3)))
        external=self.call('take',fixture='f')
        self.assertEqual(external['holder'],'@external')
        self.reopen()
        with self.assertRaisesRegex(Rejected,'fixture_taken'):
            self.call('take',fixture='f')
        self.assertEqual(self.supp(mount('f','disc',(1,3)))[0],external)

    def test_reassigning_fixture_to_another_original_reference_is_rejected(self):
        self.supp(load('first',CONSTANT),load('second',CONSTANT),mount('f','first',(1,3)))
        for wrong in (mount('f','second',(1,3)),mount('f','first',(1,4))):
            with self.subTest(fixture=wrong), self.assertRaisesRegex(Rejected,'fixture_conflict'):
                self.supp(wrong)
        self.assertEqual(self.store.fixture('f')['reference'],['1','3'])
        self.assertEqual(self.call('inventory',disc='second')['fixtures'],[])

    def test_transaction_failure_keeps_fixture_ready(self):
        self.supp(load('disc',CONSTANT),mount('f','disc',(1,3)))
        with self.assertRaisesRegex(RuntimeError,'interrupted'):
            with self.store.transaction():
                self.store.claim('f','transient')
                raise RuntimeError('interrupted')
        self.assertIsNone(self.store.fixture('f')['holder'])
        self.assertEqual(self.call('take',fixture='f')['holder'],'@external')

    def test_order_conflict_cannot_silently_replace_another_requirement(self):
        self.stock()
        alternate=tender('lane',('ring',),[card('new',(0,1))])
        with self.assertRaisesRegex(Rejected,'order_conflict'):
            self.supp(alternate)
        self.assertEqual(self.store.order('lane').checks[0].name,'main')
        self.assertEqual(self.action('seal')['state'],'sealed')

    def test_dangling_fixture_rejection_leaves_the_order_database_empty(self):
        self.supp(load('d',CONSTANT),mount('f','d',(1,2)))
        with self.assertRaisesRegex(Rejected,'unknown_fixture'):
            self.supp(tender('bad',('f','ghost'),[card('new',(0,1))]))
        with self.assertRaisesRegex(Rejected,'unknown_order'):
            self.store.order('bad')
