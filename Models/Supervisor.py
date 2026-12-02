import concurrent.futures
import os
from datetime import datetime
from fpdf import FPDF
from langsmith import traceable

# --- CORRECTIF CRITIQUE POUR L'EXÉCUTION PARALLÈLE ---
os.environ["YFINANCE_CACHE_DIR"] = "/tmp/yfinance_cache_null"

from perplexity import Perplexity
from Config.settings import PERPLEXITY_API_KEY

from Experts.News_Expert import get_news_analysis
from Experts.Market_Expert import get_market_analysis
from Experts.Alpha_Expert import get_alpha_analysis
from Experts.Fundemental_Expert import get_fundamental_analysis

# Perplexity Key
client = Perplexity()


@traceable(name="Superviseur LLM - Décision")
def supervisor_llm_decision(ticker, expert_outputs, days_horizon=5):
    """
    Supervisor LLM that analyzes all 4 expert outputs and generates a final trading decision.

    Args:
        ticker: Stock ticker symbol
        expert_outputs: Dict with keys 'news', 'market', 'alpha', 'fund' containing expert analysis results
        days_horizon: Prediction horizon in days

    Returns:
        Dict with 'action' (BUY/SELL/HOLD), 'confidence', 'reasoning', 'direction'
    """
    try:
        news_data = expert_outputs.get("news", "")
        market_data = expert_outputs.get("market", "")
        alpha_data = expert_outputs.get(
            "alpha_enhanced", expert_outputs.get("alpha", "")
        )
        fund_data = expert_outputs.get("fundamental", expert_outputs.get("fund", ""))

        has_news = bool(
            news_data and "error" not in news_data.lower() and len(news_data) > 20
        )
        has_market = bool(
            market_data
            and "error" not in market_data.lower()
            and "insufficient" not in market_data.lower()
            and len(market_data) > 20
        )
        has_alpha = bool(
            alpha_data
            and "error" not in alpha_data.lower()
            and "no price data" not in alpha_data.lower()
            and len(alpha_data) > 20
        )
        has_fund = bool(
            fund_data
            and "error" not in fund_data.lower()
            and "insufficient" not in fund_data.lower()
            and len(fund_data) > 20
        )

        prompt = f"""You are a senior portfolio supervisor analyzing {ticker} for the next {days_horizon} days.

IMPORTANT: Only use the data provided below. If an expert says "Insufficient data", "Error", or "No price data found", treat that expert as providing NO USEFUL DATA - do NOT make up or hallucinate data.

Available expert analyses:

--- NEWS EXPERT ---
{"[DATA UNAVAILABLE - no news found]" if not has_news else news_data}

--- MARKET EXPERT ---
{"[DATA UNAVAILABLE - no market data found]" if not has_market else market_data}

--- ALPHA FACTORS EXPERT ---
{"[DATA UNAVAILABLE - no alpha data found]" if not has_alpha else alpha_data}

--- FUNDAMENTAL EXPERT ---
{"[DATA UNAVAILABLE - no fundamental data found]" if not has_fund else fund_data}

TASK:
Make a trading decision based ONLY on the available data above. If multiple experts have no data, be very cautious (low confidence). Do NOT invent data or analysis that was not provided.

OUTPUT FORMAT (STRICT):
Action: [BUY | SELL | HOLD]
Confidence: [0-100%]
Reasoning: [Brief explanation, max 2 sentences - ONLY mention experts that have valid data]
Direction: [up | down | flat]
"""

        response = client.chat.completions.create(
            model="sonar", messages=[{"role": "user", "content": prompt}]
        )

        result_text = response.choices[0].message.content.strip()

        action = "HOLD"
        confidence = 50.0
        reasoning = "No clear signal from experts"
        direction = "flat"

        for line in result_text.split("\n"):
            line_lower = line.lower().strip()
            if line_lower.startswith("action:"):
                action_text = line.split(":", 1)[1].strip().upper()
                if "BUY" in action_text:
                    action = "BUY"
                elif "SELL" in action_text:
                    action = "SELL"
                else:
                    action = "HOLD"
            elif line_lower.startswith("confidence:"):
                try:
                    conf_str = line.split(":", 1)[1].strip().replace("%", "")
                    confidence = float(conf_str)
                except:
                    pass
            elif line_lower.startswith("reasoning:"):
                reasoning = line.split(":", 1)[1].strip()
            elif line_lower.startswith("direction:"):
                dir_text = line.split(":", 1)[1].strip().lower()
                if "up" in dir_text:
                    direction = "up"
                elif "down" in dir_text:
                    direction = "down"
                else:
                    direction = "flat"

        return {
            "action": action,
            "confidence": confidence,
            "reasoning": reasoning,
            "direction": direction,
            "raw_response": result_text,
        }

    except Exception as e:
        print(f"⚠️ Supervisor LLM error for {ticker}: {e}")
        return {
            "action": "HOLD",
            "confidence": 0.0,
            "reasoning": f"Error in supervisor: {str(e)}",
            "direction": "flat",
            "raw_response": "",
        }


# --- LOGIQUE BASE DE DONNÉES (SUPABASE) ---
_db = None


def get_db():
    global _db
    if _db is None:
        try:
            from Supabase.supabase_integration import TradingDatabase

            supabase_url = os.getenv("SUPABASE_URL")
            supabase_key = os.getenv("SUPABASE_KEY")
            if supabase_url and supabase_key:
                _db = TradingDatabase(supabase_url, supabase_key)
        except ImportError:
            print("⚠️ Module Supabase non trouvé.")
    return _db


def save_supervisor_session(
    portfolio_amount, holdings, watchlist, expert_outputs, supervisor_decisions
):
    db = get_db()
    if db:
        try:
            return db.save_supervisor_session(
                portfolio_amount=portfolio_amount,
                holdings=holdings,
                watchlist=watchlist,
                expert_outputs=expert_outputs,
                supervisor_decisions=supervisor_decisions,
            )
        except Exception as e:
            print(f"❌ Erreur lors de la sauvegarde Supabase : {e}")
    return None


# --- GÉNÉRATION PDF UNIQUE (VUE UTILISATEUR SÉPARÉE) ---
class PDFReport(FPDF):
    def header(self):
        self.set_font("Arial", "B", 15)
        self.cell(0, 10, "BILAN DE RICHESSE IA", 0, 1, "C")
        self.set_font("Arial", "I", 9)
        self.cell(
            0, 10, f"Généré le: {datetime.now().strftime('%d/%m/%Y %H:%M')}", 0, 1, "C"
        )
        self.line(10, 28, 200, 28)
        self.ln(10)

    def chapter_title(self, title):
        self.set_font("Arial", "B", 11)
        self.set_fill_color(240, 240, 240)
        self.cell(0, 8, f" {title}", 0, 1, "L", 1)
        self.ln(3)

    def create_table(self, header, data, col_widths):
        self.set_font("Arial", "B", 9)
        for i, h in enumerate(header):
            self.cell(col_widths[i], 8, h, 1, 0, "C")
        self.ln()
        self.set_font("Arial", "", 8)
        for row in data:
            for i, datum in enumerate(row):
                self.cell(col_widths[i], 8, str(datum), 1, 0, "C")
            self.ln()
        self.ln(5)


def generate_user_report(current_holdings, data_llm, cash_initial, prices, wallet_name):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    date_valeur = datetime.now().strftime("%d/%m/%Y")

    pdf = PDFReport()
    pdf.add_page()

    # 1. VALORISATION (Richesse)
    pdf.chapter_title("1. ÉTAT DE LA RICHESSE ACTUELLE")
    header = ["Ticker", "Qte", "Prix ($)", "Valeur ($)", "Date Info"]
    data_table = []
    total_assets = 0

    for t, q in current_holdings.items():
        p = prices.get(t, 0)
        v = p * q
        total_assets += v
        data_table.append([t, q, f"{p:.2f}", f"{v:.2f}", date_valeur])

    data_table.append(["CASH DISPONIBLE", "-", "-", f"{cash_initial:.2f}", date_valeur])
    pdf.create_table(header, data_table, [35, 20, 35, 45, 45])

    richesse_initiale = total_assets + cash_initial
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 10, f"RICHESSE TOTALE INITIALE : ${richesse_initiale:.2f}", 0, 1, "R")
    pdf.ln(5)

    cash_apres = cash_initial
    header_dec = ["Actif", "Action", "Prédiction", "Qte", "Prix ($)"]

    # 2. ANALYSE DU PORTEFEUILLE ACTUEL
    pdf.chapter_title("2. ANALYSE DU PORTEFEUILLE ACTUEL")
    pdf.set_font("Arial", "", 10)
    pdf.multi_cell(
        0,
        6,
        data_llm.get("portfolio_health", "Aucune analyse disponible.")
        .encode("latin-1", "replace")
        .decode("latin-1"),
    )
    pdf.ln(5)

    data_dec_holdings = []
    for d in data_llm.get("holdings_decisions", []):
        action = str(d.get("action", "HOLD")).upper()
        qty = float(d.get("quantity", 0))
        price = float(d.get("price", 0))

        if "ACHET" in action or "BUY" in action:
            cash_apres -= qty * price
            display_action = "ACHAT"
        elif "VEND" in action or "SELL" in action:
            cash_apres += qty * price
            display_action = "VENTE"
        else:
            display_action = "CONSERVER"

        data_dec_holdings.append(
            [
                d.get("ticker", ""),
                display_action,
                d.get("prediction_trend", "N/A"),
                str(qty),
                f"{price:.2f}",
            ]
        )

    if data_dec_holdings:
        pdf.create_table(header_dec, data_dec_holdings, [35, 35, 35, 35, 40])
    else:
        pdf.set_font("Arial", "I", 9)
        pdf.cell(0, 10, "Aucun actif dans le portefeuille principal.", 0, 1)
        pdf.ln(2)

    # 3. ANALYSE DE LA WATCHLIST
    pdf.chapter_title("3. OPPORTUNITÉS DE LA WATCHLIST")
    pdf.set_font("Arial", "", 10)
    pdf.multi_cell(
        0,
        6,
        data_llm.get("watchlist_analysis", "Aucune analyse disponible.")
        .encode("latin-1", "replace")
        .decode("latin-1"),
    )
    pdf.ln(5)

    data_dec_watchlist = []
    for d in data_llm.get("watchlist_decisions", []):
        action = str(d.get("action", "WATCH")).upper()
        qty = float(d.get("quantity", 0))
        price = float(d.get("price", 0))

        if "ACHET" in action or "BUY" in action:
            cash_apres -= qty * price
            display_action = "ACHAT"
        else:
            display_action = "OBSERVER"

        data_dec_watchlist.append(
            [
                d.get("ticker", ""),
                display_action,
                d.get("prediction_trend", "N/A"),
                str(qty),
                f"{price:.2f}",
            ]
        )

    if data_dec_watchlist:
        pdf.create_table(header_dec, data_dec_watchlist, [35, 35, 35, 35, 40])
    else:
        pdf.set_font("Arial", "I", 9)
        pdf.cell(0, 10, "Aucun actif dans la watchlist.", 0, 1)
        pdf.ln(2)

    # 4. SYNTHÈSE AVANT / APRÈS EXÉCUTION
    pdf.chapter_title("4. SYNTHÈSE AVANT / APRES EXECUTION")

    richesse_apres = richesse_initiale
    delta_richesse = richesse_apres - richesse_initiale
    delta_cash = cash_apres - cash_initial

    header_synth = ["Indicateur", "Avant Execution", "Apres Execution", "Delta"]
    data_synth = [
        [
            "Total Richesse ($)",
            f"{richesse_initiale:.2f}",
            f"{richesse_apres:.2f}",
            f"{delta_richesse:.2f}",
        ],
        [
            "Cash Disponible ($)",
            f"{cash_initial:.2f}",
            f"{cash_apres:.2f}",
            f"{delta_cash:+.2f}",
        ],
    ]

    pdf.create_table(header_synth, data_synth, [55, 45, 45, 35])

    # SAUVEGARDE
    os.makedirs("wallets/" + wallet_name + "/Rapports_Utilisateurs", exist_ok=True)
    filename = (
        f"wallets/{wallet_name}/Rapports_Utilisateurs/Bilan_Richesse_{timestamp}.pdf"
    )
    pdf.output(filename)
    return filename


# --- LOGIQUE EXPERTS ---
def run_expert_task(expert_func, ticker, days_horizon):
    try:
        return expert_func([ticker], days_horizon)
    except Exception as e:
        return f"Erreur: {str(e)}"


def get_single_ticker_intelligence(ticker, days_horizon):
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        f_news = executor.submit(
            run_expert_task, get_news_analysis, ticker, days_horizon
        )
        f_mkt = executor.submit(
            run_expert_task, get_market_analysis, ticker, days_horizon
        )
        f_alpha = executor.submit(
            run_expert_task, get_alpha_analysis, ticker, days_horizon
        )
        f_fund = executor.submit(
            run_expert_task, get_fundamental_analysis, ticker, days_horizon
        )
        return {
            "news": f_news.result(),
            "market": f_mkt.result(),
            "alpha": f_alpha.result(),
            "fund": f_fund.result(),
        }


def get_expert_briefs_parallel(tickers, days_horizon):
    expert_data = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_ticker = {
            executor.submit(get_single_ticker_intelligence, t, days_horizon): t
            for t in tickers
        }
        for future in concurrent.futures.as_completed(future_to_ticker):
            expert_data[future_to_ticker[future]] = future.result()
    return expert_data

@traceable(name="Génération Bilan LLM")
def generate_llm_summary(cash, holdings, watchlist, recs, prices):
    import json
    prompt_pdf = f"""
    En tant que Portfolio Manager, génère l'audit final de RICHESSE en FRANÇAIS.
    Tu dois SEPARER l'analyse des actifs du portefeuille de ceux de la watchlist.
    
    Cash : ${cash}
    Portefeuille (Quantités détenues) : {list(holdings.keys())}
    Watchlist (Actifs surveillés) : {watchlist}
    Recommandations calculées : {json.dumps(recs)}

    Tu DOIS retourner un JSON STRICT avec cette structure exacte, SANS AUCUN texte introductif :
    {{
        "portfolio_health": "Paragraphe sur l'état des actifs actuellement dans le portefeuille.",
        "holdings_decisions": [
            {{
                "ticker": "AAPL",
                "price": 0.0,
                "action": "ACHETER/VENDRE/CONSERVER",
                "prediction_trend": "Rise/Fall/Neutral",
                "quantity": 1.5
            }}
        ],
        "watchlist_analysis": "Paragraphe sur les opportunités identifiées dans la watchlist.",
        "watchlist_decisions": [
            {{
                "ticker": "TSLA",
                "price": 0.0,
                "action": "ACHETER/OBSERVER",
                "prediction_trend": "Rise/Fall/Neutral",
                "quantity": 0
            }}
        ]
    }}
    Note : 
    - Place les actifs de la liste 'Portefeuille' UNIQUEMENT dans 'holdings_decisions'.
    - Place les actifs de la liste 'Watchlist' UNIQUEMENT dans 'watchlist_decisions'.
    - Utilise les quantités fournies dans les 'Recommandations calculées'.
    """
    pdf_response = client.chat.completions.create(
        model="sonar", messages=[{"role": "user", "content": prompt_pdf}]
    )
    pdf_response = pdf_response.choices[0].message.content

    # Nettoyage robuste
    clean_json = pdf_response.strip()
    start_idx = clean_json.find("{")
    end_idx = clean_json.rfind("}")

    if start_idx != -1 and end_idx != -1:
        clean_json = clean_json[start_idx : end_idx + 1]
    else:
        raise ValueError("JSON introuvable dans la réponse de l'IA.")

    pdf_data = json.loads(clean_json)

    # Injection sécurisée des vrais prix du marché (Portefeuille + Watchlist)
    all_decisions = pdf_data.get("holdings_decisions", []) + pdf_data.get(
        "watchlist_decisions", []
    )
    for dec in all_decisions:
        t = dec.get("ticker")
        if t in prices:
            dec["price"] = prices[t]
            
    return pdf_data

