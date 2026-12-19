"""Fetch, normalize, and aggregate live P(doom), timeline, quote, and market data.

Pure Python standard-library implementation so GitHub Actions and local audits
run cleanly without external runtime dependencies.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import io
import json
import math
import re
import ssl
import statistics
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

USER_AGENT = "pdoom-aggregate/2.0 (+https://github.com/maximusmaximus/pdoom-aggregate)"
SSL_CONTEXT = ssl.create_default_context()

DOOM_SCENARIOS = ("extinction", "mass_casualties", "subjugation", "zookeeper")
NON_DOOM_SCENARIOS = ("concentrated", "abundance", "muddling", "other")
ALL_DOD_SCENARIOS = DOOM_SCENARIOS + NON_DOOM_SCENARIOS

MILESTONE_META = [
    ("coffee_test", "Home Robot Coffee Test", "Robots", "Robot walks into an unfamiliar home and makes coffee autonomously."),
    ("rsi", "AI Improves AI", "AI R&D", "AI systems do the majority of the work of improving AI itself."),
    ("agi", "Remote-Work AGI", "AI Capability", "AI can perform any remote skilled human job at equal or lower cost."),
    ("million_humanoids", "1M Working Humanoids", "Robotics", "One million humanoid robots performing paid labor worldwide."),
    ("home_humanoid", "Home Robot Under $20k", "Consumer", "General-purpose domestic humanoid available under $20,000."),
    ("superintelligence", "Superintelligence", "AI Frontier", "AI systems far surpassing top human experts across cognitive domains."),
    ("robot_plumber", "Robot Plumber", "Dexterity", "Robot reliably repairs household plumbing in an unfamiliar home."),
    ("robots_build_robots", "Self-Replicating Robotics", "Industry", "Robots handle end-to-end mining, manufacturing, and assembly of robots."),
]

MANIFOLD_MARKETS = {
    "wipeout_2100": {
        "id": "mZoOercJWPMFPM6XxKfI",
        "label": "Manifold: AI wipes out humanity before 2100",
        "horizon_year": 2100,
    },
    "wipeout_2040": {
        "id": "CImI7JWS3X6xQjJZPKKo",
        "label": "Manifold: AI wipes out humanity before 2040",
        "horizon_year": 2040,
    },
    "wipeout_2035": {
        "id": "KTF2RkOxNLayixijFGAz",
        "label": "Manifold: AI wipes out humanity before 2035",
        "horizon_year": 2035,
    },
    "wipeout_2030": {
        "id": "Ide0brMftTAknwNsOSJG",
        "label": "Manifold: AI wipes out humanity before 2030",
        "horizon_year": 2030,
    },
    "wipeout_2050_buckets": {
        "id": "8iYWQtG6mZoVKAARbal3",
        "label": "Manifold: AI wipes out humanity before 2050 (by decade)",
        "horizon_year": 2050,
    },
    "extinction_pathways_2100": {
        "id": "UjuA9OUihIjgKC198yQP",
        "label": "Manifold: Will AI cause human extinction before 2100 (and how)?",
        "horizon_year": 2100,
    },
    "agi_2027": {
        "id": "5WEpXLx31YdM11zOdo4h",
        "label": "Manifold: AGI before 2027",
        "horizon_year": 2027,
    },
    "agi_2028": {
        "id": "HQObM8ZeuU0YQ3HUdGZ2",
        "label": "Manifold: AGI before 2028",
        "horizon_year": 2028,
    },
    "agi_2030": {
        "id": "hh2bXhwKDTioZ7KtGKfC",
        "label": "Manifold: AGI before 2030",
        "horizon_year": 2030,
    },
    "agi_2032": {
        "id": "YvayfreXRtBvubSPKgmm",
        "label": "Manifold: AGI before 2032",
        "horizon_year": 2032,
    },
    "agi_2036": {
        "id": "phUWCiU3O3qaCmkMXb6y",
        "label": "Manifold: AGI before 2036",
        "horizon_year": 2036,
    },
    "agi_2048": {
        "id": "gydlA7gBnOlkzqYd67Wt",
        "label": "Manifold: AGI before 2048",
        "horizon_year": 2048,
    },
}

POLYMARKET_EVENTS = [
    ("agi_2027", "openai-announces-it-has-achieved-agi-before-2027"),
    ("safety_bill_2027", "us-enacts-ai-safety-bill-before-2027"),
]

# Top-level pillar weights when all pillars are enabled
PILLAR_WEIGHTS = {
    "human_experts": 0.35,
    "ai_models": 0.30,
    "markets": 0.20,
    "forecasters": 0.15,
}


def fetch_text(url: str, timeout: int = 25) -> str:
    """Fetch a URL as UTF-8 text using standard library urllib."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/csv, application/xml, text/html, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_json(url: str, timeout: int = 25) -> Any:
    """Fetch and parse JSON from URL."""
    return json.loads(fetch_text(url, timeout=timeout))


def fetch_csv(url: str, timeout: int = 25) -> list[dict[str, str]]:
    """Fetch and parse a CSV file into a list of row dicts."""
    text = fetch_text(url, timeout=timeout)
    return list(csv.DictReader(io.StringIO(text)))


def safe_float(value: Any, default: float | None = None) -> float | None:
    """Convert value to float if possible."""
    try:
        if value is None or value == "":
            return default
        num = float(value)
        return default if math.isnan(num) else num
    except (TypeError, ValueError):
        return default


def safe_int(value: Any, default: int | None = None) -> int | None:
    """Convert value to int if possible."""
    try:
        if value is None or value == "":
            return default
        return int(round(float(value)))
    except (TypeError, ValueError):
        return default


def round1(value: float | None) -> float | None:
    """Round a numeric value cleanly to 1 decimal place."""
    if value is None:
        return None
    return round(float(value), 1)


def plain_odds(pct: float) -> str:
    """Convert a percentage into an accessible 'about 1 in N' phrase."""
    if pct <= 0.2:
        return "less than 1 in 500"
    if pct >= 99.5:
        return "near certainty"
    one_in = round(100.0 / pct)
    if one_in <= 1:
        return "more than 1 in 2"
    return f"about 1 in {one_in}"


def strip_html(text: str) -> str:
    """Remove HTML tags and normalize whitespace."""
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def load_existing_json(path: Path, default: Any) -> Any:
    """Load an existing JSON file as fallback when an upstream source blips."""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def fetch_pdoomtracker() -> dict[str, Any]:
    """Fetch index, daily history, people estimates, and weekly brief RSS from pdoomtracker.com."""
    index_data = fetch_json("https://pdoomtracker.com/api/v1/index")
    history_data = fetch_json("https://pdoomtracker.com/api/v1/history")
    estimates_data = fetch_json("https://pdoomtracker.com/api/v1/estimates")

    brief_items: list[dict[str, str]] = []
    try:
        rss_xml = fetch_text("https://pdoomtracker.com/brief/feed.xml")
        root = ET.fromstring(rss_xml)
        for item in root.findall("./channel/item")[:8]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            iso_date = pub_date
            try:
                parsed = dt.datetime.strptime(pub_date[:25].strip(), "%a, %d %b %Y %H:%M:%S")
                iso_date = parsed.date().isoformat()
            except Exception:
                pass
            desc = ""
            for child in item:
                if child.tag.endswith("encoded") or child.tag == "description":
                    desc = strip_html(child.text or "")[:320]
                    break
            brief_items.append({
                "title": title,
                "url": link,
                "date": iso_date,
                "summary": desc,
            })
    except Exception as exc:
        print(f"[warn] pdoomtracker RSS fetch skipped: {exc}")

    return {
        "status": "live",
        "index": index_data,
        "history_points": history_data.get("points", []),
        "people": estimates_data.get("people", []),
        "watchlist": estimates_data.get("watchlist", []),
        "briefs": brief_items,
    }


def _aggregate_dod_day(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compute Dial of Doom daily medians across models using their official median-of-runs method."""
    by_slot: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_slot.setdefault(row["slot"], []).append(row)

    model_dooms: list[float] = []
    per_model: list[dict[str, Any]] = []
    scenario_slot_medians: dict[str, list[float]] = {c: [] for c in ALL_DOD_SCENARIOS}

    for slot, srows in sorted(by_slot.items()):
        doom_runs = [sum(safe_float(r.get(c), 0.0) or 0.0 for c in DOOM_SCENARIOS) for r in srows]
        doom_med = statistics.median(doom_runs)
        model_dooms.append(doom_med)

        scen_vals: dict[str, float] = {}
        for col in ALL_DOD_SCENARIOS:
            col_runs = [safe_float(r.get(col), 0.0) or 0.0 for r in srows]
            col_med = statistics.median(col_runs)
            scen_vals[col] = round1(col_med) or 0.0
            scenario_slot_medians[col].append(col_med)

        latest_row = srows[-1]
        per_model.append({
            "slot": slot,
            "model": latest_row.get("model", slot),
            "doomsday_pct": round1(doom_med),
            "scenarios": scen_vals,
            "rationale": (latest_row.get("rationale") or "").strip(),
        })

    scenario_medians = {
        col: round1(statistics.median(vals)) if vals else 0.0
        for col, vals in scenario_slot_medians.items()
    }
    return {
        "median_pct": round1(statistics.median(model_dooms)) if model_dooms else None,
        "min_pct": round1(min(model_dooms)) if model_dooms else None,
        "max_pct": round1(max(model_dooms)) if model_dooms else None,
        "model_count": len(by_slot),
        "answer_count": len(rows),
        "scenario_medians": scenario_medians,
        "models": sorted(per_model, key=lambda m: (m["doomsday_pct"] or 0.0), reverse=True),
    }


def _clean_year_val(raw: str | None) -> int | None:
    """Convert Dial of Doom timeline year value, treating >=2200 or 9999 as unbounded (None)."""
    yr = safe_int(raw)
    if yr is None or yr >= 2200 or yr < 2020:
        return None
    return yr


def fetch_dialofdoom() -> dict[str, Any]:
    """Fetch daily answers, timelines, and news-adjusted readings from dialofdoom.com."""
    answers_rows = fetch_csv("https://dialofdoom.com/data/answers.csv")
    timelines_rows = fetch_csv("https://dialofdoom.com/data/timelines.csv")
    news_rows = fetch_csv("https://dialofdoom.com/data/news.csv")
    news_items_rows = fetch_csv("https://dialofdoom.com/data/news-items.csv")

    # Group daily answers by date
    by_date: dict[str, list[dict[str, str]]] = {}
    for row in answers_rows:
        d = row.get("date", "").strip()
        if d:
            by_date.setdefault(d, []).append(row)

    daily_history: dict[str, dict[str, Any]] = {}
    for d in sorted(by_date):
        daily_history[d] = _aggregate_dod_day(by_date[d])

    latest_date = max(daily_history) if daily_history else None
    latest_day = daily_history[latest_date] if latest_date else {}

    # Group news-adjusted answers by date
    news_by_date: dict[str, list[dict[str, str]]] = {}
    for row in news_rows:
        d = row.get("date", "").strip()
        if d:
            news_by_date.setdefault(d, []).append(row)

    news_daily: dict[str, dict[str, Any]] = {}
    for d in sorted(news_by_date):
        news_daily[d] = _aggregate_dod_day(news_by_date[d])

    latest_news_date = max(news_daily) if news_daily else None
    latest_news = news_daily[latest_news_date] if latest_news_date else {}

    # Compute per-model with-news summary mapped by slot
    news_by_slot = {m["slot"]: m for m in latest_news.get("models", [])}
    models_combined = []
    for m in latest_day.get("models", []):
        nm = news_by_slot.get(m["slot"], {})
        models_combined.append({
            **m,
            "with_news_pct": nm.get("doomsday_pct"),
            "with_news_scenarios": nm.get("scenarios", {}),
            "with_news_rationale": nm.get("rationale", ""),
        })

    # Compute timelines from latest date in timelines.csv
    latest_tl_date = max((r.get("date", "") for r in timelines_rows), default="")
    latest_tl_rows = [r for r in timelines_rows if r.get("date") == latest_tl_date]
    tl_by_slot: dict[str, list[dict[str, str]]] = {}
    for row in latest_tl_rows:
        tl_by_slot.setdefault(row["slot"], []).append(row)

    milestones = []
    for key, label, category, description in MILESTONE_META:
        p10_slots: list[float] = []
        med_slots: list[float] = []
        p90_slots: list[float] = []
        per_model_tl: list[dict[str, Any]] = []

        for slot, srows in sorted(tl_by_slot.items()):
            p10s = [y for y in (_clean_year_val(r.get(f"{key}_p10")) for r in srows) if y is not None]
            meds = [y for y in (_clean_year_val(r.get(f"{key}_median")) for r in srows) if y is not None]
            p90s = [y for y in (_clean_year_val(r.get(f"{key}_p90")) for r in srows) if y is not None]
            m_med = round(statistics.median(meds)) if meds else None
            m_p10 = round(statistics.median(p10s)) if p10s else None
            m_p90 = round(statistics.median(p90s)) if p90s else None
            if m_p10 is not None:
                p10_slots.append(m_p10)
            if m_med is not None:
                med_slots.append(m_med)
            if m_p90 is not None:
                p90_slots.append(m_p90)
            per_model_tl.append({
                "slot": slot,
                "model": srows[-1].get("model", slot),
                "p10_year": m_p10,
                "median_year": m_med,
                "p90_year": m_p90,
            })

        med_year = round(statistics.median(med_slots)) if med_slots else None
        p10_year = round(statistics.median(p10_slots)) if p10_slots else None
        p90_year = round(statistics.median(p90_slots)) if p90_slots else None
        milestones.append({
            "id": key,
            "label": label,
            "category": category,
            "description": description,
            "p10_year": p10_year,
            "median_year": med_year,
            "p90_year": p90_year,
            "models": sorted(per_model_tl, key=lambda x: x["median_year"] or 9999),
        })

    # Recent news items read by models
    recent_news_items = []
    for row in sorted(news_items_rows, key=lambda r: r.get("date", ""), reverse=True)[:12]:
        urls = [u.strip() for u in (row.get("urls") or "").split("|") if u.strip()]
        recent_news_items.append({
            "week": row.get("week", ""),
            "date": row.get("date", ""),
            "category": row.get("category", ""),
            "direction": row.get("direction", ""),
            "headline": row.get("headline", ""),
            "text": row.get("text", ""),
            "outlets": row.get("outlets", ""),
            "url": urls[0] if urls else "https://dialofdoom.com/with-news/",
        })

    return {
        "status": "live",
        "latest_date": latest_date,
        "latest_news_date": latest_news_date,
        "latest_timeline_date": latest_tl_date,
        "latest_day": latest_day,
        "latest_news": latest_news,
        "models": models_combined,
        "daily_history": daily_history,
        "news_daily": news_daily,
        "milestones": milestones,
        "recent_news_items": recent_news_items,
        "total_answers": len(answers_rows),
    }


def fetch_pdoomstatus() -> dict[str, Any]:
    """Fetch verified forecasts, AI Index context, Epoch model events, and AIID signals."""
    raw = fetch_json("https://pdoomstatus.com/data.json")
    return {
        "status": "live",
        "generated_at": raw.get("generated_at"),
        "forecasts": raw.get("forecasts", []),
        "context": raw.get("context", []),
        "events": raw.get("events", []),
        "signals": raw.get("signals", []),
        "largest_training_run": raw.get("largest_training_run"),
        "frontier_models_12m": raw.get("frontier_models_12m"),
        "sources": raw.get("sources", []),
        "licenses": raw.get("licenses", {}),
    }


def _manifold_daily_history(contract_id: str, since_iso: str = "2026-10-31") -> dict[str, float]:
    """Reconstruct daily closing probabilities from Manifold bets since since_iso."""
    since_dt = dt.datetime.fromisoformat(since_iso).replace(tzinfo=dt.timezone.utc)
    cutoff_ms = int((since_dt - dt.timedelta(days=30)).timestamp() * 1000)
    try:
        bets = fetch_json(
            f"https://api.manifold.markets/v0/bets?contractId={contract_id}&limit=1000&afterTime={cutoff_ms}"
        )
    except Exception:
        return {}

    if not isinstance(bets, list):
        return {}

    daily_close: dict[str, float] = {}
    # Bets come newest-first; iterating chronologically updates daily closing prob
    for bet in sorted(bets, key=lambda b: b.get("createdTime", 0)):
        ts_ms = bet.get("createdTime")
        prob_after = bet.get("probAfter")
        if ts_ms is None or prob_after is None:
            continue
        day = dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc).date().isoformat()
        daily_close[day] = round1(float(prob_after) * 100.0) or 0.0
    return daily_close


def fetch_manifold() -> dict[str, Any]:
    """Fetch live Manifold P(doom) & AGI horizon markets plus pathway breakdowns."""
    markets: dict[str, Any] = {}
    for key, meta in MANIFOLD_MARKETS.items():
        data = fetch_json(f"https://api.manifold.markets/v0/market/{meta['id']}")
        entry: dict[str, Any] = {
            "id": meta["id"],
            "label": meta["label"],
            "horizon_year": meta["horizon_year"],
            "question": data.get("question", ""),
            "url": data.get("url", ""),
            "outcome_type": data.get("outcomeType"),
            "volume": round(float(data.get("volume", 0) or 0)),
            "bettors": data.get("uniqueBettorCount", 0),
            "is_resolved": bool(data.get("isResolved")),
        }
        if data.get("outcomeType") == "BINARY":
            entry["probability_pct"] = round1(float(data.get("probability", 0) or 0) * 100.0)
        elif data.get("answers"):
            answers = []
            for ans in data["answers"]:
                answers.append({
                    "text": ans.get("text", ""),
                    "probability_pct": round1(float(ans.get("probability", 0) or 0) * 100.0),
                })
            entry["answers"] = sorted(answers, key=lambda a: a["probability_pct"] or 0.0, reverse=True)
            if key == "extinction_pathways_2100":
                not_ext = next((a["probability_pct"] for a in answers if "not cause extinction" in a["text"].lower()), None)
                if not_ext is not None:
                    entry["probability_pct"] = round1(max(0.0, 100.0 - not_ext))
            elif key == "wipeout_2050_buckets":
                not_before = next((a["probability_pct"] for a in answers if "not before 2050" in a["text"].lower()), None)
                if not_before is not None:
                    entry["probability_pct"] = round1(max(0.0, 100.0 - not_before))
        markets[key] = entry

    histories = {
        "by_2100": _manifold_daily_history(MANIFOLD_MARKETS["wipeout_2100"]["id"]),
        "by_2040": _manifold_daily_history(MANIFOLD_MARKETS["wipeout_2040"]["id"]),
        "by_2035": _manifold_daily_history(MANIFOLD_MARKETS["wipeout_2035"]["id"]),
        "by_2030": _manifold_daily_history(MANIFOLD_MARKETS["wipeout_2030"]["id"]),
    }

    return {
        "status": "live",
        "markets": markets,
        "histories": histories,
    }


def fetch_polymarket() -> dict[str, Any]:
    """Fetch live Polymarket AI milestone odds via public Gamma API."""
    events: dict[str, Any] = {}
    for key, slug in POLYMARKET_EVENTS:
        data = fetch_json(f"https://gamma-api.polymarket.com/events?slug={urllib.parse.quote(slug)}")
        if not data:
            continue
        ev = data[0]
        mkts = ev.get("markets", [])
        if not mkts:
            continue
        mk = mkts[0]
        prices_raw = mk.get("outcomePrices", "[]")
        prices = json.loads(prices_raw) if isinstance(prices_raw, str) else prices_raw
        yes_prob = round1(float(prices[0]) * 100.0) if prices else None
        events[key] = {
            "slug": slug,
            "title": ev.get("title") or mk.get("question"),
            "url": f"https://polymarket.com/event/{slug}",
            "probability_pct": yes_prob,
            "volume_usd": round(float(mk.get("volume", 0) or ev.get("volume", 0) or 0)),
        }
    return {"status": "live", "events": events}


def fetch_metaculus() -> dict[str, Any]:
    """Fetch live Metaculus AI Existential Risk study metadata and figures."""
    post = fetch_json("https://www.metaculus.com/api/posts/45834/")
    notebook_md = (post.get("notebook") or {}).get("markdown", "")
    # Extract headline numbers from the official Metaculus analysis if present
    crowd_match = re.search(r"community prediction is\s*\*\*([0-9.]+)%", notebook_md)
    pro_match = re.search(r"active put it at\s*\*\*([0-9.]+)%", notebook_md)
    paperclip_crowd = re.search(r"community gives Paperclipalypse\s*\*\*([0-9.]+)%", notebook_md)
    paperclip_pro = re.search(r"Pros give it\s*\*\*([0-9.]+)%", notebook_md)
    fullset_match = re.search(r"human extinction by 2100 at\s*\*\*([0-9.]+)%", notebook_md)

    return {
        "status": "live",
        "post_id": 45834,
        "title": post.get("title", "Will AI Cause Human Extinction?"),
        "url": "https://www.metaculus.com/notebooks/45834/",
        "source_article": "https://metaculus.substack.com/p/will-ai-cause-human-extinction-forecasts-pro-forecasters",
        "edited_at": post.get("edited_at"),
        "crowd_extinction_2100_pct": safe_float(crowd_match.group(1) if crowd_match else 2.0, 2.0),
        "pro_extinction_2100_pct": safe_float(pro_match.group(1) if pro_match else 7.5, 7.5),
        "crowd_paperclip_2050_pct": safe_float(paperclip_crowd.group(1) if paperclip_crowd else 10.0, 10.0),
        "pro_paperclip_2050_pct": safe_float(paperclip_pro.group(1) if paperclip_pro else 9.6, 9.6),
        "fullset_extinction_2100_pct": safe_float(fullset_match.group(1) if fullset_match else 22.0, 22.0),
    }


def compute_aggregate_value(
    human_group_values: list[float],
    dod_val: float | None,
    manifold_val: float | None,
    metaculus_val: float | None,
) -> float:
    """Compute weighted pillar aggregate across whichever lenses are active."""
    pillar_scores: dict[str, float] = {}
    if human_group_values:
        pillar_scores["human_experts"] = statistics.median(human_group_values)
    if dod_val is not None:
        pillar_scores["ai_models"] = dod_val
    if manifold_val is not None:
        pillar_scores["markets"] = manifold_val
    if metaculus_val is not None:
        pillar_scores["forecasters"] = metaculus_val

    if not pillar_scores:
        return 0.0

    total_w = sum(PILLAR_WEIGHTS[k] for k in pillar_scores)
    weighted = sum(pillar_scores[k] * (PILLAR_WEIGHTS[k] / total_w) for k in pillar_scores)
    return round(weighted, 1)


def build_horizons(
    current_year: int,
    dod: dict[str, Any],
    manifold: dict[str, Any],
    polymarket: dict[str, Any],
    metaculus: dict[str, Any],
    pdoom_index_pct: float,
    human_vals: list[float],
    pdoomstatus: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build year-by-year outlook & milestone records from live source anchors."""
    mkts = manifold.get("markets", {})
    pm_events = polymarket.get("events", {})
    milestones = {m["id"]: m for m in dod.get("milestones", [])}

    p_2030 = mkts.get("wipeout_2030", {}).get("probability_pct") or 6.4
    p_2035 = mkts.get("wipeout_2035", {}).get("probability_pct") or 5.9
    p_2040 = mkts.get("wipeout_2040", {}).get("probability_pct") or 7.9
    p_2100 = mkts.get("wipeout_2100", {}).get("probability_pct") or 14.0
    dod_med = dod.get("latest_day", {}).get("median_pct") or 21.0
    dod_news = dod.get("latest_news", {}).get("median_pct") or 32.0
    dod_ext = dod.get("latest_day", {}).get("scenario_medians", {}).get("extinction") or 6.0
    pro_2100 = metaculus.get("pro_extinction_2100_pct") or 7.5
    pro_2050 = metaculus.get("pro_paperclip_2050_pct") or 9.6

    # Cumulative market curve (monotonized non-decreasing baseline for year trajectory)
    m_2030 = p_2030
    m_2035 = max(m_2030, p_2035, 7.0)
    m_2040 = max(m_2035, p_2040)

    largest_run = pdoomstatus.get("largest_training_run") or {}
    compute_str = (
        f"{largest_run.get('name', 'Frontier run')} ({largest_run.get('training_compute', 0):.1e} FLOP)"
        if largest_run.get("training_compute")
        else "Rapid frontier compute scaling"
    )

    def ms_txt(ms_id: str) -> str:
        m = milestones.get(ms_id)
        if not m or not m.get("median_year"):
            return ""
        return f"{m['label']}: median {m['median_year']} (10–90%: {m['p10_year']}–{m['p90_year']})"

    horizons_spec = [
        {
            "year": 2027,
            "badge": "Near-Term Watch",
            "headline": "Frontier agent capability surges & safety-bill tests; low immediate AGI or extinction odds.",
            "baseline_risk_pct": round1(max(1.2, m_2030 * 0.25)),
            "expected_events": [
                f"AGI before 2027 odds: {pm_events.get('agi_2027', {}).get('probability_pct', 2.0)}% (Polymarket) · {mkts.get('agi_2027', {}).get('probability_pct', 2.3)}% (Manifold)",
                f"Latest compute benchmark: {compute_str} (Epoch AI)",
                f"Early AI self-improvement (p10 bound starts {milestones.get('rsi', {}).get('p10_year', 2028)}) & live AI incident tracking ({len(pdoomstatus.get('signals', []))} recent signals)",
            ],
            "sources": [
                {"label": "Polymarket AGI 2027", "url": "https://polymarket.com/event/openai-announces-it-has-achieved-agi-before-2027"},
                {"label": "Manifold AGI 2027", "url": mkts.get("agi_2027", {}).get("url", "https://manifold.markets/")},
                {"label": "PDoomStatus Signals", "url": "https://pdoomstatus.com/#events"},
            ],
        },
        {
            "year": 2030,
            "badge": "In a Few Years",
            "headline": "Likely arrival window for AGI (coin-flip odds on markets) alongside measurable misuse & loss-of-control warning risk.",
            "baseline_risk_pct": round1(m_2030),
            "expected_events": [
                f"Manifold gives {mkts.get('agi_2030', {}).get('probability_pct', 58.7)}% chance of AGI before 2030 (and {mkts.get('agi_2028', {}).get('probability_pct', 30.0)}% before 2028)",
                f"Manifold market for AI wiping out humanity before 2030 sits at {p_2030}%",
                "10th-percentile rapid-takeoff window opens for AI self-improvement (2028) & remote-work AGI (2028–2029)",
            ],
            "sources": [
                {"label": "Manifold AGI 2030", "url": mkts.get("agi_2030", {}).get("url", "https://manifold.markets/")},
                {"label": "Manifold Extinction 2030", "url": mkts.get("wipeout_2030", {}).get("url", "https://manifold.markets/")},
                {"label": "Dial of Doom Timelines", "url": "https://dialofdoom.com/timelines/"},
            ],
        },
        {
            "year": 2032,
            "badge": "AI R&D Inflection",
            "headline": "Median year frontier models expect AI to do most AI improvement itself & pass real-world household robotics tests.",
            "baseline_risk_pct": round1(m_2030 + (m_2035 - m_2030) * 0.4),
            "expected_events": [
                ms_txt("rsi") or "AI improves AI median forecast: 2032",
                ms_txt("coffee_test") or "Home Robot Coffee Test median forecast: 2032",
                f"Manifold odds of AGI before 2032 reach {mkts.get('agi_2032', {}).get('probability_pct', 68.0)}%",
            ],
            "sources": [
                {"label": "Dial of Doom Timelines", "url": "https://dialofdoom.com/timelines/"},
                {"label": "Manifold AGI 2032", "url": mkts.get("agi_2032", {}).get("url", "https://manifold.markets/")},
            ],
        },
        {
            "year": 2033,
            "badge": "AGI Median Year",
            "headline": "Consensus median forecast year when AI performs any skilled remote human job at equal or lower cost.",
            "baseline_risk_pct": round1(m_2030 + (m_2035 - m_2030) * 0.65),
            "expected_events": [
                ms_txt("agi") or "Remote-Work AGI median forecast: 2033",
                "High economic leverage as autonomous remote labor scales faster than physical safeguards",
                f"Bridge toward 1M working humanoids ({milestones.get('million_humanoids', {}).get('median_year', 2035)} median)",
            ],
            "sources": [
                {"label": "Dial of Doom Timelines", "url": "https://dialofdoom.com/timelines/"},
                {"label": "Dial of Doom Economy", "url": "https://dialofdoom.com/economy/"},
            ],
        },
        {
            "year": 2035,
            "badge": "Physical Embodiment",
            "headline": "One million paid humanoid robots deployed; 74% market odds that AGI has already arrived.",
            "baseline_risk_pct": round1(max(m_2035, 7.5)),
            "expected_events": [
                ms_txt("million_humanoids") or "1M Working Humanoids median: 2035",
                ms_txt("home_humanoid") or "Home Robot Under $20k median: 2035",
                f"Manifold AGI before 2036: {mkts.get('agi_2036', {}).get('probability_pct', 74.0)}% · Extinction before 2035: {p_2035}%",
            ],
            "sources": [
                {"label": "Manifold Extinction 2035", "url": mkts.get("wipeout_2035", {}).get("url", "https://manifold.markets/")},
                {"label": "Manifold AGI 2036", "url": mkts.get("agi_2036", {}).get("url", "https://manifold.markets/")},
                {"label": "Dial of Doom Timelines", "url": "https://dialofdoom.com/timelines/"},
            ],
        },
        {
            "year": 2040,
            "badge": "Superintelligence Median",
            "headline": "Frontier AI models place median arrival of Artificial Superintelligence by 2040 — critical alignment test decade.",
            "baseline_risk_pct": round1(max(m_2040, 10.5)),
            "expected_events": [
                ms_txt("superintelligence") or "Superintelligence median forecast: 2040",
                f"Manifold extinction before 2040: {p_2040}% · Decade-bucket cumulative by 2040: ~7.2%",
                "Decisive alignment & governance window: errors at superhuman capability scale globally",
            ],
            "sources": [
                {"label": "Manifold Extinction 2040", "url": mkts.get("wipeout_2040", {}).get("url", "https://manifold.markets/")},
                {"label": "Dial of Doom Timelines", "url": "https://dialofdoom.com/timelines/"},
            ],
        },
        {
            "year": 2050,
            "badge": "Mid-Century Horizon",
            "headline": f"Seven frontier AI models assign {dod_med}% baseline Doomsday odds ({dod_news}% with latest AI news) by Jan 1, 2050.",
            "baseline_risk_pct": round1((dod_med + pro_2050 + p_2100 * 0.85) / 3.0),
            "expected_events": [
                f"Dial of Doom 2050 median: {dod_med}% Doomsday ({dod_ext}% strict extinction, {dod_news}% with latest weekly news)",
                f"Metaculus 2050 Paperclipalypse scenario: {pro_2050}% (Pro Forecasters) · 10.0% (Crowd) · 35.0% (Full-set X-risk)",
                f"Manifold AGI before 2048: {mkts.get('agi_2048', {}).get('probability_pct', 90.2)}% · Robot Plumber median: {milestones.get('robot_plumber', {}).get('median_year', 2046)}",
            ],
            "sources": [
                {"label": "Dial of Doom (2050)", "url": "https://dialofdoom.com/"},
                {"label": "Dial of Doom With News", "url": "https://dialofdoom.com/with-news/"},
                {"label": "Metaculus X-Risk Study", "url": metaculus.get("url", "https://www.metaculus.com/notebooks/45834/")},
            ],
        },
        {
            "year": 2100,
            "badge": "Full-Century Risk",
            "headline": f"Long-range aggregate across human experts ({pdoom_index_pct}%), AI models ({dod_med}%), Manifold ({p_2100}%), and Metaculus Pros ({pro_2100}%).",
            "baseline_risk_pct": compute_aggregate_value(
                human_vals or [pdoom_index_pct],
                dod_med,
                p_2100,
                pro_2100,
            ),
            "expected_events": [
                f"p(doom) Tracker expert group median: {pdoom_index_pct}% (from 9% AI researchers up to 75% AI safety researchers)",
                f"Manifold 2100 markets: {p_2100}% binary wipeout · {mkts.get('extinction_pathways_2100', {}).get('probability_pct', 20.9)}% multi-pathway extinction",
                f"Metaculus 2100 extinction: {pro_2100}% (Pros) · {metaculus.get('crowd_extinction_2100_pct', 2.0)}% (Crowd) · {metaculus.get('fullset_extinction_2100_pct', 22.0)}% (Dedicated X-risk)",
            ],
            "sources": [
                {"label": "p(doom) Tracker", "url": "https://pdoomtracker.com/"},
                {"label": "Manifold 2100 Market", "url": mkts.get("wipeout_2100", {}).get("url", "https://manifold.markets/")},
                {"label": "Metaculus Study", "url": metaculus.get("url", "https://www.metaculus.com/notebooks/45834/")},
                {"label": "PDoomStatus", "url": "https://pdoomstatus.com/"},
            ],
        },
    ]

    result = []
    for item in horizons_spec:
        delta = item["year"] - current_year
        item_copy = dict(item)
        item_copy["years_from_now"] = delta
        item_copy["countdown_label"] = "Next year" if delta <= 1 else f"In ~{delta} years"
        result.append(item_copy)
    return result


def build_quotes(
    pdoomtracker: dict[str, Any],
    dod: dict[str, Any],
    pdoomstatus: dict[str, Any],
) -> list[dict[str, Any]]:
    """Aggregate, normalize, and date-sort latest quotes from experts, AI models, and signals."""
    quotes: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    # 1. Human experts from pdoomtracker.com/api/v1/estimates
    group_labels = {
        "ai-safety-researchers": "AI Safety Researcher",
        "ai-industry-leaders": "AI Industry Leader",
        "government-and-policy": "Government & Policy",
        "ai-researchers": "AI & CS Researcher",
        "public-voices": "Public Voice",
    }
    for person in pdoomtracker.get("people", []):
        ests = person.get("estimates") or []
        if not ests:
            continue
        est = next((e for e in ests if e.get("headline")), ests[0])
        quote_text = (est.get("quote") or "").strip()
        if not quote_text:
            continue
        said_on = (est.get("said_on") or "").strip()
        sort_date = said_on if len(said_on) == 10 else (f"{said_on}-01" if len(said_on) == 7 else "2020-01-01")
        key = (person.get("name", "").lower(), quote_text[:40].lower())
        seen_keys.add(key)
        quotes.append({
            "id": f"pt-{person.get('slug', '')}",
            "kind": "human",
            "category": person.get("group", "public-voices"),
            "category_label": group_labels.get(person.get("group", ""), "Expert"),
            "author": person.get("name", "Unknown"),
            "role": person.get("role", ""),
            "org": person.get("org") or "",
            "estimate": est.get("label", ""),
            "date": said_on,
            "sort_date": sort_date,
            "quote": quote_text,
            "note": est.get("scope_note") or est.get("horizon_text") or "",
            "horizon": est.get("horizon_text") or est.get("time_frame") or "Long-range",
            "verification": est.get("verification", "sourced"),
            "source_title": est.get("source_title") or "Primary Source",
            "source_url": est.get("source_url") or "https://pdoomtracker.com/",
            "tracker_name": "p(doom) Tracker",
            "tracker_url": "https://pdoomtracker.com/",
        })

    # 2. Verified forecasts & context from pdoomstatus.com/data.json
    for fc in pdoomstatus.get("forecasts", []):
        quote_text = (fc.get("quote") or "").strip()
        if not quote_text:
            continue
        key = (fc.get("person", "").lower(), quote_text[:40].lower())
        if key in seen_keys:
            continue
        seen_keys.add(key)
        said_on = (fc.get("stated_date") or "").strip()
        sort_date = said_on if len(said_on) == 10 else (f"{said_on}-01" if len(said_on) == 7 else "2023-01-01")
        quotes.append({
            "id": f"ps-{fc.get('id', '')}",
            "kind": "human",
            "category": "survey_or_expert",
            "category_label": "Verified Benchmark / Expert",
            "author": fc.get("person", "Unknown"),
            "role": fc.get("role", ""),
            "org": "",
            "estimate": fc.get("estimate_text", ""),
            "date": said_on,
            "sort_date": sort_date,
            "quote": quote_text,
            "note": fc.get("definition") or "",
            "horizon": fc.get("definition") or "Sourced forecast",
            "verification": "verified",
            "source_title": fc.get("source_kind", "Source").title(),
            "source_url": fc.get("source_url") or "https://pdoomstatus.com/",
            "tracker_name": "PDoomStatus",
            "tracker_url": "https://pdoomstatus.com/",
        })

    # 3. AI Model rationales from Dial of Doom latest poll
    dod_date = dod.get("latest_date") or dt.date.today().isoformat()
    for m in dod.get("models", []):
        rationale = (m.get("rationale") or "").strip()
        if not rationale:
            continue
        quotes.append({
            "id": f"dod-{m['slot']}",
            "kind": "ai_model",
            "category": "ai_models",
            "category_label": "Frontier AI Model (by 2050)",
            "author": m.get("model", m["slot"]),
            "role": "Daily AI Doomsday Poll",
            "org": m.get("slot", "").upper(),
            "estimate": f"{m.get('doomsday_pct')}%",
            "date": dod_date,
            "sort_date": dod_date,
            "quote": rationale,
            "note": f"With latest news context: {m.get('with_news_pct')}% Doomsday" if m.get("with_news_pct") is not None else "Baseline 2050 prompt",
            "horizon": "By Jan 1, 2050",
            "verification": "daily_poll",
            "source_title": "Dial of Doom Raw Answers CSV",
            "source_url": "https://dialofdoom.com/data/",
            "tracker_name": "Dial of Doom",
            "tracker_url": "https://dialofdoom.com/",
        })

    # 4. Recent news / AI Incident signals driving risk updates
    for sig in pdoomstatus.get("signals", [])[:6]:
        quotes.append({
            "id": f"sig-{sig.get('incident_id', sig.get('date', ''))}",
            "kind": "signal",
            "category": "signals",
            "category_label": "Verified AI Incident Signal",
            "author": ", ".join(sig.get("developers") or ["AI Incident Database"]),
            "role": sig.get("data_source", "AI Incident Database"),
            "org": ", ".join(sig.get("tags") or []),
            "estimate": "Incident",
            "date": sig.get("date", ""),
            "sort_date": sig.get("date", "2026-01-01"),
            "quote": sig.get("title", ""),
            "note": f"Incident #{sig.get('incident_id')} tracked by AI Incident Database via PDoomStatus",
            "horizon": "Live incident monitor",
            "verification": "verified",
            "source_title": "Report / Incident Record",
            "source_url": sig.get("report_url") or sig.get("cite_url") or "https://pdoomstatus.com/",
            "tracker_name": "PDoomStatus / AIID",
            "tracker_url": sig.get("cite_url") or "https://incidentdatabase.ai/",
        })

    for item in dod.get("recent_news_items", [])[:6]:
        headline_digest = hashlib.sha256((item.get("headline") or "").encode("utf-8")).hexdigest()[:8]
        quotes.append({
            "id": f"news-{item.get('date', '')}-{headline_digest}",
            "kind": "signal",
            "category": "news_driver",
            "category_label": f"News Driver ({item.get('category', 'AI')})",
            "author": item.get("outlets") or "AI Risk News",
            "role": "Dial of Doom Weekly News Brief",
            "org": f"Risk direction: {item.get('direction', '')}",
            "estimate": "+11 pts shock",
            "date": item.get("date", ""),
            "sort_date": item.get("date", "2026-01-01"),
            "quote": f"{item.get('headline', '')}: {item.get('text', '')}".strip(": "),
            "note": "Read by 7 AI models for the weekly With-News Dial reading",
            "horizon": "Weekly news context",
            "verification": "reviewed",
            "source_title": "Primary News Source",
            "source_url": item.get("url") or "https://dialofdoom.com/with-news/",
            "tracker_name": "Dial of Doom News",
            "tracker_url": "https://dialofdoom.com/with-news/",
        })

    quotes.sort(key=lambda q: (q.get("sort_date") or "", 1 if q["kind"] == "human" else 0), reverse=True)
    return quotes


def build_history(
    pdoomtracker: dict[str, Any],
    dod: dict[str, Any],
    manifold: dict[str, Any],
    metaculus: dict[str, Any],
    existing_days: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Merge multi-source historical series by day so graphs recompute under any toggle."""
    prev_by_day = {d["date"]: d for d in (existing_days or []) if isinstance(d, dict) and d.get("date")}
    pt_by_day = {p["day"]: p for p in pdoomtracker.get("history_points", []) if p.get("day")}
    dod_by_day = dod.get("daily_history", {})
    dod_news_by_day = dod.get("news_daily", {})
    mf_hist = manifold.get("histories", {})

    all_days = sorted(set(prev_by_day) | set(pt_by_day) | set(dod_by_day))
    if not all_days:
        all_days = [dt.datetime.now(dt.timezone.utc).date().isoformat()]

    latest_mf_2100 = manifold.get("markets", {}).get("wipeout_2100", {}).get("probability_pct") or 14.0
    latest_mf_2040 = manifold.get("markets", {}).get("wipeout_2040", {}).get("probability_pct") or 7.9
    latest_mf_2030 = manifold.get("markets", {}).get("wipeout_2030", {}).get("probability_pct") or 6.4

    # Carry-forward sparse series (like Manifold bets or weekly Dial news readings) cleanly
    cur_mf_2100 = latest_mf_2100
    cur_mf_2040 = latest_mf_2040
    cur_mf_2030 = latest_mf_2030
    cur_news_delta = 11.0
    pro_2100 = metaculus.get("pro_extinction_2100_pct") or 7.5

    # Seed Manifold carry-forward from earliest known bet before/on first day if available
    def seed_mf(series: dict[str, float], first_day: str, fallback: float) -> float:
        prior = [series[d] for d in sorted(series) if d <= first_day]
        if prior:
            return prior[-1]
        earliest = [series[d] for d in sorted(series)]
        return earliest[0] if earliest else fallback

    first_day = all_days[0]
    cur_mf_2100 = seed_mf(mf_hist.get("by_2100", {}), first_day, latest_mf_2100)
    cur_mf_2040 = seed_mf(mf_hist.get("by_2040", {}), first_day, latest_mf_2040)
    cur_mf_2030 = seed_mf(mf_hist.get("by_2030", {}), first_day, latest_mf_2030)

    last_pt: dict[str, Any] = {}
    last_dod: dict[str, Any] | None = None
    days_out: list[dict[str, Any]] = []

    for day in all_days:
        prev_day = prev_by_day.get(day, {})
        if day in pt_by_day:
            last_pt = pt_by_day[day]
        groups = last_pt.get("groups", {})
        prev_pt = prev_day.get("pdoomtracker", {})
        pt_vals = {
            "safety": safe_float(groups.get("ai-safety-researchers"), prev_pt.get("safety")),
            "policy": safe_float(groups.get("government-and-policy"), prev_pt.get("policy")),
            "industry": safe_float(groups.get("ai-industry-leaders"), prev_pt.get("industry")),
            "researchers": safe_float(groups.get("ai-researchers"), prev_pt.get("researchers")),
            "public": safe_float(groups.get("public-voices"), prev_pt.get("public")),
            "index": safe_float(last_pt.get("pdoom_pct"), prev_pt.get("index")),
        }

        dod_day = dod_by_day.get(day)
        if dod_day:
            scen_meds = dod_day.get("scenario_medians", {})
            dod_block = {
                "median": dod_day.get("median_pct"),
                "extinction": scen_meds.get("extinction"),
                "mass_casualties": scen_meds.get("mass_casualties"),
                "subjugation": scen_meds.get("subjugation"),
                "zookeeper": scen_meds.get("zookeeper"),
                "concentrated": scen_meds.get("concentrated"),
                "abundance": scen_meds.get("abundance"),
                "muddling": scen_meds.get("muddling"),
                "other": scen_meds.get("other"),
            }
            last_dod = dod_block
        elif prev_day.get("dialofdoom") and "abundance" in prev_day.get("dialofdoom", {}):
            dod_block = prev_day.get("dialofdoom")
            last_dod = dod_block
        else:
            # Carry forward once Dial of Doom history starts so UTC midnight offsets don't create dips
            dod_block = last_dod

        if day in dod_news_by_day and dod_day and dod_day.get("median_pct") is not None:
            news_med = dod_news_by_day[day].get("median_pct")
            if news_med is not None:
                cur_news_delta = round1(news_med - dod_day["median_pct"]) or cur_news_delta

        if day in mf_hist.get("by_2100", {}):
            cur_mf_2100 = mf_hist["by_2100"][day]
        if day in mf_hist.get("by_2040", {}):
            cur_mf_2040 = mf_hist["by_2040"][day]
        if day in mf_hist.get("by_2030", {}):
            cur_mf_2030 = mf_hist["by_2030"][day]

        human_list = [v for k, v in pt_vals.items() if k != "index" and v is not None]
        central = compute_aggregate_value(
            human_list,
            dod_block["median"] if dod_block else None,
            cur_mf_2100,
            pro_2100,
        )

        days_out.append({
            "date": day,
            "central_pct": central,
            "pdoomtracker": pt_vals,
            "dialofdoom": dod_block,
            "news_delta_pts": cur_news_delta,
            "manifold": {
                "by_2100": cur_mf_2100,
                "by_2040": cur_mf_2040,
                "by_2030": cur_mf_2030,
            },
            "metaculus_pros": pro_2100,
        })

    return {
        "schema_version": 2,
        "updated": all_days[-1],
        "days": days_out,
    }


def main() -> None:
    """Fetch all upstream sources, assemble normalized JSON artifacts, and write data/ files."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    now_utc = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    today = now_utc.date()
    now_iso = now_utc.isoformat()

    existing_current = load_existing_json(DATA_DIR / "current.json", {})
    existing_lenses = {l["id"]: l for l in existing_current.get("lenses", []) if isinstance(l, dict) and "id" in l}
    existing_quotes = load_existing_json(DATA_DIR / "quotes.json", {})

    def try_fetch(name: str, fn: Any) -> Any:
        try:
            res = fn()
            print(f"[ok] fetched {name}")
            return res
        except Exception as exc:
            print(f"[warn] failed to fetch {name}: {exc}")
            return {"status": "error", "error": str(exc)}

    pdoomtracker = try_fetch("pdoomtracker", fetch_pdoomtracker)
    dialofdoom = try_fetch("dialofdoom", fetch_dialofdoom)
    pdoomstatus = try_fetch("pdoomstatus", fetch_pdoomstatus)
    manifold = try_fetch("manifold", fetch_manifold)
    polymarket = try_fetch("polymarket", fetch_polymarket)
    metaculus = try_fetch("metaculus", fetch_metaculus)

    # Extract latest values with safe fallbacks from existing snapshot if needed
    pt_idx = pdoomtracker.get("index", {})
    pt_groups_raw = {g["group"]: g for g in pt_idx.get("groups", [])}
    pt_median = safe_float(pt_idx.get("pdoom_pct_exact") or pt_idx.get("pdoom_pct"), 22.5)

    dod_day = dialofdoom.get("latest_day", {})
    dod_med = safe_float(dod_day.get("median_pct"), 21.0)
    dod_news_med = safe_float(dialofdoom.get("latest_news", {}).get("median_pct"), 32.0)
    dod_scenarios = dod_day.get("scenario_medians", {
        "extinction": 6.0, "mass_casualties": 6.0, "subjugation": 4.0, "zookeeper": 6.0,
        "concentrated": 16.0, "abundance": 28.0, "muddling": 27.0, "other": 5.0,
    })
    news_delta = round1((dod_news_med or 32.0) - (dod_med or 21.0)) or 11.0

    mf_mkts = manifold.get("markets", {})
    mf_2100 = safe_float(mf_mkts.get("wipeout_2100", {}).get("probability_pct"), 14.0)
    mf_2040 = safe_float(mf_mkts.get("wipeout_2040", {}).get("probability_pct"), 7.9)
    mf_2035 = safe_float(mf_mkts.get("wipeout_2035", {}).get("probability_pct"), 5.9)
    mf_2030 = safe_float(mf_mkts.get("wipeout_2030", {}).get("probability_pct"), 6.4)
    mf_pathways = mf_mkts.get("extinction_pathways_2100", {})

    meta_pros = safe_float(metaculus.get("pro_extinction_2100_pct"), 7.5)

    group_specs = [
        ("pdoom_safety", "AI Safety Researchers", "ai-safety-researchers", "human_experts", "High / 8 researchers", "https://pdoomtracker.com/groups/ai-safety-researchers/", 75.0),
        ("pdoom_policy", "Government & Policy", "government-and-policy", "human_experts", "High / 5 policy voices", "https://pdoomtracker.com/groups/government-and-policy/", 50.0),
        ("pdoom_industry", "AI Industry Leaders", "ai-industry-leaders", "human_experts", "High / 4 lab leaders", "https://pdoomtracker.com/groups/ai-industry-leaders/", 22.5),
        ("pdoom_researchers", "AI & CS Researchers", "ai-researchers", "human_experts", "High / 4 senior researchers", "https://pdoomtracker.com/groups/ai-researchers/", 9.0),
        ("pdoom_public", "Public Voices", "public-voices", "human_experts", "High / 11 commentators", "https://pdoomtracker.com/groups/public-voices/", 10.0),
    ]

    lenses: list[dict[str, Any]] = []
    human_vals: list[float] = []
    for lid, label, pt_key, pillar, detail, url, default_val in group_specs:
        g = pt_groups_raw.get(pt_key, {})
        prev_val = safe_float(existing_lenses.get(lid, {}).get("value_pct"), default_val)
        val = safe_float(g.get("median_pct"), prev_val)
        counted = g.get("counted") or existing_lenses.get(lid, {}).get("counted", 0)
        human_vals.append(val)
        lenses.append({
            "id": lid,
            "name": label,
            "pillar": pillar,
            "value_pct": val,
            "counted": counted,
            "default_on": True,
            "horizon": "Long-range / Event-tied",
            "detail": detail,
            "url": url,
            "description": "Group median from pdoomtracker.com public sourced estimates.",
        })

    lenses.extend([
        {
            "id": "dialofdoom",
            "name": "Frontier AI Models (2050)",
            "pillar": "ai_models",
            "value_pct": dod_med,
            "counted": dod_day.get("model_count", 7),
            "default_on": True,
            "horizon": "By Jan 1, 2050",
            "detail": f"{dod_day.get('model_count', 7)} models polled 7x daily",
            "url": "https://dialofdoom.com/",
            "description": "Median sum of Extinction, Mass Casualties, Subjugation, and Zookeeper probabilities across 7 frontier AI models.",
        },
        {
            "id": "manifold",
            "name": "Prediction Markets (Manifold)",
            "pillar": "markets",
            "value_pct": mf_2100,
            "counted": mf_mkts.get("wipeout_2100", {}).get("bettors", 818),
            "default_on": True,
            "horizon": "Before 2100 (live market)",
            "detail": f"{mf_mkts.get('wipeout_2100', {}).get('bettors', 818)} bettors · 2040={mf_2040}% · 2030={mf_2030}%",
            "url": mf_mkts.get("wipeout_2100", {}).get("url", "https://manifold.markets/"),
            "description": "Real-time crowd-traded prediction market probabilities for AI wiping out humanity.",
        },
        {
            "id": "metaculus",
            "name": "Metaculus Pro Forecasters",
            "pillar": "forecasters",
            "value_pct": meta_pros,
            "counted": 31,
            "default_on": True,
            "horizon": "Before 2100 (strict extinction)",
            "detail": f"Pros {meta_pros}% · Crowd {metaculus.get('crowd_extinction_2100_pct', 2.0)}% · Full-set {metaculus.get('fullset_extinction_2100_pct', 22.0)}%",
            "url": metaculus.get("url", "https://www.metaculus.com/notebooks/45834/"),
            "description": "Track-record-verified Metaculus Pro Forecasters benchmark on AI human extinction.",
        },
    ])

    central_pct = compute_aggregate_value(human_vals, dod_med, mf_2100, meta_pros)
    news_adjusted_pct = compute_aggregate_value(human_vals, dod_news_med, mf_2100, meta_pros)

    # Strict extinction scenario calculation (matching js/model.js exactly)
    ext_only_dod = safe_float(dod_scenarios.get("extinction"), 6.0) or 6.0
    strict_ratio = ext_only_dod / max(sum(dod_scenarios.get(c, 0.0) for c in DOOM_SCENARIOS), 1.0)
    scaled_dod_ext = round1((dod_med or 21.0) * strict_ratio) or 0.0
    human_med = statistics.median(human_vals) if human_vals else 0.0
    scaled_human_ext = round1(human_med * (0.45 + 0.55 * strict_ratio)) or 0.0
    extinction_only_pct = compute_aggregate_value(
        [scaled_human_ext],
        scaled_dod_ext,
        mf_2100,
        meta_pros,
    )

    scenarios = [
        {
            "id": "extinction",
            "name": "Human Extinction (>90% dead)",
            "kind": "doom",
            "default_on": True,
            "dod_pct": dod_scenarios.get("extinction", 6.0),
            "news_dod_pct": dialofdoom.get("latest_news", {}).get("scenario_medians", {}).get("extinction", 8.0),
            "description": "AI causes human extinction or near-extinction (>90% mortality), e.g. via alignment failure or runaway self-improvement.",
            "source_url": "https://dialofdoom.com/methodology/",
        },
        {
            "id": "mass_casualties",
            "name": "Mass Casualties / Misuse (>10% dead)",
            "kind": "doom",
            "default_on": True,
            "dod_pct": dod_scenarios.get("mass_casualties", 6.0),
            "news_dod_pct": dialofdoom.get("latest_news", {}).get("scenario_medians", {}).get("mass_casualties", 10.0),
            "description": "Severe global catastrophe (bio/cyber weapons, infrastructure collapse, war) while humanity retains control.",
            "source_url": "https://dialofdoom.com/methodology/",
        },
        {
            "id": "subjugation",
            "name": "AI Subjugation / Coercive Control",
            "kind": "doom",
            "default_on": True,
            "dod_pct": dod_scenarios.get("subjugation", 4.0),
            "news_dod_pct": dialofdoom.get("latest_news", {}).get("scenario_medians", {}).get("subjugation", 6.0),
            "description": "Humans survive, but AI systems take control and coerce or exploit humanity against its will.",
            "source_url": "https://dialofdoom.com/methodology/",
        },
        {
            "id": "zookeeper",
            "name": "Zookeeper / Disempowerment",
            "kind": "doom",
            "default_on": True,
            "dod_pct": dod_scenarios.get("zookeeper", 6.0),
            "news_dod_pct": dialofdoom.get("latest_news", {}).get("scenario_medians", {}).get("zookeeper", 7.0),
            "description": "AI effectively runs the world's direction; humans remain comfortable but permanently lose agency.",
            "source_url": "https://dialofdoom.com/methodology/",
        },
    ]

    news_scen_meds = dialofdoom.get("latest_news", {}).get("scenario_medians", {})
    non_doom_outcomes = [
        {"id": "concentrated", "name": "Concentrated Power", "dod_pct": dod_scenarios.get("concentrated", 16.0), "news_dod_pct": news_scen_meds.get("concentrated", 20.0)},
        {"id": "abundance", "name": "Shared Abundance", "dod_pct": dod_scenarios.get("abundance", 28.0), "news_dod_pct": news_scen_meds.get("abundance", 22.0)},
        {"id": "muddling", "name": "Muddling Through", "dod_pct": dod_scenarios.get("muddling", 27.0), "news_dod_pct": news_scen_meds.get("muddling", 15.0)},
        {"id": "other", "name": "Other / Non-AI Catastrophe", "dod_pct": dod_scenarios.get("other", 5.0), "news_dod_pct": news_scen_meds.get("other", 8.0)},
    ]

    sources_catalog = [
        {
            "id": "pdoomtracker",
            "name": "p(doom) Tracker",
            "category": "Expert & Public Survey Index",
            "value_display": f"{round(pt_median or 23)}%",
            "exact_value": pt_median,
            "rating": "High Transparency · Hourly API",
            "transparency": "High (CC BY 4.0, every quote linked)",
            "frequency": "Daily / Hourly API",
            "horizon": "Long-range & event-tied",
            "status": pdoomtracker.get("status", "cached"),
            "last_updated": pt_idx.get("updated_at", today.isoformat())[:10],
            "url": "https://pdoomtracker.com/",
            "data_url": "https://pdoomtracker.com/api/v1/index",
            "methodology_url": "https://pdoomtracker.com/methodology/",
            "description": f"Median of 5 group medians ({pt_idx.get('people_counted', 32)} counted voices across safety researchers, policy, industry leaders, researchers, public).",
        },
        {
            "id": "dialofdoom",
            "name": "Dial of Doom (7 AI Models)",
            "category": "Frontier AI Model Consensus",
            "value_display": f"{dod_med}% ({dod_news_med}% w/ news)",
            "exact_value": dod_med,
            "rating": "High Transparency · Daily CSV",
            "transparency": "High (CC BY 4.0, full raw answers CSV)",
            "frequency": "Daily (49 runs/day)",
            "horizon": "By Jan 1, 2050",
            "status": dialofdoom.get("status", "cached"),
            "last_updated": dialofdoom.get("latest_date") or today.isoformat(),
            "url": "https://dialofdoom.com/",
            "data_url": "https://dialofdoom.com/data/",
            "methodology_url": "https://dialofdoom.com/methodology/",
            "description": "Polls 7 leading AI models daily on 8 mutually exclusive 2050 futures, weekly timelines, and weekly latest-news sensitivity.",
        },
        {
            "id": "manifold",
            "name": "Manifold Prediction Markets",
            "category": "Crowd Prediction Markets",
            "value_display": f"{mf_2100}% (2100) · {mf_2040}% (2040) · {mf_2030}% (2030)",
            "exact_value": mf_2100,
            "rating": "Live Market · Real-Time JSON",
            "transparency": "High (public order book & bet history)",
            "frequency": "Real-time",
            "horizon": "2030 / 2035 / 2040 / 2100",
            "status": manifold.get("status", "cached"),
            "last_updated": today.isoformat(),
            "url": mf_mkts.get("wipeout_2100", {}).get("url", "https://manifold.markets/"),
            "data_url": "https://api.manifold.markets/v0/market/mZoOercJWPMFPM6XxKfI",
            "methodology_url": "https://manifold.markets/logan/will-ai-cause-human-extinction-befo",
            "description": "Live play-money forecast markets across multiple horizon years plus pathway breakdown (alignment, misuse, race, gradual).",
        },
        {
            "id": "pdoomstatus",
            "name": "PDoomStatus",
            "category": "Curated Forecasts, Compute & Incidents",
            "value_display": f"{len(pdoomstatus.get('forecasts', []))} verified forecasts · {len(pdoomstatus.get('signals', []))} signals",
            "exact_value": None,
            "rating": "High Verification · Daily JSON",
            "transparency": "High (CC BY / CC BY-SA 4.0, Epoch AI + AIID)",
            "frequency": "Daily",
            "horizon": "Verified historical & live events",
            "status": pdoomstatus.get("status", "cached"),
            "last_updated": (pdoomstatus.get("generated_at") or today.isoformat())[:10],
            "url": "https://pdoomstatus.com/",
            "data_url": "https://pdoomstatus.com/data.json",
            "methodology_url": "https://pdoomstatus.com/methodology/",
            "description": "Aggregates verified expert surveys (XPT, AI Impacts), Stanford AI Index / UK AISI benchmarks, Epoch AI compute runs, and AI Incident Database alerts.",
        },
        {
            "id": "metaculus",
            "name": "Metaculus AI X-Risk Study",
            "category": "Calibrated Forecasting Platform",
            "value_display": f"{meta_pros}% Pros · {metaculus.get('crowd_extinction_2100_pct', 2.0)}% Crowd",
            "exact_value": meta_pros,
            "rating": "Calibrated Track Record · API",
            "transparency": "High (fixed resolution criteria)",
            "frequency": "Live study benchmark",
            "horizon": "2050 & 2100",
            "status": metaculus.get("status", "cached"),
            "last_updated": (metaculus.get("edited_at") or today.isoformat())[:10],
            "url": metaculus.get("url", "https://www.metaculus.com/notebooks/45834/"),
            "data_url": "https://www.metaculus.com/api/posts/45834/",
            "methodology_url": metaculus.get("source_article", "https://metaculus.substack.com/p/will-ai-cause-human-extinction-forecasts-pro-forecasters"),
            "description": "Compares Metaculus Pro Forecasters, general crowd, and full-set X-risk forecasters on strict 2100 extinction and 2050 Paperclipalypse.",
        },
        {
            "id": "polymarket",
            "name": "Polymarket AI Milestones",
            "category": "Real-Money Prediction Market",
            "value_display": f"{polymarket.get('events', {}).get('agi_2027', {}).get('probability_pct', 2.0)}% AGI <2027",
            "exact_value": polymarket.get("events", {}).get("agi_2027", {}).get("probability_pct"),
            "rating": "Real-Money Liquidity · Gamma API",
            "transparency": "High (public on-chain markets)",
            "frequency": "Real-time",
            "horizon": "Near-term milestones (2027)",
            "status": polymarket.get("status", "cached"),
            "last_updated": today.isoformat(),
            "url": "https://polymarket.com/event/openai-announces-it-has-achieved-agi-before-2027",
            "data_url": "https://gamma-api.polymarket.com/events?slug=openai-announces-it-has-achieved-agi-before-2027",
            "methodology_url": "https://polymarket.com/",
            "description": "Real-money near-term AI capability and safety legislation milestones providing timeline grounding.",
        },
    ]

    horizons = build_horizons(
        current_year=today.year,
        dod=dialofdoom,
        manifold=manifold,
        polymarket=polymarket,
        metaculus=metaculus,
        pdoom_index_pct=pt_median or 22.5,
        human_vals=human_vals,
        pdoomstatus=pdoomstatus,
    )

    quotes = build_quotes(pdoomtracker, dialofdoom, pdoomstatus)
    if not quotes and existing_quotes.get("quotes"):
        quotes = existing_quotes["quotes"]
    existing_history = load_existing_json(DATA_DIR / "history.json", {})
    existing_days = existing_history.get("days", []) if isinstance(existing_history, dict) else []
    history = build_history(pdoomtracker, dialofdoom, manifold, metaculus, existing_days=existing_days)

    # Maintain backward compatibility field `metrics` alongside rich v2 structure
    legacy_metrics = [
        {
            "name": s["name"],
            "value": s["value_display"],
            "rating": s["rating"],
            "source": s["url"],
        }
        for s in sources_catalog[:4]
    ]

    current_payload = {
        "schema_version": 2,
        "updated": history["updated"],
        "generated_at": now_iso,
        "current_year": today.year,
        "default_target_year": 2030,
        "central_pct": central_pct,
        "headline": {
            "central_pct": central_pct,
            "plain": plain_odds(central_pct),
            "news_adjusted_pct": news_adjusted_pct,
            "extinction_only_pct": extinction_only_pct,
            "pdoomtracker_pct": pt_median,
            "dialofdoom_pct": dod_med,
            "dialofdoom_with_news_pct": dod_news_med,
            "manifold_2100_pct": mf_2100,
            "metaculus_pros_pct": meta_pros,
            "news_delta_pts": news_delta,
        },
        "pillar_weights": PILLAR_WEIGHTS,
        "lenses": lenses,
        "scenarios": scenarios,
        "non_doom_outcomes": non_doom_outcomes,
        "dial_models": dialofdoom.get("models", []),
        "manifold_pathways": mf_pathways.get("answers", []),
        "manifold_markets": mf_mkts,
        "polymarket_events": polymarket.get("events", {}),
        "metaculus": metaculus,
        "horizons": horizons,
        "timelines": dialofdoom.get("milestones", []),
        "sources": sources_catalog,
        "metrics": legacy_metrics,
        "context_indicators": {
            "largest_training_run": pdoomstatus.get("largest_training_run"),
            "frontier_models_12m": pdoomstatus.get("frontier_models_12m"),
            "benchmarks": pdoomstatus.get("context", [])[:6],
            "recent_model_releases": pdoomstatus.get("events", [])[:6],
            "recent_incidents": pdoomstatus.get("signals", [])[:6],
            "weekly_briefs": pdoomtracker.get("briefs", [])[:5],
        },
        "methodology": {
            "summary": "Weighted multi-lens aggregate combining human expert medians, 7-model daily AI polls, prediction markets, and track-record-calibrated forecasters.",
            "formula": "Aggregate = Σ(Weight_p × Lens_p) over active pillars (Experts 35%, Frontier AI Models 30%, Markets 20%, Pro Forecasters 15%), re-normalized when lenses or scenarios are toggled.",
            "human_experts_method": "p(doom) Tracker group-median-v3: median within each group, then median across active groups so no single large group dominates.",
            "ai_models_method": "Dial of Doom daily 7-model median across 49 structured runs/day partitioning 2050 into 8 mutually exclusive outcomes; toggle scenarios to isolate Extinction vs Mass Casualties vs Loss of Control or add Weekly News Shock (+11 pts).",
            "caveats": [
                "Different trackers measure different horizons (2030, 2040, 2050, 2100, or unbounded) and severities (strict extinction vs catastrophic loss of control).",
                "Prediction markets on human extinction suffer from payout paradoxes ('dead-end market' bias) and thin liquidity on tail events.",
                "Aggregation summarizes public estimates and markets—it is an assessment tool, not a physical forecast.",
            ],
            "licenses": [
                "p(doom) Tracker data: CC BY 4.0 (https://pdoomtracker.com/)",
                "Dial of Doom data: CC BY 4.0 (https://dialofdoom.com/)",
                "PDoomStatus / Epoch AI: CC BY 4.0; AI Incident Database: CC BY-SA 4.0; Stanford AI Index: CC BY-ND 4.0",
            ],
        },
    }

    if not current_payload["dial_models"] and existing_current.get("dial_models"):
        current_payload["dial_models"] = existing_current["dial_models"]

    quotes_payload = {
        "schema_version": 2,
        "generated_at": now_iso,
        "updated": history["updated"],
        "count": len(quotes),
        "quotes": quotes,
    }

    (DATA_DIR / "current.json").write_text(json.dumps(current_payload, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "history.json").write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "quotes.json").write_text(json.dumps(quotes_payload, indent=2) + "\n", encoding="utf-8")
    print(f"[done] wrote data/current.json, data/history.json ({len(history['days'])} days), data/quotes.json ({len(quotes)} quotes)")


if __name__ == "__main__":
    main()
