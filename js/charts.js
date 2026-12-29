/**
 * Chart.js controllers for live-reactive Historical Trend, Horizon Year Curve, and Group Comparison.
 */
(function (global) {
  "use strict";

  let historyChart = null;
  let horizonChart = null;
  let divergenceChart = null;
  let outcomesChart = null;
  let outcomesChartMode = null;

  const baseGridColor = "rgba(148, 163, 184, 0.14)";
  const baseTickColor = "#b0bdd6";

  function isNarrow() {
    return typeof global.innerWidth === "number" && global.innerWidth < 560;
  }

  function compactAxisLabel(text) {
    if (!isNarrow() || typeof text !== "string" || text.length <= 16) return text;
    const words = text.split(/\s+/);
    if (words.length <= 1) return text;
    const mid = Math.ceil(words.length / 2);
    return [words.slice(0, mid).join(" "), words.slice(mid).join(" ")];
  }

  function renderHistoryChart(canvas, series, state) {
    if (!canvas || typeof Chart === "undefined") return;
    const labels = series.map((d) => d.date);

    const datasets = [
      {
        label: state.includeNews ? "Active Aggregate (+News)" : "Active Aggregate",
        data: series.map((d) => d.aggregate),
        borderColor: "#ff5555",
        backgroundColor: "rgba(255, 85, 85, 0.12)",
        borderWidth: 3,
        fill: true,
        tension: 0.25,
        pointRadius: series.length <= 20 ? 3.5 : 1.8,
        pointHoverRadius: 6,
      },
    ];

    if (state.showSourceLines) {
      const compact = isNarrow();
      if (series.some((d) => d.human_experts != null)) {
        datasets.push({
          label: compact ? "Experts" : "Human Experts (p(doom) Tracker)",
          data: series.map((d) => d.human_experts),
          borderColor: "#a78bfa",
          borderWidth: 1.8,
          borderDash: [5, 4],
          tension: 0.2,
          pointRadius: 0,
        });
      }
      if (series.some((d) => d.ai_models != null)) {
        datasets.push({
          label: compact ? (state.includeNews ? "AI (+News)" : "AI Models") : (state.includeNews ? "AI Models (+News)" : "AI Models (Dial of Doom)"),
          data: series.map((d) => d.ai_models),
          borderColor: "#38bdf8",
          borderWidth: 1.8,
          borderDash: [4, 3],
          tension: 0.2,
          pointRadius: 0,
        });
      }
      if (series.some((d) => d.markets != null)) {
        datasets.push({
          label: compact ? "Markets" : "Markets (Manifold 2100)",
          data: series.map((d) => d.markets),
          borderColor: "#22c55e",
          borderWidth: 1.6,
          borderDash: [2, 3],
          tension: 0.15,
          pointRadius: 0,
        });
      }
      if (series.some((d) => d.forecasters != null)) {
        datasets.push({
          label: compact ? "Pros" : "Metaculus Pros",
          data: series.map((d) => d.forecasters),
          borderColor: "#f59e0b",
          borderWidth: 1.4,
          borderDash: [6, 4],
          tension: 0.1,
          pointRadius: 0,
        });
      }
    }

    if (historyChart) {
      historyChart.data.labels = labels;
      historyChart.data.datasets = datasets;
      historyChart.update("active");
      return;
    }

    historyChart = new Chart(canvas.getContext("2d"), {
      type: "line",
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: "#cbd5e1", boxWidth: 14, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: "#0f172a",
            borderColor: "#334155",
            borderWidth: 1,
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y == null ? "–" : ctx.parsed.y + "%"}`,
            },
          },
        },
        scales: {
          x: {
            ticks: { color: baseTickColor, maxTicksLimit: isNarrow() ? 5 : 8, font: { size: 11 } },
            grid: { color: baseGridColor },
          },
          y: {
            min: 0,
            suggestedMax: 40,
            ticks: {
              color: baseTickColor,
              callback: (v) => `${v}%`,
            },
            grid: { color: baseGridColor },
          },
        },
      },
    });
  }

  function renderHorizonChart(canvas, horizonSeries, state, onSelectYear) {
    if (!canvas || typeof Chart === "undefined") return;
    const labels = horizonSeries.map((h) => String(h.year));
    const adjusted = horizonSeries.map((h) => h.adjusted_risk_pct);
    const baseline = horizonSeries.map((h) => h.baseline_risk_pct);
    const pointRadii = horizonSeries.map((h) => (h.year === state.targetYear ? 8 : 4));
    const pointColors = horizonSeries.map((h) =>
      h.year === state.targetYear ? "#38bdf8" : "#ff5555"
    );

    const datasets = [
      {
        label: "Active Scenario Risk by Year",
        data: adjusted,
        borderColor: "#38bdf8",
        backgroundColor: "rgba(56, 189, 248, 0.14)",
        borderWidth: 3,
        fill: true,
        tension: 0.3,
        pointRadius: pointRadii,
        pointBackgroundColor: pointColors,
        pointBorderColor: "#080b11",
        pointBorderWidth: 2,
        pointHoverRadius: 9,
      },
      {
        label: "Default Baseline Curve",
        data: baseline,
        borderColor: "rgba(148, 163, 184, 0.45)",
        borderWidth: 1.5,
        borderDash: [4, 4],
        tension: 0.3,
        pointRadius: 0,
      },
    ];

    if (horizonChart) {
      horizonChart.data.labels = labels;
      horizonChart.data.datasets = datasets;
      horizonChart.update("active");
      return;
    }

    horizonChart = new Chart(canvas.getContext("2d"), {
      type: "line",
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        onClick: (_evt, elements) => {
          if (elements && elements.length > 0 && onSelectYear) {
            const idx = elements[0].index;
            if (horizonSeries[idx]) onSelectYear(horizonSeries[idx].year);
          }
        },
        plugins: {
          legend: {
            labels: { color: "#cbd5e1", boxWidth: 14, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: "#0f172a",
            borderColor: "#334155",
            borderWidth: 1,
            callbacks: {
              afterBody: (items) => {
                const idx = items[0] && items[0].dataIndex;
                const h = horizonSeries[idx];
                return h ? [`${h.countdown_label}: ${h.badge}`, "Click point to inspect year"] : [];
              },
            },
          },
        },
        scales: {
          x: {
            ticks: { color: baseTickColor, font: { weight: "600" } },
            grid: { color: baseGridColor },
          },
          y: {
            min: 0,
            suggestedMax: 35,
            ticks: {
              color: baseTickColor,
              callback: (v) => `${v}%`,
            },
            grid: { color: baseGridColor },
          },
        },
      },
    });
  }

  function renderDivergenceChart(canvas, currentData, state) {
    if (!canvas || typeof Chart === "undefined") return;
    const lenses = currentData.lenses || [];
    const labels = lenses.map((l) => compactAxisLabel(l.name));
    const values = lenses.map((l) => {
      if (!state.lenses[l.id]) return 0;
      if (l.id === "dialofdoom" && state.includeNews) {
        return (currentData.headline && currentData.headline.dialofdoom_with_news_pct) || l.value_pct;
      }
      return l.value_pct;
    });
    const colors = lenses.map((l) => {
      if (!state.lenses[l.id]) return "rgba(100, 116, 139, 0.25)";
      if (l.pillar === "human_experts") return "rgba(167, 139, 250, 0.85)";
      if (l.pillar === "ai_models") return "rgba(56, 189, 248, 0.85)";
      if (l.pillar === "markets") return "rgba(34, 197, 94, 0.85)";
      return "rgba(245, 158, 11, 0.85)";
    });

    if (divergenceChart) {
      divergenceChart.data.labels = labels;
      divergenceChart.data.datasets[0].data = values;
      divergenceChart.data.datasets[0].backgroundColor = colors;
      divergenceChart.update("active");
      return;
    }

    divergenceChart = new Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Cohort / Source Estimate %",
            data: values,
            backgroundColor: colors,
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.parsed.x}%`,
            },
          },
        },
        scales: {
          x: {
            min: 0,
            max: 100,
            ticks: { color: baseTickColor, callback: (v) => `${v}%` },
            grid: { color: baseGridColor },
          },
          y: {
            ticks: { color: "#e2e8f0", autoSkip: false, font: { size: 11 } },
            grid: { display: false },
          },
        },
      },
    });
  }

  function renderOutcomesChart(canvas, currentData, historyData, state) {
    if (!canvas || typeof Chart === "undefined") return;
    const mode = state.outcomesMode === "trend" ? "trend" : "models";

    const outcomeDefs = [
      { key: "extinction", label: "Extinction (>90% dead)", color: "#ef4444", isDoom: true },
      { key: "mass_casualties", label: "Mass Casualties (>10% dead)", color: "#f97316", isDoom: true },
      { key: "subjugation", label: "AI Subjugation", color: "#ec4899", isDoom: true },
      { key: "zookeeper", label: "Zookeeper / Disempowerment", color: "#eab308", isDoom: true },
      { key: "concentrated", label: "Concentrated Power", color: "#8b5cf6", isDoom: false },
      { key: "muddling", label: "Muddling Through", color: "#64748b", isDoom: false },
      { key: "abundance", label: "Shared Abundance", color: "#22c55e", isDoom: false },
      { key: "other", label: "Other", color: "#334155", isDoom: false },
    ];

    let labels = [];
    let datasets = [];

    if (mode === "trend") {
      const days = ((historyData && historyData.days) || []).filter(
        (d) => d.dialofdoom && d.dialofdoom.abundance != null
      );
      const sliced = state.rangeDays > 0 ? days.slice(-state.rangeDays) : days;
      labels = sliced.map((d) => d.date);
      datasets = outcomeDefs.map((od) => ({
        label: od.label,
        data: sliced.map((d) => (d.dialofdoom && d.dialofdoom[od.key]) || 0),
        backgroundColor:
          od.isDoom && !state.scenarios[od.key] ? "rgba(100, 116, 139, 0.22)" : od.color,
        borderColor: "#080b11",
        borderWidth: 0.5,
      }));
    } else {
      const models = currentData.dial_models || [];
      const medianMap = {};
      (currentData.scenarios || []).forEach((s) => {
        medianMap[s.id] = state.includeNews ? s.news_dod_pct : s.dod_pct;
      });
      (currentData.non_doom_outcomes || []).forEach((o) => {
        medianMap[o.id] = state.includeNews && o.news_dod_pct != null ? o.news_dod_pct : o.dod_pct;
      });

      const rows = [
        {
          name: state.includeNews ? "7-Model Median (+News)" : "7-Model Median",
          scenarios: medianMap,
        },
        ...models.map((m) => ({
          name: m.model.split("/").pop(),
          scenarios:
            state.includeNews && m.with_news_scenarios && Object.keys(m.with_news_scenarios).length
              ? m.with_news_scenarios
              : m.scenarios || {},
        })),
      ];

      labels = rows.map((r) => compactAxisLabel(r.name));
      datasets = outcomeDefs.map((od) => ({
        label: od.label,
        data: rows.map((r) => (r.scenarios && r.scenarios[od.key]) || 0),
        backgroundColor:
          od.isDoom && !state.scenarios[od.key] ? "rgba(100, 116, 139, 0.22)" : od.color,
        borderColor: "#080b11",
        borderWidth: 1,
      }));
    }

    if (outcomesChart && outcomesChartMode === mode) {
      outcomesChart.data.labels = labels;
      outcomesChart.data.datasets = datasets;
      outcomesChart.update("active");
      return;
    }

    if (outcomesChart) {
      outcomesChart.destroy();
      outcomesChart = null;
    }
    outcomesChartMode = mode;

    const isHorizontal = mode === "models";
    const xScale = isHorizontal
      ? {
          stacked: true,
          min: 0,
          max: 102,
          ticks: { color: baseTickColor, stepSize: 25, callback: (v) => (v <= 100 ? `${v}%` : "") },
          grid: { color: baseGridColor },
        }
      : {
          stacked: true,
          ticks: { color: baseTickColor, maxTicksLimit: isNarrow() ? 5 : 8 },
          grid: { color: baseGridColor },
        };
    const yScale = isHorizontal
      ? {
          stacked: true,
          ticks: { color: "#e2e8f0", autoSkip: false, font: { size: 11 } },
          grid: { display: false },
        }
      : {
          stacked: true,
          min: 0,
          max: 102,
          ticks: { color: baseTickColor, stepSize: 25, callback: (v) => (v <= 100 ? `${v}%` : "") },
          grid: { color: baseGridColor },
        };

    outcomesChart = new Chart(canvas.getContext("2d"), {
      type: "bar",
      data: { labels, datasets },
      options: {
        indexAxis: isHorizontal ? "y" : "x",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            labels: { color: "#cbd5e1", boxWidth: 12, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: "#0f172a",
            borderColor: "#334155",
            borderWidth: 1,
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${isHorizontal ? ctx.parsed.x : ctx.parsed.y}%`,
            },
          },
        },
        scales: {
          x: xScale,
          y: yScale,
        },
      },
    });
  }

  global.PdoomCharts = {
    renderHistoryChart,
    renderHorizonChart,
    renderDivergenceChart,
    renderOutcomesChart,
  };
})(window);
