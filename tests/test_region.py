"""Exact joint-ellipse ratio qualification and the four verdict states."""

from fractions import Fraction
from unittest import TestCase

from aperture_ratio.dispatch.workload import card
from aperture_ratio.meter import Band, Check, Paired, check, joint_classify
from aperture_ratio.meter.region import Expr, expr_sign


def criterion(name, ratio, reference=None, scale=1):
    return Check.read(card(name, ratio, reference, scale))


def positive_band(low, high):
    return Band.from_input([low, high], 'reference', positive=True)


class TestJointRegionQualification(TestCase):
    def test_degenerate_point_keeps_exact_inclusive_bound(self):
        # TRAP-31 with the joint path: a constant pair set is a point region.
        moments = Paired.capture(((3, 2), (3, 2), (3, 2)))
        physical = positive_band(1, 3)
        self.assertEqual(check(moments, physical,
                              criterion('edge', ('1/2', '2/3')))['state'], 'qualified')
        self.assertEqual(check(moments, physical,
                              criterion('strict', ('1/2', '66665/100000')))['state'], 'held')

    def test_equal_marginals_but_opposite_covariance_change_verdict(self):
        # The opening scenario: identical marginal means/spreads, mirrored
        # simultaneous co-variation, different guaranteed ratio range.
        positive = Paired.capture(((1, 1), (1, 2), (3, 2), (3, 3)))
        negative = Paired.capture(((1, 3), (1, 2), (3, 2), (3, 1)))
        physical = positive_band(1, 3)
        policy = criterion('spread', ('7/10', '17/10'))
        self.assertEqual(positive.observations(), negative.observations())
        self.assertEqual(check(positive, physical, policy)['state'], 'qualified')
        self.assertEqual(check(negative, physical, policy)['state'], 'uncertain')

    def test_physical_slab_clips_readings_that_exist_only_outside_fixture(self):
        # y is constant 12 while the rank-one joint segment spans reference
        # x in [(29-2*sqrt2)/3, (29+2*sqrt2)/3] ~= [8.724, 10.609].
        # The registered usable slab [10,11] clips it to x in [10,10.609],
        # so ratios lie in [~1.1311, 1.2]; 6/5 is touched exactly at x=10.
        moments = Paired.capture(((9, 12), (11, 12), (9, 12)))
        physical = positive_band(10, 11)
        policy = criterion('edge', ('11/10', '6/5'))
        result = check(moments, physical, policy)
        self.assertEqual(result['state'], 'qualified')
        self.assertEqual(result['used_reference'], ['10', '11'])

        # An unrestricted reference keeps the x~8.724 endpoint whose ratio is
        # ~1.3755, outside the card: the naive unrestricted verdict is partial.
        unrestricted = Band(Fraction(-10**9), Fraction(10**9))
        self.assertEqual(joint_classify(moments, policy.ratio, unrestricted,
                                       policy.scale), 'uncertain')

        # A single-point usable interval at the exact edge still signs off.
        self.assertEqual(check(moments, positive_band(10, 10), policy)['state'],
                         'qualified')
        # A slab beyond the segment projection has no physical evidence.
        self.assertEqual(check(moments, positive_band(11, 11), policy)['state'],
                         'pending')

    def test_scale_is_a_squared_spread_multiplier(self):
        moments = Paired.capture(((9, 12), (11, 12), (9, 12)))
        physical = positive_band(10, 11)
        tight = criterion('tight', ('11/10', '6/5'), scale=1)
        widened = criterion('widened', ('11/10', '6/5'), scale=4)
        self.assertEqual(check(moments, physical, tight)['state'], 'qualified')
        # scale 4 extends the rank-one segment to x down to ~7.78; inside the
        # [10,11] slab the feasible ratio lower bound drops below 11/10.
        self.assertEqual(check(moments, physical, widened)['state'], 'uncertain')

    def test_rank_one_varying_ratio_distinguishes_partial_and_held(self):
        # y = x + 1: ratio 1 + 1/x varies along the natural line segment.
        line = Paired.capture(((1, 2), (2, 3), (3, 4), (4, 5)))
        full = positive_band(1, 4)
        self.assertEqual(check(line, full,
                              criterion('inside', ('5/4', '2')))['state'], 'qualified')
        self.assertEqual(check(line, full,
                              criterion('cuts', ('13/10', '19/10')))['state'], 'uncertain')
        clipped = positive_band(1, 2)
        self.assertEqual(check(line, clipped,
                               criterion('above', ('201/100', '3')))['state'], 'held')
        self.assertEqual(check(line, positive_band(4, 5),
                               criterion('none', (0, 3)))['state'], 'pending')

    def test_signed_signal_spread_uses_signed_ratios(self):
        # Vertical rank-one segment at reference 2 with signal in [-3,-1].
        dark = Paired.capture(((2, -1), (2, -3)))
        physical = positive_band(2, 2)
        self.assertEqual(check(dark, physical,
                               criterion('exact', ('-3/2', '-1/2')))['state'], 'qualified')
        self.assertEqual(check(dark, physical,
                               criterion('cross', ('-1', '-1')))['state'], 'uncertain')
        self.assertEqual(check(dark, physical,
                               criterion('light', (0, 1)))['state'], 'held')

    def test_exact_single_radical_sign_arithmetic(self):
        cases = [
            (Expr(Fraction(2), Fraction(1), 4), 1),       # 2 + 2
            (Expr(Fraction(-2), Fraction(1), 4), 0),      # -2 + 2 == 0
            (Expr(Fraction(-3), Fraction(1), 4), -1),     # -3 + 2
            (Expr(Fraction(1), Fraction(-1), 4), -1),     # 1 - 2
            (Expr(Fraction(3), Fraction(-1), 4), 1),      # 3 - 2
            (Expr(Fraction(-1), Fraction(1), 2), 1),     # sqrt2 - 1 > 0
            (Expr(Fraction(1), Fraction(-1), 2), -1),      # 1 - sqrt2 < 0
            (Expr(Fraction(0), Fraction(0), 0), 0),
        ]
        for expression, expected in cases:
            self.assertEqual(expr_sign(expression), expected, expression)


class TestCheckReplyShape(TestCase):
    def test_reply_carries_policy_document_and_state(self):
        moments = Paired.capture(((2, 2), (2, 2)))
        reply = check(moments, positive_band(1, 3),
                      criterion('main', ('3/4', '5/4'), ('2', '3'), '1/2'))
        self.assertEqual(reply['check'], 'main')
        self.assertEqual(reply['ratio'], ['3/4', '5/4'])
        self.assertEqual(reply['reference'], ['2', '3'])
        self.assertEqual(reply['scale'], '1/2')
        self.assertEqual(reply['used_reference'], ['2', '3'])
        self.assertEqual(reply['state'], 'qualified')
