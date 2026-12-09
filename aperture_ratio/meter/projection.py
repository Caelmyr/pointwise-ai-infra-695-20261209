"""A separate-channel envelope for the bench's scalar diagnostic view."""

from fractions import Fraction
from math import isqrt

from .contract import Band


RESOLUTION=10**12


def cover_square_root(value):
    """Return an outward-rounded upper square root on a fixed rational display grid."""
    numerator=value.numerator * RESOLUTION**2
    denominator=value.denominator
    units=isqrt(numerator//denominator)
    if units**2*denominator!=numerator:
        units+=1
    return Fraction(units,RESOLUTION)


def channel_bands(moments,scale):
    ax,ay=moments.center()
    ref,sig,_=moments.spread()
    low=cover_square_root(ref*scale)
    high=cover_square_root(sig*scale)
    return Band(ax-low,ax+low),Band(ay-high,ay+high)


def ratio_bounds(reference,signal):
    candidates=(signal.lo/reference.lo,signal.lo/reference.hi,signal.hi/reference.lo,signal.hi/reference.hi)
    return Band(min(candidates),max(candidates))


def marginal_result(moments,allowed,scale):
    measured_ref,measured_signal=channel_bands(moments,scale)
    seen=allowed.intersect(measured_ref) if allowed is not None else None
    quotients=ratio_bounds(seen,measured_signal) if seen is not None else None
    return {'observed_reference':measured_ref.document(),'observed_signal':measured_signal.document(),
            'clipped_reference':seen.document() if seen else None,'ratio_enclosure':quotients.document() if quotients else None}
