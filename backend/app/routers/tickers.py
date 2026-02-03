from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel

from ..database import get_db
from ..models import Ticker, DailyPrice, Fundamental
from ..schemas import Ticker as TickerSchema, PriceLoadProgress
from ..services.sec_service import fetch_and_sync_tickers
from ..services.price_loader import load_prices_incremental, load_ticker_history, load_ticker_fundamentals
from ..services.alpha_vantage import get_cache_stats, clear_cache, get_options_chain
from ..services.volatility import extract_atm_iv, store_daily_iv


class TickerUpdateRequest(BaseModel):
    symbols: List[str]
    force_fundamentals: bool = False  # Force update even if recently updated


class TickerBatchRequest(BaseModel):
    symbols: List[str]


router = APIRouter()


@router.get("/sync")
async def sync_tickers(db: Session = Depends(get_db)):
    """Fetch SEC tickers and sync to database."""
    try:
        result = await fetch_and_sync_tickers(db)
        return {
            "status": "success",
            "message": "Tickers synced successfully",
            **result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=List[TickerSchema])
def list_tickers(
    skip: int = 0,
    limit: int = 100,
    search: str = None,
    db: Session = Depends(get_db)
):
    """List all tickers with optional search."""
    query = db.query(Ticker)

    if search:
        search_term = f"%{search.upper()}%"
        query = query.filter(
            (Ticker.symbol.like(search_term)) |
            (Ticker.name.ilike(f"%{search}%"))
        )

    tickers = query.order_by(Ticker.symbol).offset(skip).limit(limit).all()
    return tickers


@router.get("/count")
def count_tickers(db: Session = Depends(get_db)):
    """Get total ticker count."""
    count = db.query(Ticker).count()
    return {"count": count}


@router.get("/load-prices", response_model=PriceLoadProgress)
async def load_prices(
    limit: Optional[int] = Query(default=75, description="Max tickers to process per call"),
    db: Session = Depends(get_db)
):
    """Load historical price data for tickers.

    This endpoint runs incrementally:
    - On first call, starts loading from tickers with no data
    - On subsequent calls, continues where it left off
    - Skips tickers that already have recent data

    Call repeatedly until status is 'complete' and remaining is 0.
    """
    try:
        result = await load_prices_incremental(db, limit=limit)
        return PriceLoadProgress(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/price-stats")
def get_price_stats(db: Session = Depends(get_db)):
    """Get statistics about loaded price data."""
    total_records = db.query(DailyPrice).count()
    tickers_with_data = db.query(DailyPrice.ticker_id).distinct().count()
    total_tickers = db.query(Ticker).count()

    oldest_date = db.query(func.min(DailyPrice.date)).scalar()
    newest_date = db.query(func.max(DailyPrice.date)).scalar()

    return {
        "total_price_records": total_records,
        "tickers_with_data": tickers_with_data,
        "total_tickers": total_tickers,
        "coverage_percent": round(tickers_with_data / total_tickers * 100, 2) if total_tickers > 0 else 0,
        "oldest_date": str(oldest_date) if oldest_date else None,
        "newest_date": str(newest_date) if newest_date else None
    }


@router.get("/filter")
def filter_tickers(
    min_volume: Optional[int] = Query(default=None, description="Minimum daily volume"),
    min_price: Optional[float] = Query(default=None, description="Minimum stock price"),
    max_price: Optional[float] = Query(default=None, description="Maximum stock price"),
    min_eps: Optional[float] = Query(default=None, description="Minimum EPS (e.g., 1.0)"),
    max_eps: Optional[float] = Query(default=None, description="Maximum EPS"),
    min_market_cap: Optional[int] = Query(default=None, description="Minimum market cap (e.g., 1000000000 for $1B)"),
    max_market_cap: Optional[int] = Query(default=None, description="Maximum market cap"),
    min_pe_ratio: Optional[float] = Query(default=None, description="Minimum P/E ratio"),
    max_pe_ratio: Optional[float] = Query(default=None, description="Maximum P/E ratio"),
    min_beta: Optional[float] = Query(default=None, description="Minimum beta"),
    max_beta: Optional[float] = Query(default=None, description="Maximum beta"),
    min_dividend_yield: Optional[float] = Query(default=None, description="Minimum dividend yield"),
    limit: Optional[int] = Query(default=None, le=10000, description="Max results to return (omit for all)"),
    db: Session = Depends(get_db)
):
    """Filter tickers by volume, price, and fundamentals.

    Uses the most recent trading day's data.
    Returns tickers sorted by volume (descending).
    Includes fundamental data (EPS, P/E, market cap, etc.) when available.

    Note: Fundamental filters require the ticker to have fundamental data loaded.
    """
    # Get the most recent trading day with data
    most_recent_date = db.query(func.max(DailyPrice.date)).scalar()

    if not most_recent_date:
        return {
            "date": None,
            "total": 0,
            "tickers": [],
            "message": "No price data available. Run /api/tickers/load-prices first."
        }

    # Build query with left join on fundamentals
    query = db.query(
        Ticker.symbol,
        Ticker.name,
        DailyPrice.close.label("price"),
        DailyPrice.volume,
        DailyPrice.open,
        DailyPrice.high,
        DailyPrice.low,
        Fundamental.eps,
        Fundamental.pe_ratio,
        Fundamental.peg_ratio,
        Fundamental.book_value,
        Fundamental.dividend_yield,
        Fundamental.profit_margin,
        Fundamental.market_cap,
        Fundamental.beta,
        Fundamental.week_52_high,
        Fundamental.week_52_low,
        Fundamental.moving_avg_50,
        Fundamental.moving_avg_200,
        Fundamental.shares_outstanding
    ).join(
        DailyPrice, Ticker.id == DailyPrice.ticker_id
    ).outerjoin(
        Fundamental, Ticker.id == Fundamental.ticker_id
    ).filter(
        DailyPrice.date == most_recent_date
    )

    # Apply price/volume filters
    if min_volume is not None:
        query = query.filter(DailyPrice.volume >= min_volume)
    if min_price is not None:
        query = query.filter(DailyPrice.close >= min_price)
    if max_price is not None:
        query = query.filter(DailyPrice.close <= max_price)

    # Apply fundamental filters (requires fundamentals to be loaded)
    if min_eps is not None:
        query = query.filter(Fundamental.eps >= min_eps)
    if max_eps is not None:
        query = query.filter(Fundamental.eps <= max_eps)
    if min_market_cap is not None:
        query = query.filter(Fundamental.market_cap >= min_market_cap)
    if max_market_cap is not None:
        query = query.filter(Fundamental.market_cap <= max_market_cap)
    if min_pe_ratio is not None:
        query = query.filter(Fundamental.pe_ratio >= min_pe_ratio)
    if max_pe_ratio is not None:
        query = query.filter(Fundamental.pe_ratio <= max_pe_ratio)
    if min_beta is not None:
        query = query.filter(Fundamental.beta >= min_beta)
    if max_beta is not None:
        query = query.filter(Fundamental.beta <= max_beta)
    if min_dividend_yield is not None:
        query = query.filter(Fundamental.dividend_yield >= min_dividend_yield)

    # Order by volume descending and apply limit if specified
    query = query.order_by(DailyPrice.volume.desc())
    if limit is not None:
        query = query.limit(limit)

    results = query.all()

    return {
        "date": str(most_recent_date),
        "total": len(results),
        "tickers": [
            {
                "symbol": r.symbol,
                "name": r.name,
                "price": r.price,
                "volume": r.volume,
                "open": r.open,
                "high": r.high,
                "low": r.low,
                "eps": r.eps,
                "pe_ratio": r.pe_ratio,
                "peg_ratio": r.peg_ratio,
                "book_value": r.book_value,
                "dividend_yield": r.dividend_yield,
                "profit_margin": r.profit_margin,
                "market_cap": r.market_cap,
                "beta": r.beta,
                "week_52_high": r.week_52_high,
                "week_52_low": r.week_52_low,
                "moving_avg_50": r.moving_avg_50,
                "moving_avg_200": r.moving_avg_200,
                "shares_outstanding": r.shares_outstanding
            }
            for r in results
        ]
    }


@router.post("/batch")
def get_tickers_batch(
    request: TickerBatchRequest,
    db: Session = Depends(get_db)
):
    """Get price and fundamental data for a specific list of tickers.

    Returns the most recent trading day's data for each requested ticker.
    """
    if not request.symbols:
        return {"date": None, "total": 0, "tickers": []}

    # Normalize symbols
    symbols = [s.upper().strip() for s in request.symbols]

    # Get the most recent trading day with data
    most_recent_date = db.query(func.max(DailyPrice.date)).scalar()

    if not most_recent_date:
        return {
            "date": None,
            "total": 0,
            "tickers": [],
            "message": "No price data available. Run /api/tickers/load-prices first."
        }

    # Query tickers with price and fundamental data
    query = db.query(
        Ticker.symbol,
        Ticker.name,
        DailyPrice.close.label("price"),
        DailyPrice.volume,
        DailyPrice.open,
        DailyPrice.high,
        DailyPrice.low,
        Fundamental.eps,
        Fundamental.pe_ratio,
        Fundamental.peg_ratio,
        Fundamental.book_value,
        Fundamental.dividend_yield,
        Fundamental.profit_margin,
        Fundamental.market_cap,
        Fundamental.beta,
        Fundamental.week_52_high,
        Fundamental.week_52_low,
        Fundamental.moving_avg_50,
        Fundamental.moving_avg_200,
        Fundamental.shares_outstanding,
        Fundamental.next_earnings_date
    ).join(
        DailyPrice, Ticker.id == DailyPrice.ticker_id
    ).outerjoin(
        Fundamental, Ticker.id == Fundamental.ticker_id
    ).filter(
        DailyPrice.date == most_recent_date,
        Ticker.symbol.in_(symbols)
    )

    results = query.all()

    return {
        "date": str(most_recent_date),
        "total": len(results),
        "requested": len(symbols),
        "tickers": [
            {
                "symbol": r.symbol,
                "name": r.name,
                "price": r.price,
                "volume": r.volume,
                "open": r.open,
                "high": r.high,
                "low": r.low,
                "eps": r.eps,
                "pe_ratio": r.pe_ratio,
                "peg_ratio": r.peg_ratio,
                "book_value": r.book_value,
                "dividend_yield": r.dividend_yield,
                "profit_margin": r.profit_margin,
                "market_cap": r.market_cap,
                "beta": r.beta,
                "week_52_high": r.week_52_high,
                "week_52_low": r.week_52_low,
                "moving_avg_50": r.moving_avg_50,
                "moving_avg_200": r.moving_avg_200,
                "shares_outstanding": r.shares_outstanding,
                "next_earnings_date": str(r.next_earnings_date) if r.next_earnings_date else None
            }
            for r in results
        ]
    }


@router.get("/cache-stats")
def cache_stats():
    """Get options chain cache statistics."""
    return get_cache_stats()


@router.post("/clear-cache")
def clear_options_cache():
    """Clear the options chain cache."""
    return clear_cache()


@router.post("/update")
async def update_tickers(
    request: TickerUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update specified tickers with latest data.

    Intelligently updates:
    - Daily prices: only if not up-to-date (last price older than yesterday)
    - Fundamentals: only if not updated in last 7 days (or force_fundamentals=True)
    - IV: stores current ATM IV from options chain

    Rate limited to respect Alpha Vantage limits.
    """
    results = {
        "requested": len(request.symbols),
        "found": 0,
        "prices_updated": 0,
        "prices_skipped": 0,
        "fundamentals_updated": 0,
        "fundamentals_skipped": 0,
        "iv_stored": 0,
        "errors": [],
        "details": []
    }

    today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    for symbol in request.symbols:
        symbol = symbol.upper().strip()
        detail = {"symbol": symbol, "prices": None, "fundamentals": None, "iv": None}

        # Find ticker in database
        ticker = db.query(Ticker).filter(Ticker.symbol == symbol).first()
        if not ticker:
            results["errors"].append(f"{symbol}: not found in database")
            continue

        results["found"] += 1

        # 1. Check and update daily prices
        last_price = db.query(DailyPrice).filter(
            DailyPrice.ticker_id == ticker.id
        ).order_by(DailyPrice.date.desc()).first()

        needs_price_update = not last_price or last_price.date < yesterday

        if needs_price_update:
            try:
                price_result = await load_ticker_history(db, ticker, full=False, load_fundamentals=False)
                if price_result["status"] == "loaded":
                    results["prices_updated"] += 1
                    detail["prices"] = f"updated ({price_result['records']} records)"
                else:
                    results["prices_skipped"] += 1
                    detail["prices"] = price_result["message"]
            except Exception as e:
                results["errors"].append(f"{symbol} prices: {str(e)}")
                detail["prices"] = f"error: {str(e)}"
        else:
            results["prices_skipped"] += 1
            detail["prices"] = f"up-to-date (last: {last_price.date})"

        # Small delay between API calls
        import asyncio
        await asyncio.sleep(0.8)

        # 2. Check and update fundamentals
        try:
            fund_result = await load_ticker_fundamentals(db, ticker, force=request.force_fundamentals)
            if fund_result["status"] == "loaded":
                results["fundamentals_updated"] += 1
                detail["fundamentals"] = "updated"
            else:
                results["fundamentals_skipped"] += 1
                detail["fundamentals"] = fund_result["message"]
        except Exception as e:
            results["errors"].append(f"{symbol} fundamentals: {str(e)}")
            detail["fundamentals"] = f"error: {str(e)}"

        await asyncio.sleep(0.8)

        # 3. Fetch options chain for IV storage
        try:
            # Get current price for ATM calculation
            current_price = last_price.close if last_price else None
            if not current_price:
                price_record = db.query(DailyPrice).filter(
                    DailyPrice.ticker_id == ticker.id
                ).order_by(DailyPrice.date.desc()).first()
                current_price = price_record.close if price_record else None

            if current_price:
                options = await get_options_chain(symbol, use_cache=False)
                atm_iv = extract_atm_iv(options, current_price)
                if atm_iv:
                    store_daily_iv(db, ticker.id, atm_iv)
                    results["iv_stored"] += 1
                    detail["iv"] = f"stored ({atm_iv*100:.1f}%)"
                else:
                    detail["iv"] = "no ATM options found"
            else:
                detail["iv"] = "no price data for ATM calc"
        except Exception as e:
            results["errors"].append(f"{symbol} IV: {str(e)}")
            detail["iv"] = f"error: {str(e)}"

        results["details"].append(detail)

        await asyncio.sleep(0.8)

    return results
