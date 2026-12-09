"""Exact paired total signals and scalar eligibility estimates."""

from dataclasses import dataclass
from fractions import Fraction

from .region import classify as joint_classify


@dataclass(frozen=True, slots=True)
class Paired:
    n: int
    x: int
    y: int
    xx: int
    yy: int
    xy: int

    @classmethod
    def capture(cls,points):
        sx=sy=sxx=syy=sxy=0
        for reference,signal in points:
            sx+=reference
            sy+=signal
            sxx+=reference*reference
            syy+=signal*signal
            sxy+=reference*signal
        return cls(len(points),sx,sy,sxx,syy,sxy)

    @classmethod
    def archive(cls,body):
        return cls(**{key:body[key] for key in ('n','x','y','xx','yy','xy')})

    def proof(self):
        return {'n':self.n,'x':self.x,'y':self.y,'xx':self.xx,'yy':self.yy,'xy':self.xy}

    def center(self):
        return Fraction(self.x,self.n),Fraction(self.y,self.n)

    def spread(self):
        n=self.n
        return (Fraction(n*self.xx-self.x**2,n*n),Fraction(n*self.yy-self.y**2,n*n),
                Fraction(n*self.xy-self.x*self.y,n*n))

    def observations(self):
        x,y=self.center()
        ref,sig,_=self.spread()
        return {'pairs':self.n,'means':[str(x),str(y)],'spreads':[str(ref),str(sig)]}


def state(moments, reference, ratio, scale):
    """Qualification state for the joint region against one checked band.

    ``reference`` is the observed checked band (the check's reference band
    intersected with the fixture's physically usable interval), or ``None``
    when that physical intersection is empty.
    """
    if reference is None:
        return 'pending'
    return joint_classify(moments, ratio, reference, scale)


def check(moments, fixture, criterion):
    domain = criterion.actual(fixture)
    if domain is None:
        result_state = 'pending'
    else:
        result_state = state(moments, domain, criterion.ratio, criterion.scale)
    return {**criterion.document(), 'used_reference': domain.document() if domain else None,
            'state': result_state}
