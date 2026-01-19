from google import genai
# Import the functions from the other 4 files
from News_Expert import get_news_analysis
from Market_Expert import get_market_analysis
from Alpha_Expert import get_alpha_analysis
from Fundemental_Expert import get_fundamental_analysis
import time

client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


def run_supervisor(ticker):
    print(f"--- Starting Analysis for {ticker} ---")

    # 1. Gather Reports from Experts
    print("1. Consulting News Analyst...")
    news_report = get_news_analysis(ticker)
    time.sleep(4)

    print("2. Consulting Market Analyst...")
    market_report = get_market_analysis(ticker)
    time.sleep(4)

    print("3. Consulting Alpha Expert...")
    alpha_report = get_alpha_analysis(ticker)
    time.sleep(4)

    print("4. Consulting Fundamental Analyst...")
    fund_report = get_fundamental_analysis(ticker)
    time.sleep(4)

    # 2. Synthesize with the Supervisor LLM
    print("5. Supervisor is synthesizing results...")
    time.sleep(4)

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
    Provide a final output in this format:

    FINAL DECISION: [BUY / SELL / HOLD]
    CONFIDENCE SCORE: [0-100%]
    SUMMARY REASONING: [Your synthesis of the experts]
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )

    print("\n" + "=" * 40)
    print("FINAL SUPERVISOR REPORT")
    print("=" * 40)
    print(response.text)


if __name__ == "__main__":
    # You can change the ticker here
    run_supervisor("AAPL")