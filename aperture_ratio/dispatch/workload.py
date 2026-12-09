"""Deterministic optical syntheses for ordinary and capacity runs."""

import argparse
import json
import sys

from ..meter import FRAME_LIMIT, MAX_PAIRS


def load(disc,pairs,revision=1):
    return {'op':'capture','disc':disc,'revision':revision,'pairs':list(map(list,pairs))}


def mount(fixture,disc,reference):
    return {'op':'fixture','fixture':fixture,'disc':disc,'reference':list(reference)}


def card(name,ratio,reference=None,scale=1):
    return {'check':name,'ratio':list(ratio),'reference':list(reference) if reference is not None else None,'scale':scale}


def tender(order,fixtures,checks,prefer=None,policy='first'):
    return {'op':'order','order':order,'fixtures':list(fixtures),'checks':list(checks),'policy':policy,'prefer':prefer}


def command(op,order,**adjustment):
    return {'op':op,'order':order,**adjustment}


def ordinary(index):
    order=f'ticket-{index}'
    disc,fixture=f'sample-{index}',f'lens-{index}'
    batch=((2,2),(2,2),(2,2),(2,2))
    yield load(disc,batch)
    yield mount(fixture,disc,(1,3))
    yield tender(order,(fixture,),(card('common',('3/4','5/4')),))
    yield command('preview',order)
    yield command('seal',order)
    yield command('receipt',order)
    yield command('audit',order,ratio=['3/4','5/4'])
    yield command('verify',order)


def full_data(size):
    for index in range(size):
        # Reference and signal remain close in a fully nonlinear but bounded window.
        reference=2_000_000+100*(index%11)
        signal=1_500_000+80*(index%11)+23*(index%3-1)
        yield reference,signal


def full_work(size):
    disc,fixture,order='glass-capacity','fixture-capacity','tidal-issue'
    yield load(disc,full_data(size))
    yield mount(fixture,disc,(1_999_000,2_002_000))
    yield tender(order,(fixture,),(
        card('whole',('7/10','4/5')),
        card('middle',('7/10','4/5'),(2_000_000,2_000_990),'3/2'),
    ))
    yield command('preview',order)
    yield command('seal',order)
    yield command('receipt',order)
    yield command('audit_many',order,checks=[card('first',('7/10','4/5'),(2_000_100,2_000_195)),
                                             card('last',('4/5','9/10'),(2_000_801,2_000_900))])
    yield command('verify',order)


def encode(record):
    return json.dumps(record,separators=(',',':')).encode('utf-8')


def emit(target,records,pad=False):
    for index,entry in enumerate(records):
        raw=encode(entry)
        if len(raw)>FRAME_LIMIT:
            raise ValueError('generated optical input exceeded its frame limit')
        if pad and index==0:
            raw=raw+b' '*(FRAME_LIMIT-len(raw))
        target.write(raw+b'\n')
        target.flush()


def limit_count(value,lo,hi):
    if not value.isascii() or not value.isdigit() or len(value)>6:
        raise argparse.ArgumentTypeError('a bounded integer is required')
    value=int(value)
    if not lo<=value<=hi:
        raise argparse.ArgumentTypeError(f'choose a count from {lo} to {hi}')
    return value


def run(argv=None):
    parser=argparse.ArgumentParser(description='Write synthetic light-signal work papers to stdout.')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--work',type=lambda text:limit_count(text,1,10_000),default=1)
    mode.add_argument('--capacity',type=lambda text:limit_count(text,2,MAX_PAIRS))
    parser.add_argument('--max-frame',action='store_true')
    args=parser.parse_args(argv)
    chosen=full_work(args.capacity) if args.capacity else (
        item for index in range(1,args.work+1) for item in ordinary(index))
    emit(sys.stdout.buffer,chosen,args.max_frame)
    return 0
