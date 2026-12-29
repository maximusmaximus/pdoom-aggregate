/**
 * Main interactive dashboard controller for P(doom) Aggregate (index.html & graphs.html).
 */
(function () {
  "use strict";

  let currentData = null;
  let historyData = null;
  let quotesData = null;
  let state = null;
  let quoteFilter = "highlights";
  let quoteQuery = "";
  let quoteLimit = 12;

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const s = String(url || "").trim();
    return s.startsWith("https://") || s.startsWith("http://") ? s : "#";
  }

  function openModal(title, bodyHtml) {
    const backdrop = document.getElementById("info-modal");
    if (!backdrop) return;
    document.getElementById("modal-title").textContent = title;
    document.getElementById("modal-body").innerHTML = bodyHtml;
    backdrop.hidden = false;
    document.body.style.overflow = "hidden";
    const closeBtn = document.getElementById("modal-close-btn");
    if (closeBtn) closeBtn.focus();
  }

  function closeModal() {
    const backdrop = document.getElementById("info-modal");
    if (!backdrop) return;
    backdrop.hidden = true;
    document.body.style.overflow = "";
  }

  function openMainMethodologyModal() {
    if (!currentData || !state) return;
    const snap = window.PdoomModel.computeSnapshot(currentData, state);
    const activeScenarioNames = (currentData.scenarios || [])
      .filter((s) => state.scenarios[s.id])
      .map((s) => `${s.name} (${s.dod_pct}%)`);

    const pillarRows = [
      ["Human Experts (35% weight)", snap.activePillars.human_experts, `Median of active p(doom) Tracker groups (${snap.rawHumanMed != null ? snap.rawHumanMed + "% raw" : "off"}, severity scale ${snap.humanFactor}%)`],
      ["Frontier AI Models (30% weight)", snap.activePillars.ai_models, `Dial of Doom 2050 (${state.includeNews ? "with latest news context" : "baseline"})`],
      ["Prediction Markets (20% weight)", snap.activePillars.markets, "Manifold live 2100 wipeout market (strict extinction)"],
      ["Structured Forecasters (15% weight)", snap.activePillars.forecasters, "Metaculus Pro Forecasters 2100 benchmark"],
    ]
      .map(
        ([name, val, note]) =>
          `<li><strong>${esc(name)}:</strong> ${val == null ? "<em>Toggled off</em>" : `<strong>${val}%</strong>`} — ${esc(note)}</li>`
      )
      .join("");

    const caveats = (currentData.methodology?.caveats || []).map((c) => `<li>${esc(c)}</li>`).join("");
    const licenses = (currentData.methodology?.licenses || []).map((l) => `<li>${esc(l)}</li>`).join("");

    openModal(
      "Assessment Details & Live Calculation",
      `
      <div class="formula-box">
        Active Aggregate = ${snap.aggregatePct}% (${esc(snap.plain)})<br>
        ${esc(currentData.methodology?.formula || "")}<br>
        Active Scenarios (${activeScenarioNames.length}/4): ${esc(activeScenarioNames.join(", ") || "None")}<br>
        Latest Weekly News Shock: ${state.includeNews ? "ON (+11 pts on AI Models)" : "OFF (Baseline)"}
      </div>
      <div class="modal-section">
        <h3>Live Pillar Breakdown (Current Toggles)</h3>
        <ul>${pillarRows}</ul>
      </div>
      <div class="modal-section">
        <h3>How Scenario Toggles Work</h3>
        <p>${esc(currentData.methodology?.ai_models_method || "")}</p>
        <p>${esc(currentData.methodology?.human_experts_method || "")}</p>
      </div>
      <div class="modal-section">
        <h3>Important Caveats</h3>
        <ul>${caveats}</ul>
      </div>
      <div class="modal-section">
        <h3>Open Data & Attribution</h3>
        <ul>${licenses}</ul>
        <p>Raw JSON snapshots in this repo: <a href="data/current.json" target="_blank">data/current.json</a> · <a href="data/history.json" target="_blank">data/history.json</a> · <a href="data/quotes.json" target="_blank">data/quotes.json</a></p>
      </div>
      `
    );
  }

  function openYearModal(year) {
    const horizon = window.PdoomModel
      .computeHorizonSeries(currentData, state)
      .find((h) => h.year === year);
    if (!horizon) return;
    const eventsHtml = (horizon.expected_events || []).map((e) => `<li>${esc(e)}</li>`).join("");
    const linksHtml = (horizon.sources || [])
      .map((s) => `<a class="source-tag" href="${safeUrl(s.url)}" target="_blank" rel="noopener">${esc(s.label)} ↗</a>`)
      .join(" ");
    openModal(
      `Year ${horizon.year} (${horizon.countdown_label}) — ${horizon.badge}`,
      `
      <div class="formula-box">
        Target Year: ${horizon.year} (${horizon.countdown_label})<br>
        Scenario-Adjusted Risk by ${horizon.year}: ${horizon.adjusted_risk_pct}% (Default baseline: ${horizon.baseline_risk_pct}%)
      </div>
      <div class="modal-section">
        <h3>What Is Expected by ${horizon.year}</h3>
        <p>${esc(horizon.headline)}</p>
        <ul>${eventsHtml}</ul>
      </div>
      <div class="modal-section">
        <h3>Direct Sources for This Horizon</h3>
        <div class="year-sources">${linksHtml}</div>
      </div>
      `
    );
  }

  function openItemModal(title, metaLines, description, url, extraUrl) {
    const links = [];
    if (url) links.push(`<a class="source-tag" href="${safeUrl(url)}" target="_blank" rel="noopener">Open Primary Source ↗</a>`);
    if (extraUrl && extraUrl !== url) links.push(`<a class="source-tag" href="${safeUrl(extraUrl)}" target="_blank" rel="noopener">Raw Data / Methodology ↗</a>`);
    openModal(
      title,
      `
      <div class="formula-box">${metaLines.map(esc).join("<br>")}</div>
      <div class="modal-section">
        <h3>Details</h3>
        <p>${esc(description)}</p>
      </div>
      ${links.length ? `<div class="modal-section"><h3>Links</h3><div class="year-sources">${links.join(" ")}</div></div>` : ""}
      `
    );
  }

  function renderHeroAndYear() {
    const snap = window.PdoomModel.computeSnapshot(currentData, state);
    const horizons = window.PdoomModel.computeHorizonSeries(currentData, state);
    const selectedHorizon = horizons.find((h) => h.year === state.targetYear) || horizons[1] || horizons[0];

    const topStatus = document.getElementById("top-status");
    if (topStatus) {
      const compactDate = String(currentData.updated || "").replace(/^\d{4}-/, "");
      topStatus.textContent = `${compactDate} · ${currentData.sources.length} live`;
    }

    const centralEl = document.getElementById("central-pct");
    if (centralEl) centralEl.textContent = `${snap.aggregatePct}%`;

    const plainEl = document.getElementById("central-plain");
    if (plainEl) plainEl.textContent = snap.plain;

    const modeBadge = document.getElementById("mode-badge");
    if (modeBadge) {
      const allScenOn = window.PdoomModel.DOOM_SCENARIO_IDS.every((id) => state.scenarios[id]);
      const allLensesOn = (currentData.lenses || []).every((l) => state.lenses[l.id]);
      if (state.includeNews) {
        modeBadge.textContent = "With Latest AI News Shock";
        modeBadge.className = "mode-badge news";
      } else if (!allScenOn && Object.values(state.scenarios).filter(Boolean).length === 1 && state.scenarios.extinction) {
        modeBadge.textContent = "Strict Extinction Only";
        modeBadge.className = "mode-badge";
      } else if (allScenOn && allLensesOn) {
        modeBadge.textContent = "Balanced Aggregate";
        modeBadge.className = "mode-badge";
      } else {
        modeBadge.textContent = "Custom Scenario Filter";
        modeBadge.className = "mode-badge";
      }
    }

    const asofEl = document.getElementById("asof-line");
    if (asofEl) {
      const activeCount = Object.values(state.lenses).filter(Boolean).length;
      const scenCount = Object.values(state.scenarios).filter(Boolean).length;
      asofEl.textContent = `Updated ${currentData.updated} · ${activeCount}/${currentData.lenses.length} cohorts · ${scenCount}/4 scenarios`;
    }

    const pillarEl = document.getElementById("pillar-strip");
    if (pillarEl) {
      const chips = [
        ["Human Experts", snap.activePillars.human_experts],
        ["AI Models (2050)", snap.activePillars.ai_models],
        ["Markets (2100)", snap.activePillars.markets],
        ["Pro Forecasters", snap.activePillars.forecasters],
      ];
      pillarEl.innerHTML = chips
        .map(
          ([label, val]) => `
          <div class="pillar-chip ${val == null ? "off" : ""}">
            <span class="p-label">${esc(label)}</span>
            <span class="p-val">${val == null ? "Off" : `${val}%`}</span>
          </div>`
        )
        .join("");
    }

    // Target Year Hero
    const yrNumEl = document.getElementById("year-number");
    if (yrNumEl && selectedHorizon) {
      yrNumEl.textContent = String(selectedHorizon.year);
      document.getElementById("year-countdown").textContent = selectedHorizon.countdown_label;
      const yrLbl = document.getElementById("year-risk-label");
      if (yrLbl) yrLbl.textContent = `P(doom) by ${selectedHorizon.year}`;
      document.getElementById("year-risk-val").textContent = `${selectedHorizon.adjusted_risk_pct}%`;
      document.getElementById("year-headline").textContent = selectedHorizon.headline;
      document.getElementById("year-events").innerHTML = (selectedHorizon.expected_events || [])
        .map((ev) => `<li>${esc(ev)}</li>`)
        .join("");
      document.getElementById("year-sources").innerHTML = (selectedHorizon.sources || [])
        .map(
          (s) =>
            `<a class="source-tag" href="${safeUrl(s.url)}" target="_blank" rel="noopener">${esc(s.label)} ↗</a>`
        )
        .join("");
    }

    const yrTabsEl = document.getElementById("year-tabs");
    if (yrTabsEl) {
      yrTabsEl.innerHTML = horizons
        .map(
          (h) => `
          <button type="button" class="year-tab ${h.year === state.targetYear ? "active" : ""}" data-year="${h.year}">
            ${h.year}
            <small>${h.years_from_now <= 1 ? "+1 yr" : `+${h.years_from_now} yrs`}</small>
          </button>`
        )
        .join("");
    }
  }

  function renderToggles() {
    const scenContainer = document.getElementById("scenario-toggles");
    if (scenContainer) {
      const scenPills = (currentData.scenarios || []).map((s) => {
        const on = !!state.scenarios[s.id];
        const val = state.includeNews ? s.news_dod_pct : s.dod_pct;
        return `
          <div class="toggle-pill ${on ? "active" : "inactive"}">
            <button type="button" class="toggle-main" data-toggle-scenario="${esc(s.id)}" aria-pressed="${on}">
              <span class="toggle-switch" aria-hidden="true"></span>
              <span class="toggle-text">
                <span class="toggle-name">${esc(s.name)}</span>
                <span class="toggle-meta">AI models: ${val}%</span>
              </span>
            </button>
            <button type="button" class="info-btn" data-info-scenario="${esc(s.id)}" title="Details about ${esc(s.name)}" aria-label="Details about ${esc(s.name)}">i</button>
          </div>`;
      });

      const newsOn = !!state.includeNews;
      scenPills.push(`
        <div class="toggle-pill ${newsOn ? "news-active" : "inactive"}">
          <button type="button" class="toggle-main" id="toggle-news-btn" aria-pressed="${newsOn}">
            <span class="toggle-switch" aria-hidden="true"></span>
            <span class="toggle-text">
              <span class="toggle-name">Include Latest AI News Shock</span>
              <span class="toggle-meta">+${currentData.headline.news_delta_pts} pts on AI models</span>
            </span>
          </button>
          <button type="button" class="info-btn" id="info-news-btn" title="Details about Latest News Context" aria-label="Details about Latest News Context">i</button>
        </div>`);

      scenContainer.innerHTML = scenPills.join("");
    }

    const lensContainer = document.getElementById("lens-toggles");
    if (lensContainer) {
      lensContainer.innerHTML = (currentData.lenses || [])
        .map((l) => {
          const on = !!state.lenses[l.id];
          const dispVal =
            l.id === "dialofdoom" && state.includeNews
              ? `${currentData.headline.dialofdoom_with_news_pct}% (w/ news)`
              : `${l.value_pct}%`;
          return `
            <div class="toggle-pill ${on ? "active" : "inactive"}">
              <button type="button" class="toggle-main" data-toggle-lens="${esc(l.id)}" aria-pressed="${on}">
                <span class="toggle-switch" aria-hidden="true"></span>
                <span class="toggle-text">
                  <span class="toggle-name">${esc(l.name)}</span>
                  <span class="toggle-meta">${esc(dispVal)} · ${esc(l.horizon)}</span>
                </span>
              </button>
              <button type="button" class="info-btn" data-info-lens="${esc(l.id)}" title="Details about ${esc(l.name)}" aria-label="Details about ${esc(l.name)}">i</button>
            </div>`;
        })
        .join("");
    }
  }

  function renderCharts() {
    const histSeries = window.PdoomModel.computeHistorySeries(currentData, historyData, state);
    const horizonSeries = window.PdoomModel.computeHorizonSeries(currentData, state);
    window.PdoomCharts.renderHistoryChart(document.getElementById("history-chart"), histSeries, state);
    window.PdoomCharts.renderHorizonChart(
      document.getElementById("horizon-chart"),
      horizonSeries,
      state,
      (yr) => {
        state.targetYear = yr;
        updateReactiveViews();
      }
    );
    window.PdoomCharts.renderDivergenceChart(document.getElementById("divergence-chart"), currentData, state);
    window.PdoomCharts.renderOutcomesChart(
      document.getElementById("outcomes-chart"),
      currentData,
      historyData,
      state
    );
  }

  function formatFlop(num) {
    if (!num) return "—";
    return Number(num).toExponential(1).replace("+", "") + " FLOP";
  }

  function renderContextSignals() {
    const ctx = currentData.context_indicators;
    if (!ctx) return;

    const computeCard = document.getElementById("compute-context-body");
    if (computeCard) {
      const run = ctx.largest_training_run || {};
      const releases = (ctx.recent_model_releases || [])
        .slice(0, 4)
        .map(
          (r) => `
          <div class="signal-item">
            <div>
              <div class="signal-item-title"><a href="${safeUrl(r.source_url)}" target="_blank" rel="noopener"><strong>${esc(r.title)}</strong> ↗</a></div>
              <div class="signal-meta">${esc(r.date)} · ${esc(r.org || r.data_source)}</div>
            </div>
          </div>`
        )
        .join("");

      computeCard.innerHTML = `
        <div class="compute-hero">
          <div class="kicker">Largest Known Training Run (Epoch AI)</div>
          <div class="compute-flop">${esc(formatFlop(run.training_compute))}</div>
          <div class="section-sub"><strong>${esc(run.name || "Frontier Run")}</strong> · ${esc(run.organization || "")} (${esc(run.publication_date || "")})</div>
        </div>
        <div class="signal-list">${releases}</div>
      `;
    }

    const benchCard = document.getElementById("benchmarks-context-body");
    if (benchCard) {
      benchCard.innerHTML = `<div class="signal-list">${(ctx.benchmarks || [])
        .slice(0, 4)
        .map(
          (b, idx) => `
          <div class="signal-item">
            <div>
              <div class="signal-item-title"><strong>${esc(b.topic)}</strong>: <span style="color:var(--accent);font-weight:700;">${esc(b.figure)}</span></div>
              <div class="signal-meta"><a href="${safeUrl(b.source_url)}" target="_blank" rel="noopener">${esc(b.source_title || "Report")} ↗</a></div>
            </div>
            <button type="button" class="info-btn" data-info-benchmark="${idx}" aria-label="Details for ${esc(b.topic)}">i</button>
          </div>`
        )
        .join("")}</div>`;
    }

    const incidentsCard = document.getElementById("incidents-context-body");
    if (incidentsCard) {
      const incidentItems = (ctx.recent_incidents || []).slice(0, 3).map(
        (sig) => `
        <div class="signal-item">
          <div>
            <div class="signal-item-title"><a href="${safeUrl(sig.report_url || sig.cite_url)}" target="_blank" rel="noopener"><strong>${esc(sig.title)}</strong> ↗</a></div>
            <div class="signal-meta">${esc(sig.date)} · AIID #${esc(sig.incident_id)} · ${esc((sig.developers || []).join(", "))}</div>
          </div>
        </div>`
      );
      const briefItems = (ctx.weekly_briefs || []).slice(0, 2).map(
        (br) => `
        <div class="signal-item">
          <div>
            <div class="signal-item-title"><a href="${safeUrl(br.url)}" target="_blank" rel="noopener"><strong>${esc(br.title)}</strong> ↗</a></div>
            <div class="signal-meta">${esc(br.date)} · p(doom) Tracker Weekly Brief</div>
          </div>
        </div>`
      );
      incidentsCard.innerHTML = `<div class="signal-list">${[...incidentItems, ...briefItems].join("")}</div>`;
    }
  }

  function renderTimelinesAndBreakdowns() {
    const msGrid = document.getElementById("milestones-grid");
    if (msGrid) {
      msGrid.innerHTML = (currentData.timelines || [])
        .map((m) => {
          const delta = m.median_year ? m.median_year - currentData.current_year : null;
          return `
          <div class="milestone-card">
            <div class="milestone-top">
              <div>
                <div class="kicker">${esc(m.category)}</div>
                <div class="milestone-year">${m.median_year || "—"}</div>
              </div>
              <button type="button" class="info-btn" data-info-milestone="${esc(m.id)}" aria-label="Details for ${esc(m.label)}">i</button>
            </div>
            <div class="milestone-label">${esc(m.label)}</div>
            <div class="milestone-band">${delta != null ? `In ~${delta} yrs · ` : ""}10–90%: ${m.p10_year || "?"}–${m.p90_year || "?"}</div>
            <div class="section-sub">${esc(m.description)}</div>
          </div>`;
        })
        .join("");
    }

    const modelsBox = document.getElementById("dial-models-list");
    if (modelsBox) {
      modelsBox.innerHTML = (currentData.dial_models || [])
        .map((m) => {
          const val = state.includeNews && m.with_news_pct != null ? m.with_news_pct : m.doomsday_pct;
          return `
          <div class="bar-row">
            <span class="bar-name" title="${esc(m.model)}">${esc(m.model.split("/").pop())}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, val || 0)}%"></div></div>
            <strong class="bar-pct">${val}%</strong>
          </div>`;
        })
        .join("");
    }

    const pathsBox = document.getElementById("manifold-pathways-list");
    if (pathsBox) {
      const items = (currentData.manifold_pathways || []).filter(
        (a) => !a.text.toLowerCase().includes("not cause")
      );
      pathsBox.innerHTML = items
        .slice(0, 7)
        .map(
          (a) => `
          <div class="bar-row">
            <span class="bar-name" title="${esc(a.text)}">${esc(a.text.replace(/^Will cause extinction,\s*/i, ""))}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, (a.probability_pct || 0) * 4)}%"></div></div>
            <strong class="bar-pct">${a.probability_pct}%</strong>
          </div>`
        )
        .join("");
    }
  }

  function renderQuotes() {
    const grid = document.getElementById("quotes-grid");
    if (!grid || !quotesData) return;

    const allQuotes = quotesData.quotes || [];
    let filtered;
    if (quoteFilter === "highlights" && !quoteQuery) {
      const humans = allQuotes.filter((q) => q.kind === "human").slice(0, 6);
      const models = allQuotes.filter((q) => q.kind === "ai_model").slice(0, 3);
      const signals = allQuotes.filter((q) => q.kind === "signal").slice(0, 3);
      filtered = [...humans, ...models, ...signals];
    } else {
      filtered = allQuotes.filter((q) => {
        if (quoteFilter === "human" && q.kind !== "human") return false;
        if (quoteFilter === "ai_model" && q.kind !== "ai_model") return false;
        if (quoteFilter === "signal" && q.kind !== "signal") return false;
        if (quoteFilter === "safety" && q.category !== "ai-safety-researchers") return false;
        if (quoteFilter === "leaders" && q.category !== "ai-industry-leaders" && q.category !== "government-and-policy") return false;
        if (quoteQuery) {
          const hay = `${q.author} ${q.role} ${q.org} ${q.quote} ${q.category_label}`.toLowerCase();
          if (!hay.includes(quoteQuery)) return false;
        }
        return true;
      });
    }

    const visible = filtered.slice(0, quoteLimit);
    grid.innerHTML = visible
      .map(
        (q) => `
      <article class="quote-card">
        <div>
          <div class="quote-head">
            <div>
              <div class="kicker" style="margin-bottom:3px;">${esc(q.category_label)}</div>
              <div class="quote-author">${esc(q.author)}</div>
              ${q.role || q.org ? `<div class="quote-role">${esc(q.role || "")}${q.role && q.org ? " · " : ""}${esc(q.org || "")}</div>` : ""}
            </div>
            <span class="quote-est ${esc(q.kind)}">${esc(q.estimate || q.category_label)}</span>
          </div>
          <p class="quote-body">“${esc(q.quote)}”</p>
          ${q.note ? `<p class="quote-note">${esc(q.note)}</p>` : ""}
        </div>
        <div class="quote-foot">
          <span>${esc(q.date || "Dated")} · ${esc(q.horizon)}</span>
          <a href="${safeUrl(q.source_url)}" target="_blank" rel="noopener">${esc(q.source_title || "Source")} ↗</a>
        </div>
      </article>`
      )
      .join("");

    const countEl = document.getElementById("quotes-count");
    if (countEl) {
      countEl.textContent = `Showing ${visible.length} of ${filtered.length} sourced quotes & signals`;
    }
    const moreBtn = document.getElementById("quotes-more-btn");
    if (moreBtn) {
      moreBtn.hidden = visible.length >= filtered.length;
    }
  }

  function renderSources() {
    const grid = document.getElementById("sources-grid");
    if (!grid) return;
    grid.innerHTML = (currentData.sources || [])
      .map(
        (s) => `
      <article class="source-card">
        <div>
          <div class="card-kicker-row">
            <span class="kicker">${esc(s.category)}</span>
            <span class="status-pill">${esc(s.status)} · ${esc(s.last_updated)}</span>
          </div>
          <h3 class="source-title">${esc(s.name)}</h3>
          <div class="source-value">${esc(s.value_display)}</div>
          <p class="section-sub">${esc(s.description)}</p>
          <div class="source-meta-list">
            <div><span>Rating</span><strong>${esc(s.rating)}</strong></div>
            <div><span>Horizon</span><strong>${esc(s.horizon)}</strong></div>
          </div>
        </div>
        <div class="source-links">
          <a class="source-tag" href="${safeUrl(s.url)}" target="_blank" rel="noopener">Website ↗</a>
          <a class="source-tag" href="${safeUrl(s.data_url)}" target="_blank" rel="noopener">Live API / Data ↗</a>
          <a class="source-tag" href="${safeUrl(s.methodology_url)}" target="_blank" rel="noopener">Methodology ↗</a>
        </div>
      </article>`
      )
      .join("");
  }

  function syncNavigationAndControls() {
    const preset = window.PdoomModel.detectPreset(state, currentData);
    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.classList.toggle("active", preset != null && btn.dataset.preset === preset);
    });
    document.querySelectorAll("[data-range]").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.range) === state.rangeDays);
    });
    document.querySelectorAll("[data-outcomes-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.outcomesMode === state.outcomesMode);
    });
    const sourceLinesChk = document.getElementById("show-source-lines");
    if (sourceLinesChk) sourceLinesChk.checked = !!state.showSourceLines;

    const q = window.PdoomModel.encodeStateQuery(state, currentData);
    document.querySelectorAll('a[href^="index.html"], a[href^="graphs.html"]').forEach((link) => {
      const base = link.getAttribute("href").split("?")[0].split("#")[0];
      link.setAttribute("href", q ? `${base}?${q}` : base);
    });
  }

  function updateReactiveViews(shouldPersist = true) {
    if (shouldPersist) {
      window.PdoomModel.persistState(state, currentData);
    }
    syncNavigationAndControls();
    renderHeroAndYear();
    renderToggles();
    renderTimelinesAndBreakdowns();
    renderCharts();
  }

  function applyPreset(presetName) {
    const allLenses = {};
    (currentData.lenses || []).forEach((l) => {
      allLenses[l.id] = true;
    });
    const allScen = { extinction: true, mass_casualties: true, subjugation: true, zookeeper: true };

    if (presetName === "default") {
      state.lenses = allLenses;
      state.scenarios = allScen;
      state.includeNews = false;
    } else if (presetName === "extinction") {
      state.lenses = allLenses;
      state.scenarios = { extinction: true, mass_casualties: false, subjugation: false, zookeeper: false };
      state.includeNews = false;
    } else if (presetName === "news") {
      state.lenses = allLenses;
      state.scenarios = allScen;
      state.includeNews = true;
    } else if (presetName === "safety") {
      state.lenses = {
        pdoom_safety: true,
        pdoom_policy: false,
        pdoom_industry: false,
        pdoom_researchers: false,
        pdoom_public: false,
        dialofdoom: false,
        manifold: false,
        metaculus: false,
      };
      state.scenarios = allScen;
      state.includeNews = false;
    } else if (presetName === "markets") {
      state.lenses = {
        pdoom_safety: false,
        pdoom_policy: false,
        pdoom_industry: false,
        pdoom_researchers: false,
        pdoom_public: false,
        dialofdoom: false,
        manifold: true,
        metaculus: true,
      };
      state.scenarios = { extinction: true, mass_casualties: false, subjugation: false, zookeeper: false };
      state.includeNews = false;
    }
    updateReactiveViews();
  }

  function bindEvents() {
    document.addEventListener("click", (e) => {
      const yrBtn = e.target.closest("[data-year]");
      if (yrBtn) {
        state.targetYear = Number(yrBtn.dataset.year);
        updateReactiveViews();
        return;
      }

      const scenBtn = e.target.closest("[data-toggle-scenario]");
      if (scenBtn) {
        const id = scenBtn.dataset.toggleScenario;
        state.scenarios[id] = !state.scenarios[id];
        updateReactiveViews();
        return;
      }

      const lensBtn = e.target.closest("[data-toggle-lens]");
      if (lensBtn) {
        const id = lensBtn.dataset.toggleLens;
        state.lenses[id] = !state.lenses[id];
        updateReactiveViews();
        return;
      }

      if (e.target.closest("#toggle-news-btn")) {
        state.includeNews = !state.includeNews;
        updateReactiveViews();
        return;
      }

      const presetBtn = e.target.closest("[data-preset]");
      if (presetBtn) {
        applyPreset(presetBtn.dataset.preset);
        return;
      }

      const rangeBtn = e.target.closest("[data-range]");
      if (rangeBtn) {
        state.rangeDays = Number(rangeBtn.dataset.range);
        window.PdoomModel.persistState(state, currentData);
        syncNavigationAndControls();
        renderCharts();
        return;
      }

      const outModeBtn = e.target.closest("[data-outcomes-mode]");
      if (outModeBtn) {
        state.outcomesMode = outModeBtn.dataset.outcomesMode === "trend" ? "trend" : "models";
        window.PdoomModel.persistState(state, currentData);
        syncNavigationAndControls();
        renderCharts();
        return;
      }

      const infoBench = e.target.closest("[data-info-benchmark]");
      if (infoBench) {
        const b = (currentData.context_indicators?.benchmarks || [])[Number(infoBench.dataset.infoBenchmark)];
        if (b) {
          openItemModal(
            b.topic,
            [
              `Reported Figure: ${b.figure}`,
              `Source: ${b.source_title || "Benchmark Report"}`,
            ],
            `${b.quote ? `"${b.quote}" — ` : ""}${b.note || ""}`,
            b.source_url,
            "https://pdoomstatus.com/"
          );
        }
        return;
      }

      if (e.target.closest("#open-main-info") || e.target.closest("#nav-info-btn") || e.target.closest("[data-open-main-info]")) {
        openMainMethodologyModal();
        return;
      }

      if (e.target.closest("#open-year-info")) {
        openYearModal(state.targetYear);
        return;
      }

      if (e.target.closest("#info-news-btn")) {
        openItemModal(
          "Latest Weekly AI News Context",
          [
            `Baseline AI Model Median (2050): ${currentData.headline.dialofdoom_pct}%`,
            `With-News AI Model Median (2050): ${currentData.headline.dialofdoom_with_news_pct}% (+${currentData.headline.news_delta_pts} pts)`,
          ],
          "Every week, Dial of Doom feeds the 7 frontier AI models a curated factual summary of the past 90 days of major AI capability releases, safety benchmarks, and incidents before asking the exact same 2050 Doomsday prompt.",
          "https://dialofdoom.com/with-news/",
          "https://dialofdoom.com/data/"
        );
        return;
      }

      const infoScen = e.target.closest("[data-info-scenario]");
      if (infoScen) {
        const s = (currentData.scenarios || []).find((x) => x.id === infoScen.dataset.infoScenario);
        if (s) {
          openItemModal(
            s.name,
            [
              `Baseline AI Model Share: ${s.dod_pct}%`,
              `With Latest News Share: ${s.news_dod_pct}%`,
              `Toggle Status: ${state.scenarios[s.id] ? "Included" : "Excluded"}`,
            ],
            s.description,
            s.source_url,
            "https://dialofdoom.com/data/"
          );
        }
        return;
      }

      const infoLens = e.target.closest("[data-info-lens]");
      if (infoLens) {
        const l = (currentData.lenses || []).find((x) => x.id === infoLens.dataset.infoLens);
        if (l) {
          openItemModal(
            l.name,
            [
              `Current Value: ${l.value_pct}%`,
              `Time Horizon: ${l.horizon}`,
              `Sample / Coverage: ${l.detail}`,
            ],
            l.description,
            l.url,
            null
          );
        }
        return;
      }

      const infoMs = e.target.closest("[data-info-milestone]");
      if (infoMs) {
        const m = (currentData.timelines || []).find((x) => x.id === infoMs.dataset.infoMilestone);
        if (m) {
          const perModel = (m.models || [])
            .map((mm) => `${mm.model.split("/").pop()}: ${mm.median_year || "N/A"} (${mm.p10_year || "?"}–${mm.p90_year || "?"})`)
            .join(" | ");
          openItemModal(
            `${m.label} — Median Year ${m.median_year}`,
            [
              `Median Forecast Year: ${m.median_year} (10–90% range: ${m.p10_year}–${m.p90_year})`,
              `Per Model: ${perModel}`,
            ],
            m.description,
            "https://dialofdoom.com/timelines/",
            "https://dialofdoom.com/data/timelines.csv"
          );
        }
        return;
      }

      if (e.target.closest("#reset-toggles-btn")) {
        state = window.PdoomModel.createDefaultState(currentData);
        window.PdoomModel.clearPersistedState();
        updateReactiveViews(false);
        return;
      }

      if (e.target.closest("#copy-validation-btn")) {
        const snap = window.PdoomModel.computeSnapshot(currentData, state);
        const links = (currentData.sources || []).map((s) => `- ${s.name}: ${s.url}`).join("\n");
        const text = `P(doom) Aggregate (${currentData.updated}): ${snap.aggregatePct}% (${snap.plain})\nURL: ${window.location.href}\nSources:\n${links}`;
        navigator.clipboard.writeText(text).then(() => {
          const btn = document.getElementById("copy-validation-btn");
          if (btn) {
            const orig = btn.textContent;
            btn.textContent = "Copied validation & sources!";
            setTimeout(() => {
              btn.textContent = orig;
            }, 1800);
          }
        });
        return;
      }

      const qFilterBtn = e.target.closest("[data-quote-filter]");
      if (qFilterBtn) {
        quoteFilter = qFilterBtn.dataset.quoteFilter;
        quoteLimit = 12;
        document.querySelectorAll("[data-quote-filter]").forEach((b) => b.classList.toggle("active", b === qFilterBtn));
        renderQuotes();
        return;
      }

      if (e.target.closest("#quotes-more-btn")) {
        quoteLimit += 12;
        renderQuotes();
        return;
      }

      if (e.target.closest("#modal-close-btn") || e.target.id === "info-modal") {
        closeModal();
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModal();
    });

    const sourceLinesChk = document.getElementById("show-source-lines");
    if (sourceLinesChk) {
      sourceLinesChk.addEventListener("change", (e) => {
        state.showSourceLines = !!e.target.checked;
        window.PdoomModel.persistState(state, currentData);
        syncNavigationAndControls();
        renderCharts();
      });
    }

    const qSearch = document.getElementById("quote-search");
    if (qSearch) {
      qSearch.addEventListener("input", (e) => {
        quoteQuery = e.target.value.trim().toLowerCase();
        quoteLimit = 12;
        renderQuotes();
      });
    }
  }

  async function init() {
    try {
      const [curRes, histRes, quotesRes] = await Promise.all([
        fetch("data/current.json", { cache: "no-store" }),
        fetch("data/history.json", { cache: "no-store" }),
        fetch("data/quotes.json", { cache: "no-store" }),
      ]);
      currentData = await curRes.json();
      historyData = await histRes.json();
      quotesData = await quotesRes.json();
      state = window.PdoomModel.restoreState(currentData);

      bindEvents();
      updateReactiveViews(false);
      renderContextSignals();
      renderQuotes();
      renderSources();
    } catch (err) {
      console.error("Failed to load P(doom) Aggregate data:", err);
      const asofEl = document.getElementById("asof-line");
      if (asofEl) asofEl.textContent = "Error loading data JSON files.";
    }
  }

  init();
})();
