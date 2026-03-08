"""
Baccarat Simulation Engine - Vectorized NumPy Implementation
Runs 1,000,000 hands in under 1 second via full vectorization.
"""

import numpy as np
from dataclasses import dataclass
from typing import Optional
import time


# ---------------------------------------------------------------------------
# Third-Card Rule (Vectorized)
# ---------------------------------------------------------------------------

def _draw_third_card_vectorized(
    player_total: np.ndarray,
    banker_total: np.ndarray,
    player_third: np.ndarray,          # -1 means no third card drawn
) -> np.ndarray:
    """
    Returns final banker total after applying standard Baccarat third-card rules.
    All operations are vectorized across N simulations simultaneously.
    """
    n = len(player_total)
    final_banker = banker_total.copy()

    # Natural: either side has 8 or 9 → no more cards (handled upstream)
    natural = (player_total >= 8) | (banker_total >= 8)

    # Player stands on 6 or 7
    player_stands = (player_total >= 6) & ~natural

    # Banker draws on 0-5 when player stands
    banker_draws_standalone = player_stands & (banker_total <= 5)
    standalone_draw = np.random.randint(0, 13, n) % 10
    standalone_draw = np.minimum(standalone_draw, 9)
    final_banker = np.where(
        banker_draws_standalone,
        (banker_total + standalone_draw) % 10,
        final_banker,
    )

    # Player drew a third card (player_total <= 5 and no natural)
    player_drew = (player_total <= 5) & ~natural & ~player_stands
    pt = player_third  # player's third card value (0-9)

    # Banker third-card rules (only when player drew)
    b = banker_total

    # Banker 0-2: always draw
    cond_02 = player_drew & (b <= 2)
    # Banker 3: draw unless player's third card is 8
    cond_3 = player_drew & (b == 3) & (pt != 8)
    # Banker 4: draw if player's third card is 2-7
    cond_4 = player_drew & (b == 4) & (pt >= 2) & (pt <= 7)
    # Banker 5: draw if player's third card is 4-7
    cond_5 = player_drew & (b == 5) & (pt >= 4) & (pt <= 7)
    # Banker 6: draw if player's third card is 6-7
    cond_6 = player_drew & (b == 6) & (pt >= 6) & (pt <= 7)
    # Banker 7: always stand

    banker_draws = cond_02 | cond_3 | cond_4 | cond_5 | cond_6
    extra = np.random.randint(0, 13, n) % 10
    extra = np.minimum(extra, 9)
    final_banker = np.where(
        banker_draws,
        (banker_total + extra) % 10,
        final_banker,
    )
    return final_banker


def simulate_hands(n: int, seed: Optional[int] = None) -> dict:
    """
    Simulate n Baccarat hands fully vectorized.
    Returns dict with outcomes: 'player', 'banker', 'tie' as boolean arrays.
    """
    rng = np.random.default_rng(seed)

    def deal(size):
        cards = rng.integers(0, 13, size) % 10
        return np.minimum(cards, 9)

    # Initial two-card totals
    p1, p2 = deal(n), deal(n)
    b1, b2 = deal(n), deal(n)
    player_total = (p1 + p2) % 10
    banker_total = (b1 + b2) % 10

    natural = (player_total >= 8) | (banker_total >= 8)

    # Player third card
    player_draws = ~natural & (player_total <= 5)
    player_third = np.where(player_draws, deal(n), -1)
    player_final = np.where(
        player_draws,
        (player_total + np.maximum(player_third, 0)) % 10,
        player_total,
    )

    # Banker final
    banker_final = _draw_third_card_vectorized(player_total, banker_total, player_third)
    # Override with natural banker total where applicable
    banker_final = np.where(natural, banker_total, banker_final)

    player_wins = player_final > banker_final
    banker_wins = banker_final > player_final
    ties = player_final == banker_final

    return {
        "player_wins": player_wins,
        "banker_wins": banker_wins,
        "ties": ties,
        "player_final": player_final,
        "banker_final": banker_final,
    }


# ---------------------------------------------------------------------------
# Money Management Strategies
# ---------------------------------------------------------------------------

@dataclass
class SimResult:
    final_bankroll: float
    max_bankroll: float
    min_bankroll: float
    max_drawdown: float
    bankruptcy_count: int          # out of total simulations
    total_simulations: int
    avg_bet_size: float
    total_hands_played: int
    bankroll_history: list         # sampled every 100 hands
    ruin_probability: float
    expected_value_per_hand: float
    sharpe_ratio: float
    execution_time_ms: float


class FlatBetting:
    name = "Flat Betting"

    def run(self, bankroll: float, bet_unit: float, n_hands: int,
            outcomes: dict) -> np.ndarray:
        bets = np.full(n_hands, bet_unit)
        result = np.where(
            outcomes["banker_wins"][:n_hands], -bets,
            np.where(outcomes["player_wins"][:n_hands], bets * 0.95, 0.0)
        )
        return bankroll + np.cumsum(result)


class MartingaleStrategy:
    name = "Martingale"

    def run(self, bankroll: float, bet_unit: float, n_hands: int,
            outcomes: dict, table_limit: float = 10000) -> np.ndarray:
        balance = bankroll
        history = [balance]
        current_bet = bet_unit
        player_wins = outcomes["player_wins"][:n_hands]

        for i in range(n_hands):
            bet = min(current_bet, balance, table_limit)
            if bet <= 0:
                history.append(balance)
                continue
            if player_wins[i]:
                balance += bet * 0.95
                current_bet = bet_unit
            else:
                balance -= bet
                current_bet = min(current_bet * 2, table_limit)
            history.append(balance)
        return np.array(history[1:])


class LaborchereStrategy:
    name = "Labouchere"

    def run(self, bankroll: float, bet_unit: float, n_hands: int,
            outcomes: dict, sequence: list = None) -> np.ndarray:
        if sequence is None:
            sequence = [1, 2, 3, 4, 5]
        balance = bankroll
        history = []
        seq = list(sequence)
        player_wins = outcomes["player_wins"][:n_hands]

        for i in range(n_hands):
            if not seq:
                seq = list(sequence)
            if len(seq) == 1:
                bet = seq[0] * bet_unit
            else:
                bet = (seq[0] + seq[-1]) * bet_unit

            bet = min(bet, balance)
            if bet <= 0:
                history.append(balance)
                continue

            if player_wins[i]:
                balance += bet * 0.95
                if len(seq) >= 2:
                    seq = seq[1:-1]
                else:
                    seq = []
            else:
                balance -= bet
                seq.append(int(bet / bet_unit))
            history.append(balance)
        return np.array(history)


class Strategy1324:
    name = "1-3-2-4"

    def run(self, bankroll: float, bet_unit: float, n_hands: int,
            outcomes: dict) -> np.ndarray:
        multipliers = [1, 3, 2, 4]
        balance = bankroll
        history = []
        step = 0
        player_wins = outcomes["player_wins"][:n_hands]

        for i in range(n_hands):
            bet = multipliers[step] * bet_unit
            bet = min(bet, balance)
            if bet <= 0:
                history.append(balance)
                continue
            if player_wins[i]:
                balance += bet * 0.95
                step = (step + 1) % 4
            else:
                balance -= bet
                step = 0
            history.append(balance)
        return np.array(history)


class FibonacciStrategy:
    name = "Fibonacci"

    def run(self, bankroll: float, bet_unit: float, n_hands: int,
            outcomes: dict, table_limit: float = 10000) -> np.ndarray:
        fib = [1, 1]
        while fib[-1] < table_limit / bet_unit:
            fib.append(fib[-1] + fib[-2])

        balance = bankroll
        history = []
        idx = 0
        player_wins = outcomes["player_wins"][:n_hands]

        for i in range(n_hands):
            bet = min(fib[idx] * bet_unit, balance, table_limit)
            if bet <= 0:
                history.append(balance)
                continue
            if player_wins[i]:
                balance += bet * 0.95
                idx = max(0, idx - 2)
            else:
                balance -= bet
                idx = min(idx + 1, len(fib) - 1)
            history.append(balance)
        return np.array(history)


STRATEGIES = {
    "flat": FlatBetting,
    "martingale": MartingaleStrategy,
    "labouchere": LaborchereStrategy,
    "1-3-2-4": Strategy1324,
    "fibonacci": FibonacciStrategy,
}


# ---------------------------------------------------------------------------
# Monte Carlo Stress Tester
# ---------------------------------------------------------------------------

def run_monte_carlo(
    strategy_name: str,
    bankroll: float,
    bet_unit: float,
    n_hands: int,
    n_simulations: int,
    table_limit: float = 10000,
    seed: Optional[int] = None,
) -> SimResult:
    t0 = time.perf_counter()

    strategy_cls = STRATEGIES.get(strategy_name.lower().replace(" ", ""))
    if strategy_cls is None:
        strategy_cls = STRATEGIES["flat"]

    strategy = strategy_cls()

    final_bankrolls = []
    max_drawdowns = []
    bankrupt = 0
    all_histories = []

    total_hands = n_simulations * n_hands
    outcomes = simulate_hands(total_hands, seed=seed)

    # Slice outcomes per simulation
    sliced = {k: v.reshape(n_simulations, n_hands) for k, v in outcomes.items()
              if isinstance(v, np.ndarray)}

    for i in range(n_simulations):
        sim_outcomes = {k: v[i] for k, v in sliced.items()}

        try:
            kwargs = {"bankroll": bankroll, "bet_unit": bet_unit,
                      "n_hands": n_hands, "outcomes": sim_outcomes}
            if strategy_name in ("martingale", "fibonacci"):
                kwargs["table_limit"] = table_limit
            history = strategy.run(**kwargs)
        except Exception:
            history = np.array([bankroll])

        history = np.maximum(history, 0)
        final = float(history[-1])
        peak = float(np.max(history))
        trough_after_peak = float(np.min(history[np.argmax(history):]))
        drawdown = peak - trough_after_peak

        final_bankrolls.append(final)
        max_drawdowns.append(drawdown)
        if final <= 0:
            bankrupt += 1
        if i < 200:  # store sample histories for visualization
            all_histories.append(history[::max(1, n_hands//100)].tolist())

    final_arr = np.array(final_bankrolls)
    dd_arr = np.array(max_drawdowns)
    elapsed = (time.perf_counter() - t0) * 1000

    pnl = final_arr - bankroll
    mean_pnl = float(np.mean(pnl))
    std_pnl = float(np.std(pnl)) + 1e-9
    sharpe = mean_pnl / std_pnl

    sampled_history = all_histories[0] if all_histories else [bankroll]

    return SimResult(
        final_bankroll=float(np.mean(final_arr)),
        max_bankroll=float(np.max(final_arr)),
        min_bankroll=float(np.min(final_arr)),
        max_drawdown=float(np.mean(dd_arr)),
        bankruptcy_count=bankrupt,
        total_simulations=n_simulations,
        avg_bet_size=bet_unit,
        total_hands_played=n_hands,
        bankroll_history=sampled_history,
        ruin_probability=round(bankrupt / n_simulations * 100, 2),
        expected_value_per_hand=round(mean_pnl / n_hands, 4),
        sharpe_ratio=round(sharpe, 4),
        execution_time_ms=round(elapsed, 2),
    )


# ---------------------------------------------------------------------------
# Edge Case / Stress Test
# ---------------------------------------------------------------------------

def stress_test_table_limits(
    strategy_name: str,
    bankroll: float,
    bet_unit: float,
    n_hands: int = 500,
    n_simulations: int = 200,
) -> list[dict]:
    limits = [50, 200, 500, 2000, 10000, 50000]
    results = []
    for lim in limits:
        r = run_monte_carlo(
            strategy_name=strategy_name,
            bankroll=bankroll,
            bet_unit=bet_unit,
            n_hands=n_hands,
            n_simulations=n_simulations,
            table_limit=lim,
        )
        results.append({
            "table_limit": lim,
            "ruin_probability": r.ruin_probability,
            "max_drawdown": round(r.max_drawdown, 2),
            "expected_value": round(r.final_bankroll - bankroll, 2),
            "sharpe_ratio": r.sharpe_ratio,
        })
    return results
