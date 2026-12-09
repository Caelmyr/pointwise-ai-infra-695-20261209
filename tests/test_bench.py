from aperture_ratio.dispatch.workload import card, load, mount, tender
from aperture_ratio.meter import Rejected
from support import CONSTANT, Lab


class TestBench(Lab):
    def test_seal_repeat_after_revision(self):
        # TRAP-57
        self.stock()
        first=self.action('seal')
        self.supp(load('disco',((4,0),(4,0)),2))
        self.reopen()
        self.assertEqual(first,self.action('seal'))
        self.assertEqual(first,self.action('receipt')['receipt'])
        self.assertEqual(self.action('verify')['state'],'consistent')
        self.assertEqual(self.call('sample',disc='disco')['revision'],2)
        self.assertEqual(first['revision'],1)

    def test_preview_does_not_hold_live_stock(self):
        self.stock()
        self.assertEqual(self.action('preview')['proposed']['fixture'],'ring')
        self.assertIsNone(self.action('receipt')['receipt'])
        self.assertEqual(self.action('position')['fixtures'][0]['availability'],'ready')
        self.assertEqual(self.action('position')['state'],'open')
        self.assertEqual(self.call('activity')['issued'],[])

    def test_two_equal_fixture_options_honor_the_preferred_one(self):
        self.supp(load('unit',CONSTANT),mount('a','unit',(1,3)),mount('b','unit',(1,3)),
                  tender('lane',('a','b'),[card('only',(1,1))],'b','any'))
        before=self.action('preview')['proposed']
        self.assertEqual(before['fixture'],'b')
        self.assertEqual(self.action('seal')['fixture'],'b')
        physical=self.call('inventory')['fixtures']
        self.assertEqual([(item['fixture'],item['holder']) for item in physical],[('a',None),('b','lane')])

    def test_no_qualified_check_keeps_fixture_unused(self):
        self.stock(criteria=[card('too_high',(2,3))])
        response=self.action('seal')
        self.assertEqual(response['reason'],'no_qualified_fixture')
        self.assertIsNone(self.action('receipt')['receipt'])
        self.assertIsNone(self.call('inventory')['fixtures'][0]['holder'])

    def test_a_seal_preserves_partial_check_results(self):
        checks=[card('good',(1,1)),card('out_of_reference',(1,1),(4,5)),card('other',(2,3))]
        self.stock(criteria=checks)
        reply=self.action('seal')
        self.assertEqual([entry['state'] for entry in reply['checks']],['qualified','pending','held'])
        self.assertEqual(reply['checks'][0]['used_reference'],['1','3'])
        self.assertIsNone(reply['checks'][1]['used_reference'])
        self.assertEqual(reply['checks'][2]['ratio'],['2','3'])

    def test_later_audits_keep_original_used_range_and_report(self):
        self.stock(ref=(2,3))
        old=self.action('seal')
        with self.store.transaction():
            self.store.db.execute('UPDATE records SET joint=NULL WHERE name=?',('lane',))
        self.reopen()
        exact,changed=self.action('audit_many',checks=[card('same',('3/4','5/4')),
                                                       card('new',('1/2','5/4'),(1,2))])['checks']
        self.assertEqual(exact['state'],'qualified')
        self.assertEqual(changed['state'],'pending')
        self.assertEqual(changed['used_reference'],['2','2'])
        self.assertEqual(self.action('receipt')['receipt'],old)

    def test_support_and_raw_slices_use_requested_versions(self):
        self.stock()
        self.supp(load('disco',((3,1),(4,2),(5,3)),2))
        summary=self.call('slice',disc='disco',revision=1,range=[0,2])
        self.assertEqual(summary['pairs'],[[2,2],[2,2]])
        self.assertEqual(summary['observations']['means'],['2','2'])
        self.assertEqual(self.call('support',fixture='ring',reference=[2,4])['requested_range'],['2','3'])
        self.assertEqual(self.call('support',fixture='ring')['revision'],2)
        with self.assertRaisesRegex(Rejected,'range'):
            self.call('slice',disc='disco',range=[1,2])

    def test_compare_two_releases_keeps_physical_sources(self):
        self.stock()
        self.stock('later','spare','sample-2',criteria=[card('main',('1/2','3/2')),card('new',(1,1))])
        self.action('seal')
        self.action('seal','later')
        output=self.call('compare',left='lane',right='later')
        self.assertEqual([row['fixture'] for row in output['sources']],['ring','spare'])
        self.assertEqual([row['outcome'] for row in output['checks']],['changed_specification','added'])
        self.assertTrue(output['observations_equal'])
        self.assertEqual(self.call('activity',fixture='spare')['issued'][0]['revision'],1)

    def test_audit_and_compare_refuse_unsealed_orders(self):
        self.stock()
        with self.assertRaisesRegex(Rejected,'not_sealed'):
            self.action('audit',ratio=[0,1])
        with self.assertRaisesRegex(Rejected,'not_sealed'):
            self.call('compare',left='lane',right='lane')
        self.assertEqual(self.action('seal')['state'],'sealed')

    def test_colocated_request_reduces_physical_reference_before_measuring(self):
        self.stock(ref=(1,5))
        ordinary=self.call('projection',fixture='ring',reference=[2,4],scale='1/2')
        outside=self.call('projection',fixture='ring',reference=[6,8])
        self.assertEqual(ordinary['observed_reference'],['2','2'])
        self.assertEqual(ordinary['clipped_reference'],['2','2'])
        self.assertEqual(ordinary['ratio_enclosure'],['1','1'])
        self.assertIsNone(outside['ratio_enclosure'])
        with self.assertRaisesRegex(Rejected,'scale'):
            self.call('projection',fixture='ring',scale=0)

    def test_amount_and_revision_of_a_previous_measurement_remain_available(self):
        for revision,quant in ((3,4),(1,2),(2,3)):
            self.supp(load('curve',tuple((quant,quant) for n in range(quant)),revision))
        state=self.call('revisions',disc='curve')
        self.assertEqual(state['latest_revision'],3)
        self.assertEqual([item['revision'] for item in state['revisions']],[3,2,1])
        self.assertTrue(all(item['record_bytes']>0 for item in state['revisions']))
        self.assertEqual(self.call('sample',disc='curve',revision=1)['pairs'],2)
        self.assertEqual(self.call('sample',disc='curve')['pairs'],4)

    def test_external_consumption_shows_up_in_an_unissued_order_position(self):
        self.stock()
        self.call('take',fixture='ring')
        position=self.action('position')
        self.assertEqual(position['state'],'open')
        self.assertIsNone(position['adopted'])
        self.assertEqual(position['fixtures'][0]['holder'],'@external')
        self.assertEqual(position['fixtures'][0]['availability'],'taken')
        self.assertEqual(self.action('seal')['state'],'open')

    def test_unavailable_first_fixture_leaves_only_current_stock(self):
        self.supp(load('unit',CONSTANT),mount('a','unit',(1,2)),mount('b','unit',(2,3)),
                  tender('lane',('a','b'),[card('only',(1,1))]))
        self.call('take',fixture='a')
        selected=self.action('preview')['proposed']
        self.assertEqual(selected['fixture'],'b')
        published=self.action('seal')
        self.assertEqual(published['fixture'],'b')
        self.assertEqual(self.action('position')['adopted'],'b')
        self.assertEqual(len(self.call('activity')['issued']),1)

    def test_failed_consistency_check_leaves_sealed_paper_readable(self):
        self.stock()
        before=self.action('seal')
        with self.store.transaction():
            self.store.db.execute("UPDATE fixtures SET holder='@external' WHERE name='ring'")
        verification=self.action('verify')
        self.assertEqual(verification['issues'],['fixture_disagrees'])
        self.assertEqual(verification['state'],'inconsistent')
        self.assertEqual(self.action('receipt')['receipt'],before)
        self.assertEqual(self.action('seal'),before)

    def test_confusing_bad_audit_scopes_are_local_to_the_request(self):
        self.stock()
        self.action('seal')
        for current in ([],[{}],[{'check':'new','ratio':[0,1],'reference':[0,1]}],None):
            with self.subTest(payload=current), self.assertRaises(Rejected):
                self.action('audit_many',checks=current)
        audit=self.action('audit',ratio=['3/4','5/4'])
        self.assertEqual(audit['state'],'qualified')
        self.assertEqual(audit['fixture'],'ring')

    def test_archive_queries_use_immutable_catalog_ids(self):
        self.stock()
        self.action('seal')
        with self.assertRaisesRegex(Rejected,'unknown_fixture'):
            self.call('activity',fixture='none')
        with self.assertRaisesRegex(Rejected,'unknown_capture'):
            self.call('revisions',disc='none')
        retained=self.call('activity',fixture='ring')['issued']
        self.assertEqual(retained,[{'order':'lane','disc':'disco','revision':1,'fixture':'ring','state':'sealed'}])
        self.assertTrue(self.action('receipt')['receipt']['checks'])
