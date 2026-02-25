"""
Ultimate Trading System - Utility Functions
Common utilities and helper functions
"""

def safe_float(value, default=0.0):
    """Safely convert to float with fallback"""
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default

def safe_int(value, default=0):
    """Safely convert to int with fallback"""
    try:
        return int(value) if value is not None else default
    except (ValueError, TypeError):
        return default

def format_currency(amount):
    """Format currency with proper formatting"""
    return f"${amount:,.2f}"

def format_percentage(value):
    """Format percentage with proper formatting"""
    return f"{value:.1%}"

def truncate_text(text, max_length=100):
    """Truncate text to maximum length"""
    if not text or len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."

def parse_holdings_input(input_string):
    """Parse holdings input string into dictionary"""
    holdings = {}
    
    if not input_string or input_string.strip() == "":
        return holdings
    
    try:
        pairs = input_string.split(',')
        for pair in pairs:
            if ':' in pair:
                ticker, qty = pair.split(':')
                ticker = ticker.strip().upper()
                try:
                    qty = float(qty.strip())
                    if qty > 0:
                        holdings[ticker] = qty
                except ValueError:
                    continue
    except Exception:
        pass
    
    return holdings

def parse_watchlist_input(input_string):
    """Parse watchlist input string into list"""
    watchlist = []
    
    if not input_string or input_string.strip() == "":
        return watchlist
    
    try:
        tickers = input_string.split(',')
        for ticker in tickers:
            ticker = ticker.strip().upper()
            if ticker and len(ticker) > 0:
                watchlist.append(ticker)
    except Exception:
        pass
    
    return watchlist

def calculate_position_size(available_cash, confidence, max_percent=0.25):
    """Calculate recommended position size based on confidence"""
    if not available_cash or available_cash <= 0:
        return 0.0
    
    # Base size is percentage of available cash
    base_size = available_cash * max_percent
    
    # Adjust based on confidence (higher confidence = larger position)
    confidence_multiplier = 0.5 + (confidence * 0.5)  # 0.5 to 1.0 multiplier
    
    recommended_size = base_size * confidence_multiplier
    
    # Don't exceed available cash
    return min(recommended_size, available_cash)

def calculate_risk_score(recommendations, current_holdings):
    """Calculate portfolio risk score"""
    risk_score = 0.0
    
    # Count sell recommendations (reduce risk)
    sell_count = sum(1 for r in recommendations if r['action'] == 'SELL')
    total_recommendations = len(recommendations)
    
    if total_recommendations > 0:
        sell_ratio = sell_count / total_recommendations
        # More sells = lower risk score (portfolio reduction)
        risk_score = 1.0 - sell_ratio
    
    return risk_score

def get_recommendation_summary(recommendations):
    """Get summary statistics of recommendations"""
    if not recommendations:
        return {
            'total': 0,
            'buy': 0,
            'sell': 0,
            'hold': 0,
            'watch': 0,
            'high_priority': 0
            'medium_priority': 0,
            'low_priority': 0
        }
    
    summary = {
        'total': len(recommendations),
        'buy': 0,
        'sell': 0,
        'hold': 0,
        'watch': 0,
        'high_priority': 0,
        'medium_priority': 0,
        'low_priority': 0
    }
    
    for rec in recommendations:
        action = rec.get('action', '').upper()
        priority = rec.get('priority', '').upper()
        
        if action == 'BUY':
            summary['buy'] += 1
        elif action == 'SELL':
            summary['sell'] += 1
        elif action == 'HOLD':
            summary['hold'] += 1
        elif action == 'WATCH':
            summary['watch'] += 1
        
        if priority == 'HIGH':
            summary['high_priority'] += 1
        elif priority == 'MEDIUM':
            summary['medium_priority'] += 1
        elif priority == 'LOW':
            summary['low_priority'] += 1
    
    return summary

def format_recommendation_output(rec):
    """Format single recommendation for display"""
    action = rec.get('action', '').upper()
    ticker = rec.get('ticker', '')
    
    # Choose emoji based on action
    if action == 'BUY':
        emoji = "🟢"
        action_text = "BUY"
    elif action == 'SELL':
        emoji = "🔴"
        action_text = "SELL"
    elif action == 'HOLD':
        emoji = "🟡"
        action_text = "HOLD"
    else:
        emoji = "👁"
        action_text = "WATCH"
    
    lines = [
        f"{emoji} {action_text} {ticker}",
        f"   💭 {rec.get('reason', 'No reasoning provided')}",
        f"   🎯 Confidence: {format_percentage(rec.get('confidence', 0))}",
        f"   ⚡ Priority: {rec.get('priority', 'UNKNOWN')}"
    ]
    
    if 'shares' in rec:
        lines.append(f"   📊 Current Shares: {rec['shares']}")
    
    if 'current_value' in rec:
        lines.append(f"   💰 Current Value: {format_currency(rec['current_value'])}")
    
    if 'shares_to_buy' in rec:
        lines.append(f"   📈 Shares to Buy: {rec['shares_to_buy']:.1f}")
    
    if 'position_value' in rec:
        lines.append(f"   💵 Position Size: {format_currency(rec['position_value'])}")
    
    return "\n".join(lines)

def validate_portfolio_input(holdings, cash, watchlist):
    """Validate user input and return error messages"""
    errors = []
    
    # Validate holdings
    for ticker, shares in holdings.items():
        if not ticker or len(ticker) == 0:
            errors.append(f"Invalid ticker: {ticker}")
        elif shares <= 0:
            errors.append(f"Invalid share count for {ticker}: {shares}")
        elif shares > 1000000:  # Reasonable limit
            errors.append(f"Share count too high for {ticker}: {shares}")
    
    # Validate cash
    if cash < 0:
        errors.append("Cash amount cannot be negative")
    elif cash > 10000000000:  # 100M limit
        errors.append("Cash amount seems unreasonably high")
    
    # Validate watchlist
    for ticker in watchlist:
        if not ticker or len(ticker) == 0:
            errors.append(f"Invalid watchlist ticker: {ticker}")
    
    return errors

def create_error_message(error_text, suggestion=""):
    """Create formatted error message"""
    if suggestion:
        return f"❌ {error_text}\n💡 {suggestion}"
    return f"❌ {error_text}"

def get_system_status():
    """Get system status and capabilities"""
    status = {
        'experts_loaded': [],
        'data_sources': [],
        'features_available': []
    }
    
    # Check available experts
    try:
        from Experts.News_Expert import get_news_analysis
        status['experts_loaded'].append('News Analysis')
    except ImportError:
        pass
    
    try:
        from Experts.Market_Expert import get_market_analysis
        status['experts_loaded'].append('Market Analysis')
    except ImportError:
        pass
    
    try:
        from Experts.Fundemental_Expert import get_fundamental_analysis
        status['experts_loaded'].append('Fundamental Analysis')
    except ImportError:
        pass
    
    try:
        from Experts.Alpha_Expert_Enhanced import get_enhanced_alpha_analysis
        status['experts_loaded'].append('Enhanced Alpha Analysis')
    except ImportError:
        pass
    
    # Check data sources
    try:
        import yfinance as yf
        status['data_sources'].append('Yahoo Finance')
    except ImportError:
        pass
    
    try:
        import perplexipy
        status['data_sources'].append('Perplexity AI')
    except ImportError:
        pass
    
    # Check features
    status['features_available'] = [
        'Multi-Expert Consensus',
        'Risk Management',
        'Portfolio Valuation',
        'Signal Extraction',
        'Position Sizing',
        'Confidence Scoring'
    ]
    
    return status



from perplexipy import PerplexityClient

client = PerplexityClient()

client.