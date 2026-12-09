from fractions import Fraction
from unittest import TestCase

from aperture_ratio.meter import Band, Capture, Check, Order, Rejected, real
from aperture_ratio.dispatch.workload import card, load, tender


class TestInput(TestCase):
    def test_fraction_and_decimal_are_the_same_policy(self):
        self.assertEqual(real('15/20','ratio'),Fraction(3,4))
        self.assertEqual(real('0.7500','ratio'),Fraction(3,4))
        self.assertEqual(real('-0.7500','ratio'),Fraction(-3,4))
        self.assertEqual(real(-1,'ratio'),-1)
        for bad in (None,True,0.75,[], '1e-2','1/0',str(10**9+1)):
            with self.subTest(value=bad), self.assertRaisesRegex(Rejected,'number'):
                real(bad,'ratio')

    def test_physical_reference_demands_strict_positive_values(self):
        for bounds in ((0,1),(-1,2),(2,1),(0,0),(-2,-1),[False,2]):
            with self.subTest(bounds=bounds), self.assertRaises(Rejected):
                Band.from_input(list(bounds),'reference',positive=True)
        self.assertEqual(Band.from_input([2,2],'reference',positive=True).document(),['2','2'])
        self.assertEqual(Band.from_input([-2,-1],'ratio').document(),['-2','-1'])

    def test_separate_reference_ranges_can_just_touch(self):
        original=Band.from_input([1,3],'m',positive=True)
        next_band=Band.from_input([3,4],'m',positive=True)
        self.assertEqual(original.intersect(next_band).document(),['3','3'])
        self.assertIsNone(original.intersect(Band.from_input([4,5],'m',positive=True)))
        self.assertTrue(original.contains(1))
        self.assertTrue(original.contains(3))
        self.assertFalse(original.contains(4))

    def test_capture_paired_order_round_trips_without_relabeling(self):
        payload=load('element',((-5,4),(7,-1),(0,-4)),3)
        read=Capture.read(payload)
        self.assertEqual(read.pairs,((-5,4),(7,-1),(0,-4)))
        self.assertEqual(read.revision,3)
        self.assertEqual(Capture.read(read.document()),read)

    def test_bad_measurement_or_revision_is_rejected(self):
        for payload,error in ((load('x',((1,1),)),'array'),(load('x',((True,0),(1,1))),'integer'),
                              (load('x',((0,10**9+1),(1,1))),'integer'),(load('x',((0,0),(1,1)),0),'integer'),
                              (load('-bad',((0,0),(1,1))),'identifier')):
            with self.subTest(value=payload), self.assertRaisesRegex(Rejected,error):
                Capture.read(payload)

    def test_additional_reference_requirements_are_canonical(self):
        scenario=Check.read(card('line',('-1/3','2/3'),('3/2','200/100'),'100/25'))
        self.assertEqual(scenario.document(),{'check':'line','ratio':['-1/3','2/3'],'reference':['3/2','2'],'scale':'4'})
        self.assertEqual(scenario.actual(Band.from_input([2,3],'reference')).document(),['2','2'])
        for bad in (0,-1,1_000_001):
            with self.subTest(scale=bad), self.assertRaisesRegex(Rejected,'scale'):
                Check.read(card('line',(0,1),scale=bad))

    def test_preference_must_be_an_order_fixture(self):
        checks=[card('spot',(0,1))]
        original=Order.read(tender('copy',('a','b'),checks,'b','any'))
        self.assertEqual(Order.read(original.document()),original)
        for data,reason in ((tender('copy',('a','a'),checks),'repeated_labels'),
                            (tender('copy',('a','b'),checks+checks),'repeated_labels'),
                            (tender('copy',('a',),checks,'b'),'preference'),
                            (tender('copy',('a',),checks,policy='other'),'policy')):
            with self.subTest(payload=data), self.assertRaisesRegex(Rejected,reason):
                Order.read(data)
