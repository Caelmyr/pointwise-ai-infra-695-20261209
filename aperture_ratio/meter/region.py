"""Exact feasible ratio ranges for the simultaneous paired joint region.

The joint evidence is the population mean vector and population covariance
matrix of the paired measurements.  ``scale`` is a *squared spread
multiplier*: the ellipse is the unit Mahalanobis contour of ``scale *
covariance``.  Singular covariance has its natural point (rank 0) or line
segment (rank 1) limit.

Eligibility is decided by the ratio ``signal / reference`` over the joint
region clipped to the actually available positive reference interval.  All
contract comparisons use exact rational arithmetic plus single square-root
sign tests, so a reading landing exactly on a contract edge is handled with
the inclusive "touching counts" rule and never by a floating-point flip.
"""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Expr:
    """An exact algebraic value ``q + r*sqrt(d)``.

    ``q`` and ``r`` are exact rationals and ``d`` is a non-negative integer
    radicand.  Qualification only needs the sign of such a value.
    """

    q: Fraction
    r: Fraction
    d: int


def rat(value):
    return Expr(Fraction(value), Fraction(0), 0)


def sqrt_fraction(value):
    """Return the exact expression ``sqrt(value)`` for ``value >= 0``."""
    value = Fraction(value)
    if value == 0:
        return Expr(Fraction(0), Fraction(0), 0)
    numerator = value.numerator
    denominator = value.denominator
    # sqrt(num/den) == sqrt(num*den) / den
    return Expr(Fraction(0), Fraction(1, denominator), numerator * denominator)


def expr_sign(expr):
    """Exact sign of ``q + r*sqrt(d)`` as -1, 0 or 1."""
    q, r, d = expr.q, expr.r, expr.d
    if r == 0 or d == 0:
        return (q > 0) - (q < 0)
    radical_square = r * r * d
    if r > 0:
        if q >= 0:
            return 1
        # q < 0: compare r*sqrt(d) with -q (both non-negative).
        if radical_square > q * q:
            return 1
        if radical_square < q * q:
            return -1
        return 0
    if q <= 0:
        return -1
    # r < 0 and q > 0: compare q with |r|*sqrt(d).
    if radical_square > q * q:
        return -1
    if radical_square < q * q:
        return 1
    return 0


def _all_sign(values, predicate):
    return all(predicate(expr_sign(value)) for value in values)


def _nonnegative(sign):
    return sign >= 0


def _nonpositive(sign):
    return sign <= 0


def _positive(sign):
    return sign > 0


def _negative(sign):
    return sign < 0


class JointRegion:
    """The scaled covariance region clipped by a positive reference slab."""

    def __init__(self, moments, scale):
        n = moments.n
        self.mx = Fraction(moments.x, n)
        self.my = Fraction(moments.y, n)
        self.var_x = Fraction(n * moments.xx - moments.x ** 2, n * n)
        self.var_y = Fraction(n * moments.yy - moments.y ** 2, n * n)
        self.cov_xy = Fraction(n * moments.xy - moments.x * moments.y, n * n)
        self.scale = Fraction(scale)
        self.cxx = self.scale * self.var_x
        self.cyy = self.scale * self.var_y
        self.cxy = self.scale * self.cov_xy
        self.det = self.cxx * self.cyy - self.cxy * self.cxy
        if self.cxx == 0 and self.cyy == 0:
            self.rank = 0
        elif self.det == 0:
            self.rank = 1
        else:
            self.rank = 2

    def overlaps_slab(self, lo, hi):
        """Whether the region has any point with ``lo <= x <= hi``.

        The x-projection half-width of the region is exactly ``sqrt(cxx)``
        for every rank (point: 0; segment: its x extent; ellipse: the
        marginal ellipse projection).
        """
        dx_low = lo - self.mx
        if dx_low > 0 and dx_low * dx_low > self.cxx:
            return False
        dx_high = self.mx - hi
        if dx_high > 0 and dx_high * dx_high > self.cxx:
            return False
        return True

    def edge_candidates(self, t, rlo, rhi):
        """Candidate extrema values of ``g_t(x,y) = y - t*x`` over the clip.

        The min/max of a linear functional over the clipped convex region
        are attained at one of the returned boundary candidates, and every
        returned value belongs to the clipped region.  Qualification uses
        only universal exact sign tests over these candidates.
        """
        if self.rank == 0:
            return [rat(self.my - t * self.mx)]
        if self.rank == 1:
            return self._segment_candidates(t, rlo, rhi)
        return self._ellipse_candidates(t, rlo, rhi)

    def _segment_candidates(self, t, rlo, rhi):
        g_mu = self.my - t * self.mx
        if self.var_x > 0:
            # Rank-one covariance: the region is the segment
            #   p(s) = mu + s * (var_x, cov_xy),  |s| <= sqrt(scale/var_x).
            a = self.var_x
            w_coef = self.cov_xy - t * a  # coefficient of s in g_t(p(s))
            radius = sqrt_fraction(self.scale / a)
            q_low = (rlo - self.mx) / a
            q_high = (rhi - self.mx) / a
            # The outer overlaps_slab gate guarantees
            # q_low <= R and q_high >= -R, so the clipped interval is nonempty.
            values = []
            # s_lo = max(-R, q_low): q_low >= -R  <=>  q_low + R >= 0.
            if expr_sign(Expr(q_low + radius.q, radius.r, radius.d)) >= 0:
                s_lo = rat(q_low)
            else:
                s_lo = Expr(Fraction(0), -radius.r, radius.d)  # -R
            # s_hi = min(R, q_high): q_high <= R  <=>  R - q_high >= 0.
            if expr_sign(Expr(-q_high + radius.q, radius.r, radius.d)) >= 0:
                s_hi = rat(q_high)
            else:
                s_hi = radius  # +R
            for bound in (s_lo, s_hi):
                if bound.r == 0 and bound.d == 0:
                    values.append(rat(g_mu + w_coef * bound.q))
                else:
                    values.append(Expr(g_mu + w_coef * bound.q,
                                       w_coef * bound.r, bound.d))
            return values

        # var_x == 0 with rank 1: a vertical segment at x == mx.
        if not (rlo <= self.mx <= rhi):
            return []
        radius = sqrt_fraction(self.scale * self.var_y)
        return [Expr(g_mu + radius.q, radius.r, radius.d),
                Expr(g_mu - radius.q, -radius.r, radius.d)]

    def _ellipse_candidates(self, t, rlo, rhi):
        cut_values = []
        cxx, cxy, det = self.cxx, self.cxy, self.det

        # Vertical cuts x = rlo and x = rhi: the ellipse cross-section ends.
        for cut in (rlo, rhi):
            dx = cut - self.mx
            h = cxx - dx * dx
            if h < 0:
                continue
            radical = sqrt_fraction(det * h)  # sqrt(det*h) = radical.r*sqrt(radical.d)
            base = self.my - t * cut + cxy * dx / cxx
            coef = radical.r / cxx  # scale the radical by 1/cxx
            cut_values.append(Expr(base + radical.q / cxx, coef, radical.d))
            cut_values.append(Expr(base + radical.q / cxx, -coef, radical.d))

        # Unconstrained extrema of g_t over the whole ellipse.
        qv = cxx * t * t - 2 * cxy * t + self.cyy  # v^T C v, v = (-t, 1)
        root = sqrt_fraction(qv)
        g_mu = self.my - t * self.mx
        g_max = Expr(g_mu + root.q, root.r, root.d)
        g_min = Expr(g_mu - root.q, -root.r, root.d)

        # Their points are p_max/min = mu +/- C v / sqrt(qv), with
        # (C v)_x = cxy - cxx*t = cxv.  Express cxv/sqrt(qv) exactly as an
        # Expr: qv = qn/qd -> sqrt(qv) = sqrt(qn*qd)/qd, so
        # cxv/sqrt(qv) = (cxv/qn) * sqrt(qn*qd).
        cxv = cxy - cxx * t
        x_disp = Expr(Fraction(0), cxv / qv.numerator,
                      qv.numerator * qv.denominator)
        x_max_lo = Expr(self.mx - rlo + x_disp.q, x_disp.r, x_disp.d)
        x_max_hi = Expr(rhi - self.mx - x_disp.q, -x_disp.r, x_disp.d)
        x_min_lo = Expr(self.mx - rlo - x_disp.q, -x_disp.r, x_disp.d)
        x_min_hi = Expr(rhi - self.mx + x_disp.q, x_disp.r, x_disp.d)

        unconstrained = []
        if expr_sign(x_max_lo) >= 0 and expr_sign(x_max_hi) >= 0:
            unconstrained.append(g_max)
        if expr_sign(x_min_lo) >= 0 and expr_sign(x_min_hi) >= 0:
            unconstrained.append(g_min)
        return cut_values + unconstrained


def classify(moments, ratio_band, reference_band, scale):
    """Classify the check against the feasible ratio range.

    Returns ``qualified`` (the whole feasible ratio range is inside the
    inclusive contract), ``held`` (the whole range is strictly outside),
    ``uncertain`` (the range partially overlaps the contract) or ``pending``
    (the joint region has no evidence inside the positive reference slab).
    """
    region = JointRegion(moments, scale)
    rlo, rhi = reference_band.lo, reference_band.hi
    if not region.overlaps_slab(rlo, rhi):
        return 'pending'

    lo, hi = ratio_band.lo, ratio_band.hi
    if region.rank == 0:
        ratio = region.my / region.mx  # mx lies in a strictly positive slab
        if lo <= ratio <= hi:
            return 'qualified'
        return 'held'

    lower = region.edge_candidates(lo, rlo, rhi)
    upper = region.edge_candidates(hi, rlo, rhi)
    if not lower or not upper:
        # The slab gate proved overlap; an empty candidate set means no
        # evaluable boundary evidence -- never sign off in that situation.
        return 'pending'

    # All ratios >= lo  <=>  g_lo = y - lo*x >= 0 everywhere in the clip.
    lower_inside = _all_sign(lower, _nonnegative)
    # All ratios <= hi  <=>  g_hi = y - hi*x <= 0 everywhere in the clip.
    upper_inside = _all_sign(upper, _nonpositive)
    if lower_inside and upper_inside:
        return 'qualified'

    # The entire feasible range lies strictly on one side of the contract.
    below = _all_sign(lower, _negative)   # all ratios < lo
    above = _all_sign(upper, _positive)   # all ratios > hi
    if below or above:
        return 'held'
    return 'uncertain'
