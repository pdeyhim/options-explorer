"""Volatility calculations: HV, HV Percentile, IV storage, IV Percentile."""
import math
import logging
from datetime import datetime, timedelta, date
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..models import Ticker, DailyPrice, DailyIV

logger = logging.getLogger(__name__)


def calculate_hv(prices: list[float], period: int = 20) -> Optional[float]:
    """Calculate annualized historical volatility from price series.

    Args:
        prices: List of closing prices (most recent first)
        period: Number of days for calculation (default 20)

    Returns:
        Annualized HV as decimal (e.g., 0.25 for 25%), or None if insufficient data
    """
    if len(prices) < period + 1:
        return None

    # Calculate log returns
    log_returns = []
    for i in range(period):
        if prices[i + 1] > 0 and prices[i] > 0:
            log_returns.append(math.log(prices[i] / prices[i + 1]))

    if len(log_returns) < period:
        return None

    # Calculate standard deviation of log returns
    mean = sum(log_returns) / len(log_returns)
    variance = sum((r - mean) ** 2 for r in log_returns) / len(log_returns)
    std_dev = math.sqrt(variance)

    # Annualize (multiply by sqrt of trading days per year)
    annualized_hv = std_dev * math.sqrt(252)

    return annualized_hv


def calculate_hv_percentile(
    db: Session,
    ticker_id: int,
    current_hv: float,
    lookback_days: int = 252
) -> Optional[float]:
    """Calculate HV percentile - where current HV ranks vs historical HV.

    Args:
        db: Database session
        ticker_id: Ticker ID
        current_hv: Current HV value
        lookback_days: Days to look back for percentile calculation

    Returns:
        Percentile as decimal (0-1), or None if insufficient data
    """
    # Get prices for lookback period + buffer for HV calculation
    cutoff_date = date.today() - timedelta(days=lookback_days + 30)

    prices_query = db.query(DailyPrice.date, DailyPrice.close).filter(
        DailyPrice.ticker_id == ticker_id,
        DailyPrice.date >= cutoff_date
    ).order_by(DailyPrice.date.desc()).all()

    if len(prices_query) < 50:  # Need minimum data
        return None

    # Calculate rolling HV for each day
    prices_by_date = {p.date: p.close for p in prices_query}
    dates = sorted(prices_by_date.keys(), reverse=True)

    historical_hvs = []
    for i in range(min(lookback_days, len(dates) - 21)):
        # Get 21 prices starting from this date (for 20-day HV)
        window_prices = []
        for j in range(21):
            if i + j < len(dates):
                window_prices.append(prices_by_date[dates[i + j]])

        if len(window_prices) >= 21:
            hv = calculate_hv(window_prices, period=20)
            if hv is not None:
                historical_hvs.append(hv)

    if len(historical_hvs) < 20:  # Need minimum historical HV readings
        return None

    # Calculate percentile
    below_count = sum(1 for hv in historical_hvs if hv < current_hv)
    percentile = below_count / len(historical_hvs)

    return percentile


def get_ticker_volatility(db: Session, symbol: str) -> dict:
    """Get volatility metrics for a ticker.

    Returns:
        Dict with hv_20, hv_percentile, iv (if available), iv_percentile (if available)
    """
    ticker = db.query(Ticker).filter(Ticker.symbol == symbol.upper()).first()
    if not ticker:
        return {"error": "Ticker not found"}

    # Get recent prices for HV calculation
    prices = db.query(DailyPrice.close).filter(
        DailyPrice.ticker_id == ticker.id
    ).order_by(DailyPrice.date.desc()).limit(30).all()

    prices_list = [p.close for p in prices]

    result = {
        "symbol": symbol.upper(),
        "hv_20": None,
        "hv_percentile": None,
        "iv": None,
        "iv_percentile": None
    }

    # Calculate HV
    hv = calculate_hv(prices_list, period=20)
    if hv is not None:
        result["hv_20"] = round(hv * 100, 2)  # As percentage

        # Calculate HV percentile
        hv_pct = calculate_hv_percentile(db, ticker.id, hv)
        if hv_pct is not None:
            result["hv_percentile"] = round(hv_pct * 100, 1)

    # Get latest IV from daily_iv table
    latest_iv = db.query(DailyIV).filter(
        DailyIV.ticker_id == ticker.id
    ).order_by(DailyIV.date.desc()).first()

    if latest_iv:
        result["iv"] = round(latest_iv.iv * 100, 2)

        # Calculate IV percentile if we have enough data
        iv_count = db.query(DailyIV).filter(
            DailyIV.ticker_id == ticker.id
        ).count()

        if iv_count >= 20:  # Minimum for meaningful percentile
            ivs = db.query(DailyIV.iv).filter(
                DailyIV.ticker_id == ticker.id
            ).order_by(DailyIV.date.desc()).limit(252).all()

            iv_values = [iv.iv for iv in ivs]
            below_count = sum(1 for iv in iv_values if iv < latest_iv.iv)
            result["iv_percentile"] = round((below_count / len(iv_values)) * 100, 1)

    return result


def store_daily_iv(db: Session, ticker_id: int, iv: float, for_date: date = None) -> bool:
    """Store daily IV reading for a ticker.

    Args:
        db: Database session
        ticker_id: Ticker ID
        iv: Implied volatility as decimal (e.g., 0.25 for 25%)
        for_date: Date for the IV reading (default: today)

    Returns:
        True if stored, False if already exists
    """
    if for_date is None:
        for_date = date.today()

    # Check if already exists
    existing = db.query(DailyIV).filter(
        DailyIV.ticker_id == ticker_id,
        DailyIV.date == for_date
    ).first()

    if existing:
        # Update if different
        if abs(existing.iv - iv) > 0.0001:
            existing.iv = iv
            db.commit()
        return False

    # Insert new
    new_iv = DailyIV(ticker_id=ticker_id, date=for_date, iv=iv)
    db.add(new_iv)
    db.commit()
    return True


def extract_atm_iv(options: list[dict], stock_price: float) -> Optional[float]:
    """Extract at-the-money implied volatility from options chain.

    Uses average of nearest ATM call and put IVs.

    Args:
        options: List of option contracts
        stock_price: Current stock price

    Returns:
        ATM IV as decimal, or None if not available
    """
    if not options or stock_price <= 0:
        return None

    # Find nearest strikes to stock price
    calls = [o for o in options if o.get("option_type") == "call" and o.get("implied_volatility", 0) > 0]
    puts = [o for o in options if o.get("option_type") == "put" and o.get("implied_volatility", 0) > 0]

    if not calls and not puts:
        return None

    atm_ivs = []

    # Find nearest ATM call
    if calls:
        nearest_call = min(calls, key=lambda x: abs(x["strike"] - stock_price))
        if abs(nearest_call["strike"] - stock_price) / stock_price < 0.05:  # Within 5%
            atm_ivs.append(nearest_call["implied_volatility"])

    # Find nearest ATM put
    if puts:
        nearest_put = min(puts, key=lambda x: abs(x["strike"] - stock_price))
        if abs(nearest_put["strike"] - stock_price) / stock_price < 0.05:  # Within 5%
            atm_ivs.append(nearest_put["implied_volatility"])

    if not atm_ivs:
        return None

    return sum(atm_ivs) / len(atm_ivs)
