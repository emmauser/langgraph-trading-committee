# backend/main.py
"""FastAPI Backend: Thin Controller between Streamlit UI, Supabase, and the LangGraph Pipeline."""

import logging
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from Models.graph import graph
from Supabase.supabase_integration import TradingDatabase

load_dotenv()
logger = logging.getLogger("TradingBackend")

app = FastAPI(
    title="Ultimate Trading System API",
    version="2.0.0",
    description="Backend orchestrating LangGraph multi-agent trading pipeline with MCP servers.",
)


def _get_db() -> Optional[TradingDatabase]:
    url = os.getenv("SUPABASE_URL", "")
    key = os.getenv("SUPABASE_KEY", "")
    if url and key:
        try:
            return TradingDatabase(url, key)
        except Exception as exc:
            logger.warning(f"Supabase unavailable: {exc}")
    return None


class AnalyzeRequest(BaseModel):
    wallet_name: str = Field(default="default", min_length=1)
    cash: float = Field(default=10000.0, ge=0.0)
    holdings: Dict[str, float] = Field(default_factory=dict)
    watchlist: List[str] = Field(default_factory=list)
    horizon_days: int = Field(default=5, ge=1, le=30)
    max_per_trade: float = Field(default=0.0, ge=0.0)


@app.get("/health")
def health():
    return {"status": "ok", "architecture": "langgraph-mcp-v2"}


@app.get("/api/wallet/{wallet_name}")
def get_wallet(wallet_name: str):
    db = _get_db()
    if not db:
        return {"wallet": None, "supabase_connected": False}
    wallet = db.get_wallet_by_name(wallet_name)
    return {"wallet": wallet, "supabase_connected": True}


@app.post("/api/analyze")
async def analyze_portfolio(req: AnalyzeRequest) -> Dict[str, Any]:
    """Run the full hierarchical LangGraph + MCP + Risk Engine pipeline."""
    db = _get_db()
    holdings_clean = {k.upper().strip(): float(v) for k, v in req.holdings.items() if float(v) > 0}
    watchlist_clean = [t.upper().strip() for t in req.watchlist if t.strip()]

    if not holdings_clean and not watchlist_clean:
        raise HTTPException(status_code=400, detail="Provide at least one holding or watchlist ticker.")

    # Load or create wallet in Supabase
    if db:
        existing = db.get_wallet_by_name(req.wallet_name)
        if not existing:
            db.create_wallet(req.wallet_name, req.cash, holdings_clean)
        elif holdings_clean:
            db.update_wallet(existing["id"], req.cash, holdings_clean)

    initial_state = {
        "wallet_name": req.wallet_name,
        "cash": req.cash,
        "holdings": holdings_clean,
        "watchlist": watchlist_clean,
        "horizon_days": req.horizon_days,
        "max_per_trade": req.max_per_trade,
        "tickers": [],
        "ticker_results": {},
        "prices": {},
        "final_recommendations": [],
        "portfolio_metrics": {},
        "errors": [],
    }

    final_state = await graph.ainvoke(initial_state)

    ticker_results = final_state.get("ticker_results", {})
    recommendations = final_state.get("final_recommendations", [])
    prices = final_state.get("prices", {})
    portfolio_metrics = final_state.get("portfolio_metrics", {})

    # Format for Supabase persistence (compatible with evaluator.py)
    expert_outputs = {t: res.get("expert_analyses", {}) for t, res in ticker_results.items()}
    supervisor_decisions = {}
    for rec in recommendations:
        t = rec["ticker"]
        sup = ticker_results.get(t, {}).get("supervisor_decision", {})
        supervisor_decisions[t] = {
            **sup,
            "action": rec["action"],
            "quantity": abs(rec["delta_qty"]) if rec["action"] in ("BUY", "SELL") else rec["quantity"],
            "price": rec["price"],
            "risk_note": rec["risk_note"],
        }

    session_id = None
    if db:
        session_id = db.save_supervisor_session(
            portfolio_amount=req.cash,
            holdings=holdings_clean,
            watchlist=watchlist_clean,
            expert_outputs=expert_outputs,
            supervisor_decisions=supervisor_decisions,
        )

    return {
        "session_id": session_id,
        "wallet_name": req.wallet_name,
        "prices": prices,
        "ticker_results": ticker_results,
        "final_recommendations": recommendations,
        "portfolio_metrics": portfolio_metrics,
        "errors": final_state.get("errors", []),
    }


@app.get("/api/history")
def get_history():
    db = _get_db()
    if not db:
        return {"evaluation_history": [], "recent_sessions": [], "supabase_connected": False}
    try:
        hist = db.supabase.table("evaluation_history").select("*").order("evaluated_at").execute()
        eval_rows = hist.data or []
    except Exception:
        eval_rows = []
    sessions = db.get_recent_sessions(limit=20) or []
    return {
        "evaluation_history": eval_rows,
        "recent_sessions": sessions,
        "supabase_connected": True,
    }


@app.post("/api/evaluate")
def trigger_evaluation():
    from evaluator import evaluate_portfolio
    result = evaluate_portfolio()
    return {"status": "completed", "result": result}
