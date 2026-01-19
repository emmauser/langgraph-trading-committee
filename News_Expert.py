from google import genai
from duckduckgo_search import DDGS

# Initialize the client with the NEW library
client = genai.Client(api_key="AIzaSyC1UTyjLKEuKQRfHvY2io_1z02MIpQBRww")


def get_news_analysis(ticker, days_horizon=5):
    """Fetches news and generates a prediction."""
    print(f"Fetching news for {ticker}...")
    news_text = ""

    try:
        # Use DuckDuckGo to get real news (more reliable than yfinance)
        results = DDGS().news(keywords=f"{ticker} stock news", max_results=5)

        if results:
            for item in results:
                title = item.get('title', 'No Title')
                source = item.get('source', 'Unknown Source')
                # 'body' usually contains the snippet/summary
                snippet = item.get('body', 'No summary available.')

                news_text += f"- Title: {title}\n  Source: {source}\n  Summary: {snippet}\n\n"
        else:
            news_text = "No recent news found via search."

    except Exception as e:
        news_text = f"Error fetching news: {str(e)}"


    # prompt = f"""
    # You are a financial News Analyst.
    # Instruction: You are provided with news articles for {ticker}. Please predict how the stock will perform in the next {days_horizon} days.
    #
    # News Articles:
    # {news_text}
    #
    # Your response must strictly follow this format:
    # Reasoning: [Your detailed reasoning based on the news]
    # Prediction: [Rise or Fall or Neutral]
    # """

    prompt = f"""
        You are a financial News Analyst.
        Instruction: You are provided with news articles for AAPL anbd NVDA. Please predict how the stock will perform in the next {days_horizon} days. I have 
        1000$ I want to invest at this moment. If I should buy either of them or both tell me how to distribute my 1000$ investment.

        Fetch news and articles for this context based on yahoo finance and Google News sources in order to give me a response.

        Your response must strictly follow this format:
        Reasoning: [Your detailed reasoning based on the news]
        Prediction: [Rise or Fall or Neutral]
        """

    # NEW CALL SYNTAX
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text.strip()


if __name__ == "__main__":
    print(get_news_analysis("AAPL"))