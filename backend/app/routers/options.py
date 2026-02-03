from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime
import asyncio
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from ..database import get_db
from ..models import Ticker, DailyPrice, Fundamental
from ..schemas import OptionsSearchRequest, OptionsSearchResponse, OptionContract
from ..services.alpha_vantage import (
    get_options_chain, filter_options_by_expiry,
    calculate_otm_percent, calculate_prob_otm
)
from ..services.volatility import (
    get_ticker_volatility, extract_atm_iv, store_daily_iv
)

router = APIRouter()

# Rate limiter: 75 requests/minute = 1.25 req/sec
RATE_LIMIT = 75
RATE_WINDOW = 60  # seconds


class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window = window_seconds
        self.requests = []

    async def acquire(self):
        now = time.time()
        # Remove requests outside the window
        self.requests = [t for t in self.requests if now - t < self.window]

        if len(self.requests) >= self.max_requests:
            # Wait until oldest request exits the window
            sleep_time = self.window - (now - self.requests[0]) + 0.1
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            self.requests = self.requests[1:]

        self.requests.append(time.time())


rate_limiter = RateLimiter(RATE_LIMIT, RATE_WINDOW)


@router.post("/search", response_model=OptionsSearchResponse)
async def search_options(
    request: OptionsSearchRequest,
    db: Session = Depends(get_db)
):
    """
    Search for options based on filters:
    - min_volume: Minimum stock volume (uses stored daily prices)
    - min_price: Minimum stock price (uses stored daily prices)
    - expiry_min_days: Minimum days to expiration
    - expiry_max_days: Maximum days to expiration
    """
    logger.info("=" * 50)
    logger.info("OPTIONS SEARCH STARTED")
    logger.info(f"Filters: min_volume={request.min_volume}, min_price={request.min_price}")
    logger.info(f"Expiry: {request.expiry_min_days}-{request.expiry_max_days} days")
    logger.info(f"OTM %: {request.min_otm_percent} - {request.max_otm_percent}")
    logger.info(f"Prob OTM: {request.min_prob_otm} - {request.max_prob_otm}")
    logger.info(f"EPS: {request.min_eps} - {request.max_eps}")
    logger.info(f"Market Cap: {request.min_market_cap} - {request.max_market_cap}")

    # Check if we have price data
    price_data_count = db.query(DailyPrice).count()
    if price_data_count == 0:
        logger.warning("No price data in database!")
        raise HTTPException(
            status_code=400,
            detail="No price data in database. Run /api/tickers/load-prices first."
        )

    # Get the most recent trading day with data
    most_recent_date = db.query(func.max(DailyPrice.date)).scalar()
    logger.info(f"Using price data from: {most_recent_date}")

    # Query tickers that meet volume, price, and fundamental criteria
    # We use the most recent day's close price and volume
    qualifying_query = db.query(
        Ticker.id.label("ticker_id"),
        Ticker.symbol,
        DailyPrice.close.label("price"),
        DailyPrice.volume,
        Fundamental.dividend_yield,
        Fundamental.next_earnings_date
    ).join(
        DailyPrice, Ticker.id == DailyPrice.ticker_id
    ).outerjoin(
        Fundamental, Ticker.id == Fundamental.ticker_id
    ).filter(
        DailyPrice.date == most_recent_date,
        DailyPrice.close >= request.min_price,
        DailyPrice.volume >= request.min_volume
    )

    # Apply ticker filter if specified
    if request.ticker:
        qualifying_query = qualifying_query.filter(Ticker.symbol == request.ticker.upper())

    # Apply fundamental filters if specified
    if request.min_eps is not None:
        qualifying_query = qualifying_query.filter(Fundamental.eps >= request.min_eps)
    if request.max_eps is not None:
        qualifying_query = qualifying_query.filter(Fundamental.eps <= request.max_eps)
    if request.min_market_cap is not None:
        qualifying_query = qualifying_query.filter(Fundamental.market_cap >= request.min_market_cap)
    if request.max_market_cap is not None:
        qualifying_query = qualifying_query.filter(Fundamental.market_cap <= request.max_market_cap)

    qualifying_query = qualifying_query.order_by(DailyPrice.volume.desc()).limit(100)

    qualifying_results = qualifying_query.all()
    stocks_scanned = db.query(DailyPrice.ticker_id).filter(
        DailyPrice.date == most_recent_date
    ).distinct().count()

    qualifying_stocks = [
        {
            "ticker_id": r.ticker_id,
            "symbol": r.symbol,
            "price": r.price,
            "volume": r.volume,
            "dividend_yield": r.dividend_yield,
            "next_earnings_date": r.next_earnings_date
        }
        for r in qualifying_results
    ]

    logger.info(f"Database filter complete: {stocks_scanned} tickers with data, {len(qualifying_stocks)} qualified")
    for stock in qualifying_stocks[:10]:  # Log first 10
        logger.info(f"  [QUALIFY] {stock['symbol']}: price=${stock['price']:.2f}, volume={stock['volume']:,}")

    # Fetch options for qualifying stocks
    all_options = []
    today = datetime.now().date()
    logger.info("Fetching options chains...")

    for stock in qualifying_stocks:
        try:
            options = await get_options_chain(stock["symbol"], rate_limiter=rate_limiter)
            logger.info(f"  {stock['symbol']}: fetched {len(options)} options")

            # Calculate volatility metrics for this stock
            vol_data = get_ticker_volatility(db, stock["symbol"])
            stock["hv_20"] = vol_data.get("hv_20")
            stock["hv_percentile"] = vol_data.get("hv_percentile")
            stock["iv_percentile"] = vol_data.get("iv_percentile")

            # Extract and store ATM IV for future IV percentile
            atm_iv = extract_atm_iv(options, stock["price"])
            if atm_iv is not None:
                store_daily_iv(db, stock["ticker_id"], atm_iv)
                logger.debug(f"  {stock['symbol']}: stored ATM IV {atm_iv*100:.1f}%")

            filtered = filter_options_by_expiry(
                options,
                request.expiry_min_days,
                request.expiry_max_days
            )
            logger.info(f"  {stock['symbol']}: {len(filtered)} options in expiry range")

            for opt in filtered:
                # Apply option type filter
                if request.option_type and opt["option_type"] != request.option_type:
                    continue

                # Apply bid/ask filters
                if request.min_bid is not None and opt["bid"] < request.min_bid:
                    continue
                if request.max_bid is not None and opt["bid"] > request.max_bid:
                    continue
                if request.min_ask is not None and opt["ask"] < request.min_ask:
                    continue
                if request.max_ask is not None and opt["ask"] > request.max_ask:
                    continue

                # Calculate OTM % and Prob OTM
                otm_pct = calculate_otm_percent(
                    opt["strike"], stock["price"], opt["option_type"]
                )

                # Calculate days to expiry for prob calculation
                try:
                    exp_date = datetime.strptime(opt["expiration"], "%Y-%m-%d").date()
                    days_to_expiry = (exp_date - today).days
                except ValueError:
                    days_to_expiry = 0

                prob_otm = calculate_prob_otm(
                    stock["price"],
                    opt["strike"],
                    opt.get("implied_volatility", 0),
                    days_to_expiry,
                    opt["option_type"]
                )

                # Apply OTM % filters
                if request.min_otm_percent is not None and otm_pct < request.min_otm_percent:
                    continue
                if request.max_otm_percent is not None and otm_pct > request.max_otm_percent:
                    continue

                # Apply Prob OTM filters
                if prob_otm is not None:
                    if request.min_prob_otm is not None and prob_otm < request.min_prob_otm:
                        continue
                    if request.max_prob_otm is not None and prob_otm > request.max_prob_otm:
                        continue

                # Calculate premium yield (return if selling option)
                premium_yield = (opt["bid"] / stock["price"] * 100) if stock["price"] > 0 else 0

                # Apply yield filters
                if request.min_yield is not None and premium_yield < request.min_yield:
                    continue
                if request.max_yield is not None and premium_yield > request.max_yield:
                    continue

                # Check if earnings falls before option expiry
                earnings_date = stock.get("next_earnings_date")
                earnings_before_expiry = None
                earnings_date_str = None
                if earnings_date:
                    earnings_date_str = earnings_date.isoformat()
                    earnings_before_expiry = earnings_date <= exp_date

                all_options.append(OptionContract(
                    symbol=opt["symbol"],
                    underlying=opt["underlying"],
                    underlying_price=stock["price"],
                    strike=opt["strike"],
                    expiration=opt["expiration"],
                    option_type=opt["option_type"],
                    bid=opt["bid"],
                    ask=opt["ask"],
                    volume=opt["volume"],
                    open_interest=opt["open_interest"],
                    implied_volatility=opt.get("implied_volatility"),
                    otm_percent=otm_pct,
                    prob_otm=prob_otm,
                    premium_yield=premium_yield,
                    dividend_yield=stock.get("dividend_yield"),
                    hv_20=stock.get("hv_20"),
                    hv_percentile=stock.get("hv_percentile"),
                    iv_percentile=stock.get("iv_percentile"),
                    next_earnings_date=earnings_date_str,
                    earnings_before_expiry=earnings_before_expiry
                ))
                prob_str = f"{prob_otm*100:.1f}%" if prob_otm else "N/A"
                logger.debug(f"    + {opt['option_type'].upper()} ${opt['strike']} exp:{opt['expiration']} OTM:{otm_pct:.1f}% Prob:{prob_str}")

        except Exception as e:
            logger.warning(f"  [ERROR] {stock['symbol']}: {str(e)}")
            continue

    logger.info("=" * 50)
    logger.info(f"SEARCH COMPLETE: {len(all_options)} options found from {stocks_scanned} stocks scanned")
    logger.info("=" * 50)

    return OptionsSearchResponse(
        results=all_options,
        total_count=len(all_options),
        stocks_scanned=stocks_scanned
    )


@router.get("/chain/{symbol}")
async def get_option_chain(symbol: str):
    """Get options chain for a specific symbol."""
    try:
        options = await get_options_chain(symbol.upper())
        return {
            "symbol": symbol.upper(),
            "options": options,
            "count": len(options)
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
