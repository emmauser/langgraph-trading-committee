# 🧠 Mon Système de Trading IA — Expliqué comme à un enfant de 10 ans

> **Ce document explique TOUTE la nouvelle architecture, étape par étape, avec des analogies simples et des exemples concrets.**
> Exemple utilisé tout au long : on analyse l'action **NVDA** (NVIDIA), avec **10 000 $ de cash** disponible.

---

## 🏗️ Vue d'ensemble : C'est quoi le système ?

Imagine que tu veux savoir si tu dois **acheter, vendre ou garder** une action en bourse.

Plutôt que de décider tout seul, tu appelles **4 spécialistes** (des experts), tu leur demandes leur avis, tu demandes à un **chef** de synthétiser, puis à un **auditeur** de vérifier que le chef n'a pas dit n'importe quoi. Enfin, un **gestionnaire de risques** te dit combien d'actions tu peux te permettre d'acheter.

C'est exactement ce que fait le système — mais avec des **intelligences artificielles** à la place des humains.

```
Toi (Streamlit)
    ↓
Réceptionniste (FastAPI Backend)
    ↓
4 Experts analysent chacun leur domaine
    ↓
Le Synthétiseur additionne les avis (maths pures)
    ↓
Le Chef décide : BUY / SELL / HOLD
    ↓
L'Auditeur vérifie que le Chef n'est pas incohérent
    ↓
Le Gestionnaire de Risques calcule COMBIEN acheter
    ↓
Résultat : PDF + tableau + sauvegarde en base de données
    ↓ (le lendemain)
L'Évaluateur vérifie si on avait raison
```

---

## 🖥️ Étape 0 — L'Interface Streamlit (ce que TU vois)

### C'est quoi ?
C'est la page web que tu ouvres dans ton navigateur. C'est là où tu tapes tes informations.

### Qu'est-ce que tu rentres ?

| Champ | Exemple | Ce que ça veut dire |
|---|---|---|
| **Nom du wallet** | `mon_portefeuille` | Le nom de ton compte fictif |
| **Cash disponible** | `10 000 $` | L'argent que tu peux dépenser |
| **Holdings** | `NVDA:10, AAPL:5` | Tu as déjà 10 actions NVIDIA et 5 Apple |
| **Watchlist** | `TSLA, MSFT` | Les actions que tu surveilles mais que tu n'as pas encore |
| **Horizon** | `5 jours` | Tu veux une prédiction sur les 5 prochains jours |
| **Max par trade** | `2 000 $` | Tu ne veux pas dépenser plus de 2000$ en une seule fois |

### Ce que Streamlit NE fait PAS (dans la nouvelle archi)
❌ Streamlit ne parle **jamais directement** aux intelligences artificielles.  
❌ Streamlit ne va **jamais chercher** des données boursières (yfinance).  
❌ Streamlit ne touche **jamais** à la base de données Supabase directement.

> 💡 **Analogie :** Streamlit c'est comme le comptoir d'accueil d'un hôpital. Tu donnes tes informations à l'accueil, et l'accueil les transmet aux médecins. Tu ne vas pas directement dans la salle d'opération.

### Ce que Streamlit fait
✅ Elle envoie toutes tes informations au **Backend FastAPI** via un seul appel réseau : `POST /analyze`  
✅ Elle affiche les résultats quand le backend lui répond  
✅ Elle montre les graphiques de performance, le PDF, les recommandations

---

## 📮 Étape 1 — Le Backend FastAPI (le réceptionniste)

### C'est quoi ?
C'est un serveur Python (FastAPI) qui reçoit ta demande depuis Streamlit et orchestre tout le reste.

### Ce qu'il fait en premier : vérifier et charger ton wallet

```python
# Exemple de ce qui se passe dans le backend

# 1. Reçoit les données de Streamlit
portefeuille = {
    "wallet_name": "mon_portefeuille",
    "cash": 10_000,
    "holdings": {"NVDA": 10, "AAPL": 5},
    "watchlist": ["TSLA", "MSFT"],
    "horizon": 5,
    "max_per_trade": 2000
}

# 2. Vérifie si ce wallet existe dans Supabase
wallet_existant = supabase.get_wallet("mon_portefeuille")

# 3. Si oui → charge les vraies données (au cas où le cash aurait changé)
# 4. Si non → crée un nouveau wallet dans Supabase
```

### La base de données Supabase 🗄️

Supabase c'est une **base de données PostgreSQL dans le cloud**. Elle stocke :

| Table | Ce qu'elle contient |
|---|---|
| `wallets` | Ton nom, ton cash, tes actions détenues |
| `sessions` | Chaque analyse que tu as lancée (avec date, décisions, etc.) |
| `evaluation_history` | Les performances passées (est-ce qu'on avait raison ?) |
| `expert_weights` | Les poids de chaque expert (mis à jour automatiquement) |

> 💡 **Analogie :** Supabase c'est le **dossier médical** de l'hôpital. Toutes tes informations sont sauvegardées là. Le réceptionniste y accède pour connaître ton historique.

### Ce que le Backend prépare pour la suite

Une fois le wallet chargé, le backend crée un objet qu'on appelle **`PortfolioState`** — c'est comme un dossier qui va suivre ton analyse du début à la fin :

```python
PortfolioState = {
    "wallet_id": "uuid-123",
    "cash": 10_000,
    "holdings": {"NVDA": 10, "AAPL": 5},
    "watchlist": ["TSLA", "MSFT"],
    "horizon_days": 5,
    "max_per_trade": 2000,
    "tickers_to_analyze": ["NVDA", "AAPL", "TSLA", "MSFT"],  # holdings + watchlist
    "expert_outputs": {},        # sera rempli par les experts
    "supervisor_decisions": {},  # sera rempli par le Supervisor
    "judge_evaluations": {},     # sera rempli par le Judge
    "final_recommendations": [], # sera rempli par le Risk Engine
    "retry_counts": {}           # compteur de retries pour le Judge
}
```

> 💡 **Analogie :** C'est le **dossier médical** que le médecin va emporter partout avec lui pendant toute la consultation.

---

## 🔀 Étape 2 — LangGraph lance tout en parallèle (le chef d'orchestre)

### C'est quoi LangGraph ?
LangGraph est une bibliothèque Python qui permet de créer des **graphes d'agents IA**. Un graphe, c'est un ensemble de cases (nœuds) reliées par des flèches (arêtes). Le système passe d'une case à l'autre selon des règles.

> 💡 **Analogie :** LangGraph c'est le **planning de l'hôpital** : il dit "d'abord tu vas chez le cardiologue, ensuite chez le radiologue, ensuite le médecin généraliste regroupe tout". Il gère l'ordre et la coordination.

### Le Fan-out : analyser tous les tickers en parallèle

Pour **chaque ticker** (NVDA, AAPL, TSLA, MSFT), LangGraph crée un **sous-graphe indépendant** qui s'exécute en même temps que les autres.

```
PortfolioState
     ↓ Fan-out via Send()
  ┌──────────────┬──────────────┬──────────────┬──────────────┐
  │   NVDA       │   AAPL       │   TSLA       │   MSFT       │
  │ (sous-graphe)│ (sous-graphe)│ (sous-graphe)│ (sous-graphe)│
  └──────────────┴──────────────┴──────────────┴──────────────┘
                            (en parallèle)
     ↓ Fan-in : on regroupe tous les résultats
  Risk Engine global (voit TOUT)
```

**Pourquoi en parallèle ?** Pour aller vite. Au lieu d'analyser NVDA, puis attendre la fin, puis analyser AAPL... on les analyse tous en même temps. Sur 4 tickers, ça divise le temps par ~4.

---

## 🤖 Étape 3 — Les 4 Agents Experts (les spécialistes)

Pour chaque ticker, 4 agents IA s'occupent chacun d'un domaine différent. Ils tournent **en parallèle entre eux** à l'intérieur du sous-graphe.

### Comment un agent expert fonctionne-t-il ?

Chaque expert est un **agent LangChain** avec des **outils MCP**. Voici ce que ça veut dire :

**LangChain** gère :
- Le LLM (l'intelligence artificielle)
- Les prompts (les instructions)
- La structure de la réponse (Pydantic)
- La traçabilité (LangSmith)

**Les outils MCP** sont des fonctions que l'agent peut appeler pour aller chercher des données. L'agent décide **lui-même** quels outils appeler et combien de fois.

> 💡 **Analogie :** L'agent expert c'est un médecin spécialiste qui a accès à des machines de diagnostic. Le médecin décide lui-même quels examens commander. L'IA décide elle-même quelles données aller chercher.

### La boucle ReAct (comment l'agent pense)

ReAct = **Rea**son + A**ct**. L'agent alterne entre "je réfléchis" et "j'agis" :

```
Agent (IA) : "Je dois analyser NVDA sur 5 jours. Je vais d'abord chercher les news."
   → Appelle l'outil MCP : get_news("NVDA", max_results=5)
   → Reçoit : [{"titre": "NVIDIA signe avec Microsoft", "source": "Reuters"}, ...]

Agent (IA) : "Intéressant. Je vais aussi chercher les news sur l'IA en général."
   → Appelle l'outil MCP : search_web("NVIDIA AI GPU 2026")
   → Reçoit : [...]

Agent (IA) : "J'ai assez d'informations. Je peux maintenant analyser."
   → Produit sa réponse finale structurée
```

### Les 4 Serveurs MCP (où les agents cherchent leurs données)

MCP = **Model Context Protocol**. C'est un standard qui permet à un agent IA d'appeler des outils de manière standardisée, comme des API.

Chaque expert a **son propre serveur MCP** qui expose ses outils :

---

#### 🗞️ Agent Expert News (`MCP News & RAG`)

**Son domaine :** Les actualités financières récentes sur l'action.

**Ses outils MCP :**
```python
get_financial_news(ticker, max_results)      # DuckDuckGo + Finnhub
get_yahoo_news(ticker)                       # Yahoo Finance RSS
get_academic_articles(ticker)                # OpenAlex (articles académiques)
search_chromadb(query, ticker)               # Base vectorielle RAG (si présente)
get_fmp_news(ticker, api_key)               # Financial Modeling Prep
```

**Ce qu'il analyse :** Communiqués de presse, partenariats, scandales, résultats trimestriels, tweets viraux d'analystes...

**Ce qu'il retourne :**
```python
ExpertOutput(
    direction="up",      # L'action va probablement monter
    confidence=72.0,     # Il est sûr à 72%
    reasoning="Annonce d'un partenariat majeur avec Microsoft pour des data centers GPU. "
              "Couverture médiatique très positive sur 3 sources différentes. "
              "Pas de news négatives identifiées."
)
```

---

#### 📈 Agent Expert Market (`MCP Market Data`)

**Son domaine :** L'évolution du prix de l'action ces dernières semaines.

**Ses outils MCP :**
```python
get_historical_prices(ticker, period="2w")  # Prix sur 2 semaines
get_technical_indicators(ticker)            # RSI, MACD, Bollinger Bands
get_volume_data(ticker)                     # Volumes d'échanges
get_market_regime(ticker)                   # Tendance globale du marché
```

**Ce qu'il analyse :** Est-ce que le prix monte ou descend ? Est-ce que beaucoup de gens achètent ? Y a-t-il des signaux techniques importants ?

**Ce qu'il retourne :**
```python
ExpertOutput(
    direction="up",
    confidence=65.0,
    reasoning="Tendance haussière claire depuis 2 semaines (+8%). "
              "RSI=58 (zone neutre, pas suracheté). "
              "Volume en hausse les 3 derniers jours (+25%), signal bullish. "
              "Volatilité faible (0.018), environnement stable."
)
```

---

#### 🏦 Agent Expert Fondamental (`MCP Fundamentals`)

**Son domaine :** La santé financière de l'entreprise (les chiffres du bilan).

**Ses outils MCP :**
```python
get_fundamental_metrics(ticker)   # PE, PB, marges, dette, croissance...
get_earnings_history(ticker)      # Historique des bénéfices
get_analyst_ratings(ticker)       # Notes des analystes (Buy/Hold/Sell)
get_competitor_comparison(ticker) # Comparaison avec les concurrents
```

**Ce qu'il analyse :** L'entreprise est-elle rentable ? Sa dette est-elle trop élevée ? Son prix en bourse est-il raisonnable par rapport à ses bénéfices ?

**Ce qu'il retourne :**
```python
ExpertOutput(
    direction="flat",   # Pas clair
    confidence=48.0,    # Peu confiant (situation mitigée)
    reasoning="PE=68 très élevé par rapport au secteur tech (25-30). "
              "Marges solides à 55% et croissance forte (+42% YoY). "
              "Valorisation tendue mais justifiée par la croissance. "
              "Signal neutre : entreprise solide mais chère."
)
```

---

#### 🔢 Agent Expert Alpha (`MCP Quant`)

**Son domaine :** Les facteurs quantitatifs — des formules mathématiques sur l'action.

**Ses outils MCP :**
```python
get_price_history(ticker, period="1y")   # 1 an de prix pour les calculs
get_fundamental_data(ticker)              # Pour certains facteurs
compute_alpha_factors(ticker)             # Les 10 facteurs alpha (voir ci-dessous)
```

**Les 10 facteurs alpha calculés par le MCP :**

| Facteur | Formule | Valeur NVDA | Signal |
|---|---|---|---|
| Momentum (1 an) | `(prix_actuel / prix_il_y_a_1_an) - 1` | +185% | Fort ✅ |
| Momentum (court) | `(prix_actuel / prix_il_y_a_3_mois) - 1` | +28% | Fort ✅ |
| Value | `1 / PE_ratio` | 0.015 (PE=68) | Faible ❌ |
| Quality | `ROE × marge_nette` | 35% × 55% | Fort ✅ |
| Volatilité | `std(rendements_30j)` | Faible | Fort ✅ |
| RSI (14j) | Indicateur technique | 58 | Neutre |
| Beta | Sensibilité au marché | 1.6 | Élevé |
| Dividende | `dividende / prix` | 0.03% | Quasi nul |
| SMA50/SMA200 | Prix > moyenne mobile ? | Au-dessus | Fort ✅ |
| Growth | Croissance bénéfices | +42% | Fort ✅ |

**Ce qu'il retourne :**
```python
ExpertOutput(
    direction="up",
    confidence=81.0,    # Très confiant
    reasoning="Score de Momentum exceptionnel (+185% sur 1 an). "
              "Quality élevé (ROE=35%, marges=55%). "
              "Value faible (PE=68) mais compensé par la croissance. "
              "Signal global fortement bullish."
)
```

---

## ⚖️ Étape 4 — Le Guardrail Déterministe (le vérificateur de formulaires)

Avant d'aller plus loin, un **programme Python simple** (pas une IA) vérifie que les données des experts sont exploitables.

### Ce qu'il vérifie (vérifications mathématiques, pas d'IA) :

```python
def guardrail(expert_outputs):
    for expert_name, output in expert_outputs.items():

        # 1. L'expert a-t-il retourné une erreur ?
        if "error" in output.reasoning.lower():
            output.confidence = 0.0
            output.direction = "flat"
            # → Poids réduit à 0 dans le MetaSynthesizer

        # 2. La confiance est-elle dans les bornes ?
        output.confidence = max(0.0, min(100.0, output.confidence))

        # 3. La direction est-elle valide ?
        assert output.direction in ["up", "down", "flat"]

        # 4. Le raisonnement est-il assez long pour être utile ?
        if len(output.reasoning) < 20:
            output.confidence = 0.0

    return expert_outputs
```

> 💡 **Analogie :** C'est comme vérifier que le formulaire médical est bien rempli avant de le donner au médecin. Si une case est vide ou illisible, on le marque "non renseigné" plutôt que de laisser le médecin interpréter une case vide comme "normal".

**Pourquoi pas un LLM ici ?**
Parce que ces vérifications sont **100% déterministes** : soit la confiance est > 100%, soit elle ne l'est pas. Pas besoin d'une IA pour ça. Utiliser un LLM ici serait lent, cher, et incohérent.

---

## 🧮 Étape 5 — Le MetaSynthesizer (la calculatrice des avis)

### C'est quoi ?
C'est un programme Python qui **additionne mathématiquement** les 4 avis d'experts en tenant compte de leur poids et de leur confiance.

> 💡 **Analogie :** Imagine 4 professeurs qui notent ton devoir. Le prof de maths compte pour 30%, le prof de français pour 20%, le prof d'histoire pour 20%, et le prof de sciences pour 30%. La note finale est une moyenne pondérée.

### Les poids des experts

Les poids **ne sont pas fixes** : ils évoluent selon les performances passées (mis à jour par l'Évaluateur chaque jour) :

| Expert | Poids par défaut | Peut monter à | Peut descendre à |
|---|---|---|---|
| News | 20% | 35% | 5% |
| Market | 30% | 40% | 10% |
| Fundamental | 20% | 35% | 5% |
| Alpha | 30% | 40% | 10% |

### Le calcul du score pondéré

```python
# Conversion direction → nombre
direction_map = {"up": +1, "flat": 0, "down": -1}

# Pour NVDA :
contributions = {
    "news":        direction_map["up"]   × (72/100) × 0.20  = +1 × 0.72 × 0.20 = +0.144
    "market":      direction_map["up"]   × (65/100) × 0.30  = +1 × 0.65 × 0.30 = +0.195
    "fundamental": direction_map["flat"] × (48/100) × 0.20  =  0 × 0.48 × 0.20 =  0.000
    "alpha":       direction_map["up"]   × (81/100) × 0.30  = +1 × 0.81 × 0.30 = +0.243
}

# Score final
weighted_score = 0.144 + 0.195 + 0.000 + 0.243 = +0.582
# → Positif = signal haussier (up)
```

### Calcul du désaccord entre experts

```python
# Écart-type des contributions → mesure à quel point les experts sont d'accord
valeurs = [0.144, 0.195, 0.000, 0.243]
moyenne = 0.146
ecart_type = sqrt(mean([(x - 0.146)² for x in valeurs])) = 0.088

# Désaccord normalisé (0 = accord parfait, 1 = désaccord total)
desaccord = min(1.0, ecart_type × 2) = 0.176 = 17.6%
```

### L'expert dominant (cas de désaccord fort)

Si le désaccord est > 50% **ET** qu'un expert a une confiance > 70%, cet expert peut "prendre le dessus" :

```python
# Exemple : si Fundamental avait dit "down" à 85% de confiance
# → Le MetaSynthesizer peut overrider la direction vers "down"
# Pour NVDA, désaccord = 17.6% < 50% → pas d'override
```

### Ce que retourne le MetaSynthesizer

```python
MetaSynthesizerOutput = {
    "weighted_score": +0.582,
    "direction": "up",           # car score > 0.1
    "signal_strength": 0.58,     # force du signal (0 à 1)
    "confidence_meta": 63.5,     # % de confiance calculée
    "disagreement": 0.176,       # 17.6% de désaccord entre experts
    "override_applied": False,    # pas d'expert dominant
    "adjustement": 0.91          # facteur de réduction dû au désaccord
}
```

---

## 🧑‍💼 Étape 6 — Le Supervisor LLM (le chef qui décide)

### C'est quoi ?
C'est une IA (LLM comme Mistral ou GPT) qui reçoit **tout ce qui a été calculé** et prend la **décision finale par ticker** : BUY, SELL ou HOLD.

### Ce qu'il reçoit en entrée (son prompt)

```
Tu es un senior portfolio manager. Analyse NVDA sur 5 jours.

=== SYNTHÈSE MATHÉMATIQUE ===
Score pondéré : +0.582 (direction : up)
Force du signal : 0.58/1.0
Désaccord entre experts : 17.6%

=== ANALYSES DES EXPERTS ===
News Expert (poids 20%) → UP à 72% :
  "Annonce partenariat Microsoft pour data centers GPU. 
   Couverture médiatique très positive sur 3 sources."

Market Expert (poids 30%) → UP à 65% :
  "Tendance haussière claire depuis 2 semaines (+8%).
   RSI=58, volume en hausse, volatilité faible."

Fundamental Expert (poids 20%) → FLAT à 48% :
  "PE=68 élevé vs secteur (25-30). Marges solides 55%.
   Valorisation tendue mais justifiée par la croissance."

Alpha Expert (poids 30%) → UP à 81% :
  "Momentum exceptionnel (+185% sur 1 an). Quality fort.
   Value faible mais compensé. Signal fortement bullish."

=== TA TÂCHE ===
Produis une décision BUY/SELL/HOLD avec ce schéma exact.
Ne te base QUE sur les données ci-dessus. Ne les invente pas.
```

### Ce qu'il retourne (Pydantic structuré)

LangChain force le LLM à répondre avec **exactement** ce schéma — pas de texte libre :

```python
class SupervisorDecision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float            # 0–100
    reasoning: str               # max 2 phrases
    direction: Literal["up", "down", "flat"]
```

**Réponse pour NVDA :**
```python
SupervisorDecision(
    action="BUY",
    confidence=74.0,
    direction="up",
    reasoning="3 experts sur 4 confirment une dynamique haussière portée par un momentum "
              "Alpha exceptionnel et un catalyseur news concret (partenariat Microsoft). "
              "Le PE élevé signalé par Fundamental justifie une position modérée plutôt qu'agressive."
)
```

---

## 🏛️ Étape 7 — Le LLM-as-a-Judge (l'auditeur indépendant)

### C'est quoi ?
C'est une **deuxième IA indépendante** (un autre LLM) qui **relit la décision du Supervisor** et vérifie qu'il n'a pas dit n'importe quoi.

> 💡 **Analogie :** Imagine que le chef cuisinier (Supervisor) a préparé un plat. Avant de le servir au client, un inspecteur sanitaire (Judge) vérifie que le plat est correct. Si l'inspecteur trouve un problème, le chef doit refaire le plat (1 seule tentative supplémentaire).

### Ce que le Judge vérifie (uniquement la logique, pas les données de marché)

Le Judge **ne sait pas** si le prix de NVDA va vraiment monter. Il vérifie uniquement :

1. **La décision est-elle cohérente avec ce que les experts ont dit ?**
   → Si 3 experts sur 4 disent "down" et le Supervisor dit "BUY", c'est suspect.

2. **Le Supervisor a-t-il inventé des informations ?**
   → Si le Supervisor dit "le Market Expert a signalé une chute du volume" mais que le Market Expert n'a pas dit ça, c'est une hallucination.

3. **Le Supervisor a-t-il cité un expert qui avait échoué ?**
   → Si l'expert News a retourné une erreur et que le Supervisor dit "les news sont positives", c'est faux.

4. **La confiance est-elle cohérente avec le consensus ?**
   → 3 experts bullish à 70%+ → la confiance du Supervisor à 20% serait bizarre.

### Ce qu'il retourne (Pydantic structuré)

```python
class JudgeEvaluation(BaseModel):
    coherent: bool                    # Oui ou non, c'est cohérent ?
    logic_score: int                  # Note de 1 (terrible) à 5 (parfait)
    missing_data_hallucinated: bool   # A-t-il inventé des données ?
    contradictions: List[str]         # Liste des problèmes trouvés
    explanation: str                  # Explication en 1-3 phrases
    suggested_action: Optional[str]   # Sa suggestion si la décision est mauvaise
```

**Pour NVDA (cas approuvé) :**
```python
JudgeEvaluation(
    coherent=True,
    logic_score=4,
    missing_data_hallucinated=False,
    contradictions=[],
    explanation="BUY est cohérent avec 3/4 experts bullish. "
                "Le Supervisor reconnaît correctement la réserve Fundamental. "
                "Confiance de 74% raisonnable pour ce niveau de consensus.",
    suggested_action=None
)
```

### La boucle conditionnelle LangGraph (le moment critique)

```
Supervisor décide BUY pour NVDA
         ↓
      Judge évalue
         ↓
    ┌─────────────────────────────────────────────────┐
    │  coherent=True ET logic_score >= 3 ?            │
    └─────────────────────────────────────────────────┘
              │                        │
             OUI                      NON
              ↓                        ↓
    → Risk Engine              retry_count < 1 ?
    (on continue)              │              │
                              OUI            NON
                               ↓              ↓
                     Critique injectée    HOLD forcé
                     dans le prompt       confiance = 30%
                     du Supervisor        → Risk Engine
                     (1 seule fois)
                               ↓
                     Supervisor se
                     corrige et retourne
                     une nouvelle décision
                               ↓
                           Judge re-évalue
                               ↓
                           → Risk Engine
```

---

## 🎲 Étape 8 — Le Risk Engine Global (le gestionnaire de risques)

### C'est quoi ?
C'est un programme Python (pas une IA) qui reçoit **toutes les décisions de tous les tickers en même temps** et calcule **combien d'actions acheter ou vendre concrètement**.

> 💡 **Analogie :** Les médecins spécialistes ont dit "ce patient a besoin d'un médicament A et d'un médicament B". Le pharmacien vérifie que les deux médicaments sont compatibles, que la dose n'est pas trop élevée, et que le patient peut se les permettre. Le Risk Engine c'est le pharmacien.

### Ce qu'il reçoit (vue globale du portefeuille)

```python
# Il voit TOUT en même temps
input = {
    "decisions": {
        "NVDA": {"action": "BUY",  "confidence": 74, "direction": "up"},
        "AAPL": {"action": "HOLD", "confidence": 55, "direction": "flat"},
        "TSLA": {"action": "SELL", "confidence": 68, "direction": "down"},
        "MSFT": {"action": "BUY",  "confidence": 61, "direction": "up"},
    },
    "portfolio": {
        "cash": 10_000,
        "holdings": {"NVDA": 10, "AAPL": 5},
        "prices": {
            "NVDA": 900.0,
            "AAPL": 215.0,
            "TSLA": 420.0,
            "MSFT": 460.0
        },
        "max_per_trade": 2000
    }
}
```

### Les calculs effectués

#### 1. Valeur totale du portefeuille
```
Valeur NVDA  = 10 × 900  = 9 000 $
Valeur AAPL  = 5  × 215  = 1 075 $
Cash                      = 10 000 $
─────────────────────────────────────
Total portfolio           = 20 075 $
```

#### 2. Concentration (HHI) — trop concentré ?
```
% NVDA  = 9 000 / 20 075 = 44.8%
% AAPL  = 1 075 / 20 075 = 5.4%
% Cash  = 10 000 / 20 075 = 49.8%

HHI = 0.448² + 0.054² + 0.498² = 0.451
⚠️  HHI > 0.25 = Trop concentré sur NVDA !
→ Même si Supervisor dit "BUY NVDA", le Risk Engine va réduire la position.
```

#### 3. Kelly Criterion pour NVDA (taille optimale de la position)
```
b = odds estimés = 1.3 (basé sur confiance 74%)
p = probabilité de succès = 0.74
q = probabilité d'échec = 0.26

Kelly = (b × p - q) / b = (1.3 × 0.74 - 0.26) / 1.3 = 0.54
Quarter-Kelly (sécurité) = 0.54 × 0.25 = 0.135

Montant Kelly = 0.135 × cash disponible = 0.135 × 10 000 = 1 350 $
```

#### 4. Application des contraintes
```
Montant Kelly     = 1 350 $   ✅
Max par trade     = 2 000 $   → 1 350 < 2 000 ✅
Contrainte HHI    = ⚠️ Trop concentré en NVDA
  → Override : réduire à max 500 $ pour ne pas aggraver la concentration

Quantité finale = 500 $ / 900 $ par action = 0.55 actions de NVDA
```

### Ce qu'il retourne (les recommandations finales)

```python
recommendations = [
    {
        "ticker": "NVDA",
        "action": "BUY",
        "quantity": 0.55,          # actions à acheter
        "investment_amount": 500,  # $ à investir
        "note": "Réduit car concentration HHI trop élevée"
    },
    {
        "ticker": "AAPL",
        "action": "HOLD",
        "quantity": 5,             # garder les 5 actions
        "investment_amount": 0
    },
    {
        "ticker": "TSLA",
        "action": "SELL",
        "quantity_to_sell": 0,     # TSLA pas en portefeuille → rien à vendre
        "investment_amount": 0,
        "note": "TSLA n'est pas dans les holdings actuels"
    },
    {
        "ticker": "MSFT",
        "action": "BUY",
        "quantity": 1.74,          # 800 $ / 460 $ par action
        "investment_amount": 800,
        "note": "Budget restant : 10 000 - 500 = 9 500 $"
    }
]

# Cash restant après toutes les décisions :
# 10 000 - 500 (NVDA) - 800 (MSFT) = 8 700 $
```

---

## 📄 Étape 9 — Les Sorties (ce que tu reçois à la fin)

Une fois que le Risk Engine a calculé tout ça, le Backend génère plusieurs sorties :

### Le PDF (`fpdf2`)
Un rapport complet contenant :
- État initial du portefeuille (valeur avant)
- Décisions de l'IA pour chaque ticker
- Raisonnements des experts
- État simulé après exécution des ordres
- Évaluation du Judge pour chaque décision

### Le CSV
Tableau téléchargeable avec toutes les recommandations.

### Supabase (sauvegarde de la session)
```python
db.save_session({
    "wallet_id": "uuid-123",
    "portfolio_amount": 10_000,
    "holdings": {"NVDA": 10, "AAPL": 5},
    "watchlist": ["TSLA", "MSFT"],
    "expert_outputs": {...},          # les 4 analyses de chaque expert
    "supervisor_decisions": {...},    # les décisions du Supervisor
    "final_recommendations": [...]    # les recommandations du Risk Engine
})
```

### L'interface Streamlit
Mise à jour avec :
- Tableau : État initial vs État après exécution
- Graphique : Évolution de la richesse totale
- Scores du Judge pour chaque ticker
- Bouton "Télécharger le PDF"

---

## 🔄 Étape 10 — L'Évaluateur (le lendemain matin)

### C'est quoi ?
C'est un programme Python (`evaluator.py`) qui tourne **automatiquement chaque matin** (via un cron job ou un scheduler). Il regarde ce qu'on avait recommandé la veille et vérifie si on avait raison.

> 💡 **Analogie :** Tu avais prédit "demain il pleuvra". Le lendemain, tu regardes par la fenêtre. Il pleut ? Tu avais raison. Soleil ? Tu avais tort. L'évaluateur fait pareil avec les prix des actions.

### Comment il fonctionne

```python
# 1. Charge la session d'hier depuis Supabase
session_hier = db.get_session(date="hier")
decisions_hier = session_hier["supervisor_decisions"]

# 2. Récupère les prix d'hier ET d'aujourd'hui via yfinance
prix_hier_NVDA = yfinance.get_price("NVDA", date="hier") = 900 $
prix_auj_NVDA  = yfinance.get_price("NVDA", date="aujourd'hui") = 923 $

# 3. Simule ce qui se serait passé si on avait suivi les recommandations
# 4. Calcule la performance
valeur_hier = 10×900 + 5×215 + 0 + 10_000  = 20_075 $
valeur_auj  = 10.55×923 + 5×218 + 1.74×465 + 8_700 = 21_233 $
delta = +1_158 $ (+5.77%)
winrate = 2 positions gagnantes / 2 positions actives = 100%
```

### La boucle d'apprentissage (le plus important)

```python
# 5. Met à jour les poids des experts selon leurs performances
performance_experts = {
    "news":        {"correct": True,  "confidence_avait": 72},
    "market":      {"correct": True,  "confidence_avait": 65},
    "fundamental": {"correct": False, "confidence_avait": 48},
    "alpha":       {"correct": True,  "confidence_avait": 81}
}

# Mise à jour des poids : les experts corrects gagnent du poids
nouveau_poids_alpha = ancien_poids_alpha × 1.05  # +5% car correct
nouveau_poids_fund  = ancien_poids_fund  × 0.97  # -3% car incorrect

# → Ces nouveaux poids sont utilisés la PROCHAINE fois par le MetaSynthesizer
db.update_expert_weights(nouveau_poids)
```

> 💡 **C'est ça la boucle d'apprentissage :** Le système s'améliore tout seul au fil du temps. Si l'Alpha Expert a raison plus souvent que le News Expert, il aura progressivement plus de poids dans les décisions futures.

---

## 🗺️ Résumé visuel du flux complet (NVDA en exemple)

```
👤 Utilisateur
   Saisit dans Streamlit : NVDA:10, AAPL:5, cash=10000$, watchlist=TSLA,MSFT
         ↓ POST /analyze
🖥️ Backend FastAPI
   Charge wallet Supabase → crée PortfolioState
         ↓
🔀 LangGraph Fan-out (Send)
   Lance 4 sous-graphes en parallèle : NVDA | AAPL | TSLA | MSFT
         ↓ (focus sur NVDA)
🤖 4 Experts en parallèle
   News Agent  → appelle MCP News  → "up 72%"
   Market Agent → appelle MCP Market → "up 65%"
   Fund Agent  → appelle MCP Funda  → "flat 48%"
   Alpha Agent → appelle MCP Quant  → "up 81%"
         ↓
🔒 Guardrail Python
   Vérifie les 4 outputs : tout est correct ✅
         ↓
🧮 MetaSynthesizer
   Score pondéré = +0.582 | direction = "up" | désaccord = 17.6%
         ↓
🧑‍💼 Supervisor LLM (LangChain)
   Reçoit tout → "BUY, 74% confiance"
         ↓
🏛️ Judge LLM (LangChain)
   Vérifie la cohérence → "coherent=True, score=4/5" ✅
         ↓
🔀 LangGraph Fan-in
   Regroupe les décisions de NVDA + AAPL + TSLA + MSFT
         ↓
🎲 Risk Engine Python (vue globale)
   Calcule Kelly, HHI, budget → BUY 0.55 NVDA (500$), BUY 1.74 MSFT (800$)
         ↓
📤 Sorties
   PDF + CSV + Supabase sauvegardée + Interface Streamlit mise à jour
         ↓ (le lendemain)
📊 Évaluateur automatique
   Compare prix hier vs aujourd'hui → PnL + Winrate → Poids experts mis à jour
```

---

## ⚖️ Tableau comparatif : Ancien vs Nouveau

| Aspect | Ancienne Architecture | Nouvelle Architecture |
|---|---|---|
| **Rôle de Streamlit** | Contient de la logique métier, appelle les LLM et Supabase | **Thin Client pur** : envoie un JSON au backend et affiche les résultats |
| **Récupération des données** | Un nœud unique `fetch_data_node` aspire tout à l'aveugle | **Serveurs MCP dédiés** : chaque expert interroge ses propres outils via ReAct |
| **Gestion d'état LangGraph** | `expert_analyses: Dict` sans reducer (écrasement en parallèle) | **State typé avec reducers** (`Annotated[dict, operator.or_]`) |
| **Gestion du désaccord** | MetaSynthesizer isolé et non appelé par LangGraph | **MetaSynthesizer intégré** entre les experts et le Supervisor |
| **Rôle du Judge LLM** | Bloquant en fin de chaîne, écrase arbitrairement en HOLD | **Audit logique avec boucle de révision** (1 retry conditionnel) |
| **Dimensionnement des positions** | Ticker par ticker (aucun contrôle sur le cash global total) | **Risk Engine global** (Kelly Criterion, HHI de concentration, budget réel) |
| **Boucle d'évaluation** | Calcul de PnL passif dans `evaluator.py` sans impact sur le modèle | **Apprentissage continu** : mise à jour dynamique des poids des experts |

---

## 🔑 Les 5 règles d'or à retenir

> **1. L'UI Streamlit ne touche JAMAIS aux LLM ou aux APIs financières.** Elle envoie juste un formulaire au backend.  
> **2. Chaque Expert est autonome.** Il décide lui-même quelles données aller chercher via son MCP server.  
> **3. MetaSynthesizer = Maths pures.** Ce n'est pas un LLM. C'est une moyenne pondérée avec détection de désaccord. Rapide, déterministe, reproductible.  
> **4. Supervisor LLM = le seul qui dit BUY/SELL/HOLD.** Il synthétise tout et décide. Le Judge vérifie qu'il n'est pas incohérent.  
> **5. Risk Engine = le seul qui traduit BUY en "combien d'actions".** Il voit tout le portefeuille global et applique Kelly + HHI + budget.
