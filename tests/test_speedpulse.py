"""Unit tests for SpeedPulse on CachyOS Linux."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from speedpulse import build_paypal_donate_url
from speedpulse.config import STRINGS, SpeedRecord, export_history_csv, load_history, save_history
from speedpulse.engine import compute_ping_and_jitter
from speedpulse.widgets import _speed_to_fraction


class TestSpeedPulse(unittest.TestCase):
    def test_ping_and_jitter_math(self) -> None:
        ping, jitter = compute_ping_and_jitter([12.0, 14.0, 16.0, 14.0, 12.0])
        self.assertAlmostEqual(ping, 14.0)
        self.assertAlmostEqual(jitter, 2.0)

    def test_speed_scale_monotonic(self) -> None:
        vals = [_speed_to_fraction(v) for v in (0, 10, 50, 250, 1000)]
        self.assertEqual(vals, sorted(vals))
        self.assertAlmostEqual(vals[0], 0.0)
        self.assertAlmostEqual(vals[-1], 1.0)

    def test_history_and_csv_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hp = Path(tmp) / "history.json"
            cp = Path(tmp) / "out.csv"
            recs = [SpeedRecord.now(420.5, 210.2, 13.4, 1.8)]
            self.assertTrue(save_history(recs, hp))
            self.assertEqual(len(load_history(hp)), 1)
            self.assertTrue(export_history_csv(recs, cp))
            self.assertIn("420.5", cp.read_text(encoding="utf-8"))

    def test_i18n_and_paypal(self) -> None:
        self.assertEqual(set(STRINGS["es"].keys()), set(STRINGS["en"].keys()))
        self.assertIn("ormayjcapote%40gmail.com", build_paypal_donate_url(5, "en"))


if __name__ == "__main__":
    unittest.main()
