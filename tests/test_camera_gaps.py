import unittest

from edl_hardware.observation_gaps import observation_gaps


class CameraGapTests(unittest.TestCase):
    def test_fresh_sample_gap_includes_silent_time_and_window_edges(self):
        report = observation_gaps([0., .1, .2, .3, .6, .7], [False, False, True, False, True, False], 1.)
        self.assertTrue(report["leading_missing"] and report["trailing_missing"])
        self.assertEqual(report["longest_s"], .4)
        self.assertEqual([(x["start_s"], x["end_s"]) for x in report["intervals_ge_250ms"]], [(.2, .6), (.6, 1.)])

    def test_no_observations_and_exact_boundary(self):
        report = observation_gaps([0., .1], [False, False], .25)
        self.assertEqual(report["intervals_ge_250ms"], [{"start_s": 0., "end_s": .25, "duration_s": .25}])
        self.assertEqual(observation_gaps([0., .249], [True, True], .249)["intervals_ge_250ms"], [])

    def test_repeated_or_mismatched_timestamps_are_rejected(self):
        for times, valid, end in [([0., 0.], [True, True], .25), ([0.], [], .25), ([.3], [False], .1)]:
            with self.assertRaises(ValueError):
                observation_gaps(times, valid, end)
