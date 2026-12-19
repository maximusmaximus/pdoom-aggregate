# P(doom) Aggregate

Live multi-source dashboard aggregating public AI existential risk estimates, frontier AI model polls, prediction markets, calibrated forecaster studies, horizon milestones, and primary sourced quotes.

Site: https://maximusmaximus.github.io/pdoom-aggregate/

## Key Capabilities

- **Aggregated P(doom) Index + Info (`i`) Modal**: Weighted assessment across 4 independent pillars (Human Experts 35%, Frontier AI Models 30%, Prediction Markets 20%, Calibrated Pro Forecasters 15%), with a clickable **`i`** button revealing exact live formulas, active weights, definitions, and caveats.
- **Target Year & Near-Term Expectations**: Clear headline horizon year selector (`2027`, `2030`, `2032`, `2033`, `2035`, `2040`, `2050`, `2100`) showing countdown years and concrete expected milestones (AI self-improvement, remote-work AGI, humanoid scale-up, superintelligence, and cumulative doom probabilities).
- **Interactive Scenario & Cohort Toggles**: Toggle specific catastrophe scenarios (`Human Extinction`, `Mass Casualties`, `AI Subjugation`, `Zookeeper`, and `Latest Weekly AI News Shock`) or individual cohorts/sources on and off. The headline number, year curve, and historical graph recalculate live.
- **Live Reactive Graphs**: Historical multi-source trend chart (`2026-11-01` onward) and 2027–2100 horizon trajectory chart update dynamically on toggle and after every daily sync.
- **Latest Quotes & Signals**: Filterable, searchable feed of dated human expert quotes, daily AI model rationales, and verified AI incidents/news drivers with direct links to every primary source.

## Repository Layout

```text
├── .github/workflows/update.yml   # Daily cron + manual sync, test, commit & Pages deploy
├── data/
│   ├── current.json               # Normalized headline, horizons, scenarios, sources & milestones
│   ├── history.json               # Merged multi-source daily history
│   └── quotes.json                # Dated quotes, model rationales & incident signals
├── scripts/
│   ├── fetch_sources.py           # Pure stdlib Python fetcher for all live upstream APIs/CSVs
│   └── validate_data.py           # Schema and value bounds validation
├── tests/
│   └── test_aggregate.py          # Unit & artifact integrity tests
├── css/styles.css
├── js/
│   ├── model.js                   # Shared live scenario/history computation engine
│   ├── charts.js                  # Chart.js live reactive controllers
│   └── app.js                     # Dashboard & modal controller
├── index.html
└── graphs.html
```

## Live Upstream Sources

- [p(doom) Tracker](https://pdoomtracker.com/) (`CC BY 4.0`) — JSON index, daily group history, individual sourced estimates, and weekly brief RSS
- [Dial of Doom](https://dialofdoom.com/) (`CC BY 4.0`) — Daily 7-model raw answers CSV, weekly AI/robotics timelines CSV, and weekly with-news CSV
- [PDoomStatus](https://pdoomstatus.com/) (`CC BY 4.0 / CC BY-SA 4.0`) — Curated forecasts, Stanford AI Index / UK AISI benchmarks, Epoch AI compute runs, and AI Incident Database signals
- [Manifold Markets](https://manifold.markets/) — Real-time horizon markets (`2030`, `2035`, `2040`, `2050`, `2100`) and extinction pathway markets
- [Metaculus](https://www.metaculus.com/notebooks/45834/) — Pro Forecasters vs crowd vs full-set X-risk forecaster benchmark
- [Polymarket](https://polymarket.com/) — Real-money near-term AI capability and safety legislation odds

## Local Development & Verification

```bash
python -m scripts.fetch_sources
python -m scripts.validate_data
python -m unittest discover -s tests -v
python -m http.server 8000
```
