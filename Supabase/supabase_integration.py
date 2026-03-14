"""
Supabase Integration Module for Trading System - New Architecture
Only uses new tables: news_data, market_data, fundamental_data, alpha_data, supervisor_sessions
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

    # ==================== EXPERT RAW DATA TABLES ====================

    def save_news_data(
        self,
        session_id: str,
        ticker: str,
        articles: List[Dict],
        tickers_related: List[str] = None,
    ):
        """Save raw news data fetched by News Expert"""
        try:
            news_data = {
                "session_id": session_id,
                "ticker": ticker,
                "articles": articles,
                "tickers_related": tickers_related or [],
                "fetched_at": datetime.utcnow().isoformat(),
            }
            self.supabase.table("news_data").insert(news_data).execute()
        except Exception as e:
            print(f"❌ Error saving news data: {e}")

    def save_market_data(
        self,
        session_id: str,
        ticker: str,
        price_history: List[Dict],
        trend: str,
        volatility: float,
    ):
        """Save raw market data fetched by Market Expert"""
        try:
            market_data = {
                "session_id": session_id,
                "ticker": ticker,
                "price_history": price_history,
                "trend": trend,
                "volatility": volatility,
                "fetched_at": datetime.utcnow().isoformat(),
            }
            self.supabase.table("market_data").insert(market_data).execute()
        except Exception as e:
            print(f"❌ Error saving market data: {e}")

    def save_fundamental_data(
        self,
        session_id: str,
        ticker: str,
        market_cap: float = None,
        price: float = None,
        pe_ratio: float = None,
        debt_equity: float = None,
        revenue_growth: float = None,
        sector: str = None,
    ):
        """Save raw fundamental data fetched by Fundamental Expert"""
        try:
            fundamental_data = {
                "session_id": session_id,
                "ticker": ticker,
                "market_cap": market_cap,
                "price": price,
                "pe_ratio": pe_ratio,
                "debt_equity": debt_equity,
                "revenue_growth": revenue_growth,
                "sector": sector,
                "fetched_at": datetime.utcnow().isoformat(),
            }
            self.supabase.table("fundamental_data").insert(fundamental_data).execute()
        except Exception as e:
            print(f"❌ Error saving fundamental data: {e}")

    def save_alpha_data(
        self,
        session_id: str,
        ticker: str,
        alpha_factors: Dict,
    ):
        """Save raw alpha factors fetched by Alpha Expert Enhanced"""
        try:
            alpha_data = {
                "session_id": session_id,
                "ticker": ticker,
                "momentum": alpha_factors.get("momentum", {}),
                "technical": alpha_factors.get("technical", {}),
                "volume": alpha_factors.get("volume", {}),
                "price_patterns": alpha_factors.get("price_patterns", {}),
                "fundamentals": alpha_factors.get("fundamentals", {}),
                "sentiment": alpha_factors.get("sentiment", {}),
                "options": alpha_factors.get("options", {}),
                "insider": alpha_factors.get("insider", {}),
                "institutional": alpha_factors.get("institutional", {}),
                "analyst": alpha_factors.get("analyst", {}),
                "earnings": alpha_factors.get("earnings", {}),
                "metadata": alpha_factors.get("metadata", {}),
                "fetched_at": datetime.utcnow().isoformat(),
            }
            self.supabase.table("alpha_data").insert(alpha_data).execute()
        except Exception as e:
            print(f"❌ Error saving alpha data: {e}")

    # ==================== SUPERVISOR SESSION TABLE ====================

    def save_supervisor_session(
        self,
        portfolio_amount: float,
        holdings: Dict,
        watchlist: List[str],
        expert_outputs: Dict[str, Dict[str, str]],
        supervisor_decisions: Dict[str, Dict],
    ) -> str:
        """
        Save complete supervisor session in a single row.
        - portfolio_amount: cash available
        - holdings: current positions {ticker: shares}
        - watchlist: tickers to watch/consider
        - expert_outputs: {ticker: {expert_type: prediction}}
          e.g. {"AAPL": {"news": "Rise", "market": "Fall", "alpha": "Rise", "fundamental": "Neutral"}}
        - supervisor_decisions: {ticker: {action, reasoning, confidence}}
        """
        try:
            session_data = {
                "created_at": datetime.utcnow().isoformat(),
                "portfolio_amount": portfolio_amount,
                "holdings": holdings,
                "watchlist": watchlist,
                "expert_outputs": expert_outputs,
                "supervisor_decisions": supervisor_decisions,
            }
            response = (
                self.supabase.table("supervisor_sessions")
                .insert(session_data)
                .execute()
            )
            session_id = response.data[0]["id"]
            print(f"✅ Supervisor session saved: {session_id}")
            return session_id
        except Exception as e:
            print(f"❌ Error saving supervisor session: {e}")
            return None

    def get_supervisor_session(self, session_id: str):
        """Retrieve a supervisor session"""
        try:
            response = (
                self.supabase.table("supervisor_sessions")
                .select("*")
                .eq("id", session_id)
                .execute()
            )
            return response.data[0] if response.data else None
        except Exception as e:
            print(f"❌ Error fetching supervisor session: {e}")
            return None

    def get_recent_sessions(self, limit: int = 10):
        """Retrieve recent supervisor sessions"""
        try:
            response = (
                self.supabase.table("supervisor_sessions")
                .select("*")
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            print(f"❌ Error fetching sessions: {e}")
            return []

    def update_supervisor_session(
        self,
        session_id: str,
        expert_outputs: Dict[str, Dict[str, str]],
        supervisor_decisions: Dict[str, Dict],
    ):
        """Update an existing supervisor session with expert outputs and decisions"""
        try:
            update_data = {
                "expert_outputs": expert_outputs,
                "supervisor_decisions": supervisor_decisions,
            }
            self.supabase.table("supervisor_sessions").update(update_data).eq(
                "id", session_id
            ).execute()
            print(f"✅ Supervisor session updated: {session_id}")
            return True
        except Exception as e:
            print(f"❌ Error updating supervisor session: {e}")
            return False

    # ==================== WALLET/PORTFOLIO MANAGEMENT ====================

    def create_wallet(
        self,
        wallet_name: str,
        initial_cash: float = 0.0,
        holdings: Dict[str, float] = None,
    ) -> str:
        """Create a new wallet/portfolio"""
        try:
            wallet_data = {
                "name": wallet_name,
                "cash": initial_cash,
                "holdings": holdings or {},
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat(),
            }
            response = self.supabase.table("wallets").insert(wallet_data).execute()
            wallet_id = response.data[0]["id"]
            print(f"✅ Wallet '{wallet_name}' created with ID: {wallet_id}")
            return wallet_id
        except Exception as e:
            print(f"❌ Error creating wallet: {e}")
            return None

    def get_wallet_by_name(self, wallet_name: str):
        """Get wallet by name"""
        try:
            response = (
                self.supabase.table("wallets")
                .select("*")
                .eq("name", wallet_name)
                .execute()
            )
            return response.data[0] if response.data else None
        except Exception as e:
            print(f"❌ Error fetching wallet: {e}")
            return None

    def update_wallet(
        self, wallet_id: str, cash: float = None, holdings: Dict[str, float] = None
    ):
        """Update wallet cash and/or holdings"""
        try:
            update_data = {"updated_at": datetime.utcnow().isoformat()}
            if cash is not None:
                update_data["cash"] = cash
            if holdings is not None:
                update_data["holdings"] = holdings

            self.supabase.table("wallets").update(update_data).eq(
                "id", wallet_id
            ).execute()
            print(f"✅ Wallet updated successfully")
            return True
        except Exception as e:
            print(f"❌ Error updating wallet: {e}")
            return False

    def get_all_wallets(self):
        """Get all wallets"""
        try:
            response = self.supabase.table("wallets").select("*").execute()
            return response.data
        except Exception as e:
            print(f"❌ Error fetching wallets: {e}")
            return []

    def delete_wallet(self, wallet_id: str):
        """Delete a wallet"""
        try:
            self.supabase.table("wallets").delete().eq("id", wallet_id).execute()
            print(f"✅ Wallet deleted successfully")
            return True
        except Exception as e:
            print(f"❌ Error deleting wallet: {e}")
            return False

    def save_portfolio_history(
        self,
        wallet_id: str,
        portfolio_value: float,
        holdings: Dict[str, float],
        cash: float,
    ):
        """Save portfolio snapshot for history tracking"""
        try:
            history_data = {
                "wallet_id": wallet_id,
                "portfolio_value": portfolio_value,
                "holdings": holdings,
                "cash": cash,
                "recorded_at": datetime.utcnow().isoformat(),
            }
            self.supabase.table("portfolio_history").insert(history_data).execute()
            return True
        except Exception as e:
            print(f"❌ Error saving portfolio history: {e}")
            return False

    def get_portfolio_history(self, wallet_id: str, limit: int = 30):
        """Get portfolio history"""
        try:
            response = (
                self.supabase.table("portfolio_history")
                .select("*")
                .eq("wallet_id", wallet_id)
                .order("recorded_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data
        except Exception as e:
            print(f"❌ Error fetching portfolio history: {e}")
            return []


# ==================== DATABASE SCHEMA ====================

SCHEMA_SQL = """
-- Table 1: News Data
CREATE TABLE IF NOT EXISTS news_data (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id VARCHAR(100),
    ticker VARCHAR(10),
    articles JSONB,
    tickers_related JSONB,
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Table 2: Market Data
CREATE TABLE IF NOT EXISTS market_data (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id VARCHAR(100),
    ticker VARCHAR(10),
    price_history JSONB,
    trend VARCHAR(20),
    volatility DECIMAL(10, 6),
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Table 3: Fundamental Data
CREATE TABLE IF NOT EXISTS fundamental_data (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id VARCHAR(100),
    ticker VARCHAR(10),
    market_cap DECIMAL(20, 2),
    price DECIMAL(15, 4),
    pe_ratio DECIMAL(10, 2),
    debt_equity DECIMAL(10, 2),
    revenue_growth DECIMAL(10, 4),
    sector VARCHAR(100),
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Table 4: Alpha Data
CREATE TABLE IF NOT EXISTS alpha_data (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id VARCHAR(100),
    ticker VARCHAR(10),
    momentum JSONB,
    technical JSONB,
    volume JSONB,
    price_patterns JSONB,
    fundamentals JSONB,
    sentiment JSONB,
    options JSONB,
    insider JSONB,
    institutional JSONB,
    analyst JSONB,
    earnings JSONB,
    metadata JSONB,
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Table 5: Supervisor Sessions
CREATE TABLE IF NOT EXISTS supervisor_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    portfolio_amount DECIMAL(15, 2),
    holdings JSONB,
    watchlist JSONB,
    expert_outputs JSONB,
    supervisor_decisions JSONB
);

-- Table 6: Wallets (User Portfolios)
CREATE TABLE IF NOT EXISTS wallets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) UNIQUE NOT NULL,
    cash DECIMAL(15, 2) DEFAULT 0,
    holdings JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Table 7: Portfolio History
CREATE TABLE IF NOT EXISTS portfolio_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    wallet_id UUID REFERENCES wallets(id) ON DELETE CASCADE,
    portfolio_value DECIMAL(15, 2),
    holdings JSONB,
    cash DECIMAL(15, 2),
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_news_ticker ON news_data(ticker);
CREATE INDEX IF NOT EXISTS idx_market_ticker ON market_data(ticker);
CREATE INDEX IF NOT EXISTS idx_fundamental_ticker ON fundamental_data(ticker);
CREATE INDEX IF NOT EXISTS idx_alpha_ticker ON alpha_data(ticker);
CREATE INDEX IF NOT EXISTS idx_supervisor_created ON supervisor_sessions(created_at);
"""


def setup_database_instructions():
    """Print instructions for setting up Supabase database"""
    print("""
    ============================================================
           SUPABASE DATABASE SETUP INSTRUCTIONS
    ============================================================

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

    The schema creates 5 tables (new architecture):
    - news_data - Raw news from News Expert
    - market_data - Raw market data from Market Expert
    - fundamental_data - Raw fundamentals from Fundamental Expert
    - alpha_data - Raw alpha factors from Alpha Expert Enhanced
    - supervisor_sessions - Complete session with expert outputs and decisions
    """)
    print("\n" + "=" * 70)
    print("SQL SCHEMA TO COPY:")
    print("=" * 70 + "\n")
    print(SCHEMA_SQL)


if __name__ == "__main__":
    setup_database_instructions()
