"""One bounded NDJSON response per physical input line."""

import argparse
import json
import sqlite3
import sys

from ..archive import Warehouse
from ..meter import FRAME_LIMIT, Rejected
from .bench import Bench


def frames(stream,cap=FRAME_LIMIT):
    while frame:=stream.readline(cap+3):
        final=frame.endswith(b'\n')
        body=frame[:-1].removesuffix(b'\r') if final else frame
        if len(body)<=cap:
            yield body
        else:
            while not final and (tail:=stream.readline(64*1024)):
                final=tail.endswith(b'\n')
            yield None


def reject_nan(item):
    raise ValueError(item)


def response(bench,frame):
    if frame is None:
        return {'ok':False,'error':'oversize'}
    try:
        data=json.loads(frame.decode('utf-8'),parse_constant=reject_nan)
    except (ValueError,UnicodeError,RecursionError):
        return {'ok':False,'error':'invalid_json'}
    try:
        return {'ok':True,**bench.dispatch(data)}
    except Rejected as error:
        return {'ok':False,'error':error.reason,'field':error.field}
    except sqlite3.OperationalError as error:
        if error.sqlite_errorcode not in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
            raise
        return {'ok':False,'error':'archive_busy'}


def run(argv=None,source=None,target=None):
    parser=argparse.ArgumentParser(description='A physical fixture desk for paired synthetic photocurrents.')
    parser.add_argument('--archive',required=True)
    args=parser.parse_args(argv)
    source=sys.stdin.buffer if source is None else source
    target=sys.stdout if target is None else target
    with Warehouse(args.archive) as store:
        bench=Bench(store)
        for line in frames(source):
            print(json.dumps(response(bench,line),separators=(',',':')),file=target,flush=True)
    return 0
