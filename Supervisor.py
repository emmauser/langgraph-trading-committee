# V2

from google import genai
from perplexipy import PerplexityClient

from News_Expert import get_news_analysis
from Market_Expert import get_market_analysis
from Alpha_Expert import get_alpha_analysis
from Fundemental_Expert import get_fundamental_analysis
import time

# client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")

# Perplexity Key
key = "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"
client = PerplexityClient(key = key)

def run_supervisor(tickers, days_horizon=5, capital=None):
    # Prepare output
    final_reports = ""

    for ticker in tickers:
        ticker = ticker.strip().upper()
        print(f"--- Starting Analysis for {ticker} ---")

        # 1. Gather Reports from Experts
        print("1. Consulting News Analyst...")
        news_report = get_news_analysis([ticker], days_horizon)
        time.sleep(4)

        print("2. Consulting Market Analyst...")
        market_report = get_market_analysis([ticker], days_horizon)
        time.sleep(4)

        print("3. Consulting Alpha Expert...")
        alpha_report = get_alpha_analysis([ticker], days_horizon)
        time.sleep(4)

        print("4. Consulting Fundamental Analyst...")
        fund_report = get_fundamental_analysis([ticker], days_horizon)
        time.sleep(4)

        # 2. Supervisor LLM
        print("5. Supervisor is synthesizing results...")

        prompt = f"""
        You are the Supervisor of a Quantitative Trading Desk.
        You have received reports from 4 specialized experts regarding the stock {ticker}.

        Your Goal: synthesize these reports and provide a final trading recommendation.

        --- Report 1: News Analyst ---
        {news_report}

        --- Report 2: Market Analyst (Price Action) ---
        {market_report}

        --- Report 3: Alpha Expert (Technical Indicators) ---
        {alpha_report}

        --- Report 4: Fundamental Analyst ---
        {fund_report}

        ---
        Instruction:
        Weigh the conflicting evidence. If News and Technicals are negative but Fundamentals are positive, explain your weighting.

        Output format (STRICT):

        [{ticker}]
        FINAL DECISION: [BUY / SELL / HOLD]
        CONFIDENCE SCORE: [0-100%]
        SUMMARY REASONING: [Your synthesis of the experts]
        """

        # response = client.models.generate_content(
        #     model="gemini-2.0-flash",
        #     contents=prompt
        # )

        response = client.query(prompt)
        final_reports += response.strip() + "\n\n"

    # If capital is provided, allocate based on confidence
    if capital:
        final_reports += allocate_capital(final_reports, capital)

    return final_reports


def allocate_capital(report_text, capital):
    """
    Parses the supervisor report and allocates capital proportionally to confidence.
    This is a simple implementation; you can improve parsing logic if needed.
    """
    allocations = []
    lines = report_text.splitlines()

    for line in lines:
        if "FINAL DECISION" in line:
            decision = line.split(":")[1].strip()
        if "CONFIDENCE SCORE" in line:
            # confidence = int(line.split(":")[1].strip().replace("%", ""))
            confidence = int(''.join(filter(str.isdigit, line.split(":")[1])))
            allocations.append((decision, confidence))

    # Normalize confidence
    total_conf = sum([c for _, c in allocations]) or 1
    allocation_text = "\nCapital Allocation:\n"
    for dec, conf in allocations:
        amount = round((conf / total_conf) * capital, 2)
        allocation_text += f"- {dec}: ${amount}\n"

    return allocation_text


if __name__ == "__main__":
    user_input = input("Enter tickers (comma separated): ")
    tickers = user_input.split(",")

    days = input("Enter horizon in days (default 5): ")
    days_horizon = int(days) if days else 5

    capital = input("Enter capital amount (optional): ")
    capital = float(capital) if capital else None

    print(run_supervisor(tickers, days_horizon, capital))
