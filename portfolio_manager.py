#!/usr/bin/env python3
"""
Portfolio Manager Script
Buy/Sell stocks and manage your wallet outside of analysis runs
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

from Supabase.supabase_integration import TradingDatabase
import yfinance as yf


def get_current_price(ticker):
    """Get current price for a ticker"""
    try:
        hist = yf.Ticker(ticker).history(period="5d")
        if not hist.empty:
            return hist["Close"].iloc[-1]
    except Exception as e:
        print(f"Error fetching {ticker}: {e}")
    return None


def show_portfolio(wallet, db=None):
    """Display portfolio details"""
    name = wallet.get("name", "Unknown")
    cash = wallet.get("cash", 0)
    holdings = wallet.get("holdings", {})

    print(f"\n{'=' * 50}")
    print(f"💼 WALLET: {name}")
    print(f"{'=' * 50}")
    print(f"💵 Cash: ${cash:,.2f}")

    if holdings:
        print(f"\n📈 HOLDINGS:")
        print("-" * 40)

        tickers = list(holdings.keys())
        prices = {}
        for t in tickers:
            prices[t] = get_current_price(t)

        total_holdings_value = 0
        for t, qty in holdings.items():
            price = prices.get(t, 0) or 0
            value = qty * price
            total_holdings_value += value
            price_str = f"${price:.2f}" if price else "N/A"
            value_str = f"${value:,.2f}" if price else "N/A"
            print(f"   {t:6} | {qty:8.2f} shares @ {price_str:>10} = {value_str:>12}")

        total_worth = cash + total_holdings_value
        print("-" * 40)
        print(f"📊 Holdings Value: ${total_holdings_value:,.2f}")
        print(f"💰 TOTAL WORTH:    ${total_worth:,.2f}")
    else:
        print("\n📭 No holdings")
        print(f"💰 TOTAL WORTH:    ${cash:,.2f}")

    return wallet


def buy_stock(wallet_name, ticker, quantity, db):
    """Buy stock"""
    ticker = ticker.upper().strip()

    wallet = db.get_wallet_by_name(wallet_name)
    if not wallet:
        print(f"❌ Wallet '{wallet_name}' not found")
        return

    cash = wallet.get("cash", 0)
    holdings = wallet.get("holdings", {})

    price = get_current_price(ticker)
    if not price:
        print(f"❌ Could not fetch price for {ticker}")
        return

    cost = price * quantity

    if cost > cash:
        print(f"❌ Insufficient funds. Need ${cost:,.2f}, have ${cash:,.2f}")
        return

    holdings[ticker] = holdings.get(ticker, 0) + quantity
    cash -= cost

    db.update_wallet(wallet["id"], cash, holdings)
    db.save_portfolio_history(wallet["id"], 0, holdings, cash)

    print(f"\n✅ BOUGHT: {quantity} shares of {ticker} @ ${price:.2f}")
    print(f"   Cost: ${cost:,.2f}")
    print(f"   Remaining cash: ${cash:,.2f}")
    print(f"   New position: {ticker} = {holdings[ticker]:.2f} shares")


def sell_stock(wallet_name, ticker, quantity, db):
    """Sell stock"""
    ticker = ticker.upper().strip()

    wallet = db.get_wallet_by_name(wallet_name)
    if not wallet:
        print(f"❌ Wallet '{wallet_name}' not found")
        return

    cash = wallet.get("cash", 0)
    holdings = wallet.get("holdings", {})

    current_qty = holdings.get(ticker, 0)
    if current_qty < quantity:
        print(
            f"❌ Cannot sell {quantity} shares. Only have {current_qty} shares of {ticker}"
        )
        return

    price = get_current_price(ticker)
    if not price:
        print(f"❌ Could not fetch price for {ticker}")
        return

    revenue = price * quantity

    holdings[ticker] -= quantity
    if holdings[ticker] <= 0:
        del holdings[ticker]

    cash += revenue

    db.update_wallet(wallet["id"], cash, holdings)
    db.save_portfolio_history(wallet["id"], 0, holdings, cash)

    print(f"\n✅ SOLD: {quantity} shares of {ticker} @ ${price:.2f}")
    print(f"   Revenue: ${revenue:,.2f}")
    print(f"   New cash balance: ${cash:,.2f}")


def add_cash(wallet_name, amount, db):
    """Add cash to wallet"""
    wallet = db.get_wallet_by_name(wallet_name)
    if not wallet:
        print(f"❌ Wallet '{wallet_name}' not found")
        return

    cash = wallet.get("cash", 0)
    holdings = wallet.get("holdings", {})

    cash += amount

    db.update_wallet(wallet["id"], cash, holdings)
    db.save_portfolio_history(wallet["id"], 0, holdings, cash)

    print(f"\n✅ Added ${amount:,.2f} to wallet")
    print(f"   New cash balance: ${cash:,.2f}")


def create_wallet(db):
    """Create new wallet"""
    print("\n=== CREATE NEW WALLET ===")
    name = input("Wallet name: ").strip()

    if not name:
        print("❌ Wallet name required")
        return

    existing = db.get_wallet_by_name(name)
    if existing:
        print(f"❌ Wallet '{name}' already exists")
        return

    try:
        cash = float(input("Initial cash ($): ").strip() or "0")
    except:
        cash = 0.0

    wallet_id = db.create_wallet(name, cash, {})
    if wallet_id:
        print(f"\n✅ Wallet '{name}' created with ${cash:,.2f}")
    else:
        print("❌ Failed to create wallet")


def main():
    print("=" * 50)
    print("💼 PORTFOLIO MANAGER")
    print("=" * 50)

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")

    if not SUPABASE_URL or not SUPABASE_KEY:
        print("❌ Supabase credentials not found in .env")
        return

    db = TradingDatabase(SUPABASE_URL, SUPABASE_KEY)

    while True:
        print("\n" + "-" * 50)
        print("1. List all wallets")
        print("2. View portfolio")
        print("3. Buy stock")
        print("4. Sell stock")
        print("5. Add cash")
        print("6. Create new wallet")
        print("7. Exit")

        choice = input("\nSelect option: ").strip()

        if choice == "1":
            wallets = db.get_all_wallets()
            if wallets:
                print("\n📋 Wallets:")
                for w in wallets:
                    print(f"   - {w['name']}: ${w.get('cash', 0):,.2f}")
            else:
                print("No wallets found")

        elif choice == "2":
            name = input("Wallet name: ").strip()
            if name:
                wallet = db.get_wallet_by_name(name)
                if wallet:
                    show_portfolio(wallet, db)
                else:
                    print(f"Wallet '{name}' not found")

        elif choice == "3":
            name = input("Wallet name: ").strip()
            if not name:
                continue
            ticker = input("Ticker symbol: ").strip()
            try:
                qty = float(input("Quantity: ").strip())
            except:
                print("Invalid quantity")
                continue
            if ticker and qty > 0:
                buy_stock(name, ticker, qty, db)

        elif choice == "4":
            name = input("Wallet name: ").strip()
            if not name:
                continue
            ticker = input("Ticker symbol: ").strip()
            try:
                qty = float(input("Quantity: ").strip())
            except:
                print("Invalid quantity")
                continue
            if ticker and qty > 0:
                sell_stock(name, ticker, qty, db)

        elif choice == "5":
            name = input("Wallet name: ").strip()
            if not name:
                continue
            try:
                amount = float(input("Amount to add ($): ").strip())
            except:
                print("Invalid amount")
                continue
            if amount > 0:
                add_cash(name, amount, db)

        elif choice == "6":
            create_wallet(db)

        elif choice == "7":
            print("Goodbye!")
            break


if __name__ == "__main__":
    main()
