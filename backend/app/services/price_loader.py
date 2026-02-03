import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from ..models import Ticker, DailyPrice, Fundamental
from .alpha_vantage import get_daily_prices, get_fundamentals, get_earnings_date

logger = logging.getLogger(__name__)


async def load_ticker_fundamentals(
    db: Session,
    ticker: Ticker,
    force: bool = False
) -> dict:
    """Load fundamental data for a single ticker.

    Args:
        db: Database session
        ticker: Ticker model instance
        force: If True, fetch even if recently updated

    Returns:
        Dict with status info: {"status": "loaded"|"skipped"|"error", "message": str}
    """
    # Check if fundamentals exist and when they were last updated
    existing = db.query(Fundamental).filter(
        Fundamental.ticker_id == ticker.id
    ).first()

    today = datetime.now()
    seven_days_ago = today - timedelta(days=7)

    if existing and not force:
        # Skip if updated within the last 7 days
        if existing.updated_at and existing.updated_at >= seven_days_ago:
            return {
                "status": "skipped",
                "message": f"Recently updated ({existing.updated_at.date()})"
            }

    try:
        fundamentals_data = await get_fundamentals(ticker.symbol)

        if not fundamentals_data:
            return {
                "status": "skipped",
                "message": "No fundamental data returned"
            }

        # Also fetch earnings date
        try:
            earnings_date_str = await get_earnings_date(ticker.symbol)
            if earnings_date_str:
                from datetime import datetime as dt
                fundamentals_data["next_earnings_date"] = dt.strptime(earnings_date_str, "%Y-%m-%d").date()
        except Exception as e:
            logger.warning(f"Could not fetch earnings date for {ticker.symbol}: {e}")

        if existing:
            # Update existing record
            for key, value in fundamentals_data.items():
                setattr(existing, key, value)
            existing.updated_at = func.now()
        else:
            # Create new record
            new_fundamental = Fundamental(
                ticker_id=ticker.id,
                **fundamentals_data
            )
            db.add(new_fundamental)

        db.commit()

        return {
            "status": "loaded",
            "message": "Fundamentals updated"
        }

    except Exception as e:
        db.rollback()
        error_msg = str(e)
        logger.error(f"Error loading fundamentals for {ticker.symbol}: {error_msg}")
        return {
            "status": "error",
            "message": error_msg
        }


async def load_ticker_history(
    db: Session,
    ticker: Ticker,
    full: bool = False,
    load_fundamentals: bool = True
) -> dict:
    """Load historical price data and fundamentals for a single ticker.

    Args:
        db: Database session
        ticker: Ticker model instance
        full: If True, fetch full history; if False, fetch compact (100 days)
        load_fundamentals: If True, also load fundamental data

    Returns:
        Dict with status info: {"status": "loaded"|"skipped"|"error", "records": int, "message": str, "fundamentals": str}
    """
    # Check last date in daily_prices for this ticker
    last_price = db.query(DailyPrice).filter(
        DailyPrice.ticker_id == ticker.id
    ).order_by(DailyPrice.date.desc()).first()

    today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    prices_skipped = False
    if last_price:
        # Skip if already up to date (last date is today or yesterday)
        if last_price.date >= yesterday:
            prices_skipped = True
        else:
            # Use compact fetch for incremental update
            full = False

    price_records = 0
    price_message = ""
    price_status = "skipped"

    if prices_skipped:
        price_message = f"Already up to date (last: {last_price.date})"
    else:
        try:
            prices = await get_daily_prices(ticker.symbol, full=full)

            if not prices:
                price_message = "No price data returned"
            else:
                # Get existing dates for this ticker to avoid duplicates
                existing_dates = set(
                    row[0] for row in db.query(DailyPrice.date).filter(
                        DailyPrice.ticker_id == ticker.id
                    ).all()
                )

                # Insert only new dates
                new_records = []
                for price in prices:
                    if price["date"] not in existing_dates:
                        new_records.append(DailyPrice(
                            ticker_id=ticker.id,
                            date=price["date"],
                            open=price["open"],
                            high=price["high"],
                            low=price["low"],
                            close=price["close"],
                            volume=price["volume"]
                        ))

                if new_records:
                    db.bulk_save_objects(new_records)
                    db.commit()

                price_records = len(new_records)
                price_status = "loaded"
                price_message = f"Inserted {len(new_records)} new price records"

        except Exception as e:
            db.rollback()
            error_msg = str(e)
            logger.error(f"Error loading prices for {ticker.symbol}: {error_msg}")
            return {
                "status": "error",
                "records": 0,
                "message": error_msg,
                "fundamentals": "skipped"
            }

    # Load fundamentals if requested
    fundamentals_status = "skipped"
    if load_fundamentals:
        fund_result = await load_ticker_fundamentals(db, ticker)
        fundamentals_status = fund_result["status"]
        if fund_result["status"] == "error":
            price_message += f"; Fundamentals error: {fund_result['message']}"

    # Determine overall status
    if price_status == "loaded" or fundamentals_status == "loaded":
        overall_status = "loaded"
    else:
        overall_status = "skipped"

    return {
        "status": overall_status,
        "records": price_records,
        "message": price_message,
        "fundamentals": fundamentals_status
    }


async def bulk_load_all(
    db: Session,
    batch_size: int = 75,
    delay_seconds: float = 60.0
) -> dict:
    """Load historical prices for all tickers with rate limiting.

    Args:
        db: Database session
        batch_size: Number of requests per batch (default 75, Alpha Vantage limit)
        delay_seconds: Delay between batches in seconds

    Returns:
        Dict with progress info
    """
    # Get all tickers
    tickers = db.query(Ticker).order_by(Ticker.symbol).all()
    total_tickers = len(tickers)

    loaded = 0
    skipped = 0
    errors = 0
    error_details = []

    logger.info(f"Starting bulk price load for {total_tickers} tickers")

    for i, ticker in enumerate(tickers):
        # Determine if this is a fresh load or incremental
        has_data = db.query(DailyPrice).filter(
            DailyPrice.ticker_id == ticker.id
        ).first() is not None

        result = await load_ticker_history(db, ticker, full=not has_data)

        if result["status"] == "loaded":
            loaded += 1
            logger.info(f"[{i+1}/{total_tickers}] {ticker.symbol}: {result['message']}")
        elif result["status"] == "skipped":
            skipped += 1
            logger.debug(f"[{i+1}/{total_tickers}] {ticker.symbol}: {result['message']}")
        else:
            errors += 1
            error_details.append(f"{ticker.symbol}: {result['message']}")
            logger.warning(f"[{i+1}/{total_tickers}] {ticker.symbol}: ERROR - {result['message']}")

        # Rate limiting: pause after each batch
        if (i + 1) % batch_size == 0 and i + 1 < total_tickers:
            logger.info(f"Rate limit pause: waiting {delay_seconds}s after {i+1} requests")
            await asyncio.sleep(delay_seconds)

    logger.info(f"Bulk load complete: {loaded} loaded, {skipped} skipped, {errors} errors")

    return {
        "status": "complete",
        "loaded": loaded,
        "skipped": skipped,
        "errors": errors,
        "total_tickers": total_tickers,
        "error_details": error_details[:50]  # Limit error details to first 50
    }


async def load_prices_incremental(
    db: Session,
    limit: Optional[int] = None
) -> dict:
    """Load prices and fundamentals incrementally - process tickers that need updates.

    This is designed to be called repeatedly and will pick up where it left off.
    Each ticker may require up to 2 API calls (prices + fundamentals).

    Args:
        db: Database session
        limit: Optional limit on number of tickers to process in this call

    Returns:
        Dict with progress info
    """
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    seven_days_ago = datetime.now() - timedelta(days=7)

    # Find tickers that need PRICE updates:
    # 1. Tickers with no price data
    # 2. Tickers whose last price is older than yesterday

    # Subquery to get last price date per ticker
    last_price_subq = db.query(
        DailyPrice.ticker_id,
        func.max(DailyPrice.date).label("last_date")
    ).group_by(DailyPrice.ticker_id).subquery()

    # Tickers with no price data
    tickers_no_prices = set(
        t.id for t in db.query(Ticker).outerjoin(
            last_price_subq, Ticker.id == last_price_subq.c.ticker_id
        ).filter(last_price_subq.c.last_date.is_(None)).all()
    )

    # Tickers with stale price data
    tickers_stale_prices = set(
        t.id for t in db.query(Ticker).join(
            last_price_subq, Ticker.id == last_price_subq.c.ticker_id
        ).filter(last_price_subq.c.last_date < yesterday).all()
    )

    # Find tickers that need FUNDAMENTAL updates:
    # 1. Tickers with no fundamentals
    # 2. Tickers whose fundamentals are older than 7 days

    # Tickers with no fundamentals
    tickers_no_fundamentals = set(
        t.id for t in db.query(Ticker).outerjoin(
            Fundamental, Ticker.id == Fundamental.ticker_id
        ).filter(Fundamental.id.is_(None)).all()
    )

    # Tickers with stale fundamentals
    tickers_stale_fundamentals = set(
        t.id for t in db.query(Ticker).join(
            Fundamental, Ticker.id == Fundamental.ticker_id
        ).filter(Fundamental.updated_at < seven_days_ago).all()
    )

    # Combine: tickers needing price OR fundamental updates
    tickers_needing_prices = tickers_no_prices | tickers_stale_prices
    tickers_needing_fundamentals = tickers_no_fundamentals | tickers_stale_fundamentals
    all_ticker_ids_to_update = tickers_needing_prices | tickers_needing_fundamentals

    # Fetch the actual ticker objects
    tickers_to_update = db.query(Ticker).filter(
        Ticker.id.in_(all_ticker_ids_to_update)
    ).order_by(Ticker.symbol).all() if all_ticker_ids_to_update else []

    total_remaining = len(all_ticker_ids_to_update)

    if limit:
        tickers_to_update = tickers_to_update[:limit]

    total_to_process = len(tickers_to_update)

    if total_to_process == 0:
        return {
            "status": "complete",
            "loaded": 0,
            "skipped": 0,
            "errors": 0,
            "total_tickers": db.query(Ticker).count(),
            "remaining": 0,
            "current_ticker": None,
            "error_details": [],
            "message": "All tickers are up to date"
        }

    loaded = 0
    skipped = 0
    errors = 0
    error_details = []
    current_ticker = None

    for i, ticker in enumerate(tickers_to_update):
        current_ticker = ticker.symbol

        # Determine if we need prices (affects API call count for rate limiting)
        needs_prices = ticker.id in tickers_needing_prices
        needs_fundamentals = ticker.id in tickers_needing_fundamentals

        # Fresh load (full history) only for tickers with no price data at all
        full_history = ticker.id in tickers_no_prices

        result = await load_ticker_history(
            db, ticker,
            full=full_history,
            load_fundamentals=needs_fundamentals
        )

        if result["status"] == "loaded":
            loaded += 1
            fund_info = f" (fundamentals: {result.get('fundamentals', 'n/a')})"
            logger.info(f"[{i+1}/{total_to_process}] {ticker.symbol}: {result['message']}{fund_info}")
        elif result["status"] == "skipped":
            skipped += 1
        else:
            errors += 1
            error_details.append(f"{ticker.symbol}: {result['message']}")
            logger.warning(f"[{i+1}/{total_to_process}] {ticker.symbol}: ERROR - {result['message']}")

        # Rate limiting: adjust based on number of API calls needed
        if i + 1 < total_to_process:
            # 0.8s per API call, max 2 calls per ticker
            delay = 0.8 if not needs_prices or not needs_fundamentals else 1.6
            await asyncio.sleep(delay)

    return {
        "status": "in_progress" if total_remaining > total_to_process else "complete",
        "loaded": loaded,
        "skipped": skipped,
        "errors": errors,
        "total_tickers": db.query(Ticker).count(),
        "remaining": total_remaining - total_to_process,
        "current_ticker": current_ticker,
        "error_details": error_details[:50],
        "message": f"Processed {total_to_process} tickers (prices + fundamentals)"
    }
