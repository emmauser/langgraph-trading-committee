import os
from dotenv import load_dotenv
from supabase_integration import TradingDatabase
import json
from datetime import datetime

# Load environment variables
load_dotenv()


def test_connection():
    """Test basic connection to Supabase"""
    print("=" * 60)
    print("TESTING SUPABASE CONNECTION")
    print("=" * 60)

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")

    if not SUPABASE_URL or not SUPABASE_KEY:
        print("❌ FAILED: Missing credentials in .env file")
        print("\nPlease create a .env file with:")
        print("SUPABASE_URL=your_project_url")
        print("SUPABASE_KEY=your_anon_key")
        return None

    print(f"✅ Found credentials")
    print(f"   URL: {SUPABASE_URL[:30]}...")
    print(f"   Key: {SUPABASE_KEY[:20]}...")

    try:
        db = TradingDatabase(SUPABASE_URL, SUPABASE_KEY)
        print("✅ Successfully connected to Supabase!")
        return db
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return None


def test_session_creation(db):
    """Test creating a user session"""
    print("\n" + "=" * 60)
    print("TESTING SESSION CREATION")
    print("=" * 60)

    try:
        session_id = db.create_user_session(
            holdings={"AAPL": 10, "MSFT": 5},
            cash=1000.0,
            watchlist=["GOOGL", "TSLA"],
            horizon_days=5
        )

        if session_id:
            print(f"✅ Session created successfully!")
            print(f"   Session ID: {session_id}")
            return session_id
        else:
            print("❌ Session creation returned None")
            return None

    except Exception as e:
        print(f"❌ Session creation failed: {e}")
        return None


def test_data_logging(db, session_id):
    """Test logging data fetches"""
    print("\n" + "=" * 60)
    print("TESTING DATA FETCH LOGGING")
    print("=" * 60)

    try:
        # Test successful fetch
        db.log_data_fetch(
            session_id=session_id,
            ticker="AAPL",
            source="yahoo_finance",
            data_type="price",
            raw_data={"price": 150.50, "volume": 1000000},
            success=True
        )
        print("✅ Logged successful data fetch")

        # Test failed fetch
        db.log_data_fetch(
            session_id=session_id,
            ticker="INVALID",
            source="yahoo_finance",
            data_type="price",
            raw_data={},
            success=False,
            error_message="Ticker not found"
        )
        print("✅ Logged failed data fetch")

        return True

    except Exception as e:
        print(f"❌ Data logging failed: {e}")
        return False


def test_expert_analysis(db, session_id):
    """Test saving expert analysis"""
    print("\n" + "=" * 60)
    print("TESTING EXPERT ANALYSIS STORAGE")
    print("=" * 60)

    try:
        analysis_id = db.save_expert_analysis(
            session_id=session_id,
            ticker="AAPL",
            expert_type="news",
            analysis_text="Test analysis for AAPL showing positive sentiment",
            prediction="Rise",
            confidence=75.0,
            reasoning="Strong earnings report and positive market sentiment",
            bias="Bullish"
        )

        if analysis_id:
            print(f"✅ Expert analysis saved!")
            print(f"   Analysis ID: {analysis_id}")
            return True
        else:
            print("❌ Analysis save returned None")
            return False

    except Exception as e:
        print(f"❌ Expert analysis save failed: {e}")
        return False


def test_price_snapshot(db, session_id):
    """Test saving price snapshot"""
    print("\n" + "=" * 60)
    print("TESTING PRICE SNAPSHOT STORAGE")
    print("=" * 60)

    try:
        db.save_price_snapshot(
            session_id=session_id,
            ticker="AAPL",
            price=150.50,
            market_cap=2500000000000,
            volume=75000000,
            pe_ratio=28.5
        )
        print("✅ Price snapshot saved!")
        return True

    except Exception as e:
        print(f"❌ Price snapshot save failed: {e}")
        return False


def test_recommendation(db, session_id):
    """Test saving recommendation"""
    print("\n" + "=" * 60)
    print("TESTING RECOMMENDATION STORAGE")
    print("=" * 60)

    try:
        db.save_recommendation(
            session_id=session_id,
            ticker="AAPL",
            action="BUY",
            reasoning="Strong fundamentals and positive technical signals",
            confidence=80.0,
            priority="HIGH",
            shares=5.0,
            position_size=750.0
        )
        print("✅ Recommendation saved!")
        return True

    except Exception as e:
        print(f"❌ Recommendation save failed: {e}")
        return False


def test_session_update(db, session_id):
    """Test updating session with results"""
    print("\n" + "=" * 60)
    print("TESTING SESSION UPDATE")
    print("=" * 60)

    try:
        recommendations = [
            {
                "ticker": "AAPL",
                "action": "BUY",
                "confidence": 80,
                "priority": "HIGH"
            }
        ]

        db.update_session_results(
            session_id=session_id,
            recommendations=recommendations,
            analysis_summary="Test analysis completed successfully"
        )
        print("✅ Session updated with results!")
        return True

    except Exception as e:
        print(f"❌ Session update failed: {e}")
        return False


def test_query_functions(db):
    """Test querying data"""
    print("\n" + "=" * 60)
    print("TESTING QUERY FUNCTIONS")
    print("=" * 60)

    try:
        # Get recent sessions
        sessions = db.get_session_history(limit=5)
        print(f"✅ Retrieved {len(sessions)} recent sessions")

        if sessions:
            print("\n   Most recent session:")
            latest = sessions[0]
            print(f"   - ID: {latest.get('id')}")
            print(f"   - Created: {latest.get('created_at')}")
            print(f"   - Status: {latest.get('status')}")

        # Get ticker history
        ticker_history = db.get_ticker_analysis_history("AAPL", limit=3)
        print(f"\n✅ Retrieved {len(ticker_history)} AAPL analyses")

        return True

    except Exception as e:
        print(f"❌ Query functions failed: {e}")
        return False


def run_all_tests():
    """Run all tests in sequence"""
    print("\n🚀 STARTING SUPABASE INTEGRATION TESTS\n")

    # Test 1: Connection
    db = test_connection()
    if not db:
        print("\n❌ Cannot proceed without database connection")
        return

    # Test 2: Session creation
    session_id = test_session_creation(db)
    if not session_id:
        print("\n❌ Cannot proceed without session")
        return

    # Run remaining tests
    results = []
    results.append(("Data Logging", test_data_logging(db, session_id)))
    results.append(("Expert Analysis", test_expert_analysis(db, session_id)))
    results.append(("Price Snapshot", test_price_snapshot(db, session_id)))
    results.append(("Recommendation", test_recommendation(db, session_id)))
    results.append(("Session Update", test_session_update(db, session_id)))
    results.append(("Query Functions", test_query_functions(db)))

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status} - {test_name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Your Supabase integration is working perfectly!")
        print(f"\n📝 Test session ID: {session_id}")
        print("You can view this data in your Supabase dashboard under Table Editor")
    else:
        print("\n⚠️ Some tests failed. Please check:")
        print("1. Your database tables are created correctly")
        print("2. Your credentials are correct")
        print("3. Your Supabase project has RLS disabled (for testing)")


if __name__ == "__main__":
    run_all_tests()