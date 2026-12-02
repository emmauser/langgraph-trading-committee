# Models/judge.py
import json
import logging
import os
from typing import Any, Dict, Optional
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from Models.schemas import JudgeEvaluation

logger = logging.getLogger("LLMJudge")


def _get_judge_llm():
    perplexity_key = os.getenv("PERPLEXITY_API_KEY", "")
    mistral_key = os.getenv("MISTRAL_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")

    if mistral_key:
        from langchain_mistralai import ChatMistralAI
        return ChatMistralAI(model="open-mistral-7b", api_key=mistral_key, temperature=0.0)
    if perplexity_key:
        return ChatOpenAI(
            model="sonar",
            openai_api_key=perplexity_key,
            openai_api_base="https://api.perplexity.ai",
            temperature=0.0,
        )
    if openai_key:
        return ChatOpenAI(model="gpt-4o-mini", api_key=openai_key, temperature=0.0)
    return None


async def evaluate_decision(
    ticker: str,
    expert_outputs: Dict[str, Any],
    supervisor_decision: Dict[str, Any],
    meta_synthesis: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    LLM-as-a-Judge node to audit the logical consistency of the supervisor's decision.
    Checks alignment with expert outputs and flags contradictions or hallucinations.
    """
    llm = _get_judge_llm()
    if llm is None:
        logger.warning("No LLM API key found, using fallback judge evaluation.")
        return JudgeEvaluation(
            coherent=True,
            logic_score=5,
            missing_data_hallucinated=False,
            contradictions=[],
            explanation="No API key provided. Automatically passed.",
            suggested_action=None,
        ).model_dump()

    try:
        structured_llm = llm.with_structured_output(JudgeEvaluation)
        prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                "You are an independent financial auditor evaluating trading decisions. "
                "Check ONLY logical consistency between the provided expert analyses and the supervisor decision. "
                "Do NOT invent or look up external market data.",
            ),
            (
                "user",
                "Audit the supervisor's recommendation for {ticker}.\n\n"
                "--- EXPERT ANALYSES ---\n"
                "- News Expert: {news_expert}\n"
                "- Market Expert: {market_expert}\n"
                "- Fundamental Expert: {fund_expert}\n"
                "- Alpha Expert: {alpha_expert}\n\n"
                "--- META-SYNTHESIZER ---\n{meta_synthesis}\n\n"
                "--- SUPERVISOR DECISION ---\n"
                "- Action: {action}\n"
                "- Direction: {direction}\n"
                "- Confidence: {confidence}%\n"
                "- Reasoning: {reasoning}\n\n"
                "Evaluate coherence, logic_score (1-5), missing_data_hallucinated, contradictions, and suggested_action if incoherent.",
            ),
        ])

        chain = prompt | structured_llm
        result = await chain.ainvoke({
            "ticker": ticker,
            "news_expert": json.dumps(expert_outputs.get("news", "Unavailable")),
            "market_expert": json.dumps(expert_outputs.get("market", "Unavailable")),
            "fund_expert": json.dumps(expert_outputs.get("fundamental", "Unavailable")),
            "alpha_expert": json.dumps(expert_outputs.get("alpha", "Unavailable")),
            "meta_synthesis": json.dumps(meta_synthesis or {}),
            "action": supervisor_decision.get("action", "HOLD"),
            "direction": supervisor_decision.get("direction", "flat"),
            "confidence": supervisor_decision.get("confidence", 50.0),
            "reasoning": supervisor_decision.get("reasoning", ""),
        })
        return result.model_dump()

    except Exception as exc:
        logger.error(f"Error in LLM-as-a-judge: {exc}")
        return JudgeEvaluation(
            coherent=True,
            logic_score=3,
            missing_data_hallucinated=False,
            contradictions=[],
            explanation=f"Judge fallback due to error: {exc}",
            suggested_action=None,
        ).model_dump()
