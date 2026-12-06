# Scalper — bot de scalping crypto (compte démo) + dashboard iPhone

Bot autonome : stratégie EMA/VWAP/RSI/MACD/volume/ATR sur 5 min (filtre de tendance 15 min) + filtre
actualités (RSS CoinDesk/Cointelegraph/Decrypt/The Block + Fear & Greed). Exécution sur le **compte démo OKX**
(argent fictif, prix réels) ou en **paper** (simulation locale). MT5 n'est pas utilisé (Windows uniquement).

## Mise en route 100 % iPhone (≈10 min)
1. **OKX** (appli iOS ou okx.com dans Safari) : créer un compte → *Trading démo* → *Compte démo → API* → créer une clé
   (permissions Lecture + Trading, **jamais Retrait**). Noter clé, secret, passphrase.
2. **Render** (render.com, connexion GitHub, Safari) : *New → Blueprint* → dépôt `Henry41113/ddddd`,
   *Blueprint Path* = `render-trader.yaml` → renseigner `OKX_API_KEY`, `OKX_API_SECRET`, `OKX_API_PASSPHRASE`.
   Le plan Starter (~7 $/mois) est requis : le plan gratuit s'endort.
3. Démarrer en `TRADER_MODE=paper` (par défaut) 1–2 jours, puis passer à `okx_demo` dans *Environment*.
4. Ouvrir `https://<ton-service>.onrender.com`, entrer `DASH_TOKEN` (Render → Environment), puis
   Partager → *Sur l'écran d'accueil*.

## Stratégie
Entrée LONG (SHORT symétrique), tous les critères :
tendance 15m (EMA50>EMA200, prix>EMA50, ADX>20) · déclencheur 5m (croisement EMA9/21 ou rebond VWAP) ·
RSI 50–70 · MACD histogramme croissant · volume > 1,5× moyenne 20 · OBV > sa EMA · ATR dans une bande ·
pas de mèche adverse > 2×ATR · sentiment news non contraire · pas de pause « high impact ».
Sorties : SL 1,2×ATR · TP 1,6R · break-even à 1R puis trailing 1×ATR · sortie temporelle 20 min.
Risque : 0,5 %/trade · levier ≤ 3 · 3 positions max · stop journalier −2 % · stop après 4 pertes consécutives · KILL.
Tous les paramètres sont modifiables par variables d'environnement (`trader/config.py`).

## Commandes
```
pip install -r requirements-trader.txt
python -m pytest trader/tests                          # tests
python -m trader.backtest --symbol BTC/USDT:USDT --days 30   # backtest sur historique OKX
python -m trader                                        # bot + dashboard (port $PORT ou 8000)
```
Critères pour passer en démo : ≥ 20 trades, espérance > 0, profit factor > 1,2, drawdown < 10 %.

## Limites
Pas de garantie de rentabilité (frais/slippage pèsent lourd en scalping). Compte démo uniquement.
SL/TP sont aussi posés côté OKX comme filet de sécurité si le bot s'arrête.
