"""Validate generated data JSON files for completeness, types, ranges, and links."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def _assert(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def validate_current(data: dict[str, Any]) -> None:
    """Validate data/current.json schema and value bounds."""
    _assert(data.get("schema_version") == 2, "current.json missing schema_version == 2")
    _assert(isinstance(data.get("central_pct"), (int, float)), "central_pct must be numeric")
    _assert(0.0 <= data["central_pct"] <= 100.0, "central_pct out of [0, 100]")
    _assert(isinstance(data.get("current_year"), int) and data["current_year"] >= 2026, "invalid current_year")

    lenses = data.get("lenses", [])
    _assert(len(lenses) >= 8, f"expected >= 8 lenses, got {len(lenses)}")
    for lens in lenses:
        _assert(0.0 <= lens["value_pct"] <= 100.0, f"lens {lens['id']} value out of range")
        _assert(lens.get("url", "").startswith("https://"), f"lens {lens['id']} missing https URL")

    scenarios = data.get("scenarios", [])
    _assert({s["id"] for s in scenarios} == {"extinction", "mass_casualties", "subjugation", "zookeeper"}, "scenarios mismatch")

    horizons = data.get("horizons", [])
    _assert(len(horizons) >= 6, f"expected >= 6 horizons, got {len(horizons)}")
    years = [h["year"] for h in horizons]
    _assert(years == sorted(years), "horizons must be sorted by year ascending")
    for h in horizons:
        _assert(0.0 <= h["baseline_risk_pct"] <= 100.0, f"horizon {h['year']} risk out of range")
        _assert(len(h.get("expected_events", [])) >= 2, f"horizon {h['year']} needs expected_events")

    sources = data.get("sources", [])
    _assert(len(sources) >= 5, "expected >= 5 sources")
    for s in sources:
        _assert(s.get("url", "").startswith("https://"), f"source {s['id']} missing https url")


def validate_history(data: dict[str, Any]) -> None:
    """Validate data/history.json schema and monotonic dates."""
    _assert(data.get("schema_version") == 2, "history.json missing schema_version == 2")
    days = data.get("days", [])
    _assert(len(days) >= 30, f"expected >= 30 daily history points, got {len(days)}")
    dates = [d["date"] for d in days]
    _assert(dates == sorted(dates) and len(dates) == len(set(dates)), "history dates must be unique and sorted")
    for d in days:
        _assert(0.0 <= d["central_pct"] <= 100.0, f"day {d['date']} central_pct out of range")


def validate_quotes(data: dict[str, Any]) -> None:
    """Validate data/quotes.json has sourced, linked quotes."""
    quotes = data.get("quotes", [])
    _assert(len(quotes) >= 20, f"expected >= 20 quotes, got {len(quotes)}")
    for q in quotes:
        _assert(bool(q.get("author")) and bool(q.get("quote")), f"quote {q.get('id')} missing author or quote")
        _assert(q.get("source_url", "").startswith("http"), f"quote {q.get('id')} missing source_url")


def main() -> int:
    current = json.loads((DATA_DIR / "current.json").read_text(encoding="utf-8"))
    history = json.loads((DATA_DIR / "history.json").read_text(encoding="utf-8"))
    quotes = json.loads((DATA_DIR / "quotes.json").read_text(encoding="utf-8"))

    validate_current(current)
    validate_history(history)
    validate_quotes(quotes)
    print(
        f"[ok] validated current.json (central={current['central_pct']}%), "
        f"history.json ({len(history['days'])} days), quotes.json ({len(quotes['quotes'])} quotes)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
