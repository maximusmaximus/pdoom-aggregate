/**
 * Shared P(doom) Aggregate calculation & scenario engine.
 * Used identically by index.html and graphs.html so numbers, toggles, and charts stay in sync.
 */
(function (global) {
  "use strict";

  const DOOM_SCENARIO_IDS = ["extinction", "mass_casualties", "subjugation", "zookeeper"];
  const HUMAN_LENS_IDS = [
    "pdoom_safety",
    "pdoom_policy",
    "pdoom_industry",
    "pdoom_researchers",
    "pdoom_public",
  ];
  const PILLAR_WEIGHTS = {
    human_experts: 0.35,
    ai_models: 0.30,
    markets: 0.20,
    forecasters: 0.15,
  };

  function median(nums) {
    if (!nums || nums.length === 0) return null;
    const sorted = [...nums].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid];
  }

  function round1(n) {
    return n == null ? null : Math.round(n * 10) / 10;
  }

  function plainOdds(pct) {
    if (pct <= 0.2) return "less than 1 in 500";
    if (pct >= 99.5) return "near certainty";
    const oneIn = Math.round(100 / pct);
    if (oneIn <= 1) return "more than 1 in 2";
    return `about 1 in ${oneIn}`;
  }

  const STATE_STORAGE_KEY = "pdoom_aggregate_state_v1";

  function createDefaultState(currentData) {
    const lenses = {};
    (currentData.lenses || []).forEach((l) => {
      lenses[l.id] = l.default_on !== false;
    });
    const scenarios = {};
    (currentData.scenarios || []).forEach((s) => {
      scenarios[s.id] = s.default_on !== false;
    });
    return {
      targetYear: currentData.default_target_year || 2030,
      includeNews: false,
      lenses,
      scenarios,
      rangeDays: 0, // 0 = all days
      showSourceLines: true,
      outcomesMode: "models",
    };
  }

  function encodeStateQuery(state, currentData) {
    const def = createDefaultState(currentData);
    const params = new URLSearchParams();
    if (state.targetYear !== def.targetYear) {
      params.set("year", String(state.targetYear));
    }
    if (state.includeNews !== def.includeNews) {
      params.set("news", state.includeNews ? "1" : "0");
    }
    const allScenKeys = Object.keys(def.scenarios);
    const activeScens = allScenKeys.filter((k) => !!state.scenarios[k]);
    if (activeScens.length !== allScenKeys.length) {
      params.set("scen", activeScens.length ? activeScens.join(",") : "none");
    }
    const allLensKeys = Object.keys(def.lenses);
    const activeLenses = allLensKeys.filter((k) => !!state.lenses[k]);
    if (activeLenses.length !== allLensKeys.length) {
      params.set("lenses", activeLenses.length ? activeLenses.join(",") : "none");
    }
    if (state.rangeDays !== def.rangeDays) {
      params.set("range", String(state.rangeDays));
    }
    if (state.showSourceLines !== def.showSourceLines) {
      params.set("lines", state.showSourceLines ? "1" : "0");
    }
    if (state.outcomesMode && state.outcomesMode !== def.outcomesMode) {
      params.set("outcomes", state.outcomesMode);
    }
    return params.toString();
  }

  function applyQueryToState(baseState, queryStr, currentData) {
    const params = new URLSearchParams(queryStr || "");
    const next = {
      ...baseState,
      lenses: { ...baseState.lenses },
      scenarios: { ...baseState.scenarios },
    };
    const validYears = new Set((currentData.horizons || []).map((h) => h.year));
    if (params.has("year")) {
      const y = Number(params.get("year"));
      if (validYears.has(y)) next.targetYear = y;
    }
    if (params.has("news")) {
      next.includeNews = params.get("news") === "1" || params.get("news") === "true";
    }
    if (params.has("scen")) {
      const raw = params.get("scen") || "";
      const chosen = raw === "none" ? new Set() : new Set(raw.split(",").filter(Boolean));
      Object.keys(next.scenarios).forEach((k) => {
        next.scenarios[k] = chosen.has(k);
      });
    }
    if (params.has("lenses")) {
      const raw = params.get("lenses") || "";
      const chosen = raw === "none" ? new Set() : new Set(raw.split(",").filter(Boolean));
      Object.keys(next.lenses).forEach((k) => {
        next.lenses[k] = chosen.has(k);
      });
    }
    if (params.has("range")) {
      const r = Number(params.get("range"));
      if ([0, 14, 30].includes(r)) next.rangeDays = r;
    }
    if (params.has("lines")) {
      next.showSourceLines = params.get("lines") !== "0";
    }
    if (params.has("outcomes")) {
      const mode = params.get("outcomes");
      if (mode === "models" || mode === "trend") next.outcomesMode = mode;
    }
    return next;
  }

  function restoreState(currentData) {
    const def = createDefaultState(currentData);
    try {
      const search = (global.location && global.location.search) || "";
      const params = new URLSearchParams(search);
      const hasUrlState = ["year", "news", "scen", "lenses", "range", "lines", "outcomes"].some((k) => params.has(k));
      if (hasUrlState) {
        return applyQueryToState(def, search, currentData);
      }
      if (global.localStorage) {
        const raw = global.localStorage.getItem(STATE_STORAGE_KEY);
        if (raw) {
          const saved = JSON.parse(raw);
          const merged = {
            ...def,
            targetYear: typeof saved.targetYear === "number" ? saved.targetYear : def.targetYear,
            includeNews: typeof saved.includeNews === "boolean" ? saved.includeNews : def.includeNews,
            rangeDays: [0, 14, 30].includes(saved.rangeDays) ? saved.rangeDays : def.rangeDays,
            showSourceLines: typeof saved.showSourceLines === "boolean" ? saved.showSourceLines : def.showSourceLines,
            outcomesMode: saved.outcomesMode === "trend" ? "trend" : "models",
            lenses: { ...def.lenses },
            scenarios: { ...def.scenarios },
          };
          if (saved.lenses && typeof saved.lenses === "object") {
            Object.keys(merged.lenses).forEach((k) => {
              if (typeof saved.lenses[k] === "boolean") merged.lenses[k] = saved.lenses[k];
            });
          }
          if (saved.scenarios && typeof saved.scenarios === "object") {
            Object.keys(merged.scenarios).forEach((k) => {
              if (typeof saved.scenarios[k] === "boolean") merged.scenarios[k] = saved.scenarios[k];
            });
          }
          return merged;
        }
      }
    } catch (_err) {
      // Fall back safely if storage or URL is unavailable
    }
    return def;
  }

  function persistState(state, currentData) {
    try {
      if (global.localStorage) {
        global.localStorage.setItem(STATE_STORAGE_KEY, JSON.stringify(state));
      }
      if (global.history && typeof global.history.replaceState === "function" && global.location) {
        const q = encodeStateQuery(state, currentData);
        const targetUrl = global.location.pathname + (q ? `?${q}` : "") + (global.location.hash || "");
        global.history.replaceState(null, "", targetUrl);
      }
    } catch (_err) {
      // Ignore storage/history quota errors in restricted sandboxes
    }
  }

  function clearPersistedState() {
    try {
      if (global.localStorage) global.localStorage.removeItem(STATE_STORAGE_KEY);
      if (global.history && typeof global.history.replaceState === "function" && global.location) {
        global.history.replaceState(null, "", global.location.pathname + (global.location.hash || ""));
      }
    } catch (_err) {
      // Ignore
    }
  }

  function detectPreset(state, currentData) {
    const allLenses = (currentData.lenses || []).every((l) => !!state.lenses[l.id]);
    const allScen = DOOM_SCENARIO_IDS.every((id) => !!state.scenarios[id]);
    const extOnlyScen = !!state.scenarios.extinction && !state.scenarios.mass_casualties && !state.scenarios.subjugation && !state.scenarios.zookeeper;
    if (allLenses && allScen && !state.includeNews) return "default";
    if (allLenses && extOnlyScen && !state.includeNews) return "extinction";
    if (allLenses && allScen && state.includeNews) return "news";
    const onlySafety = !!state.lenses.pdoom_safety && (currentData.lenses || []).every((l) => l.id === "pdoom_safety" || !state.lenses[l.id]);
    if (onlySafety && allScen && !state.includeNews) return "safety";
    const onlyMarkets = !!state.lenses.manifold && !!state.lenses.metaculus && (currentData.lenses || []).every((l) => l.id === "manifold" || l.id === "metaculus" || !state.lenses[l.id]);
    if (onlyMarkets && extOnlyScen && !state.includeNews) return "markets";
    return null;
  }

  function getScenarioScale(scenariosList, activeScenarios) {
    const map = {};
    (scenariosList || []).forEach((s) => {
      map[s.id] = s;
    });
    const all4 = DOOM_SCENARIO_IDS.reduce((acc, id) => acc + ((map[id] && map[id].dod_pct) || 0), 0);
    const activeSum = DOOM_SCENARIO_IDS.reduce(
      (acc, id) => acc + (activeScenarios[id] ? (map[id] && map[id].dod_pct) || 0 : 0),
      0
    );
    const newsSumAll = DOOM_SCENARIO_IDS.reduce(
      (acc, id) => acc + ((map[id] && map[id].news_dod_pct) || 0),
      0
    );
    const newsActiveSum = DOOM_SCENARIO_IDS.reduce(
      (acc, id) => acc + (activeScenarios[id] ? (map[id] && map[id].news_dod_pct) || 0 : 0),
      0
    );
    const ratio = all4 > 0 ? activeSum / all4 : 0;
    const newsRatio = newsSumAll > 0 ? newsActiveSum / newsSumAll : ratio;
    const extinctionOn = !!activeScenarios.extinction;
    return { all4, activeSum, ratio, newsRatio, extinctionOn };
  }

  function computeSnapshot(currentData, state) {
    const scale = getScenarioScale(currentData.scenarios, state.scenarios);
    const lensMap = {};
    (currentData.lenses || []).forEach((l) => {
      lensMap[l.id] = l;
    });

    // 1. Human Experts pillar (median of active human groups, scaled cleanly when filtering strict extinction vs misuse)
    const activeHumanRaw = HUMAN_LENS_IDS
      .filter((id) => state.lenses[id] && lensMap[id])
      .map((id) => lensMap[id].value_pct);

    const humanFactor = scale.activeSum === 0
      ? 0
      : scale.extinctionOn
        ? 0.45 + 0.55 * scale.ratio
        : 0.55 * scale.ratio;

    const rawHumanMed = median(activeHumanRaw);
    const humanVal = rawHumanMed != null ? round1(rawHumanMed * humanFactor) : null;

    // 2. Frontier AI Models pillar (Dial of Doom exact scenario sum + optional News shock)
    let dodVal = null;
    if (state.lenses.dialofdoom && lensMap.dialofdoom) {
      const baseDod = lensMap.dialofdoom.value_pct || 0;
      const newsDod = (currentData.headline && currentData.headline.dialofdoom_with_news_pct) || baseDod;
      if (state.includeNews) {
        dodVal = round1(newsDod * scale.newsRatio);
      } else {
        dodVal = round1(baseDod * scale.ratio);
      }
    }

    // 3. Prediction Markets pillar (Manifold — measures strict extinction)
    let manifoldVal = null;
    if (state.lenses.manifold && lensMap.manifold) {
      manifoldVal = scale.extinctionOn ? lensMap.manifold.value_pct : 0;
    }

    // 4. Structured Forecasters pillar (Metaculus Pros — strict extinction)
    let metaculusVal = null;
    if (state.lenses.metaculus && lensMap.metaculus) {
      metaculusVal = scale.extinctionOn ? lensMap.metaculus.value_pct : 0;
    }

    const activePillars = {};
    if (humanVal != null) activePillars.human_experts = humanVal;
    if (dodVal != null) activePillars.ai_models = dodVal;
    if (manifoldVal != null) activePillars.markets = manifoldVal;
    if (metaculusVal != null) activePillars.forecasters = metaculusVal;

    const totalWeight = Object.keys(activePillars).reduce((acc, k) => acc + PILLAR_WEIGHTS[k], 0);
    const weightedSum = Object.entries(activePillars).reduce(
      (acc, [k, val]) => acc + val * (totalWeight > 0 ? PILLAR_WEIGHTS[k] / totalWeight : 0),
      0
    );
    const aggregatePct = totalWeight > 0 ? round1(weightedSum) : 0;

    return {
      aggregatePct,
      plain: plainOdds(aggregatePct),
      activePillars,
      totalWeight,
      scale,
      rawHumanMed: rawHumanMed != null ? round1(rawHumanMed) : null,
      humanFactor: round1(humanFactor * 100),
    };
  }

  function computeHistorySeries(currentData, historyData, state) {
    const days = (historyData && historyData.days) || [];
    const sliced = state.rangeDays > 0 ? days.slice(-state.rangeDays) : days;
    const scale = getScenarioScale(currentData.scenarios, state.scenarios);

    const ptKeyByLens = {
      pdoom_safety: "safety",
      pdoom_policy: "policy",
      pdoom_industry: "industry",
      pdoom_researchers: "researchers",
      pdoom_public: "public",
    };

    const humanFactor = scale.activeSum === 0
      ? 0
      : scale.extinctionOn
        ? 0.45 + 0.55 * scale.ratio
        : 0.55 * scale.ratio;

    return sliced.map((d) => {
      const pt = d.pdoomtracker || {};
      const activeHumans = Object.entries(ptKeyByLens)
        .filter(([lid, pkey]) => state.lenses[lid] && pt[pkey] != null)
        .map(([, pkey]) => pt[pkey]);

      const humanMed = median(activeHumans);
      const humanVal = humanMed != null ? round1(humanMed * humanFactor) : null;

      let dodVal = null;
      if (state.lenses.dialofdoom && d.dialofdoom && d.dialofdoom.median != null) {
        const dodObj = d.dialofdoom;
        const dayAll4 = DOOM_SCENARIO_IDS.reduce((acc, s) => acc + (dodObj[s] || 0), 0);
        const dayActive = DOOM_SCENARIO_IDS.reduce(
          (acc, s) => acc + (state.scenarios[s] ? dodObj[s] || 0 : 0),
          0
        );
        const dayRatio = dayAll4 > 0 ? dayActive / dayAll4 : scale.ratio;
        const base = dodObj.median * dayRatio;
        const newsAdd = state.includeNews ? (d.news_delta_pts || 0) * dayRatio : 0;
        dodVal = round1(base + newsAdd);
      }

      const mfVal =
        state.lenses.manifold && d.manifold && d.manifold.by_2100 != null
          ? scale.extinctionOn
            ? d.manifold.by_2100
            : 0
          : null;

      const metaVal =
        state.lenses.metaculus && d.metaculus_pros != null
          ? scale.extinctionOn
            ? d.metaculus_pros
            : 0
          : null;

      const pillars = {};
      if (humanVal != null) pillars.human_experts = humanVal;
      if (dodVal != null) pillars.ai_models = dodVal;
      if (mfVal != null) pillars.markets = mfVal;
      if (metaVal != null) pillars.forecasters = metaVal;

      const wSum = Object.keys(pillars).reduce((acc, k) => acc + PILLAR_WEIGHTS[k], 0);
      const agg =
        wSum > 0
          ? round1(Object.entries(pillars).reduce((acc, [k, v]) => acc + v * (PILLAR_WEIGHTS[k] / wSum), 0))
          : 0;

      return {
        date: d.date,
        aggregate: agg,
        human_experts: humanVal,
        ai_models: dodVal,
        markets: mfVal,
        forecasters: metaVal,
      };
    });
  }

  function computeHorizonSeries(currentData, state) {
    const snap = computeSnapshot(currentData, state);
    const defaultPct = (currentData.headline && currentData.headline.central_pct) || 18.1;
    const multiplier = defaultPct > 0 ? snap.aggregatePct / defaultPct : 1;

    return (currentData.horizons || []).map((h) => ({
      ...h,
      adjusted_risk_pct: round1(Math.min(99.9, Math.max(0, h.baseline_risk_pct * multiplier))),
    }));
  }

  global.PdoomModel = {
    DOOM_SCENARIO_IDS,
    HUMAN_LENS_IDS,
    PILLAR_WEIGHTS,
    median,
    round1,
    plainOdds,
    createDefaultState,
    encodeStateQuery,
    applyQueryToState,
    restoreState,
    persistState,
    clearPersistedState,
    detectPreset,
    computeSnapshot,
    computeHistorySeries,
    computeHorizonSeries,
  };
})(window);
