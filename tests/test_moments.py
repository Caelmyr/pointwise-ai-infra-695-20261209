from fractions import Fraction
from unittest import TestCase

from aperture_ratio.meter import Band, Check, Paired, check, marginal_result
from aperture_ratio.dispatch.workload import card


def reference(left=1,right=3):
    return Band.from_input([left,right],'reference',positive=True)


class TestMoments(TestCase):
    def test_exact_ratio_bound(self):
        # TRAP-31
        moments=Paired.capture(((3,2),(3,2),(3,2)))
        exact=Check.read(card('edge',('1/2','2/3')))
        strict=Check.read(card('small',('1/2','66665/100000')))
        self.assertEqual(check(moments,reference(),exact)['state'],'qualified')
        self.assertEqual(check(moments,reference(),strict)['state'],'held')

    def test_permuted_pair_order(self):
        # TRAP-60
        recorded=((1,1),(1,2),(3,2),(3,3))
        first=Paired.capture(recorded)
        last=Paired.capture(tuple(reversed(recorded)))
        self.assertEqual(first,last)
        self.assertEqual(first.center(),(2,2))
        self.assertEqual(first.spread(),(1,Fraction(1,2),Fraction(1,2)))
        self.assertEqual(Paired.archive(last.proof()),first)

    def test_equal_marginals_do_not_imply_same_paired_proof(self):
        positive=Paired.capture(((1,1),(1,2),(3,2),(3,3)))
        negative=Paired.capture(((1,3),(1,2),(3,2),(3,1)))
        self.assertEqual(positive.observations(),negative.observations())
        self.assertNotEqual(positive.proof(),negative.proof())
        self.assertEqual(negative.spread()[-1],Fraction(-1,2))
        projection=reference('29/10',3)
        self.assertEqual(marginal_result(positive,projection,1),marginal_result(negative,projection,1))

    def test_signed_ratio_obeys_signed_signal(self):
        moments=Paired.capture(((2,-1),(2,-1)))
        criterion=Check.read(card('dark',('-1/2','-1/2')))
        self.assertEqual(check(moments,reference(2,2),criterion)['state'],'qualified')
        past=Check.read(card('light',(0,'1/2')))
        self.assertEqual(check(moments,reference(2,2),past)['state'],'held')

    def test_physical_range_and_card_range_can_disagree(self):
        original=Paired.capture(((2,2),(2,2)))
        condition=Check.read(card('light',(0,1),(4,5)))
        result=check(original,reference(),condition)
        self.assertIsNone(result['used_reference'])
        self.assertEqual(result['state'],'pending')

    def test_diagnostic_projects_exact_positive_and_negative_ranges(self):
        original=Paired.capture(((2,-3),(2,-3)))
        output=marginal_result(original,reference(1,3),1)
        self.assertEqual(output['observed_signal'],['-3','-3'])
        self.assertEqual(output['clipped_reference'],['2','2'])
        self.assertEqual(output['ratio_enclosure'],['-3/2','-3/2'])
        self.assertIsNone(marginal_result(original,reference(4,5),2)['ratio_enclosure'])

    def test_cancellation_and_scale_keep_numeric_totals_exact(self):
        value=Paired.capture(((10**9,10**9),(-10**9,-10**9)))
        self.assertEqual(value.center(),(0,0))
        self.assertEqual(value.spread(),(10**18,10**18,10**18))
        self.assertEqual(value.observations()['means'],['0','0'])
