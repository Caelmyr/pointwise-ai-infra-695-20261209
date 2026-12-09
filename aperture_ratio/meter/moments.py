"""Exact paired total signals and scalar eligibility estimates."""

from dataclasses import dataclass
from fractions import Fraction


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


def state(moments,reference,ratio,scale):
    if reference is None:
        return 'pending'
    x,y=moments.center()
    if x<=0:
        return 'pending'
    return 'qualified' if ratio.contains(y/x) else 'held'


def check(moments,fixture,criterion):
    domain=criterion.actual(fixture)
    return {**criterion.document(),'used_reference':domain.document() if domain else None,
            'state':state(moments,domain,criterion.ratio,criterion.scale)}
