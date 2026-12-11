# Solana DCA Paper-Trading Backtester

A bilingual (English / 繁體中文) paper-trading backtester for Solana-ecosystem
tokens. Pick a token, a period, an amount and a buy frequency; it backtests
three strategies on **identical total budgets** using CoinGecko historical
prices — DCA vs lump sum vs holding a stablecoin — and shows the risk
(max drawdown, volatility, worst 30 days) before the returns. Every run is
written into a decision journal you can export.

![Overview](docs/screenshot-overview.png)

Built for the CoinGecko × Superteam **Long Tail** hackathon,
**Trading & Financial Markets** track. Paper trading only: no wallet, no
orders, no real funds, and no profit promises — the official track brief
says it plainly: *"the numbers must be right and the risk visible. You
don't need to show profits."*

## How it works

1. Choose a Solana-ecosystem token (SOL, JUP, RAY, JTO, PYTH, ORCA, BONK),
   period (90–730 days), amount per buy, buy frequency, and a
   fee + slippage assumption in basis points.
2. The server fetches daily historical prices from CoinGecko and runs:
   - **DCA** — fixed amount every N days, uninvested cash held as reserve
   - **Lump sum** — the whole budget invested on day one
   - **Stablecoin** — the whole budget held in cash at 0% yield
3. Results: equity curves, final value, return on budget, max drawdown,
   units held, DCA average cost, a full buy ledger, a risk panel, live
   Solana DEX pool context, and an auto-logged decision journal entry
   (exportable as Markdown; your notes stay in your browser).

Assumptions are printed next to every result: fee+slippage per buy,
0% stablecoin yield, daily prices, no taxes. If live data cannot be
fetched, the UI falls back to clearly labelled **SAMPLE** data — sample
numbers are never presented as live.

## How CoinGecko API is used

CoinGecko is the core data layer. Historical daily prices come from
`/coins/{id}/market_chart` (the entire backtest is computed from this
series); the token universe is scoped to the `solana-ecosystem` category.
The API key is read from the `COINGECKO_API_KEY` environment variable and
used server-side only — it never reaches the browser. Transient failures
(429/5xx/timeouts) are retried with backoff, and a real cached payload up
to 15 minutes old is served before any sample fallback. Data is attributed
in the UI footer with the fetch timestamp.

## How Solana is used

The backtest universe is Solana-ecosystem assets, the cash leg is a USD
stablecoin as held on Solana, and each run pulls live **Solana on-chain DEX
pool context** (top pool by liquidity, DEX, reserve, 24h volume) from
GeckoTerminal, CoinGecko's on-chain product — so a paper plan is always
shown next to the real Solana market it would execute in.

## Different from our other Long Tail entries

- Analytics track: a live narrative/new-pool monitoring **dashboard** you read.
- AI Agents track: a task-based **research agent** that writes briefs.
- Trading track (this): a historical **simulation** tool — different inputs
  (history vs live), different output (backtest + decision journal).

## Screenshots

| | |
|---|---|
| ![Risk panel and buy ledger](docs/screenshot-risk.png) | ![Decision journal](docs/screenshot-journal.png) |
| ![Traditional Chinese UI](docs/screenshot-zh.png) | |

## Setup

Zero dependencies — Python 3 standard library only.

```bash
cp .env.example .env   # optional: add your CoinGecko API key
./start.sh             # http://127.0.0.1:8767
```

Without a key it still runs on the keyless public tier; with
`FORCE_SAMPLE_DATA=1` it runs fully offline on labelled sample data.
Deploy: `render.yaml` is a Render free-tier Blueprint
(`COINGECKO_API_KEY` is `sync: false`, entered privately in Render).

## Disclaimer

Paper-trading backtest for research and education only. Past performance
does not predict future results. Not financial advice.
