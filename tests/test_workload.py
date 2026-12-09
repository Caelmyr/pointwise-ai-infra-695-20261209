from io import BytesIO
import json
from unittest import TestCase

from aperture_ratio.dispatch.workload import emit, full_work, limit_count, ordinary
from aperture_ratio.meter import FRAME_LIMIT, MAX_PAIRS, Capture


class TestWorkload(TestCase):
    def test_full_capacity_has_actual_distinct_paired_levels(self):
        track=list(full_work(MAX_PAIRS))
        specimen=Capture.read(track[0])
        self.assertEqual(len(specimen.pairs),MAX_PAIRS)
        self.assertGreater(len(set(specimen.pairs)),20)
        self.assertEqual(track[2]['checks'][1]['scale'],'3/2')
        self.assertEqual(track[4]['op'],'seal')
        self.assertEqual(track[-1]['op'],'verify')
        self.assertEqual(len(track[-2]['checks']),2)

    def test_two_workloads_use_independent_specimens(self):
        first,second=list(ordinary(1)),list(ordinary(2))
        self.assertNotEqual(first[0]['disc'],second[0]['disc'])
        self.assertNotEqual(first[1]['fixture'],second[1]['fixture'])
        self.assertNotEqual(first[2]['order'],second[2]['order'])
        self.assertEqual(first[5]['order'],first[2]['order'])
        self.assertEqual(first[0]['pairs'],second[0]['pairs'])

    def test_max_frame_padding_alters_size_and_preserves_json(self):
        buffer=BytesIO()
        contents=list(ordinary(2))
        emit(buffer,contents,pad=True)
        settled=buffer.getvalue().splitlines()
        self.assertEqual(len(settled[0]),FRAME_LIMIT)
        self.assertTrue(all(len(frame)<FRAME_LIMIT for frame in settled[1:]))
        self.assertEqual([json.loads(frame) for frame in settled],contents)
        self.assertEqual(limit_count('48000',2,MAX_PAIRS),MAX_PAIRS)

    def test_generator_rejects_unreasonable_counts_before_output(self):
        from argparse import ArgumentTypeError
        for invalid in ('0','-1','50,000','48001','001000000','１２'):
            with self.subTest(count=invalid), self.assertRaises(ArgumentTypeError):
                limit_count(invalid,2,MAX_PAIRS)
        self.assertEqual(limit_count('02',2,MAX_PAIRS),2)
