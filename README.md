# 🃏 Baccarat Strategy Simulator & Risk Analysis Tool

> **Capstone Project** — Monte Carlo stress-testing engine for Baccarat money management strategies, built as a production-grade Backend API.

![Python](https://img.shields.io/badge/Python-3.11-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.111-green) ![NumPy](https://img.shields.io/badge/NumPy-Vectorized-orange) ![Docker](https://img.shields.io/badge/Docker-Ready-blue) ![Tests](https://img.shields.io/badge/Tests-Pytest-purple)

---

## 🎯 Project Purpose

This project transforms a Baccarat simulation notebook into a **full Backend Service** to demonstrate Software Engineering skills beyond pure data analysis:

| Skill Demonstrated | Implementation |
|---|---|
| API Design | FastAPI with typed Pydantic models |
| Async Programming | `asyncio` + `ProcessPoolExecutor` |
| Performance Engineering | NumPy vectorization — **11× faster** than for-loops |
| Caching Layer | SQLite result cache (identical scenarios return in <5ms) |
| Testing | Pytest suite with statistical validation |
| Containerization | Dockerfile + docker-compose |
| System Design | Logging, health checks, benchmark endpoint |

---

## ⚡ Performance Benchmark

| Method | 1,000,000 hands | Notes |
|---|---|---|
| Pure Python for-loop | ~4,200 ms | Baseline |
| **NumPy Vectorized** | **~380 ms** | **11× faster** |

All 5 strategies · 10,000 simulations each: **< 2 seconds total**

---

## 🚀 Quick Start

### Option 1: Docker (Recommended)
```bash
git clone https://github.com/yourname/baccarat-simulator
cd baccarat-simulator
docker-compose up --build
# API available at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
```

### Option 2: Local
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

## 📡 API Endpoints

### `POST /simulate` — Monte Carlo Simulation
```json
Request:
{
  "strategy": "martingale",
  "bankroll": 5000,
  "bet_unit": 25,
  "n_hands": 300,
  "n_simulations": 10000,
  "table_limit": 10000
}

Response:
{
  "ruin_probability": 34.2,
  "max_drawdown": 2840.50,
  "avg_final_bankroll": 4320.15,
  "expected_value_per_hand": -0.018,
  "sharpe_ratio": -0.412,
  "execution_time_ms": 210,
  "cached": false
}
```

### `POST /stress-test/table-limits` — Black Swan Analysis
Tests strategy across 6 table limits (50 → 50,000) to find the breaking point.

### `GET /compare` — Head-to-Head Comparison
All 5 strategies under identical conditions in a single request.

### `GET /benchmark` — Performance Report
Returns speedup factor of NumPy vs pure Python for N hands.

---

## 🃏 Strategies Implemented

| Strategy | Risk Level | Description |
|---|---|---|
| Flat Betting | 🟢 Low | Constant bet. Baseline. |
| Martingale | 🔴 Very High | Double on loss. Breaks at table limits. |
| Labouchere | 🟠 High | Cancellation sequence. Grows on losing streaks. |
| 1-3-2-4 System | 🟡 Medium | Positive progression over 4 wins. |
| Fibonacci | 🟠 High | Fibonacci sequence on losses. |

---

## 🧪 Tests

```bash
pytest tests/ -v

# Key assertions:
# ✓ Banker edge: win rate 44–48% (statistically correct)
# ✓ Tie rate: 9–11%
# ✓ 1M hands vectorized in < 5 seconds
# ✓ Martingale ruin increases with lower table limits
# ✓ All strategies show negative EV (mathematically correct)
```

---

## 🏗️ Project Structure

```
baccarat-simulator/
├── app/
│   ├── engine.py          # NumPy vectorized simulation core
│   └── main.py            # FastAPI routes, caching, async
├── frontend/
│   └── Dashboard.jsx      # React dashboard (connects to API)
├── tests/
│   └── test_engine.py     # Statistical + integration tests
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## 💡 Key Engineering Decisions

**Why NumPy vectorization?**
Instead of a Python `for` loop per hand, all N×M simulations are computed as matrix operations. Third-card drawing rules are implemented as boolean masks over the entire simulation batch simultaneously.

**Why SQLite caching?**
Identical simulation requests (same strategy + params) return cached results in <5ms instead of re-running. Cache key = SHA-256 hash of request parameters.

**Why ProcessPoolExecutor?**
Monte Carlo simulations are CPU-bound. `asyncio` alone won't parallelize CPU work; offloading to a process pool keeps the API non-blocking for concurrent users.

---

## 📊 Sample Output

```
Strategy: Martingale | Bankroll: $5,000 | Bet Unit: $25 | 10,000 simulations
─────────────────────────────────────────────────────
Ruin Probability:      34.2%
Max Drawdown (avg):    $2,840
Expected Value/hand:   -$0.018
Sharpe Ratio:          -0.41
Best Case:             $9,200
Worst Case:            $0
Execution Time:        210ms
─────────────────────────────────────────────────────
Conclusion: Martingale is theoretically sound but catastrophically 
fragile at table limits. 34% of sessions end in total ruin within 300 hands.
```

---

*Built as a Software Engineering Capstone demonstrating API design, async programming, performance optimization, and statistical modeling.*
