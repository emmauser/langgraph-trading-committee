"""
Script to clean incorrectly stored JSON data in Supabase
Removes double-escaped JSON strings
"""

import os
import json
from supabase import create_client


def clean_supabase_data():
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        print("Missing SUPABASE_URL or SUPABASE_KEY in environment")
        return

    supabase = create_client(supabase_url, supabase_key)

    def fix_json_field(value):
        if value is None:
            return None
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                return parsed
            except json.JSONDecodeError:
                try:
                    fixed = (
                        value.replace('\\"', '"').replace('"{', "{").replace('}"', "}")
                    )
                    return json.loads(fixed)
                except:
                    return value
        return value

    print("Cleaning supervisor_sessions...")
    sessions = supabase.table("supervisor_sessions").select("*").execute()

    for session in sessions.data:
        updates = {}
        fields_to_fix = [
            "holdings",
            "watchlist",
            "expert_outputs",
            "supervisor_decisions",
        ]

        for field in fields_to_fix:
            if session.get(field):
                fixed = fix_json_field(session[field])
                if fixed != session[field]:
                    updates[field] = fixed

        if updates:
            supabase.table("supervisor_sessions").update(updates).eq(
                "id", session["id"]
            ).execute()
            print(f"  Fixed session {session['id']}")

    print("Cleaning news_data...")
    news_records = supabase.table("news_data").select("*").execute()

    for record in news_records.data:
        updates = {}

        if record.get("articles"):
            fixed = fix_json_field(record["articles"])
            if fixed != record["articles"]:
                updates["articles"] = fixed

        if record.get("tickers_related"):
            fixed = fix_json_field(record["tickers_related"])
            if fixed != record["tickers_related"]:
                updates["tickers_related"] = fixed

        if updates:
            supabase.table("news_data").update(updates).eq("id", record["id"]).execute()
            print(f"  Fixed news record {record['id']}")

    print("Cleaning market_data...")
    market_records = supabase.table("market_data").select("*").execute()

    for record in market_records.data:
        if record.get("price_history"):
            fixed = fix_json_field(record["price_history"])
            if fixed != record["price_history"]:
                supabase.table("market_data").update({"price_history": fixed}).eq(
                    "id", record["id"]
                ).execute()
                print(f"  Fixed market record {record['id']}")

    print("Cleaning alpha_data...")
    alpha_records = supabase.table("alpha_data").select("*").execute()

    jsonb_fields = [
        "momentum",
        "technical",
        "volume",
        "price_patterns",
        "fundamentals",
        "sentiment",
        "options",
        "insider",
        "institutional",
        "analyst",
        "earnings",
        "metadata",
    ]

    for record in alpha_records.data:
        updates = {}
        for field in jsonb_fields:
            if record.get(field):
                fixed = fix_json_field(record[field])
                if fixed != record[field]:
                    updates[field] = fixed

        if updates:
            supabase.table("alpha_data").update(updates).eq(
                "id", record["id"]
            ).execute()
            print(f"  Fixed alpha record {record['id']}")

    print("Done!")


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    clean_supabase_data()
