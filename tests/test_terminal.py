from io import BytesIO, StringIO
import json
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
from subprocess import PIPE, Popen, run
from sys import executable
from tempfile import TemporaryDirectory
from unittest import TestCase

from aperture_ratio.dispatch.terminal import frames, run as terminal
from aperture_ratio.dispatch.workload import encode, load, mount, ordinary
from aperture_ratio.meter import FRAME_LIMIT
from support import CONSTANT


APP=Path(__file__).resolve().parents[1]


class TestTerminal(TestCase):
    def setUp(self):
        stash=TemporaryDirectory()
        self.addCleanup(stash.cleanup)
        self.archive=str(Path(stash.name)/'bench.sqlite')

    def inline(self,blob):
        result=StringIO()
        self.assertEqual(terminal(['--archive',self.archive],BytesIO(blob),result),0)
        return [json.loads(raw) for raw in result.getvalue().splitlines()]

    def test_maximum_frame_and_recovery(self):
        # TRAP-58
        capture=encode(load('x',CONSTANT))
        legal=capture+b' '*(FRAME_LIMIT-len(capture))+b'\r\n'
        oversized=b'?'*(FRAME_LIMIT+32)+b'\n'
        result=self.inline(legal+oversized+encode(mount('fixture','x',(1,3)))+b'\n')
        self.assertEqual(result[0]['pairs'],3)
        self.assertEqual(result[1]['error'],'oversize')
        self.assertEqual(result[2]['fixture'],'fixture')

    def test_unicode_error_is_local(self):
        # TRAP-56
        frame=b'{"op":"\xe4\x81"}\n'
        valid=encode(load('known',CONSTANT))
        reply=self.inline(frame+valid)
        self.assertEqual(reply[0]['error'],'invalid_json')
        self.assertEqual(reply[1]['disc'],'known')
        self.assertTrue(reply[1]['ok'])

    def test_bundled_fixture_runs_using_the_real_entry(self):
        with (APP/'fixtures/shift.ndjson').open('rb') as data:
            result=run([executable,'-B','-m','aperture_ratio','--archive',self.archive],cwd=APP,
                       stdin=data,capture_output=True,check=True,timeout=5)
        proof=[json.loads(row) for row in result.stdout.splitlines()]
        self.assertEqual(len(proof),7)
        self.assertEqual(proof[-3]['state'],'sealed')
        self.assertEqual(proof[-2]['receipt']['fixture'],'probe-7')
        self.assertEqual(proof[-1]['state'],'qualified')
        self.assertEqual(result.stderr,b'')

    def test_line_reader_answers_before_pipe_is_closed(self):
        with Popen([executable,'-B','-m','aperture_ratio','--archive',self.archive],cwd=APP,
                   stdin=PIPE,stdout=PIPE,stderr=PIPE) as child, DefaultSelector() as ready:
            ready.register(child.stdout,EVENT_READ)
            try:
                for item in ordinary(2):
                    child.stdin.write(encode(item)+b'\n')
                    child.stdin.flush()
                    self.assertTrue(ready.select(3),item['op'])
                    response=json.loads(child.stdout.readline())
                    self.assertTrue(response['ok'])
                self.assertEqual(response['state'],'consistent')
            finally:
                child.stdin.close()
                child.wait(timeout=5)
            self.assertEqual(child.returncode,0)
            self.assertEqual(child.stderr.read(),b'')

    def test_unknown_structures_fail_without_touching_the_archive(self):
        malformed=b'[]\n{"op":[]}\n{"op":"missing"}\n{"op":NaN}\n'
        parsed=self.inline(malformed+encode(load('known',CONSTANT))+b'\n')
        self.assertEqual([item.get('error') for item in parsed],['message','operation','operation','invalid_json',None])
        self.assertEqual(parsed[-1]['revision'],1)
        self.assertEqual(parsed[-1]['pairs'],3)

    def test_frame_parser_discards_payload_through_the_end_of_that_line(self):
        raw=BytesIO(b'123\r\n'+b'x'*200_000+b'\nlast\nfinal')
        result=list(frames(raw,cap=5))
        self.assertEqual(result,[b'123',None,b'last',b'final'])
