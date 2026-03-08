"""
Baccarat Strategy Simulator — FastAPI Backend
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import Optional, List
import hashlib, json, sqlite3, os, asyncio, time
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from app.engine import (
    run_monte_carlo, stress_test_table_limits,
    simulate_hands, STRATEGIES, SimResult
)

# ---------------------------------------------------------------------------
# App init
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Baccarat Strategy Simulator API",
    description="""
## 🃏 Baccarat Money Management — Stress Test API

Simulate **millions of Baccarat hands** across multiple money-management strategies.

### Key Features
- **Monte Carlo Engine**: Up to 100,000 simulations per request
- **Vectorized NumPy Core**: 1M hands < 1 second
- **SQLite Caching**: Identical scenarios return instantly
- **Stress Testing**: Break strategies at table limits
- **5 Strategies**: Flat, Martingale, Labouchere, 1-3-2-4, Fibonacci
    """,
    version="1.0.0",
    contact={"name": "Capstone Project — Risk Analysis Tool"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

executor = ProcessPoolExecutor(max_workers=4)

# ---------------------------------------------------------------------------
# SQLite Cache
# ---------------------------------------------------------------------------

DB_PATH = os.getenv("DB_PATH", "simulation_cache.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS simulation_cache (
            cache_key TEXT PRIMARY KEY,
            result_json TEXT,
            created_at REAL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS simulation_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            strategy TEXT,
            bankroll REAL,
            n_simulations INTEGER,
            ruin_probability REAL,
            exec_time_ms REAL,
            created_at REAL
        )
    """)
    conn.commit()
    conn.close()

init_db()

def cache_get(key: str) -> Optional[dict]:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT result_json FROM simulation_cache WHERE cache_key = ?", (key,)
    ).fetchone()
    conn.close()
    return json.loads(row[0]) if row else None

def cache_set(key: str, data: dict):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT OR REPLACE INTO simulation_cache VALUES (?, ?, ?)",
        (key, json.dumps(data), time.time())
    )
    conn.commit()
    conn.close()

def log_simulation(strategy, bankroll, n_sims, ruin_prob, exec_ms):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO simulation_log (strategy,bankroll,n_simulations,ruin_probability,exec_time_ms,created_at) VALUES (?,?,?,?,?,?)",
        (strategy, bankroll, n_sims, ruin_prob, exec_ms, time.time())
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------------------------

class SimulationRequest(BaseModel):
    strategy: str = Field(
        "martingale",
        description="Strategy name: flat | martingale | labouchere | 1-3-2-4 | fibonacci"
    )
    bankroll: float = Field(5000, ge=100, le=1_000_000, description="Starting bankroll (USD)")
    bet_unit: float = Field(25, ge=1, le=10000, description="Base betting unit (USD)")
    n_hands: int = Field(300, ge=10, le=2000, description="Hands per simulation session")
    n_simulations: int = Field(1000, ge=100, le=100_000, description="Number of Monte Carlo runs")
    table_limit: float = Field(10000, ge=50, description="Table max bet limit")
    seed: Optional[int] = Field(None, description="Random seed for reproducibility")

    @validator("strategy")
    def validate_strategy(cls, v):
        key = v.lower().replace(" ", "").replace("-", "")
        mapping = {
            "flat": "flat", "martingale": "martingale",
            "labouchere": "labouchere", "labouchere": "labouchere",
            "1324": "1-3-2-4", "fibonacci": "fibonacci",
        }
        if key not in mapping and v not in STRATEGIES:
            raise ValueError(f"Unknown strategy '{v}'. Choose: {list(STRATEGIES.keys())}")
        return v

    @validator("bet_unit")
    def bet_unit_vs_bankroll(cls, v, values):
        if "bankroll" in values and v > values["bankroll"] * 0.5:
            raise ValueError("bet_unit cannot exceed 50% of bankroll")
        return v


class SimulationResponse(BaseModel):
    strategy: str
    bankroll: float
    n_simulations: int
    n_hands: int
    # Core risk metrics
    ruin_probability: float
    max_drawdown: float
    avg_final_bankroll: float
    expected_value_per_hand: float
    sharpe_ratio: float
    # Extremes
    best_case_bankroll: float
    worst_case_bankroll: float
    # Meta
    cached: bool
    execution_time_ms: float
    bankroll_history_sample: List[float]


class StressTestRequest(BaseModel):
    strategy: str = Field("martingale")
    bankroll: float = Field(5000, ge=100)
    bet_unit: float = Field(25, ge=1)
    n_hands: int = Field(500, ge=50, le=1000)
    n_simulations: int = Field(200, ge=50, le=2000)


class BenchmarkResponse(BaseModel):
    n_hands: int
    for_loop_ms: float
    numpy_vectorized_ms: float
    speedup_factor: float


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_cache_key(req: SimulationRequest) -> str:
    payload = req.dict()
    payload.pop("seed", None)  # seed-agnostic cache
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def _run_simulation_sync(req_dict: dict) -> dict:
    """Run in executor (separate process)."""
    r = run_monte_carlo(
        strategy_name=req_dict["strategy"],
        bankroll=req_dict["bankroll"],
        bet_unit=req_dict["bet_unit"],
        n_hands=req_dict["n_hands"],
        n_simulations=req_dict["n_simulations"],
        table_limit=req_dict["table_limit"],
        seed=req_dict.get("seed"),
    )
    return {
        "final_bankroll": r.final_bankroll,
        "max_bankroll": r.max_bankroll,
        "min_bankroll": r.min_bankroll,
        "max_drawdown": r.max_drawdown,
        "bankruptcy_count": r.bankruptcy_count,
        "total_simulations": r.total_simulations,
        "ruin_probability": r.ruin_probability,
        "expected_value_per_hand": r.expected_value_per_hand,
        "sharpe_ratio": r.sharpe_ratio,
        "execution_time_ms": r.execution_time_ms,
        "bankroll_history": r.bankroll_history,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/", tags=["Health"])
def root():
    return {
        "service": "Baccarat Strategy Simulator API",
        "version": "1.0.0",
        "docs": "/docs",
        "strategies": list(STRATEGIES.keys()),
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "timestamp": time.time()}


@app.get("/strategies", tags=["Info"])
def list_strategies():
    """List all available betting strategies with descriptions."""
    return {
        "strategies": [
            {"id": "flat", "name": "Flat Betting", "risk": "Low",
             "description": "Constant bet every hand. Baseline comparison."},
            {"id": "martingale", "name": "Martingale", "risk": "Very High",
             "description": "Double bet after every loss. Catastrophic at table limits."},
            {"id": "labouchere", "name": "Labouchere", "risk": "High",
             "description": "Sequence-based cancellation system. Sequence grows on losing streaks."},
            {"id": "1-3-2-4", "name": "1-3-2-4 System", "risk": "Medium",
             "description": "Positive progression over 4 wins. Limits upside but controls losses."},
            {"id": "fibonacci", "name": "Fibonacci", "risk": "High",
             "description": "Fibonacci sequence on losses. Slower doubling than Martingale."},
        ]
    }


@app.post("/simulate", response_model=SimulationResponse, tags=["Simulation"])
async def simulate(req: SimulationRequest, background_tasks: BackgroundTasks):
    """
    Run Monte Carlo simulation for a given strategy.

    - **strategy**: Betting strategy to simulate
    - **bankroll**: Starting capital
    - **n_simulations**: Number of independent sessions (max 100,000)
    - **n_hands**: Hands per session

    Returns risk metrics including ruin probability and max drawdown.
    """
    cache_key = make_cache_key(req)
    cached = cache_get(cache_key)
    if cached:
        cached["cached"] = True
        return cached

    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(
            executor, _run_simulation_sync, req.dict()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    response = {
        "strategy": req.strategy,
        "bankroll": req.bankroll,
        "n_simulations": req.n_simulations,
        "n_hands": req.n_hands,
        "ruin_probability": result["ruin_probability"],
        "max_drawdown": round(result["max_drawdown"], 2),
        "avg_final_bankroll": round(result["final_bankroll"], 2),
        "expected_value_per_hand": result["expected_value_per_hand"],
        "sharpe_ratio": result["sharpe_ratio"],
        "best_case_bankroll": round(result["max_bankroll"], 2),
        "worst_case_bankroll": round(result["min_bankroll"], 2),
        "cached": False,
        "execution_time_ms": result["execution_time_ms"],
        "bankroll_history_sample": result["bankroll_history"],
    }

    background_tasks.add_task(cache_set, cache_key, response)
    background_tasks.add_task(
        log_simulation, req.strategy, req.bankroll,
        req.n_simulations, result["ruin_probability"],
        result["execution_time_ms"]
    )
    return response


@app.post("/stress-test/table-limits", tags=["Stress Testing"])
async def stress_test_limits(req: StressTestRequest):
    """
    **Black Swan Analysis**: Run strategy across multiple table limits.

    Reveals at which table limit each strategy collapses.
    Critical for understanding Martingale and Fibonacci failure modes.
    """
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(
        executor,
        partial(
            stress_test_table_limits,
            req.strategy, req.bankroll, req.bet_unit,
            req.n_hands, req.n_simulations,
        )
    )
    return {
        "strategy": req.strategy,
        "bankroll": req.bankroll,
        "bet_unit": req.bet_unit,
        "table_limit_analysis": results,
        "insight": "Higher table limits reduce ruin risk for progressive strategies.",
    }


@app.post("/compare", tags=["Simulation"])
async def compare_strategies(
    bankroll: float = 5000,
    bet_unit: float = 25,
    n_hands: int = 300,
    n_simulations: int = 500,
):
    """
    Compare **all 5 strategies** side-by-side under identical conditions.
    """
    results = {}
    loop = asyncio.get_event_loop()
    tasks = []
    for strat in STRATEGIES.keys():
        req_dict = {
            "strategy": strat, "bankroll": bankroll,
            "bet_unit": bet_unit, "n_hands": n_hands,
            "n_simulations": n_simulations, "table_limit": 10000,
        }
        tasks.append(loop.run_in_executor(executor, _run_simulation_sync, req_dict))

    sim_results = await asyncio.gather(*tasks)
    for strat, r in zip(STRATEGIES.keys(), sim_results):
        results[strat] = {
            "ruin_probability": r["ruin_probability"],
            "max_drawdown": round(r["max_drawdown"], 2),
            "avg_final_bankroll": round(r["final_bankroll"], 2),
            "sharpe_ratio": r["sharpe_ratio"],
            "exec_ms": r["execution_time_ms"],
        }
    return {"comparison": results, "conditions": {
        "bankroll": bankroll, "bet_unit": bet_unit,
        "n_hands": n_hands, "n_simulations": n_simulations,
    }}


@app.get("/benchmark", response_model=BenchmarkResponse, tags=["Performance"])
async def benchmark(n_hands: int = 1_000_000):
    """
    Benchmark: **Pure Python for-loop** vs **NumPy Vectorized** simulation.

    Demonstrates the performance engineering rationale behind the engine design.
    """
    import time

    # --- Pure Python ---
    t0 = time.perf_counter()
    import random
    wins = 0
    for _ in range(min(n_hands, 100_000)):  # cap Python at 100k
        p = (random.randint(0, 9) + random.randint(0, 9)) % 10
        b = (random.randint(0, 9) + random.randint(0, 9)) % 10
        if p > b:
            wins += 1
    python_ms = (time.perf_counter() - t0) * 1000
    # Scale to full n_hands
    python_ms_scaled = python_ms * (n_hands / 100_000)

    # --- NumPy ---
    t0 = time.perf_counter()
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, simulate_hands, n_hands)
    numpy_ms = (time.perf_counter() - t0) * 1000

    speedup = round(python_ms_scaled / numpy_ms, 1)

    return {
        "n_hands": n_hands,
        "for_loop_ms": round(python_ms_scaled, 2),
        "numpy_vectorized_ms": round(numpy_ms, 2),
        "speedup_factor": speedup,
    }


@app.get("/history", tags=["Analytics"])
def simulation_history(limit: int = 20):
    """Retrieve recent simulation runs from the log."""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT strategy, bankroll, n_simulations, ruin_probability, exec_time_ms, created_at "
        "FROM simulation_log ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return {"history": [
        {"strategy": r[0], "bankroll": r[1], "n_simulations": r[2],
         "ruin_probability": r[3], "exec_time_ms": r[4], "timestamp": r[5]}
        for r in rows
    ]}


@app.delete("/cache", tags=["Admin"])
def clear_cache():
    """Clear all cached simulation results."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM simulation_cache")
    conn.commit()
    conn.close()
    return {"message": "Cache cleared"}
