# Configuration for Ultimate Trading System
# Adjust these settings to customize system behavior

# Portfolio Settings
MAX_POSITION_SIZE_PERCENT = 0.25  # Maximum 25% of portfolio in single position
BASE_POSITION_SIZE_PERCENT = 0.20  # Base 20% of cash for new positions
MIN_CONFIDENCE_THRESHOLD = 0.6  # Minimum confidence for recommendations

# Risk Management
MAX_PORTFOLIO_RISK = 0.15  # Maximum 15% portfolio volatility
HIGH_CONFIDENCE_THRESHOLD = 0.8  # High confidence threshold
MEDIUM_CONFIDENCE_THRESHOLD = 0.6  # Medium confidence threshold

import os
from dotenv import load_dotenv

load_dotenv()

# API Keys (loaded from environment variables)
PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY", "")
FINANCIAL_MODELING_PREP_API_KEY = os.getenv("FINANCIAL_MODELING_PREP_API_KEY", "")
FINANCIAL_MODELING_PREP_API_KEY_ALT = os.getenv(
    "FINANCIAL_MODELING_PREP_API_KEY_ALT", ""
)  # Alternative FMP key
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "")
QUANDL_API_KEY = os.getenv("QUANDL_API_KEY", "")
IEX_API_KEY = os.getenv("IEX_API_KEY", "")
GOOGLE_GEMINI_API_KEY = os.getenv("GOOGLE_GEMINI_API_KEY", "")

# Supabase Configuration
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

# Analysis Settings
DEFAULT_TIME_HORIZON = 5  # Default analysis period in days
MAX_TICKERS_PER_ANALYSIS = 20  # Maximum tickers to analyze at once

# Price Data Settings
DEFAULT_PRICE = 100.0  # Default price when API fails
PRICE_DATA_PERIOD = "2d"  # Period for price history

# Expert Weights (Default values)
EXPERT_WEIGHTS = {"news": 0.25, "market": 0.25, "fundamental": 0.25, "alpha": 0.25}

# Display Settings
MAX_RECOMMENDATIONS_TO_SHOW = 10  # Maximum recommendations to display
ENABLE_DEBUG_OUTPUT = False  # Set to True for verbose debugging

# Signal Detection Keywords
BUY_KEYWORDS = ["bullish", "buy", "rise", "gain", "strong", "positive"]
SELL_KEYWORDS = ["bearish", "sell", "fall", "loss", "weak", "negative"]
HOLD_KEYWORDS = ["neutral", "hold", "stable", "sideways", "unchanged"]
