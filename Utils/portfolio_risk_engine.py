# Utils/portfolio_risk_engine.py
"""Deterministic Global Portfolio Risk & Position Sizing Engine."""

from typing import Any, Dict, List, Tuple


MAX_POSITION_SHARE = 0.25  # Max 25% of total portfolio in a single ticker
HHI_CONCENTRATION_LIMIT = 0.25
QUARTER_KELLY_MULTIPLIER = 0.25


def compute_hhi(weights: Dict[str, float]) -> float:
    """Compute Herfindahl-Hirschman Index (0..1) over portfolio weights."""
    return round(sum(w * w for w in weights.values()), 4)


def quarter_kelly_fraction(confidence_pct: float, win_loss_ratio: float = 1.3) -> float:
    """Compute conservative Quarter-Kelly allocation fraction in [0, 0.25]."""
    p = max(0.0, min(1.0, confidence_pct / 100.0))
    q = 1.0 - p
    raw_kelly = (win_loss_ratio * p - q) / win_loss_ratio
    if raw_kelly <= 0:
        return 0.0
    return min(MAX_POSITION_SHARE, raw_kelly * QUARTER_KELLY_MULTIPLIER)


def compute_portfolio_recommendations(
    ticker_results: Dict[str, Dict[str, Any]],
    cash: float,
    holdings: Dict[str, float],
    watchlist: List[str],
    prices: Dict[str, float],
    max_per_trade: float = 0.0,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Translate per-ticker Supervisor decisions into concrete share quantities,
    enforcing global cash budget, max_per_trade, max 25% position cap, and HHI concentration checks.
    """
    holdings_value = sum(qty * prices.get(t, 0.0) for t, qty in holdings.items())
    total_worth = cash + holdings_value

    # Current weights (including cash)
    weights = {}
    if total_worth > 0:
        for t, qty in holdings.items():
            val = qty * prices.get(t, 0.0)
            if val > 0:
                weights[t] = val / total_worth
        weights["CASH"] = cash / total_worth

    hhi_before = compute_hhi(weights)
    remaining_cash = float(cash)
    effective_max_trade = max_per_trade if max_per_trade and max_per_trade > 0 else remaining_cash

    recommendations: List[Dict[str, Any]] = []

    # Process SELLs first so freed cash is accounted for cleanly (conservative: don't spend unsettled cash beyond initial cash, or track projected cash)
    sorted_tickers = sorted(
        ticker_results.keys(),
        key=lambda t: (
            0 if ticker_results[t].get("supervisor_decision", {}).get("action") == "SELL" else 1,
            -float(ticker_results[t].get("supervisor_decision", {}).get("confidence", 0.0)),
        ),
    )

    for ticker in sorted_tickers:
        res = ticker_results[ticker]
        sup = res.get("supervisor_decision", {})
        meta = res.get("meta_synthesis", {})
        judge = res.get("judge_evaluation", {})

        action = str(sup.get("action", "HOLD")).upper()
        confidence = float(sup.get("confidence", 50.0))
        direction = sup.get("direction", "flat")
        reasoning = sup.get("reasoning", "")
        price = float(prices.get(ticker, 0.0))

        held_qty = float(holdings.get(ticker, 0.0))
        held_value = held_qty * price
        current_weight = (held_value / total_worth) if total_worth > 0 else 0.0

        rec: Dict[str, Any] = {
            "ticker": ticker,
            "action": action,
            "direction": direction,
            "confidence": round(confidence, 1),
            "price": round(price, 2),
            "current_qty": held_qty,
            "quantity": held_qty,
            "delta_qty": 0.0,
            "investment_amount": 0.0,
            "reasoning": reasoning,
            "meta_score": meta.get("weighted_score", 0.0),
            "disagreement": meta.get("disagreement_score", 0.0),
            "judge_score": judge.get("logic_score", 5),
            "judge_coherent": judge.get("coherent", True),
            "risk_note": "",
        }

        if price <= 0:
            rec["action"] = "HOLD"
            rec["risk_note"] = "Skipped sizing: unavailable price"
            recommendations.append(rec)
            continue

        if action == "SELL":
            if held_qty > 0:
                sell_qty = round(held_qty * 0.25, 4) if confidence < 80 else round(held_qty * 0.5, 4)
                if sell_qty <= 0:
                    sell_qty = held_qty
                rec["delta_qty"] = -sell_qty
                rec["quantity"] = round(max(0.0, held_qty - sell_qty), 4)
                rec["investment_amount"] = -round(sell_qty * price, 2)
                rec["risk_note"] = f"Partial sell ({int((sell_qty / held_qty) * 100)}% of holding)"
            else:
                rec["action"] = "HOLD"
                rec["risk_note"] = "Not in holdings (watchlist): no shares to sell"

        elif action == "BUY":
            if remaining_cash <= 0:
                rec["action"] = "HOLD"
                rec["risk_note"] = "Insufficient remaining cash budget"
            else:
                kelly_frac = quarter_kelly_fraction(confidence)
                target_budget = kelly_frac * total_worth

                # Cap by max_per_trade and remaining cash
                target_budget = min(target_budget, effective_max_trade, remaining_cash)

                # Cap single-position weight at 25% of portfolio
                max_allowed_value = MAX_POSITION_SHARE * total_worth
                headroom = max(0.0, max_allowed_value - held_value)
                if target_budget > headroom:
                    target_budget = headroom
                    rec["risk_note"] = f"Capped at 25% max position size (current {current_weight*100:.1f}%)"

                # Extra HHI concentration guard
                if hhi_before > HHI_CONCENTRATION_LIMIT and current_weight > 0.20:
                    target_budget = min(target_budget, effective_max_trade * 0.25)
                    rec["risk_note"] = f"Reduced due to high portfolio HHI ({hhi_before:.2f})"

                if target_budget >= 1.0:
                    buy_qty = round(target_budget / price, 4)
                    actual_cost = round(buy_qty * price, 2)
                    remaining_cash = round(remaining_cash - actual_cost, 2)
                    rec["delta_qty"] = buy_qty
                    rec["quantity"] = round(held_qty + buy_qty, 4)
                    rec["investment_amount"] = actual_cost
                    if not rec["risk_note"]:
                        rec["risk_note"] = f"Quarter-Kelly sizing ({kelly_frac*100:.1f}%)"
                else:
                    rec["action"] = "HOLD"
                    rec["risk_note"] = "Position already at concentration cap"

        recommendations.append(rec)

    portfolio_metrics = {
        "initial_cash": round(cash, 2),
        "holdings_value": round(holdings_value, 2),
        "total_worth": round(total_worth, 2),
        "remaining_cash_after_buys": round(remaining_cash, 2),
        "total_invested": round(cash - remaining_cash, 2),
        "hhi_concentration": hhi_before,
        "concentrated_warning": hhi_before > HHI_CONCENTRATION_LIMIT,
    }
    return recommendations, portfolio_metrics
