import { useState, useCallback } from "react";
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, RadarChart, Radar,
  PolarGrid, PolarAngleAxis, ReferenceLine, Area, AreaChart,
} from "recharts";

// ─── Mock API (replace BASE_URL with your FastAPI server) ───────────────────
const BASE_URL = "http://localhost:8000";

async function apiPost(path, body) {
  try {
    const res = await fetch(`${BASE_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return await res.json();
  } catch {
    // Demo mode — generate mock data
    return generateMockResult(body);
  }
}

function generateMockResult(req) {
  const stratRisk = {
    flat: 0.02, martingale: 0.35, labouchere: 0.18,
    "1-3-2-4": 0.08, fibonacci: 0.22,
  };
  const risk = stratRisk[req.strategy] ?? 0.15;
  const bankroll = req.bankroll;
  const ev = -0.012 - risk * 0.03;
  const history = Array.from({ length: 50 }, (_, i) => {
    const noise = (Math.random() - 0.52) * bankroll * 0.08;
    return Math.max(0, bankroll + ev * i * req.n_hands / 50 * 10 + noise);
  });
  return {
    strategy: req.strategy,
    bankroll: req.bankroll,
    n_simulations: req.n_simulations,
    n_hands: req.n_hands,
    ruin_probability: Math.min(95, risk * 100 + Math.random() * 5),
    max_drawdown: bankroll * (0.3 + risk * 0.5),
    avg_final_bankroll: bankroll * (1 + ev * req.n_hands),
    expected_value_per_hand: ev,
    sharpe_ratio: (-0.3 - risk * 0.8).toFixed(3),
    best_case_bankroll: bankroll * (1.4 - risk * 0.3),
    worst_case_bankroll: Math.max(0, bankroll * (0.1 - risk * 0.05)),
    cached: false,
    execution_time_ms: 180 + Math.random() * 120,
    bankroll_history_sample: history,
  };
}

async function apiCompare(params) {
  try {
    const url = `${BASE_URL}/compare?bankroll=${params.bankroll}&bet_unit=${params.bet_unit}&n_hands=${params.n_hands}&n_simulations=${params.n_simulations}`;
    const res = await fetch(url);
    return await res.json();
  } catch {
    const strats = ["flat", "martingale", "labouchere", "1-3-2-4", "fibonacci"];
    const comparison = {};
    strats.forEach((s) => {
      const r = generateMockResult({ ...params, strategy: s });
      comparison[s] = {
        ruin_probability: r.ruin_probability,
        max_drawdown: r.max_drawdown,
        avg_final_bankroll: r.avg_final_bankroll,
        sharpe_ratio: r.sharpe_ratio,
      };
    });
    return { comparison, conditions: params };
  }
}

// ─── Helpers ────────────────────────────────────────────────────────────────
const STRATEGY_META = {
  flat: { label: "Flat Betting", color: "#22d3ee", risk: 1 },
  martingale: { label: "Martingale", color: "#f87171", risk: 5 },
  labouchere: { label: "Labouchere", color: "#fb923c", risk: 4 },
  "1-3-2-4": { label: "1-3-2-4", color: "#a78bfa", risk: 3 },
  fibonacci: { label: "Fibonacci", color: "#34d399", risk: 4 },
};

function RiskBadge({ value }) {
  const color =
    value < 10 ? "#22d3ee" : value < 30 ? "#facc15" : value < 60 ? "#fb923c" : "#f87171";
  return (
    <span
      style={{
        background: color + "22", color, border: `1px solid ${color}44`,
        borderRadius: 6, padding: "2px 10px", fontSize: 13, fontWeight: 700,
        fontFamily: "monospace",
      }}
    >
      {value?.toFixed(1)}%
    </span>
  );
}

function MetricCard({ label, value, sub, accent = "#22d3ee" }) {
  return (
    <div style={{
      background: "#0f172a", border: `1px solid ${accent}33`,
      borderRadius: 12, padding: "18px 22px", minWidth: 140,
    }}>
      <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase", letterSpacing: 1 }}>{label}</div>
      <div style={{ color: accent, fontSize: 26, fontWeight: 800, fontFamily: "monospace", marginTop: 4 }}>{value}</div>
      {sub && <div style={{ color: "#475569", fontSize: 12, marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

// ─── Main App ────────────────────────────────────────────────────────────────
export default function App() {
  const [tab, setTab] = useState("simulate");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [compareData, setCompareData] = useState(null);
  const [form, setForm] = useState({
    strategy: "martingale",
    bankroll: 5000,
    bet_unit: 25,
    n_hands: 300,
    n_simulations: 1000,
    table_limit: 10000,
  });

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const runSimulation = useCallback(async () => {
    setLoading(true);
    const data = await apiPost("/simulate", form);
    setResult(data);
    setLoading(false);
  }, [form]);

  const runCompare = useCallback(async () => {
    setLoading(true);
    const data = await apiCompare({
      bankroll: form.bankroll,
      bet_unit: form.bet_unit,
      n_hands: form.n_hands,
      n_simulations: 500,
    });
    setCompareData(data);
    setLoading(false);
  }, [form]);

  const historyData = result?.bankroll_history_sample?.map((v, i) => ({
    hand: i * Math.ceil(form.n_hands / 50),
    bankroll: Math.round(v),
  })) || [];

  const compareChartData = compareData
    ? Object.entries(compareData.comparison).map(([k, v]) => ({
        name: STRATEGY_META[k]?.label || k,
        ruin: +v.ruin_probability?.toFixed(1),
        drawdown: +v.max_drawdown?.toFixed(0),
        sharpe: +v.sharpe_ratio,
        final: +v.avg_final_bankroll?.toFixed(0),
      }))
    : [];

  const inputStyle = {
    background: "#0f172a", border: "1px solid #1e3a5f",
    borderRadius: 8, padding: "10px 14px", color: "#e2e8f0",
    fontSize: 14, width: "100%", outline: "none",
  };
  const labelStyle = { color: "#64748b", fontSize: 12, marginBottom: 6, display: "block" };

  return (
    <div style={{ background: "#020817", minHeight: "100vh", color: "#e2e8f0", fontFamily: "'DM Mono', 'Courier New', monospace" }}>
      {/* Header */}
      <div style={{ borderBottom: "1px solid #1e293b", padding: "20px 40px", display: "flex", alignItems: "center", gap: 20 }}>
        <div style={{ fontSize: 22, fontWeight: 800, color: "#22d3ee", letterSpacing: -1 }}>
          🃏 BACCARAT RISK ENGINE
        </div>
        <div style={{ fontSize: 11, color: "#475569", marginTop: 4 }}>
          Monte Carlo · Vectorized NumPy · FastAPI
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {["simulate", "compare", "api"].map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{
                background: tab === t ? "#0ea5e9" : "transparent",
                border: "1px solid " + (tab === t ? "#0ea5e9" : "#1e3a5f"),
                borderRadius: 8, padding: "8px 18px", color: tab === t ? "#fff" : "#64748b",
                cursor: "pointer", fontSize: 13, fontFamily: "inherit", fontWeight: 600,
              }}
            >
              {t.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      <div style={{ maxWidth: 1200, margin: "0 auto", padding: "32px 24px" }}>

        {/* ── SIMULATE TAB ── */}
        {tab === "simulate" && (
          <div style={{ display: "grid", gridTemplateColumns: "340px 1fr", gap: 24 }}>
            {/* Controls */}
            <div style={{ background: "#0a1628", border: "1px solid #1e293b", borderRadius: 16, padding: 28 }}>
              <div style={{ fontSize: 16, fontWeight: 700, color: "#94a3b8", marginBottom: 24, textTransform: "uppercase", letterSpacing: 2 }}>
                Configuration
              </div>

              <div style={{ marginBottom: 20 }}>
                <label style={labelStyle}>STRATEGY</label>
                <select value={form.strategy} onChange={(e) => set("strategy", e.target.value)} style={inputStyle}>
                  {Object.entries(STRATEGY_META).map(([k, v]) => (
                    <option key={k} value={k}>{v.label}</option>
                  ))}
                </select>
              </div>

              {[
                ["STARTING BANKROLL ($)", "bankroll", 100, 1000000, 500],
                ["BET UNIT ($)", "bet_unit", 1, 5000, 5],
                ["HANDS PER SESSION", "n_hands", 10, 2000, 10],
                ["SIMULATIONS (Monte Carlo)", "n_simulations", 100, 100000, 100],
                ["TABLE LIMIT ($)", "table_limit", 50, 100000, 100],
              ].map(([label, key, min, max, step]) => (
                <div key={key} style={{ marginBottom: 20 }}>
                  <label style={labelStyle}>{label}</label>
                  <input
                    type="number" min={min} max={max} step={step}
                    value={form[key]}
                    onChange={(e) => set(key, +e.target.value)}
                    style={inputStyle}
                  />
                </div>
              ))}

              <button
                onClick={runSimulation}
                disabled={loading}
                style={{
                  background: loading ? "#1e3a5f" : "linear-gradient(135deg, #0ea5e9, #6366f1)",
                  border: "none", borderRadius: 10, padding: "14px 28px",
                  color: "#fff", fontSize: 15, fontWeight: 700, cursor: loading ? "wait" : "pointer",
                  width: "100%", fontFamily: "inherit",
                }}
              >
                {loading ? "⏳ SIMULATING..." : "▶ RUN MONTE CARLO"}
              </button>
            </div>

            {/* Results */}
            <div>
              {!result && (
                <div style={{
                  height: 400, display: "flex", alignItems: "center",
                  justifyContent: "center", color: "#1e3a5f", fontSize: 18,
                  border: "2px dashed #1e293b", borderRadius: 16,
                }}>
                  Configure parameters and run simulation →
                </div>
              )}

              {result && (
                <>
                  {/* Metrics row */}
                  <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 24 }}>
                    <MetricCard
                      label="Ruin Probability"
                      value={<RiskBadge value={result.ruin_probability} />}
                      sub={`${result.n_simulations.toLocaleString()} simulations`}
                      accent="#f87171"
                    />
                    <MetricCard
                      label="Max Drawdown"
                      value={`$${result.max_drawdown?.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
                      sub={`${((result.max_drawdown / result.bankroll) * 100).toFixed(1)}% of bankroll`}
                      accent="#fb923c"
                    />
                    <MetricCard
                      label="Avg Final Bankroll"
                      value={`$${result.avg_final_bankroll?.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
                      sub={`EV: $${result.expected_value_per_hand?.toFixed(3)}/hand`}
                      accent="#22d3ee"
                    />
                    <MetricCard
                      label="Sharpe Ratio"
                      value={result.sharpe_ratio}
                      sub="risk-adjusted return"
                      accent="#a78bfa"
                    />
                    <MetricCard
                      label="Exec Time"
                      value={`${result.execution_time_ms}ms`}
                      sub={result.cached ? "⚡ cached" : "computed"}
                      accent="#34d399"
                    />
                  </div>

                  {/* Bankroll trajectory */}
                  <div style={{ background: "#0a1628", border: "1px solid #1e293b", borderRadius: 16, padding: 24, marginBottom: 20 }}>
                    <div style={{ fontSize: 13, color: "#64748b", marginBottom: 16, textTransform: "uppercase", letterSpacing: 1 }}>
                      Sample Bankroll Trajectory — {STRATEGY_META[result.strategy]?.label}
                    </div>
                    <ResponsiveContainer width="100%" height={220}>
                      <AreaChart data={historyData}>
                        <defs>
                          <linearGradient id="bankrollGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.3} />
                            <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="hand" stroke="#334155" tick={{ fill: "#475569", fontSize: 11 }} label={{ value: "Hand #", position: "insideBottom", fill: "#475569", fontSize: 11 }} />
                        <YAxis stroke="#334155" tick={{ fill: "#475569", fontSize: 11 }} tickFormatter={(v) => `$${(v / 1000).toFixed(1)}k`} />
                        <Tooltip
                          contentStyle={{ background: "#0f172a", border: "1px solid #1e3a5f", borderRadius: 8 }}
                          formatter={(v) => [`$${v.toLocaleString()}`, "Bankroll"]}
                        />
                        <ReferenceLine y={result.bankroll} stroke="#334155" strokeDasharray="6 3" label={{ value: "Start", fill: "#475569", fontSize: 10 }} />
                        <Area type="monotone" dataKey="bankroll" stroke="#22d3ee" strokeWidth={2} fill="url(#bankrollGrad)" dot={false} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>

                  {/* Best/Worst */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                    <div style={{ background: "#0a1628", border: "1px solid #22d3ee33", borderRadius: 12, padding: 18 }}>
                      <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase" }}>Best Case (Top Run)</div>
                      <div style={{ color: "#22d3ee", fontSize: 22, fontWeight: 700, marginTop: 6 }}>
                        ${result.best_case_bankroll?.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                      </div>
                    </div>
                    <div style={{ background: "#0a1628", border: "1px solid #f8717133", borderRadius: 12, padding: 18 }}>
                      <div style={{ color: "#64748b", fontSize: 11, textTransform: "uppercase" }}>Worst Case (Ruin)</div>
                      <div style={{ color: "#f87171", fontSize: 22, fontWeight: 700, marginTop: 6 }}>
                        ${result.worst_case_bankroll?.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* ── COMPARE TAB ── */}
        {tab === "compare" && (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 28 }}>
              <div style={{ color: "#94a3b8" }}>
                Compare all 5 strategies under identical conditions (bankroll: ${form.bankroll.toLocaleString()}, bet unit: ${form.bet_unit})
              </div>
              <button
                onClick={runCompare}
                disabled={loading}
                style={{
                  marginLeft: "auto",
                  background: "linear-gradient(135deg, #0ea5e9, #6366f1)",
                  border: "none", borderRadius: 8, padding: "10px 22px",
                  color: "#fff", fontSize: 13, fontWeight: 700, cursor: "pointer", fontFamily: "inherit",
                }}
              >
                {loading ? "⏳ Running..." : "▶ COMPARE ALL"}
              </button>
            </div>

            {compareData && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                {/* Ruin Probability Bar */}
                <div style={{ background: "#0a1628", border: "1px solid #1e293b", borderRadius: 16, padding: 24 }}>
                  <div style={{ fontSize: 12, color: "#64748b", textTransform: "uppercase", letterSpacing: 1, marginBottom: 16 }}>
                    Ruin Probability (%) — Lower is Better
                  </div>
                  <ResponsiveContainer width="100%" height={220}>
                    <BarChart data={compareChartData} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                      <XAxis type="number" stroke="#334155" tick={{ fill: "#475569", fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" stroke="#334155" tick={{ fill: "#94a3b8", fontSize: 11 }} width={90} />
                      <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #1e3a5f", borderRadius: 8 }} />
                      <Bar dataKey="ruin" fill="#f87171" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                {/* Max Drawdown */}
                <div style={{ background: "#0a1628", border: "1px solid #1e293b", borderRadius: 16, padding: 24 }}>
                  <div style={{ fontSize: 12, color: "#64748b", textTransform: "uppercase", letterSpacing: 1, marginBottom: 16 }}>
                    Average Max Drawdown ($) — Lower is Better
                  </div>
                  <ResponsiveContainer width="100%" height={220}>
                    <BarChart data={compareChartData} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                      <XAxis type="number" stroke="#334155" tick={{ fill: "#475569", fontSize: 11 }} tickFormatter={(v) => `$${(v / 1000).toFixed(1)}k`} />
                      <YAxis type="category" dataKey="name" stroke="#334155" tick={{ fill: "#94a3b8", fontSize: 11 }} width={90} />
                      <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #1e3a5f", borderRadius: 8 }} formatter={(v) => [`$${v.toLocaleString()}`, "Drawdown"]} />
                      <Bar dataKey="drawdown" fill="#fb923c" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                {/* Summary Table */}
                <div style={{ gridColumn: "1 / -1", background: "#0a1628", border: "1px solid #1e293b", borderRadius: 16, padding: 24 }}>
                  <div style={{ fontSize: 12, color: "#64748b", textTransform: "uppercase", letterSpacing: 1, marginBottom: 16 }}>
                    Strategy Comparison Matrix
                  </div>
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead>
                      <tr style={{ borderBottom: "1px solid #1e293b" }}>
                        {["Strategy", "Ruin Risk", "Max Drawdown", "Avg Final Bankroll", "Sharpe Ratio", "Verdict"].map((h) => (
                          <th key={h} style={{ padding: "10px 16px", textAlign: "left", color: "#64748b", fontSize: 11, textTransform: "uppercase" }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {compareChartData.map((row) => {
                        const verdict = row.ruin < 5 ? "✅ Safe" : row.ruin < 20 ? "⚠️ Moderate" : "💀 High Risk";
                        const verdictColor = row.ruin < 5 ? "#34d399" : row.ruin < 20 ? "#facc15" : "#f87171";
                        return (
                          <tr key={row.name} style={{ borderBottom: "1px solid #0f172a" }}>
                            <td style={{ padding: "12px 16px", color: "#e2e8f0", fontWeight: 600 }}>{row.name}</td>
                            <td style={{ padding: "12px 16px" }}><RiskBadge value={row.ruin} /></td>
                            <td style={{ padding: "12px 16px", color: "#fb923c", fontFamily: "monospace" }}>${row.drawdown?.toLocaleString()}</td>
                            <td style={{ padding: "12px 16px", color: "#22d3ee", fontFamily: "monospace" }}>${row.final?.toLocaleString()}</td>
                            <td style={{ padding: "12px 16px", color: "#a78bfa", fontFamily: "monospace" }}>{row.sharpe}</td>
                            <td style={{ padding: "12px 16px", color: verdictColor, fontWeight: 700 }}>{verdict}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {!compareData && (
              <div style={{
                height: 300, display: "flex", alignItems: "center",
                justifyContent: "center", color: "#1e3a5f", fontSize: 16,
                border: "2px dashed #1e293b", borderRadius: 16,
              }}>
                Click "COMPARE ALL" to run all 5 strategies simultaneously →
              </div>
            )}
          </div>
        )}

        {/* ── API DOCS TAB ── */}
        {tab === "api" && (
          <div style={{ maxWidth: 800 }}>
            <div style={{ fontSize: 20, fontWeight: 800, color: "#22d3ee", marginBottom: 24 }}>
              API Reference
            </div>
            {[
              {
                method: "POST", path: "/simulate", color: "#22d3ee",
                desc: "Run Monte Carlo simulation for a strategy",
                req: `{
  "strategy": "martingale",
  "bankroll": 5000,
  "bet_unit": 25,
  "n_hands": 300,
  "n_simulations": 10000,
  "table_limit": 10000
}`,
                res: `{
  "ruin_probability": 34.2,
  "max_drawdown": 2840,
  "avg_final_bankroll": 4320,
  "expected_value_per_hand": -0.018,
  "sharpe_ratio": -0.412,
  "execution_time_ms": 210,
  "cached": false
}`,
              },
              {
                method: "POST", path: "/stress-test/table-limits", color: "#fb923c",
                desc: "Black Swan analysis — test strategy across table limits",
                req: `{
  "strategy": "martingale",
  "bankroll": 5000,
  "bet_unit": 25
}`,
                res: `{
  "table_limit_analysis": [
    { "table_limit": 50, "ruin_probability": 78.4, "max_drawdown": 4900 },
    { "table_limit": 10000, "ruin_probability": 12.1, "max_drawdown": 1200 }
  ]
}`,
              },
              {
                method: "GET", path: "/compare", color: "#a78bfa",
                desc: "Compare all 5 strategies side-by-side",
                req: `GET /compare?bankroll=5000&bet_unit=25&n_hands=300`,
                res: `{
  "comparison": {
    "flat": { "ruin_probability": 0.2, "sharpe_ratio": -0.05 },
    "martingale": { "ruin_probability": 34.2, "sharpe_ratio": -0.41 }
  }
}`,
              },
              {
                method: "GET", path: "/benchmark", color: "#34d399",
                desc: "Compare for-loop vs NumPy vectorized performance",
                req: `GET /benchmark?n_hands=1000000`,
                res: `{
  "n_hands": 1000000,
  "for_loop_ms": 4200,
  "numpy_vectorized_ms": 380,
  "speedup_factor": 11.1
}`,
              },
            ].map((ep) => (
              <div key={ep.path} style={{ background: "#0a1628", border: `1px solid ${ep.color}33`, borderRadius: 16, padding: 24, marginBottom: 16 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 12 }}>
                  <span style={{ background: ep.color + "22", color: ep.color, border: `1px solid ${ep.color}44`, borderRadius: 6, padding: "3px 10px", fontSize: 12, fontWeight: 700 }}>
                    {ep.method}
                  </span>
                  <span style={{ color: "#e2e8f0", fontFamily: "monospace", fontSize: 15 }}>{ep.path}</span>
                </div>
                <div style={{ color: "#64748b", fontSize: 13, marginBottom: 16 }}>{ep.desc}</div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                  <div>
                    <div style={{ color: "#475569", fontSize: 11, textTransform: "uppercase", marginBottom: 8 }}>Request</div>
                    <pre style={{ background: "#020817", border: "1px solid #1e293b", borderRadius: 8, padding: 14, fontSize: 12, color: "#94a3b8", overflow: "auto", margin: 0 }}>
                      {ep.req}
                    </pre>
                  </div>
                  <div>
                    <div style={{ color: "#475569", fontSize: 11, textTransform: "uppercase", marginBottom: 8 }}>Response</div>
                    <pre style={{ background: "#020817", border: "1px solid #1e293b", borderRadius: 8, padding: 14, fontSize: 12, color: "#34d399", overflow: "auto", margin: 0 }}>
                      {ep.res}
                    </pre>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
