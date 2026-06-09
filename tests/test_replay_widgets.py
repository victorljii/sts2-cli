"""Regression tests for replay UI helpers."""

from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from replay_views import _stat_text
from replay_widgets import _format_card_stats


class ReplayWidgetRegressionTests(unittest.TestCase):
    def test_format_card_stats_handles_none(self):
        self.assertEqual(_format_card_stats(None), "")

    def test_stat_text_handles_none(self):
        self.assertEqual(_stat_text(None).plain, "")


if __name__ == "__main__":
    unittest.main()
