# Models/graph.py
"""Hierarchical LangGraph orchestration with real MCP expert agents, Guardrail,
MetaSynthesizer, Supervisor <-> Judge conditional feedback loop, and global Risk Engine."""

import json
import logging
import os
from typing import Any, Dict, List

from langchain_core.prompts import ChatPromptTemplate
from langgraph.constants import Send
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import create_react_agent

from Models.judge import evaluate_decision
from Models.schemas import ExpertOutput, SupervisorDecision
from Models.state import PortfolioState, TickerState
from Utils.ensemble_weights import EnsembleWeights, MetaSynthesizer
from Utils.mcp_client import get_tools_for_server
from Utils.portfolio_risk_engine import compute_portfolio_recommendations

logger = logging.getLogger("TradingGraph")


def get_llm():
    """Return configured ChatModel (Mistral preferred, fallback to Perplexity or OpenAI)."""
    if os.getenv("LANGCHAIN_API_KEY"):
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ.setdefault("LANGCHAIN_PROJECT", "trading_graph")

    mistral_key = os.getenv("MISTRAL_API_KEY", "")
    perplexity_key = os.getenv("PERPLEXITY_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")

    if mistral_key:
        from langchain_mistralai import ChatMistralAI
        return ChatMistralAI(model="open-mistral-7b", api_key=mistral_key, temperature=0.0)
    if perplexity_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model="sonar",
            openai_api_key=perplexity_key,
            openai_api_base="https://api.perplexity.ai",
            temperature=0.0,
        )
    if openai_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model="gpt-4o-mini", api_key=openai_key, temperature=0.0)

    raise ValueError("No LLM API key found (set MISTRAL_API_KEY, PERPLEXITY_API_KEY, or OPENAI_API_KEY).")


async def _run_mcp_expert(
    expert_key: str,
    server_name: str,
    system_prompt: str,
    user_prompt: str,
) -> Dict[str, Any]:
    """Run an autonomous LangChain ReAct agent connected to its dedicated MCP server."""
    try:
        tools = await get_tools_for_server(server_name)
        llm = get_llm()
        agent = create_react_agent(
            model=llm,
            tools=tools,
            prompt=system_prompt,
            response_format=ExpertOutput,
        )
        result = await agent.ainvoke({"messages": [("user", user_prompt)]})
        structured = result.get("structured_response")
        if isinstance(structured, ExpertOutput):
            return {"expert_analyses": {expert_key: structured.model_dump()}}
        if isinstance(structured, dict):
            return {"expert_analyses": {expert_key: ExpertOutput(**structured).model_dump()}}
        return {
            "expert_analyses": {
                expert_key: {
                    "direction": "flat",
                    "confidence": 0.0,
                    "reasoning": "Agent did not return structured output.",
                }
            }
        }
    except Exception as exc:
        logger.error(f"Error in {expert_key} expert node: {exc}")
        return {
            "expert_analyses": {
                expert_key: {
                    "direction": "flat",
                    "confidence": 0.0,
                    "reasoning": f"Error: {exc}",
                }
            },
            "errors": [f"{expert_key}: {exc}"],
        }


# ==================== TICKER SUBGRAPH NODES ====================

async def init_ticker_node(state: TickerState) -> Dict[str, Any]:
    return {
        "expert_analyses": {},
        "retry_count": state.get("retry_count", 0),
        "errors": [],
    }


async def news_expert_node(state: TickerState) -> Dict[str, Any]:
    ticker = state["ticker"]
    horizon = state["horizon_days"]
    return await _run_mcp_expert(
        expert_key="news",
        server_name="news",
        system_prompt=(
            "You are a professional financial news analyst. "
            "Use your MCP tools to fetch recent news and academic context, then predict short-term direction."
        ),
        user_prompt=f"Fetch financial news for {ticker} and predict its direction over a {horizon}-day horizon.",
    )


async def market_expert_node(state: TickerState) -> Dict[str, Any]:
    ticker = state["ticker"]
    horizon = state["horizon_days"]
    return await _run_mcp_expert(
        expert_key="market",
        server_name="market",
        system_prompt=(
            "You are a professional Market Structure Analyst. "
            "Use your MCP tools to fetch price action, RSI, SMA20, and volatility, then predict short-term direction."
        ),
        user_prompt=f"Analyze market technicals for {ticker} over a {horizon}-day horizon.",
    )


async def fundamental_expert_node(state: TickerState) -> Dict[str, Any]:
    ticker = state["ticker"]
    horizon = state["horizon_days"]
    return await _run_mcp_expert(
        expert_key="fundamental",
        server_name="fundamental",
        system_prompt=(
            "You are a Fundamental Value Analyst. "
            "Use your MCP tools to inspect valuation (PE, PB), margins, ROE, and debt, then predict direction."
        ),
        user_prompt=f"Evaluate fundamental metrics for {ticker} over a {horizon}-day horizon.",
    )


async def alpha_expert_node(state: TickerState) -> Dict[str, Any]:
    ticker = state["ticker"]
    horizon = state["horizon_days"]
    return await _run_mcp_expert(
        expert_key="alpha",
        server_name="quant",
        system_prompt=(
            "You are a Quantitative Alpha Expert. "
            "Use your MCP tools to compute quantitative alpha factors (momentum, value, quality, volatility, Sharpe), then predict direction."
        ),
        user_prompt=f"Compute and interpret quantitative alpha factors for {ticker} over a {horizon}-day horizon.",
    )


def guardrail_node(state: TickerState) -> Dict[str, Any]:
    """Deterministic Python guardrail: sanitizes expert outputs without calling an LLM."""
    cleaned: Dict[str, Any] = {}
    for expert_name, raw in (state.get("expert_analyses") or {}).items():
        reasoning = str(raw.get("reasoning", ""))
        direction = raw.get("direction", "flat")
        if direction not in ("up", "down", "flat"):
            direction = "flat"
        try:
            confidence = float(raw.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0

        if "error" in reasoning.lower() or len(reasoning.strip()) < 15:
            confidence = 0.0
            direction = "flat"
        else:
            confidence = max(0.0, min(100.0, confidence))

        cleaned[expert_name] = {
            "direction": direction,
            "confidence": round(confidence, 1),
            "reasoning": reasoning,
        }
    return {"expert_analyses": cleaned}


def meta_synthesizer_node(state: TickerState) -> Dict[str, Any]:
    """Deterministic mathematical fusion using EnsembleWeights + MetaSynthesizer."""
    analyses = state.get("expert_analyses") or {}
    weights_mgr = EnsembleWeights()
    weights = weights_mgr.get_current_weights()

    synthesizer = MetaSynthesizer()
    signal_strength, weighted_direction = synthesizer.compute_signal_strength(analyses, weights)
    signed_score = signal_strength if weighted_direction == "up" else (-signal_strength if weighted_direction == "down" else 0.0)
    synthesis = synthesizer.synthesize(
        weighted_score=signed_score,
        weighted_direction=weighted_direction,
        expert_outputs=analyses,
        expert_weights=weights,
    )
    synthesis["weights_used"] = weights
    return {"meta_synthesis": synthesis}


async def supervisor_node(state: TickerState) -> Dict[str, Any]:
    """Supervisor LLM synthesizes the 4 experts + MetaSynthesizer into BUY/SELL/HOLD."""
    ticker = state["ticker"]
    analyses = state.get("expert_analyses") or {}
    meta = state.get("meta_synthesis") or {}
    judge_prev = state.get("judge_evaluation") or {}
    retry_count = state.get("retry_count", 0)

    critique_block = ""
    if retry_count > 0 and judge_prev:
        critique_block = (
            f"\n\n⚠️ JUDGE AUDIT CRITIQUE (Revision {retry_count}/1):\n"
            f"- Explanation: {judge_prev.get('explanation')}\n"
            f"- Contradictions: {judge_prev.get('contradictions')}\n"
            f"- Suggested Action: {judge_prev.get('suggested_action')}\n"
            "Revise your decision addressing this critique strictly."
        )

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a senior portfolio supervisor. Aggregate the 4 expert analyses and mathematical "
            "MetaSynthesizer signal to produce a structured BUY, SELL, or HOLD decision. "
            "Use ONLY the provided data.",
        ),
        (
            "user",
            "Make a consensus decision for {ticker} over {horizon} days.\n\n"
            "META-SYNTHESIZER SIGNAL:\n{meta}\n\n"
            "EXPERT INPUTS:\n"
            "- News: {news}\n"
            "- Market: {market}\n"
            "- Fundamental: {fundamental}\n"
            "- Alpha: {alpha}"
            "{critique}",
        ),
    ])

    try:
        llm = get_llm().with_structured_output(SupervisorDecision)
        chain = prompt | llm
        result = await chain.ainvoke({
            "ticker": ticker,
            "horizon": state["horizon_days"],
            "meta": json.dumps(meta),
            "news": json.dumps(analyses.get("news", {})),
            "market": json.dumps(analyses.get("market", {})),
            "fundamental": json.dumps(analyses.get("fundamental", {})),
            "alpha": json.dumps(analyses.get("alpha", {})),
            "critique": critique_block,
        })
        return {"supervisor_decision": result.model_dump()}
    except Exception as exc:
        logger.error(f"Error in supervisor node for {ticker}: {exc}")
        return {
            "supervisor_decision": {
                "action": "HOLD",
                "confidence": 0.0,
                "reasoning": f"Supervisor error: {exc}",
                "direction": "flat",
            }
        }


async def judge_node(state: TickerState) -> Dict[str, Any]:
    """LLM-as-a-Judge audits logical coherence of SupervisorDecision."""
    ticker = state["ticker"]
    evaluation = await evaluate_decision(
        ticker=ticker,
        expert_outputs=state.get("expert_analyses") or {},
        supervisor_decision=state.get("supervisor_decision") or {},
        meta_synthesis=state.get("meta_synthesis") or {},
    )
    retries = state.get("retry_count", 0)
    is_coherent = evaluation.get("coherent", True) and evaluation.get("logic_score", 5) >= 3

    updates: Dict[str, Any] = {"judge_evaluation": evaluation}
    if not is_coherent:
        if retries >= 1:
            # Max retries reached: return an immutable fallback decision
            sup = dict(state.get("supervisor_decision") or {})
            sup["action"] = "HOLD"
            sup["confidence"] = 30.0
            sup["reasoning"] = f"Fallback HOLD after Judge rejection: {evaluation.get('explanation', '')}"
            updates["supervisor_decision"] = sup
        else:
            updates["retry_count"] = retries + 1
    return updates


def judge_router(state: TickerState) -> str:
    """Route back to Supervisor once if incoherent, otherwise finalize."""
    judge = state.get("judge_evaluation") or {}
    is_coherent = judge.get("coherent", True) and judge.get("logic_score", 5) >= 3
    if is_coherent:
        return "finalize"
    # Note: judge_node already incremented retry_count to 1 on first rejection,
    # or kept it at 1 with HOLD fallback on second rejection.
    if state.get("supervisor_decision", {}).get("action") == "HOLD" and "Fallback HOLD" in state.get("supervisor_decision", {}).get("reasoning", ""):
        return "finalize"
    return "supervisor"


def finalize_ticker_node(state: TickerState) -> Dict[str, Any]:
    ticker = state["ticker"]
    return {
        "ticker_results": {
            ticker: {
                "expert_analyses": state.get("expert_analyses", {}),
                "meta_synthesis": state.get("meta_synthesis", {}),
                "supervisor_decision": state.get("supervisor_decision", {}),
                "judge_evaluation": state.get("judge_evaluation", {}),
            }
        }
    }


def build_ticker_subgraph():
    sub = StateGraph(TickerState)
    sub.add_node("init_ticker", init_ticker_node)
    sub.add_node("news_expert", news_expert_node)
    sub.add_node("market_expert", market_expert_node)
    sub.add_node("fundamental_expert", fundamental_expert_node)
    sub.add_node("alpha_expert", alpha_expert_node)
    sub.add_node("guardrail", guardrail_node)
    sub.add_node("meta_synthesizer", meta_synthesizer_node)
    sub.add_node("supervisor", supervisor_node)
    sub.add_node("judge", judge_node)
    sub.add_node("finalize", finalize_ticker_node)

    sub.set_entry_point("init_ticker")
    sub.add_conditional_edges(
        "init_ticker",
        lambda _state: ["news_expert", "market_expert", "fundamental_expert", "alpha_expert"],
    )
    sub.add_edge("news_expert", "guardrail")
    sub.add_edge("market_expert", "guardrail")
    sub.add_edge("fundamental_expert", "guardrail")
    sub.add_edge("alpha_expert", "guardrail")
    sub.add_edge("guardrail", "meta_synthesizer")
    sub.add_edge("meta_synthesizer", "supervisor")
    sub.add_edge("supervisor", "judge")
    sub.add_conditional_edges(
        "judge",
        judge_router,
        {"supervisor": "supervisor", "finalize": "finalize"},
    )
    sub.add_edge("finalize", END)
    return sub.compile()


ticker_subgraph = build_ticker_subgraph()


# ==================== PORTFOLIO GRAPH NODES ====================

def init_portfolio_node(state: PortfolioState) -> Dict[str, Any]:
    holdings = state.get("holdings") or {}
    watchlist = state.get("watchlist") or []
    tickers = list(dict.fromkeys([t.upper().strip() for t in list(holdings.keys()) + watchlist if t.strip()]))
    return {"tickers": tickers, "ticker_results": {}, "errors": []}


def distribute_tickers(state: PortfolioState) -> List[Send]:
    return [
        Send(
            "ticker_analysis",
            {
                "ticker": ticker,
                "horizon_days": state.get("horizon_days", 5),
                "expert_analyses": {},
                "meta_synthesis": {},
                "supervisor_decision": {},
                "judge_evaluation": {},
                "retry_count": 0,
                "errors": [],
                "ticker_results": {},
            },
        )
        for ticker in state.get("tickers", [])
    ]


async def risk_engine_node(state: PortfolioState) -> Dict[str, Any]:
    """Fetch current prices via Market MCP (or yfinance fallback) and run global deterministic sizing."""
    import yfinance as yf

    tickers = state.get("tickers", [])
    prices: Dict[str, float] = dict(state.get("prices") or {})

    # Try Market MCP server first for prices not yet populated
    missing = [t for t in tickers if not prices.get(t)]
    if missing:
        try:
            market_tools = await get_tools_for_server("market")
            price_tool = next((t for t in market_tools if t.name == "get_current_price"), None)
            if price_tool:
                for t in missing:
                    val = await price_tool.ainvoke({"ticker": t})
                    prices[t] = float(val) if val else 0.0
        except Exception as exc:
            logger.warning(f"MCP price fetch fallback to yfinance: {exc}")

    for t in tickers:
        if not prices.get(t):
            try:
                hist = yf.Ticker(t).history(period="5d")
                prices[t] = round(float(hist["Close"].iloc[-1]), 4) if not hist.empty else 0.0
            except Exception:
                prices[t] = 0.0

    recs, metrics = compute_portfolio_recommendations(
        ticker_results=state.get("ticker_results", {}),
        cash=float(state.get("cash", 0.0)),
        holdings=state.get("holdings") or {},
        watchlist=state.get("watchlist") or [],
        prices=prices,
        max_per_trade=float(state.get("max_per_trade", 0.0)),
    )
    return {
        "prices": prices,
        "final_recommendations": recs,
        "portfolio_metrics": metrics,
    }


def build_portfolio_graph():
    builder = StateGraph(PortfolioState)
    builder.add_node("init_portfolio", init_portfolio_node)
    builder.add_node("ticker_analysis", ticker_subgraph)
    builder.add_node("risk_engine", risk_engine_node)

    builder.set_entry_point("init_portfolio")
    builder.add_conditional_edges("init_portfolio", distribute_tickers, ["ticker_analysis"])
    builder.add_edge("ticker_analysis", "risk_engine")
    builder.add_edge("risk_engine", END)
    return builder.compile()


graph = build_portfolio_graph()
