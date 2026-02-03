import os
import math
import httpx
import logging
from datetime import datetime, timedelta
from typing import Optional
from scipy.stats import norm

logger = logging.getLogger(__name__)

ALPHA_VANTAGE_BASE_URL = "https://www.alphavantage.co/query"

# Options chain cache with 1 day TTL
OPTIONS_CACHE_TTL_MINUTES = 1440 
_options_cache: dict[str, dict] = {}


def get_cache_stats() -> dict:
    """Get cache statistics."""
    now = datetime.now()
    valid_entries = 0
    expired_entries = 0

    for symbol, entry in _options_cache.items():
        age = (now - entry["fetched_at"]).total_seconds() / 60
        if age < OPTIONS_CACHE_TTL_MINUTES:
            valid_entries += 1
        else:
            expired_entries += 1

    return {
        "total_entries": len(_options_cache),
        "valid_entries": valid_entries,
        "expired_entries": expired_entries,
        "ttl_minutes": OPTIONS_CACHE_TTL_MINUTES,
        "cached_symbols": list(_options_cache.keys())
    }


def clear_cache() -> dict:
    """Clear all cached options data."""
    count = len(_options_cache)
    _options_cache.clear()
    return {"cleared_entries": count}


def calculate_otm_percent(strike: float, stock_price: float, option_type: str) -> float:
    """Calculate how far out-of-the-money an option is as a percentage."""
    if stock_price <= 0:
        return 0.0
    if option_type == "call":
        return (strike - stock_price) / stock_price * 100
    else:  # put
        return (stock_price - strike) / stock_price * 100


def calculate_prob_otm(
    stock_price: float,
    strike: float,
    iv: float,
    days_to_expiry: int,
    option_type: str,
    risk_free_rate: float = 0.05
) -> Optional[float]:
    """Calculate probability of option expiring out-of-the-money using Black-Scholes."""
    if iv <= 0 or days_to_expiry <= 0 or stock_price <= 0 or strike <= 0:
        return None

    T = days_to_expiry / 365.0
    sqrt_T = math.sqrt(T)

    d2 = (math.log(stock_price / strike) + (risk_free_rate - 0.5 * iv ** 2) * T) / (iv * sqrt_T)

    if option_type == "call":
        return norm.cdf(-d2)  # P(S < K at expiry)
    else:  # put
        return norm.cdf(d2)   # P(S > K at expiry)


def get_api_key() -> str:
    key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
    if not key or key == "your_api_key_here":
        raise ValueError("ALPHA_VANTAGE_API_KEY not configured")
    return key


async def get_stock_quote(symbol: str) -> Optional[dict]:
    """Fetch current stock quote from Alpha Vantage."""
    api_key = get_api_key()

    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol,
        "apikey": api_key
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()

    quote = data.get("Global Quote", {})
    if not quote:
        return None

    return {
        "symbol": quote.get("01. symbol"),
        "price": float(quote.get("05. price", 0)),
        "volume": int(quote.get("06. volume", 0)),
        "change": float(quote.get("09. change", 0)),
        "change_percent": quote.get("10. change percent", "0%")
    }


async def get_options_chain(symbol: str, use_cache: bool = True, rate_limiter=None) -> list[dict]:
    """Fetch options chain from Alpha Vantage with caching.

    Args:
        symbol: Stock ticker symbol
        use_cache: If True, use cached data if available and not expired
        rate_limiter: Optional rate limiter to call before API requests

    Returns:
        List of options contracts
    """
    symbol = symbol.upper()
    now = datetime.now()

    # Check cache first
    if use_cache and symbol in _options_cache:
        cached = _options_cache[symbol]
        age_minutes = (now - cached["fetched_at"]).total_seconds() / 60
        if age_minutes < OPTIONS_CACHE_TTL_MINUTES:
            logger.info(f"  {symbol}: CACHE HIT ({age_minutes:.1f} min old)")
            return cached["data"]

    # Apply rate limiting only when making actual API call
    if rate_limiter:
        await rate_limiter.acquire()

    # Fetch from API
    api_key = get_api_key()

    params = {
        "function": "HISTORICAL_OPTIONS",
        "symbol": symbol,
        "apikey": api_key
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()

    options = []
    options_data = data.get("data", [])

    for opt in options_data:
        options.append({
            "symbol": opt.get("contractID", ""),
            "underlying": symbol,
            "strike": float(opt.get("strike", 0)),
            "expiration": opt.get("expiration", ""),
            "option_type": opt.get("type", "").lower(),
            "bid": float(opt.get("bid", 0)),
            "ask": float(opt.get("ask", 0)),
            "volume": int(opt.get("volume", 0) or 0),
            "open_interest": int(opt.get("open_interest", 0) or 0),
            "implied_volatility": float(opt.get("implied_volatility", 0) or 0)
        })

    # Store in cache
    _options_cache[symbol] = {
        "data": options,
        "fetched_at": now
    }
    logger.info(f"  {symbol}: fetched from API and cached ({len(options)} options)")

    return options


def filter_options_by_expiry(options: list[dict], min_days: int, max_days: int) -> list[dict]:
    """Filter options by expiration date range."""
    today = datetime.now().date()
    min_date = today + timedelta(days=min_days)
    max_date = today + timedelta(days=max_days)

    filtered = []
    for opt in options:
        try:
            exp_date = datetime.strptime(opt["expiration"], "%Y-%m-%d").date()
            if min_date <= exp_date <= max_date:
                filtered.append(opt)
        except (ValueError, KeyError):
            continue

    return filtered


async def get_daily_prices(symbol: str, full: bool = False) -> list[dict]:
    """Fetch daily OHLCV prices from Alpha Vantage.

    Args:
        symbol: Stock ticker symbol
        full: If True, fetch 20+ years of data; if False, fetch last 100 days

    Returns:
        List of daily price records with date, open, high, low, close, volume
    """
    api_key = get_api_key()

    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "outputsize": "full" if full else "compact",
        "apikey": api_key
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()

    if "Error Message" in data:
        raise ValueError(f"Alpha Vantage error: {data['Error Message']}")

    if "Note" in data:
        raise ValueError(f"Alpha Vantage rate limit: {data['Note']}")

    time_series = data.get("Time Series (Daily)", {})
    if not time_series:
        return []

    prices = []
    one_year_ago = datetime.now().date() - timedelta(days=365)

    for date_str, values in time_series.items():
        try:
            price_date = datetime.strptime(date_str, "%Y-%m-%d").date()

            # Only include data from the last year
            if price_date < one_year_ago:
                continue

            prices.append({
                "date": price_date,
                "open": float(values.get("1. open", 0)),
                "high": float(values.get("2. high", 0)),
                "low": float(values.get("3. low", 0)),
                "close": float(values.get("4. close", 0)),
                "volume": int(values.get("5. volume", 0))
            })
        except (ValueError, KeyError):
            continue

    # Sort by date descending (most recent first)
    prices.sort(key=lambda x: x["date"], reverse=True)

    return prices


async def get_fundamentals(symbol: str) -> Optional[dict]:
    """Fetch company fundamental data from Alpha Vantage OVERVIEW endpoint.

    Args:
        symbol: Stock ticker symbol

    Returns:
        Dict with fundamental data or None if not available
    """
    api_key = get_api_key()

    params = {
        "function": "OVERVIEW",
        "symbol": symbol,
        "apikey": api_key
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()

    if "Error Message" in data:
        raise ValueError(f"Alpha Vantage error: {data['Error Message']}")

    if "Note" in data:
        raise ValueError(f"Alpha Vantage rate limit: {data['Note']}")

    # Check if we got valid data (empty response means no data for this symbol)
    if not data or "Symbol" not in data:
        return None

    def safe_float(value) -> Optional[float]:
        if value is None or value == "" or value == "None" or value == "-":
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    def safe_int(value) -> Optional[int]:
        if value is None or value == "" or value == "None" or value == "-":
            return None
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return None

    return {
        "eps": safe_float(data.get("EPS")),
        "pe_ratio": safe_float(data.get("PERatio")),
        "peg_ratio": safe_float(data.get("PEGRatio")),
        "book_value": safe_float(data.get("BookValue")),
        "dividend_yield": safe_float(data.get("DividendYield")),
        "profit_margin": safe_float(data.get("ProfitMargin")),
        "market_cap": safe_int(data.get("MarketCapitalization")),
        "beta": safe_float(data.get("Beta")),
        "week_52_high": safe_float(data.get("52WeekHigh")),
        "week_52_low": safe_float(data.get("52WeekLow")),
        "moving_avg_50": safe_float(data.get("50DayMovingAverage")),
        "moving_avg_200": safe_float(data.get("200DayMovingAverage")),
        "shares_outstanding": safe_int(data.get("SharesOutstanding"))
    }


async def get_earnings_date(symbol: str) -> Optional[str]:
    """Fetch next earnings date from Alpha Vantage EARNINGS_CALENDAR endpoint.

    Args:
        symbol: Stock ticker symbol

    Returns:
        Next earnings date as string (YYYY-MM-DD) or None if not available
    """
    api_key = get_api_key()

    params = {
        "function": "EARNINGS_CALENDAR",
        "symbol": symbol,
        "horizon": "3month",
        "apikey": api_key
    }

    async with httpx.AsyncClient() as client:
        response = await client.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()

        # EARNINGS_CALENDAR returns CSV, not JSON
        content = response.text

    if "Error Message" in content or "Invalid API call" in content:
        return None

    if "Note" in content and "API call frequency" in content:
        raise ValueError(f"Alpha Vantage rate limit reached")

    # Parse CSV response
    # Format: symbol,name,reportDate,fiscalDateEnding,estimate,currency
    lines = content.strip().split('\n')
    if len(lines) < 2:
        return None

    # Skip header, get first data row
    for line in lines[1:]:
        fields = line.split(',')
        if len(fields) >= 3 and fields[0].upper() == symbol.upper():
            report_date = fields[2]  # reportDate field
            if report_date and report_date != "None":
                return report_date

    return None
