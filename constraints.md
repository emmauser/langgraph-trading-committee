# System Constraints

This document outlines all constraints enforced throughout the BotFinancier stock prediction system.

---

## 1. Prompt Constraints - Expert LLMs

### 1.1 News Expert (`Experts/News_Expert.py`)
| Constraint | Description |
|-----------|-------------|
| **Use ONLY provided news** | Must only analyze the news provided in the prompt, cannot fetch external data |
| **No external data** | Must not question or add external data not in the prompt |
| **Output format strict** | Must follow exact output format with fields: `[TICKER]`, `**Reasoning:**`, `**Overall Bias:**`, `**Prediction:**`, `**Confidence:**` |

### 1.2 Market Expert (`Experts/Market_Expert.py`)
| Constraint | Description |
|-----------|-------------|
| **Computed data only** | Must treat market data as computed - do NOT question or verify them |
| **Just analyze and predict** | Must not add external context or verify price data |
| **Output format strict** | Must follow exact output format with fields: `[TICKER]`, `**Reasoning:**`, `**Overall Bias:**`, `**Prediction:**`, `**Confidence:**` |

### 1.3 Fundamental Expert (`Experts/Fundemental_Expert.py`)
| Constraint | Description |
|-----------|-------------|
| **Computed data only** | Must treat fundamental data as computed - do NOT question or verify them |
| **Just analyze and predict** | Must not add external context or verify financial metrics |
| **P/E Benchmark awareness** | Must consider Tech sector P/E benchmark of ~25-30 |
| **Debt/Equity risk threshold** | Must flag risk if Debt/Equity > 200 |
| **Output format strict** | Must follow exact output format |

### 1.4 Alpha Expert (`Experts/Alpha_Expert.py`)
| Constraint | Description |
|-----------|-------------|
| **Computed alpha factors** | Must treat all alpha factors as computed - do NOT question or verify them |
| **Just analyze and predict** | Must not add external context |
| **Output format strict** | Must follow exact output format with fields: `[TICKER]`, `**Reasoning:**`, `**Overall Bias:**`, `**Prediction:**`, `**Confidence:**` |

---

## 2. Prompt Constraints - Supervisor LLM

### 2.1 Supervisor Decision (`Models/Supervisor.py`)
| Constraint | Description |
|-----------|-------------|
| **Only use provided data** | Must only use expert data provided in the prompt |
| **No hallucination** | Must NOT make up or hallucinate data if an expert reports "Insufficient data", "Error", or "No price data found" |
| **Treat unavailable experts as N/A** | Must treat experts reporting insufficient data as providing NO USEFUL DATA |
| **Cautious with missing data** | If multiple experts have no data, must be very cautious (low confidence) |
| **Max 2 sentences reasoning** | Reasoning must be brief, maximum 2 sentences |
| **Only mention valid experts** | Reasoning must ONLY mention experts that have valid data |
| **Output format strict** | Must output: `Action: [BUY | SELL | HOLD]`, `Confidence: [0-100%]`, `Reasoning: [max 2 sentences]`, `Direction: [up | down | flat]` |

---

## 3. Input/Portfolio Constraints

### 3.1 User Holdings Validation (`Utils/helpers.py:194-218`)
| Constraint | Value | Error |
|-----------|-------|-------|
| Ticker must exist | Non-empty string | "Invalid ticker" |
| Shares must be positive | > 0 | "Invalid share count" |
| Max shares per ticker | ≤ 1,000,000 | "Share count too high" |
| Cash cannot be negative | ≥ 0 | "Cash amount cannot be negative" |
| Max cash allowed | ≤ 10,000,000,000 ($10B) | "Cash amount seems unreasonably high" |

### 3.2 Max Amount Per Trade (`run.py:97-122`)
| Constraint | Description |
|-----------|-------------|
| **User-defined limit** | User specifies maximum amount per trade |
| **Cannot exceed cash** | Max per trade cannot exceed available cash |
| **Validation error** | System generates error if max per trade > available cash |

---

## 4. Position Sizing Constraints

### 4.1 Configuration Limits (`Config/settings.py`)
| Constraint | Value |
|-----------|-------|
| Max position size | 25% of portfolio (0.25) |
| Base position size | 20% of cash (0.20) |
| Min confidence threshold | 0.60 (60%) for recommendations |
| Max portfolio risk | 15% volatility (0.15) |
| High confidence threshold | 0.80 (80%) |
| Medium confidence threshold | 0.60 (60%) |

### 4.2 Trading Rules (`run.py:497-639`)
| Constraint | Value |
|-----------|-------|
| Holdings with UP direction | Buy 30% of normal allocation |
| Holdings with DOWN direction | Sell 25% of holdings |
| Skip invalid tickers | Skip tickers with no price data |
| Watchlist allocation | Budget split equally among buy signals |
| User max per trade | Respects user-defined max amount per trade |

---

## 5. Risk Management Constraints

### 5.1 Portfolio Risk (`Utils/risk_management.py`)
| Constraint | Threshold | Action |
|-----------|-----------|--------|
| Portfolio risk | > 15% | Warning: reduce position sizes |
| Concentration risk (HHI) | > 0.25 | Warning: diversify |
| Single position size | > 25% | Warning: reduce below 25% |
| Beta exposure | > 1.3 | Warning: high market sensitivity |
| Beta exposure | < 0.7 | Warning: may underperform |
| Sector concentration | > 40% | Warning: diversify sectors |
| Average correlation | > 0.7 | Warning: add uncorrelated assets |

### 5.2 Liquidity Risk (`Utils/risk_management.py:289-329`)
| Days to Liquidate | Score |
|------------------|-------|
| < 1 day | 1.0 (Highly liquid) |
| < 5 days | 0.7 |
| < 20 days | 0.4 |
| > 20 days | 0.1 (Illiquid) |

### 5.3 Kelly Criterion Position Sizing (`Utils/risk_management.py:415-469`)
| Constraint | Description |
|-----------|-------------|
| Kelly fraction safety | Quarter Kelly (0.25 × Kelly) for safety |
| Max size by Kelly | Capped at Kelly fraction |
| Risk adjustment | Reduce position if portfolio already volatile |

---

## 6. Expert Weight Constraints

### 6.1 Default Weights (`Config/settings.py`)
| Expert | Default Weight |
|--------|---------------|
| News | 25% |
| Market | 25% |
| Fundamental | 25% |
| Alpha | 25% |

### 6.2 Fixed Ensemble Weights (`Utils/ensemble_weights.py:496-501`)
| Expert | Fixed Weight |
|--------|-------------|
| News | 20% |
| Market | 30% |
| Alpha | 30% |
| Fundamental | 20% |

### 6.3 Weight Redistribution
| Constraint | Description |
|-----------|-------------|
| Missing experts | Weights redistributed proportionally among available experts |
| Minimum weight floor | 0.05 (5%) minimum per expert |
| Low accuracy penalty | Accuracy < 45% gets 0.5× multiplier |

### 6.4 MetaSynthesizer Constraints (`Utils/ensemble_weights.py`)
| Constraint | Value |
|-----------|-------|
| Disagreement threshold | 0.5 (50%) |
| Dominance threshold | 0.7 (70%) confidence required to override |
| Min confidence (non-flat) | 30% minimum |
| Min confidence (flat) | 15% minimum |
| Direction threshold | ±0.1 to determine direction |

---

## 7. Confidence & Signal Constraints

### 7.1 Parsing Constraints (`run.py:226-278`)
| Constraint | Description |
|-----------|-------------|
| Confidence clamping | Must be between 0.2 (20%) and 1.0 (100%) |
| Confidence > 100 | Divide by 100 if value > 1 |
| Direction mapping | rise/up/bullish/buy → "up", fall/down/bearish/sell → "down", neutral/flat/hold → "flat" |

### 7.2 Expert Data Validation (`Models/Supervisor.py:41-61`)
| Expert | Valid Data Requirements |
|--------|------------------------|
| News | Must have > 50 chars AND not contain "error" |
| Market | Must have > 50 chars AND not contain "error" OR "insufficient" |
| Alpha | Must have > 50 chars AND not contain "error" OR "no price data" |
| Fundamental | Must have > 50 chars AND not contain "error" OR "insufficient" |

### 7.3 Output Clamping
| Value | Min | Max |
|-------|-----|-----|
| Confidence | 0% | 100% |
| Direction | "down" | "up" |

---

## 8. Error Handling Constraints

### 8.1 Expert Errors
| Scenario | Constraint |
|----------|------------|
| News fetch failure | Returns "Error fetching news" |
| Market data empty | Returns "Insufficient market data" with 0% confidence |
| Alpha data empty | Returns "No price data found" with 0% confidence |
| Fundamental fetch failure | Returns "Error" with neutral prediction |

### 8.2 Supervisor Errors (`Models/Supervisor.py:137-145`)
| Scenario | Return Value |
|----------|--------------|
| Any exception | Action: HOLD, Confidence: 0%, Direction: flat |

### 8.3 Price Validation (`run.py:140-158`, `run.py:519-524`)
| Scenario | Action |
|----------|--------|
| Price unavailable | Set price to 0.0 |
| Price ≤ 0 | Skip ticker from recommendations |
| No price data | Print warning, skip from analysis |

---

## 9. Data Processing Constraints

### 9.1 Alpha Factor Constraints (`Experts/Alpha_Expert.py`)
| Factor | Constraint |
|--------|------------|
| Momentum period | 252 days (1 year) or fallback to available data |
| Value Score | 1/P/E or 1/P/B, fallback to 0 if unavailable |
| Dividend Yield | If > 1.0, divide by 100 (convert from raw to decimal) |
| RSI(14) | Default to 50 if unavailable |
| SMA50 | Default to current price if unavailable |
| Beta | Default to 1.0 if unavailable |

### 9.2 Time Constraints
| Constraint | Value |
|-----------|-------|
| Default horizon | 5 days |
| Price history period (Market Expert) | 2 weeks |
| Price history period (Alpha Expert) | 1 year |
| Rate limiting (Market Expert) | 3 second sleep between requests |
| Rate limiting (Alpha Expert) | 2 second sleep between requests |

---

## 10. Output Format Constraints

### 10.1 Expert Output Fields (All Experts)
```
[TICKER]
**Reasoning:**
- [analysis points]
**Overall Bias:** [Bullish | Bearish | Neutral]
**Prediction:** [Rise | Fall | Neutral]
**Confidence:** [0-100%]
```

### 10.2 Supervisor Output Fields
```
Action: [BUY | SELL | HOLD]
Confidence: [0-100%]
Reasoning: [Brief explanation, max 2 sentences]
Direction: [up | down | flat]
```

### 10.3 Recommendation Output
```
- action: BUY | SELL | HOLD | BUY_MORE | SELL_PARTIAL
- direction: up | down | flat
- confidence: 0-100%
- quantity: number of shares
- investment_amount: dollar amount
```

---

## 11. Keyword Detection Constraints

### 11.1 Signal Keywords (`Config/settings.py:50-52`)
| Signal | Keywords |
|--------|----------|
| BUY | bullish, buy, rise, gain, strong, positive |
| SELL | bearish, sell, fall, loss, weak, negative |
| HOLD | neutral, hold, stable, sideways, unchanged |

---

## 12. System Limits

### 12.1 Configuration Limits (`Config/settings.py`)
| Limit | Value |
|-------|-------|
| Max tickers per analysis | 20 |
| Default price on API failure | $100.00 |
| Max recommendations display | 10 |
| Price data period | 2 days |

### 12.2 Risk-Free Rate
| Parameter | Value |
|-----------|-------|
| Risk-free rate | 2% annual |

---

## Summary Table

| Category | Key Constraints |
|----------|-----------------|
| **Max Position** | 25% of portfolio |
| **Min Confidence** | 60% for recommendations |
| **Max Per Trade** | User-defined (cannot exceed cash) |
| **Max Portfolio Risk** | 15% volatility |
| **Sell Threshold** | 25% of holdings |
| **Buy Existing** | 30% of normal allocation |
| **Expert Weights** | News 20%, Market 30%, Alpha 30%, Fundamental 20% |
| **Min Expert Data** | 50 characters minimum |
| **No Hallucination** | Supervisor must not invent data |
| **Max Reasoning** | Supervisor max 2 sentences |
