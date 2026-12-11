#!/usr/bin/env python3
"""
Solana DCA Paper-Trading Backtester — zero-dependency backend.

Uses only the Python 3 standard library (http.server + urllib).
Run:  python3 server.py            (then open http://127.0.0.1:8767)

What it does
------------
Backtests three paper strategies on CoinGecko historical daily prices
for a Solana-ecosystem token, on an identical total budget:
  1. DCA        — invest a fixed amount every N days, keep the rest in cash
  2. Lump sum   — invest the whole budget on day one
  3. Stablecoin — hold the whole budget in a USD stablecoin (0% yield)
Fees + slippage (basis points, user-set) are deducted from every buy and
shown next to the results. A GeckoTerminal lookup adds live Solana DEX
pool context (top pool liquidity / volume) for the selected token.

Data sources
------------
* CoinGecko API (core): /coins/{id}/market_chart historical prices and
  /coins/markets?category=solana-ecosystem for the token list. Key read
  from COINGECKO_API_KEY env var only; never sent to the browser.
  Plan via COINGECKO_API_PLAN=demo|pro.
* GeckoTerminal API (CoinGecko's on-chain product, keyless public tier):
  Solana DEX pool search — the substantive Solana on-chain integration.

Graceful degradation: if a live call fails (no key, rate limit, network),
the response falls back to clearly-labelled SAMPLE data. Nothing here is
financial advice; past performance does not predict future results.
Paper trading only — no wallet, no orders, no real funds.
"""

import json
import math
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
SAMPLE_PATH = ROOT / "data" / "sample_data.json"

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8767"))
CACHE_TTL = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
FORCE_SAMPLE = os.environ.get("FORCE_SAMPLE_DATA", "").strip() in ("1", "true", "yes")
HTTP_TIMEOUT = 10

CG_KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
CG_PLAN = os.environ.get("COINGECKO_API_PLAN", "demo").strip().lower()
if CG_PLAN not in ("demo", "pro"):
    CG_PLAN = "demo"
CG_BASE = (
    "https://pro-api.coingecko.com/api/v3"
    if CG_PLAN == "pro"
    else "https://api.coingecko.com/api/v3"
)
GT_BASE = "https://api.geckoterminal.com/api/v2"

_cache = {}  # url -> {"expires_at", "fetched_at", "payload"}
_failures = {}  # url -> retry_not_before epoch (429 / error cooldown)
_cache_lock = threading.Lock()
CACHE_MAX_ENTRIES = 200
UPSTREAM_COOLDOWN = 120  # seconds to leave a rate-limited upstream alone
MAX_UPSTREAM_BYTES = 2_000_000

# --- HTTP hardening (security audit 2026-12-12) ---
CSP = ("default-src 'self'; script-src 'self'; "
       "style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
       "connect-src 'self'; font-src 'self' data:; object-src 'none'; "
       "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
SECURITY_HEADERS = [
    ("Content-Security-Policy", CSP),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
]
_rate = {}  # ip -> [timestamps]
_rate_lock = threading.Lock()
RATE_LIMIT = 60  # API requests per IP per minute


def rate_limited(ip):
    now = time.time()
    with _rate_lock:
        hits = [t for t in _rate.get(ip, []) if now - t < 60]
        hits.append(now)
        _rate[ip] = hits
        if len(_rate) > 10000:  # bound memory under IP churn
            _rate.clear()
            _rate[ip] = hits
        return len(hits) > RATE_LIMIT


def log_error(context, exc):
    print(f"[error] {context}: {type(exc).__name__}: {exc}", file=sys.stderr)

# Curated Solana-ecosystem tokens (CoinGecko ids verified live 2026-12-11).
TOKENS = [
    {"id": "solana", "symbol": "SOL", "name": "Solana"},
    {"id": "jupiter-exchange-solana", "symbol": "JUP", "name": "Jupiter"},
    {"id": "raydium", "symbol": "RAY", "name": "Raydium"},
    {"id": "jito-governance-token", "symbol": "JTO", "name": "Jito"},
    {"id": "pyth-network", "symbol": "PYTH", "name": "Pyth Network"},
    {"id": "orca", "symbol": "ORCA", "name": "Orca"},
    {"id": "bonk", "symbol": "BONK", "name": "Bonk"},
]
TOKEN_BY_ID = {t["id"]: t for t in TOKENS}


def load_env_file():
    """Minimal .env loader (KEY=VALUE lines). Real env vars win."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file()
CG_KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
CG_PLAN = os.environ.get("COINGECKO_API_PLAN", "demo").strip().lower()
if CG_PLAN not in ("demo", "pro"):
    CG_PLAN = "demo"
CG_BASE = (
    "https://pro-api.coingecko.com/api/v3"
    if CG_PLAN == "pro"
    else "https://api.coingecko.com/api/v3"
)
HOST = os.environ.get("HOST", HOST)
PORT = int(os.environ.get("PORT", PORT))
FORCE_SAMPLE = os.environ.get("FORCE_SAMPLE_DATA", "").strip() in ("1", "true", "yes")


def fetch_json(url, headers=None):
    """GET JSON with a bounded cache. Returns (payload, fetched_at, stale).

    Security audit 2026-12-12 (D2/R5 pattern): cache is capped and
    pruned; upstream bodies are size-capped; a 429 is never retried —
    the upstream is left alone for a cooldown (Retry-After honoured,
    clamped); 5xx/timeout gets one retry. On failure, real cached
    data <=15 min old is served with stale=True so callers label it
    STALE, never LIVE. Raises when no usable real data exists.
    """
    now = time.time()
    with _cache_lock:
        hit = _cache.get(url)
        cooldown_until = _failures.get(url, 0)
    if hit and hit["expires_at"] > now:
        return hit["payload"], hit["fetched_at"], False
    if cooldown_until > now:
        if hit and now - hit["fetched_at"] <= 900:
            return hit["payload"], hit["fetched_at"], True
        raise RuntimeError("upstream_cooldown")
    last_exc = None
    for attempt in range(2):
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "solana-dca-backtester/0.1 (hackathon MVP)",
                **(headers or {}),
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                body = resp.read(MAX_UPSTREAM_BYTES + 1)
            if len(body) > MAX_UPSTREAM_BYTES:
                raise ValueError("upstream response too large")
            payload = json.loads(body.decode("utf-8"))
            fetched_at = time.time()
            with _cache_lock:
                _cache[url] = {"expires_at": fetched_at + CACHE_TTL,
                               "fetched_at": fetched_at, "payload": payload}
                _failures.pop(url, None)
                if len(_cache) > CACHE_MAX_ENTRIES:  # prune oldest first
                    for k in sorted(_cache, key=lambda k: _cache[k]["fetched_at"]
                                    )[: len(_cache) - CACHE_MAX_ENTRIES]:
                        del _cache[k]
            return payload, fetched_at, False
        except Exception as exc:  # HTTPError, URLError, timeout, bad JSON
            last_exc = exc
            status = getattr(exc, "code", None)
            if status == 429:
                retry_after = None
                hdrs = getattr(exc, "headers", None)
                if hdrs is not None:
                    try:
                        retry_after = float(hdrs.get("Retry-After"))
                    except (TypeError, ValueError):
                        retry_after = None
                cooldown = min(max(UPSTREAM_COOLDOWN, retry_after or 0), 1800)
                with _cache_lock:
                    _failures[url] = time.time() + cooldown
                break  # do not hammer a rate-limited upstream
            if status is not None and status < 500:
                break  # permanent client error: retrying will not help
            if attempt == 0:
                time.sleep(1.0)  # transient 5xx/timeout: one retry
    with _cache_lock:
        _failures.setdefault(url, time.time() + UPSTREAM_COOLDOWN)
        hit = _cache.get(url)
    if hit and time.time() - hit["fetched_at"] <= 900:
        return hit["payload"], hit["fetched_at"], True
    raise last_exc


def cg_headers():
    if not CG_KEY:
        return {}
    header = "x-cg-pro-api-key" if CG_PLAN == "pro" else "x-cg-demo-api-key"
    return {header: CG_KEY}


def sample():
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def daily_series(prices):
    """[[ts_ms, price], ...] -> [(date_str, price)] one point per UTC day."""
    by_day = {}
    for ts, price in prices:
        if price is None or price <= 0:
            continue
        day = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        by_day[day] = float(price)  # last point of the day wins
    return [(d, by_day[d]) for d in sorted(by_day)]


def max_drawdown(curve):
    peak, worst = -math.inf, 0.0
    for v in curve:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1.0)
    return worst  # <= 0


def backtest(series, amount, freq_days, cost_bps):
    """Pure backtest math. series=[(date,price)], returns dict of results.

    Identical total budget for all three strategies:
    budget = amount * number_of_dca_buys.
    """
    if len(series) < 2:
        raise ValueError("not enough price history")
    cost = cost_bps / 10000.0
    buy_idx = list(range(0, len(series), max(1, freq_days)))
    budget = amount * len(buy_idx)

    # --- DCA ---
    units, invested, buys = 0.0, 0.0, []
    dca_curve, bi = [], 0
    for i, (date, price) in enumerate(series):
        while bi < len(buy_idx) and buy_idx[bi] == i:
            got = amount * (1 - cost) / price
            units += got
            invested += amount
            buys.append({
                "date": date, "price": price, "amount": amount,
                "units": got, "cum_units": units,
                "avg_cost": invested / units if units else None,
            })
            bi += 1
        dca_curve.append(units * price + (budget - invested))

    # --- Lump sum (whole budget day one) ---
    lump_units = budget * (1 - cost) / series[0][1]
    lump_curve = [lump_units * p for _, p in series]

    # --- Stablecoin (cash, 0% yield) ---
    stable_curve = [budget] * len(series)

    def metrics(curve, units_held):
        final = curve[-1]
        return {
            "final_value": final,
            "return_pct": (final / budget - 1.0) * 100 if budget else 0.0,
            "max_drawdown_pct": max_drawdown(curve) * 100,
            "units": units_held,
        }

    # Token risk stats from daily log returns.
    rets = [math.log(series[i][1] / series[i - 1][1]) for i in range(1, len(series))]
    vol = (statistics.pstdev(rets) * math.sqrt(365) * 100) if len(rets) > 1 else 0.0
    worst30 = min(
        (series[i][1] / series[i - 30][1] - 1.0) * 100
        for i in range(30, len(series))
    ) if len(series) > 30 else None

    step = max(1, len(series) // 180)  # thin curve for the chart payload
    chart = [
        {"date": series[i][0], "price": series[i][1],
         "dca": dca_curve[i], "lump": lump_curve[i], "stable": stable_curve[i]}
        for i in range(0, len(series), step)
    ]
    if chart[-1]["date"] != series[-1][0]:
        chart.append({"date": series[-1][0], "price": series[-1][1],
                      "dca": dca_curve[-1], "lump": lump_curve[-1],
                      "stable": stable_curve[-1]})

    return {
        "budget": budget,
        "n_buys": len(buy_idx),
        "start_date": series[0][0],
        "end_date": series[-1][0],
        "start_price": series[0][1],
        "end_price": series[-1][1],
        "price_change_pct": (series[-1][1] / series[0][1] - 1.0) * 100,
        "avg_cost_dca": invested / units if units else None,
        "strategies": {
            "dca": metrics(dca_curve, units),
            "lump": metrics(lump_curve, lump_units),
            "stable": metrics(stable_curve, 0.0),
        },
        "risk": {"annualized_vol_pct": vol, "worst_30d_pct": worst30},
        "buys": buys,
        "chart": chart,
    }


def get_backtest(coin, days, amount, freq, cost_bps):
    token = TOKEN_BY_ID.get(coin, TOKENS[0])
    if FORCE_SAMPLE:
        raise RuntimeError("FORCE_SAMPLE_DATA")
    url = (f"{CG_BASE}/coins/{urllib.parse.quote(token['id'], safe='')}/market_chart"
           f"?vs_currency=usd&days={days}")
    payload, fetched_at, stale = fetch_json(url, cg_headers())
    meta = {"source": "stale" if stale else "live", "coin": token, "days": days,
            "amount": amount, "freq_days": freq, "cost_bps": cost_bps,
            "fetched_at": datetime.fromtimestamp(fetched_at, timezone.utc).isoformat(),
            "attribution": "Data provided by CoinGecko and GeckoTerminal"}
    series = daily_series(payload.get("prices", []))
    if len(series) < 10:
        raise RuntimeError("insufficient history returned")
    return meta, backtest(series, amount, freq, cost_bps)


def sample_backtest(coin, days, amount, freq, cost_bps, error=None):
    token = TOKEN_BY_ID.get(coin, TOKENS[0])
    s = sample()
    series = [(row[0], row[1]) for row in s["prices"]][-max(30, min(days, 365)):]
    if error:
        log_error("backtest live fetch failed, serving SAMPLE", error)
    meta = {"source": "sample", "coin": token, "days": len(series),
            "amount": amount, "freq_days": freq, "cost_bps": cost_bps,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "error": "upstream_unavailable" if error else None,
            "attribution": "SAMPLE data (fictional) — live CoinGecko data unavailable"}
    return meta, backtest(series, amount, freq, cost_bps)


def get_pool(symbol):
    """Top Solana DEX pool for a symbol via GeckoTerminal (on-chain)."""
    if FORCE_SAMPLE:
        raise RuntimeError("FORCE_SAMPLE_DATA")
    q = urllib.parse.quote(symbol, safe="")
    url = f"{GT_BASE}/search/pools?query={q}&network=solana&page=1"
    payload, fetched_at, stale = fetch_json(url)
    pools = payload.get("data", [])
    best = None
    for p in pools:
        a = p.get("attributes", {})
        try:
            reserve = float(a.get("reserve_in_usd") or 0)
        except (TypeError, ValueError):
            reserve = 0.0
        if best is None or reserve > best[0]:
            best = (reserve, p)
    if not best or best[0] <= 0:
        raise RuntimeError("no Solana pool found")
    p = best[1]
    a = p.get("attributes", {})
    rel = p.get("relationships", {})
    dex = (rel.get("dex", {}).get("data", {}) or {}).get("id", "")
    vol = a.get("volume_usd", {}) or {}
    address = a.get("address", "") or ""
    return {
        "source": "stale" if stale else "live",
        "name": a.get("name", ""),
        "dex": dex,
        "reserve_usd": best[0],
        "volume_24h_usd": float(vol.get("h24") or 0),
        "address": address,
        "fetched_at": datetime.fromtimestamp(fetched_at, timezone.utc).isoformat(),
        "url": "https://www.geckoterminal.com/solana/pools/"
               + urllib.parse.quote(address, safe=""),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "Server"
    sys_version = ""
    timeout = 15  # drop slow/stalled connections (slowloris guard)

    def log_message(self, fmt, *args):
        pass

    def client_ip(self):
        fwd = self.headers.get("X-Forwarded-For", "")
        return fwd.split(",")[0].strip() or self.client_address[0]

    def send_security_headers(self):
        for name, value in SECURITY_HEADERS:
            self.send_header(name, value)

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path, qs = parsed.path, urllib.parse.parse_qs(parsed.query)

        def q(name, default):
            return qs.get(name, [default])[0]

        if path.startswith("/api/") and rate_limited(self.client_ip()):
            return self.send_json({"error": "rate_limited"}, 429)
        if path == "/api/health":
            return self.send_json({"ok": True})
        if path == "/api/tokens":
            return self.send_json({"tokens": TOKENS})
        if path == "/api/backtest":
            coin = q("coin", "solana")
            if coin not in TOKEN_BY_ID:
                return self.send_json({"error": "bad parameters"}, 400)
            try:
                raw_days = int(q("days", "365"))
                amount = float(q("amount", "100"))
                freq = min(90, max(1, int(q("freq", "7"))))
                cost_bps = float(q("cost_bps", "35"))
            except ValueError:
                return self.send_json({"error": "bad parameters"}, 400)
            if not (math.isfinite(amount) and math.isfinite(cost_bps)):
                return self.send_json({"error": "bad parameters"}, 400)
            # Snap days to fixed buckets so arbitrary values cannot be
            # used to burn upstream quota with unique cache keys (D2).
            days = min((90, 180, 365, 730), key=lambda d: abs(d - raw_days))
            amount = min(100000.0, max(1.0, amount))
            cost_bps = min(500.0, max(0.0, cost_bps))
            try:
                meta, result = get_backtest(coin, days, amount, freq, cost_bps)
            except Exception as exc:
                meta, result = sample_backtest(coin, days, amount, freq, cost_bps, exc)
            return self.send_json({"meta": meta, "result": result})
        if path == "/api/pool":
            symbol = q("symbol", "SOL").strip().upper()
            if symbol not in {t["symbol"] for t in TOKENS}:
                return self.send_json({"error": "unsupported symbol"}, 400)
            try:
                return self.send_json(get_pool(symbol))
            except Exception as exc:
                log_error("pool live fetch failed, serving SAMPLE", exc)
                s = sample()["pool"]
                return self.send_json({**s, "source": "sample",
                                       "error": "upstream_unavailable"})
        # static files
        if path == "/":
            path = "/index.html"
        fp = (STATIC / path.lstrip("/")).resolve()
        if STATIC.resolve() not in fp.parents or not fp.is_file():
            return self.send_json({"error": "not found"}, 404)
        ctype = {".html": "text/html", ".css": "text/css",
                 ".js": "application/javascript",
                 ".png": "image/png", ".svg": "image/svg+xml",
                 ".ico": "image/x-icon"}.get(fp.suffix)
        if ctype is None:
            return self.send_json({"error": "not found"}, 404)
        body = fp.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type",
                         ctype + ("; charset=utf-8" if ctype.startswith(
                             ("text/", "application/javascript")) else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_security_headers()
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Solana DCA Paper-Trading Backtester on http://{HOST}:{PORT} "
          f"(plan={CG_PLAN}, key={'set' if CG_KEY else 'none'}, "
          f"sample={'forced' if FORCE_SAMPLE else 'fallback only'})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
