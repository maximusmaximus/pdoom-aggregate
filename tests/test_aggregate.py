"""Unit tests for P(doom) aggregation, normalization, and data schema checks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.fetch_sources import (
    _aggregate_dod_day,
    _clean_year_val,
    build_history,
    compute_aggregate_value,
    plain_odds,
)
from scripts.validate_data import validate_current, validate_history, validate_quotes

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class AggregateMathTests(unittest.TestCase):
    def test_compute_aggregate_all_pillars(self) -> None:
        # 5 human groups median = 22.5; dod = 21.0; manifold = 14.0; metaculus = 7.5
        val = compute_aggregate_value([75.0, 50.0, 22.5, 9.0, 10.0], 21.0, 14.0, 7.5)
        # 0.35*22.5 + 0.30*21.0 + 0.20*14.0 + 0.15*7.5 = 7.875 + 6.3 + 2.8 + 1.125 = 18.1
        self.assertEqual(val, 18.1)

    def test_compute_aggregate_subset_renormalizes(self) -> None:
        val = compute_aggregate_value([20.0], None, 10.0, None)
        # Weights 0.35 and 0.20 -> normalized (0.35*20 + 0.20*10) / 0.55 = 16.36 -> 16.4
        self.assertEqual(val, 16.4)

    def test_compute_aggregate_empty_returns_zero(self) -> None:
        self.assertEqual(compute_aggregate_value([], None, None, None), 0.0)

    def test_plain_odds_formatting(self) -> None:
        self.assertEqual(plain_odds(20.0), "about 1 in 5")
        self.assertEqual(plain_odds(0.1), "less than 1 in 500")
        self.assertEqual(plain_odds(99.8), "near certainty")

    def test_dod_day_aggregation_uses_median_of_runs(self) -> None:
        rows = [
            {
                "slot": "a", "model": "Model A",
                "extinction": "5", "mass_casualties": "5", "subjugation": "3", "zookeeper": "7",
                "concentrated": "10", "abundance": "40", "muddling": "25", "other": "5", "rationale": "r1",
            },
            {
                "slot": "a", "model": "Model A",
                "extinction": "10", "mass_casualties": "10", "subjugation": "5", "zookeeper": "5",
                "concentrated": "10", "abundance": "30", "muddling": "25", "other": "5", "rationale": "r2",
            },
            {
                "slot": "b", "model": "Model B",
                "extinction": "4", "mass_casualties": "4", "subjugation": "2", "zookeeper": "4",
                "concentrated": "16", "abundance": "40", "muddling": "25", "other": "5", "rationale": "r3",
            },
        ]
        res = _aggregate_dod_day(rows)
        # Model A runs sum to 20 and 30 -> median 25; Model B = 14 -> overall median = 19.5
        self.assertEqual(res["median_pct"], 19.5)
        self.assertEqual(res["model_count"], 2)

    def test_clean_year_handles_unbounded(self) -> None:
        self.assertIsNone(_clean_year_val("9999"))
        self.assertIsNone(_clean_year_val("2205"))
        self.assertEqual(_clean_year_val("2033"), 2033)

    def test_build_history_preserves_existing_days_on_empty_fetch(self) -> None:
        existing = [{"date": "2026-11-01", "central_pct": 16.0, "pdoomtracker": {"safety": 75.0}}]
        res = build_history({"history_points": []}, {"daily_history": {}, "news_daily": {}}, {"histories": {}, "markets": {}}, {}, existing_days=existing)
        self.assertEqual(len(res["days"]), 1)
        self.assertEqual(res["days"][0]["date"], "2026-11-01")

    def test_build_history_carries_forward_dialofdoom_across_midnight(self) -> None:
        pt = {
            "history_points": [
                {"day": "2026-12-18", "pdoom_pct": 22.5, "groups": {"ai-industry-leaders": 22.5}},
                {"day": "2026-12-19", "pdoom_pct": 22.5, "groups": {"ai-industry-leaders": 22.5}},
            ]
        }
        dod = {
            "daily_history": {
                "2026-12-18": {"median_pct": 21.0, "scenario_medians": {"extinction": 6.0, "mass_casualties": 6.0, "subjugation": 4.0, "zookeeper": 6.0}},
            },
            "news_daily": {},
        }
        res = build_history(pt, dod, {"histories": {}, "markets": {}}, {})
        self.assertEqual(res["days"][0]["central_pct"], res["days"][1]["central_pct"])
        self.assertIsNotNone(res["days"][1]["dialofdoom"])


class GeneratedDataIntegrityTests(unittest.TestCase):
    def test_generated_json_artifacts_valid(self) -> None:
        if not (DATA_DIR / "current.json").exists():
            self.skipTest("data/current.json not yet generated")
        current = json.loads((DATA_DIR / "current.json").read_text(encoding="utf-8"))
        history = json.loads((DATA_DIR / "history.json").read_text(encoding="utf-8"))
        quotes = json.loads((DATA_DIR / "quotes.json").read_text(encoding="utf-8"))
        if current.get("schema_version") != 2:
            self.skipTest("data/current.json still at schema v1")
        validate_current(current)
        validate_history(history)
        validate_quotes(quotes)
        ctx = current.get("context_indicators", {})
        self.assertIn("recent_incidents", ctx)
        dod_days = [d for d in history["days"] if d.get("dialofdoom")]
        self.assertTrue(len(dod_days) > 0)
        self.assertIn("abundance", dod_days[-1]["dialofdoom"])


if __name__ == "__main__":
    unittest.main()
