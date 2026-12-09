"""Measurements, positive reference bands, and ratio work cards."""

from dataclasses import dataclass
from fractions import Fraction
from re import fullmatch


FRAME_LIMIT=4*1024*1024
MAX_PAIRS=48_000
MAX_LEVEL=10**9


class Rejected(ValueError):
    def __init__(self,reason,field):
        super().__init__(reason)
        self.reason=reason
        self.field=field


def label(value,field):
    if not isinstance(value,str) or not fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}',value):
        raise Rejected('identifier',field)
    return value


def integer(value,low,high,field):
    if type(value) is not int or not low<=value<=high:
        raise Rejected('integer',field)
    return value


def array(value,low,high,field):
    if not isinstance(value,list) or not low<=len(value)<=high:
        raise Rejected('array',field)
    return value


def real(value,field):
    if type(value) is int:
        resolved=Fraction(value)
    elif isinstance(value,str) and fullmatch(r'-?\d{1,15}(?:\.\d{1,13}|/\d{1,13})?',value):
        try:
            resolved=Fraction(value)
        except ZeroDivisionError:
            raise Rejected('number',field) from None
    else:
        raise Rejected('number',field)
    if abs(resolved)>MAX_LEVEL:
        raise Rejected('number',field)
    return resolved


def revision(value):
    return integer(value,1,2**31-1,'revision')


@dataclass(frozen=True, slots=True)
class Band:
    lo: Fraction
    hi: Fraction

    @classmethod
    def from_input(cls,source,field,positive=False):
        low,high=(real(value,field) for value in array(source,2,2,field))
        if low>high or (positive and low<=0):
            raise Rejected('band',field)
        return cls(low,high)

    def document(self):
        return [str(self.lo),str(self.hi)]

    def intersect(self,other):
        left=max(self.lo,other.lo)
        right=min(self.hi,other.hi)
        return Band(left,right) if left<=right else None

    def contains(self,value):
        return self.lo<=value<=self.hi


@dataclass(frozen=True, slots=True)
class Capture:
    disc: str
    revision: int
    pairs: tuple

    @classmethod
    def read(cls,data):
        pairs=[]
        for line in array(data.get('pairs'),2,MAX_PAIRS,'pairs'):
            left,right=array(line,2,2,'pair')
            pairs.append((integer(left,-MAX_LEVEL,MAX_LEVEL,'reference'),integer(right,-MAX_LEVEL,MAX_LEVEL,'signal')))
        return cls(label(data.get('disc'),'disc'),revision(data.get('revision')),tuple(pairs))

    def document(self):
        return {'disc':self.disc,'revision':self.revision,'pairs':list(map(list,self.pairs))}


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ratio: Band
    reference: Band | None
    scale: Fraction

    @classmethod
    def read(cls,data):
        if not isinstance(data,dict):
            raise Rejected('check','checks')
        ref=data.get('reference')
        region=Band.from_input(ref,'reference',positive=True) if ref is not None else None
        scale=real(data.get('scale',1),'scale')
        if not 0<scale<=1_000_000:
            raise Rejected('scale','scale')
        return cls(label(data.get('check'),'check'),Band.from_input(data.get('ratio'),'ratio'),region,scale)

    def document(self):
        return {'check':self.name,'ratio':self.ratio.document(),'reference':self.reference.document() if self.reference else None,
                'scale':str(self.scale)}

    def actual(self,fixture):
        return fixture.intersect(self.reference) if self.reference is not None else fixture


@dataclass(frozen=True, slots=True)
class Order:
    name: str
    fixtures: tuple
    checks: tuple
    preference: str | None
    policy: str

    @classmethod
    def read(cls,data):
        fixtures=tuple(label(name,'fixture') for name in array(data.get('fixtures'),1,24,'fixtures'))
        checks=tuple(Check.read(check) for check in array(data.get('checks'),1,32,'checks'))
        if len(set(fixtures))!=len(fixtures) or len({check.name for check in checks})!=len(checks):
            raise Rejected('repeated_labels','order')
        policy=data.get('policy','first')
        if policy not in ('first','any'):
            raise Rejected('policy','policy')
        preference=data.get('prefer')
        if preference is not None and (not isinstance(preference,str) or preference not in fixtures):
            raise Rejected('preference','prefer')
        return cls(label(data.get('order'),'order'),fixtures,checks,preference,policy)

    def document(self):
        return {'order':self.name,'fixtures':list(self.fixtures),'checks':[check.document() for check in self.checks],
                'prefer':self.preference,'policy':self.policy}
