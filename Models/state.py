# Models/state.py
import operator
from typing import Annotated, Any, Dict, List, TypedDict


class TickerState(TypedDict):
    """State for analyzing a single ticker inside the parallel subgraph."""
    ticker: str
    horizon_days: int
    expert_analyses: Annotated[Dict[str, Any], operator.or_]
    meta_synthesis: Dict[str, Any]
    supervisor_decision: Dict[str, Any]
    judge_evaluation: Dict[str, Any]
    retry_count: int
    errors: Annotated[List[str], operator.add]
    # Populated at the end of the subgraph to merge back into PortfolioState
    ticker_results: Annotated[Dict[str, Any], operator.or_]


class PortfolioState(TypedDict):
    """Global portfolio state orchestrated by the top-level LangGraph."""
    wallet_name: str
    cash: float
    holdings: Dict[str, float]
    watchlist: List[str]
    horizon_days: int
    max_per_trade: float
    tickers: List[str]
    ticker_results: Annotated[Dict[str, Any], operator.or_]
    prices: Dict[str, float]
    final_recommendations: List[Dict[str, Any]]
    portfolio_metrics: Dict[str, Any]
    errors: Annotated[List[str], operator.add]
