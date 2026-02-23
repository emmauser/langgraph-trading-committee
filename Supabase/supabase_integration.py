"""
Supabase Integration Module for Trading System
Handles all database operations for tracking analyses, user inputs, and predictions
"""

import os
from datetime import datetime
from supabase import create_client, Client
import json
from typing import Dict, List, Optional


class TradingDatabase:
    def __init__(self, supabase_url: str, supabase_key: str):
        """Initialize Supabase client"""
        self.supabase: Client = create_client(supabase_url, supabase_key)

    # ==================== USER SESSION TRACKING ====================

    def create_user_session(
        self, holdings: Dict, cash: float, watchlist: List[str], horizon_days: int
    ) -> str:
        """
        Create a new user session when analysis starts
        Returns: session_id
        """
        try:
            session_data = {
                "created_at": datetime.utcnow().isoformat(),
                "holdings": json.dumps(holdings),
                "cash_available": cash,
                "watchlist": json.dumps(watchlist),
                "horizon_days": horizon_days,
                "portfolio_value": sum(holdings.values()) if holdings else 0,
                "status": "in_progress",
            }

            response = (
                self.supabase.table("user_sessions").insert(session_data).execute()
            )
            session_id = response.data[0]["id"]
            print(f"✅ Session created: {session_id}")
            return session_id

        except Exception as e:
            print(f"❌ Error creating session: {e}")
            return None

    def update_session_results(
        self, session_id: str, recommendations: List[Dict], analysis_summary: str
    ):
        """Update session with final recommendations and analysis"""
        try:
            update_data = {
                "recommendations": json.dumps(recommendations),
                "analysis_summary": analysis_summary,
                "status": "completed",
                "completed_at": datetime.utcnow().isoformat(),
            }

            self.supabase.table("user_sessions").update(update_data).eq(
                "id", session_id
            ).execute()
            print(f"✅ Session {session_id} updated with results")

        except Exception as e:
            print(f"❌ Error updating session: {e}")

    # ==================== DATA SOURCE TRACKING ====================

    def log_data_fetch(
        self,
        session_id: str,
        ticker: str,
        source: str,
        data_type: str,
        raw_data: Dict,
        success: bool = True,
        error_message: str = None,
    ):
        """
        Log every data fetch from external sources (Yahoo, FMP, DuckDuckGo, etc.)
        """
        try:
            log_entry = {
                "session_id": session_id,
                "ticker": ticker,
                "source": source,  # 'yahoo_finance', 'fmp', 'duckduckgo', 'perplexity'
                "data_type": data_type,  # 'price', 'news', 'fundamentals', 'technical'
                "raw_data": json.dumps(raw_data),
                "success": success,
                "error_message": error_message,
                "fetched_at": datetime.utcnow().isoformat(),
            }

            self.supabase.table("data_fetches").insert(log_entry).execute()

        except Exception as e:
            print(f"⚠️ Error logging data fetch: {e}")

    # ==================== EXPERT ANALYSIS TRACKING ====================

    def save_expert_analysis(
        self,
        session_id: str,
        ticker: str,
        expert_type: str,
        analysis_text: str,
        prediction: str,
        confidence: float,
        reasoning: str,
        bias: str,
    ):
        """
        Save individual expert analysis (News, Market, Alpha, Fundamental)
        """
        try:
            analysis_data = {
                "session_id": session_id,
                "ticker": ticker,
                "expert_type": expert_type,  # 'news', 'market', 'alpha', 'fundamental'
                "analysis_text": analysis_text,
                "prediction": prediction,  # 'Rise', 'Fall', 'Neutral'
                "confidence": confidence,
                "reasoning": reasoning,
                "bias": bias,  # 'Bullish', 'Bearish', 'Neutral'
                "analyzed_at": datetime.utcnow().isoformat(),
            }

            response = (
                self.supabase.table("expert_analyses").insert(analysis_data).execute()
            )
            return response.data[0]["id"]

        except Exception as e:
            print(f"❌ Error saving expert analysis: {e}")
            return None

    # ==================== PRICE & MARKET DATA ====================

    def save_price_snapshot(
        self,
        session_id: str,
        ticker: str,
        price: float,
        market_cap: Optional[float] = None,
        volume: Optional[float] = None,
        pe_ratio: Optional[float] = None,
    ):
        """Save price snapshot for historical tracking"""
        try:
            price_data = {
                "session_id": session_id,
                "ticker": ticker,
                "price": price,
                "market_cap": market_cap,
                "volume": volume,
                "pe_ratio": pe_ratio,
                "snapshot_time": datetime.utcnow().isoformat(),
            }

            self.supabase.table("price_snapshots").insert(price_data).execute()

        except Exception as e:
            print(f"⚠️ Error saving price snapshot: {e}")

    # ==================== RECOMMENDATIONS TRACKING ====================

    def save_recommendation(
        self,
        session_id: str,
        ticker: str,
        action: str,
        reasoning: str,
        confidence: float,
        priority: str,
        shares: Optional[float] = None,
        position_size: Optional[float] = None,
    ):
        """Save final trading recommendation"""
        try:
            rec_data = {
                "session_id": session_id,
                "ticker": ticker,
                "action": action,  # 'BUY', 'SELL', 'HOLD', 'WATCH'
                "reasoning": reasoning,
                "confidence": confidence,
                "priority": priority,
                "shares": shares,
                "position_size": position_size,
                "recommended_at": datetime.utcnow().isoformat(),
            }

            self.supabase.table("recommendations").insert(rec_data).execute()

        except Exception as e:
            print(f"❌ Error saving recommendation: {e}")

    # ==================== QUERY FUNCTIONS ====================

    def get_session_history(self, limit: int = 10):
        """Retrieve recent user sessions"""
        try:
            response = (
                self.supabase.table("user_sessions")
                .select("*")
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            print(f"❌ Error fetching sessions: {e}")
            return []

    def get_ticker_analysis_history(self, ticker: str, limit: int = 5):
        """Get past analyses for a specific ticker"""
        try:
            response = (
                self.supabase.table("expert_analyses")
                .select("*")
                .eq("ticker", ticker)
                .order("analyzed_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            print(f"❌ Error fetching ticker history: {e}")
            return []

    def get_recommendation_performance(self, session_id: str):
        """Track how recommendations performed (requires price updates)"""
        try:
            # Get recommendations
            recs = (
                self.supabase.table("recommendations")
                .select("*")
                .eq("session_id", session_id)
                .execute()
            )

            return recs.data
        except Exception as e:
            print(f"❌ Error fetching recommendations: {e}")
            return []

    def get_expert_predictions(self, session_id: str, ticker: str):
        """Query expert predictions for a specific ticker in a session"""
        try:
            response = (
                self.supabase.table("expert_analyses")
                .select("prediction, confidence, expert_type")
                .eq("session_id", session_id)
                .eq("ticker", ticker)
                .execute()
            )
            return response.data
        except Exception as e:
            print(f"❌ Error fetching expert predictions: {e}")
            return []


# ==================== DATABASE SCHEMA ====================

SCHEMA_SQL = """
             -- Table 1: User Sessions (Main tracking table)
             CREATE TABLE IF NOT EXISTS user_sessions \
             ( \
                 id \
                 UUID \
                 PRIMARY \
                 KEY \
                 DEFAULT \
                 uuid_generate_v4 \
             ( \
             ),
                 created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                 completed_at TIMESTAMP \
                                      WITH TIME ZONE,
                                          holdings JSONB, -- {"AAPL": 10, "MSFT": 5}
                                          cash_available DECIMAL (15, 2),
                 watchlist JSONB, -- ["GOOGL", "TSLA"]
                 horizon_days INTEGER,
                 portfolio_value DECIMAL \
             ( \
                 15, \
                 2 \
             ),
                 recommendations JSONB, -- Final recommendations
                 analysis_summary TEXT, -- Summary of analysis
                 status VARCHAR \
             ( \
                 20 \
             ) DEFAULT 'in_progress' -- 'in_progress', 'completed', 'error'
                 );

-- Table 2: Data Fetches (Track all external API calls)
             CREATE TABLE IF NOT EXISTS data_fetches \
             ( \
                 id \
                 UUID \
                 PRIMARY \
                 KEY \
                 DEFAULT \
                 uuid_generate_v4 \
             ( \
             ),
                 session_id UUID REFERENCES user_sessions \
             ( \
                 id \
             ),
                 ticker VARCHAR \
             ( \
                 10 \
             ),
                 source VARCHAR \
             ( \
                 50 \
             ), -- 'yahoo_finance', 'fmp', 'duckduckgo', 'perplexity'
                 data_type VARCHAR \
             ( \
                 50 \
             ), -- 'price', 'news', 'fundamentals', 'technical'
                 raw_data JSONB,
                 success BOOLEAN DEFAULT TRUE,
                 error_message TEXT,
                 fetched_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                 );

-- Table 3: Expert Analyses (Individual expert outputs)
             CREATE TABLE IF NOT EXISTS expert_analyses \
             ( \
                 id \
                 UUID \
                 PRIMARY \
                 KEY \
                 DEFAULT \
                 uuid_generate_v4 \
             ( \
             ),
                 session_id UUID REFERENCES user_sessions \
             ( \
                 id \
             ),
                 ticker VARCHAR \
             ( \
                 10 \
             ),
                 expert_type VARCHAR \
             ( \
                 20 \
             ), -- 'news', 'market', 'alpha', 'fundamental'
                 analysis_text TEXT,
                 prediction VARCHAR \
             ( \
                 20 \
             ), -- 'Rise', 'Fall', 'Neutral'
                 confidence DECIMAL \
             ( \
                 5, \
                 2 \
             ),
                 reasoning TEXT,
                 bias VARCHAR \
             ( \
                 20 \
             ), -- 'Bullish', 'Bearish', 'Neutral'
                 analyzed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                 );

-- Table 4: Price Snapshots (Historical price data)
             CREATE TABLE IF NOT EXISTS price_snapshots \
             ( \
                 id \
                 UUID \
                 PRIMARY \
                 KEY \
                 DEFAULT \
                 uuid_generate_v4 \
             ( \
             ),
                 session_id UUID REFERENCES user_sessions \
             ( \
                 id \
             ),
                 ticker VARCHAR \
             ( \
                 10 \
             ),
                 price DECIMAL \
             ( \
                 15, \
                 4 \
             ),
                 market_cap DECIMAL \
             ( \
                 20, \
                 2 \
             ),
                 volume DECIMAL \
             ( \
                 20, \
                 2 \
             ),
                 pe_ratio DECIMAL \
             ( \
                 10, \
                 2 \
             ),
                 snapshot_time TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                 );

-- Table 5: Recommendations (Final trading recommendations)
             CREATE TABLE IF NOT EXISTS recommendations \
             ( \
                 id \
                 UUID \
                 PRIMARY \
                 KEY \
                 DEFAULT \
                 uuid_generate_v4 \
             ( \
             ),
                 session_id UUID REFERENCES user_sessions \
             ( \
                 id \
             ),
                 ticker VARCHAR \
             ( \
                 10 \
             ),
                 action VARCHAR \
             ( \
                 20 \
             ), -- 'BUY', 'SELL', 'HOLD', 'WATCH'
                 reasoning TEXT,
                 confidence DECIMAL \
             ( \
                 5, \
                 2 \
             ),
                 priority VARCHAR \
             ( \
                 10 \
             ), -- 'HIGH', 'MEDIUM', 'LOW'
                 shares DECIMAL \
             ( \
                 15, \
                 4 \
             ),
                 position_size DECIMAL \
             ( \
                 15, \
                 2 \
             ),
                 recommended_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

                 -- For tracking performance (optional, updated later)
                 executed BOOLEAN DEFAULT FALSE,
                 execution_price DECIMAL \
             ( \
                 15, \
                 4 \
             ),
                 outcome VARCHAR \
             ( \
                 20 \
             ), -- 'profitable', 'loss', 'pending'
                 outcome_updated_at TIMESTAMP \
                                          WITH TIME ZONE
                                              );

-- Indexes for better query performance
             CREATE INDEX IF NOT EXISTS idx_sessions_created ON user_sessions(created_at);
             CREATE INDEX IF NOT EXISTS idx_data_fetches_ticker ON data_fetches(ticker);
             CREATE INDEX IF NOT EXISTS idx_expert_ticker ON expert_analyses(ticker);
             CREATE INDEX IF NOT EXISTS idx_recs_session ON recommendations(session_id); \
             """


def setup_database_instructions():
    """Print instructions for setting up Supabase database"""
    print("""
    ╔════════════════════════════════════════════════════════════════╗
    ║           SUPABASE DATABASE SETUP INSTRUCTIONS                 ║
    ╚════════════════════════════════════════════════════════════════╝

    Follow these steps to set up your Supabase database:

    1. Go to your Supabase project dashboard
    2. Click on "SQL Editor" in the left sidebar
    3. Click "New Query"
    4. Copy and paste the SQL schema from above
    5. Click "Run" to create all tables

    6. Get your credentials:
       - Project URL: Settings > API > Project URL
       - API Key: Settings > API > anon/public key

    7. Create a .env file in your project root:
       SUPABASE_URL=your_project_url
       SUPABASE_KEY=your_anon_key

    The schema creates 5 tables:
    ✅ user_sessions - Tracks each analysis run
    ✅ data_fetches - Logs all external API calls
    ✅ expert_analyses - Saves individual expert outputs
    ✅ price_snapshots - Stores price history
    ✅ recommendations - Final trading recommendations
    """)
    print("\n" + "=" * 70)
    print("SQL SCHEMA TO COPY:")
    print("=" * 70 + "\n")
    print(SCHEMA_SQL)


if __name__ == "__main__":
    setup_database_instructions()
