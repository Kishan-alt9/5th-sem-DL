"""Small synthetic checks for the frozen-model audit."""
import unittest
from unittest.mock import patch

import numpy as np

from training.audit360 import describe, outcomes


class AuditTest(unittest.TestCase):
    def test_cutoff_is_inclusive(self):
        y = np.array([1, 0, 1, 0])
        self.assertEqual(outcomes(y, np.array([.5, .5, 0, 0]), .5),
                         dict(tp=1, fp=1, fn=1, tn=1))

    def test_masking_and_slices(self):
        x = np.zeros((4, 8))
        x[:, 4] = [1, 1, 0, 0]
        x[:, 5] = [1, 0, 1, 0]
        original = x.copy()
        with patch("training.audit360.forward", side_effect=[
                np.array([.1, .9, .8, .1]), np.array([.9, .1, .8, .1])]):
            report = describe(np.array([1, 0, 1, 0]), x, np.array(["a", "a", "b", "c"]),
                              dict(review=.5, strong=.85))
        self.assertEqual(report["domains"], 3)
        self.assertEqual(report["without_heading"], dict(
            misses_fixed=1, new_misses=0, false_alarms_fixed=1, new_false_alarms=0))
        self.assertEqual(report["slices"]["heading_1_password_1"]["fn"], 1)
        self.assertEqual(report["strong"]["fn"], 2)
        np.testing.assert_array_equal(x, original)
