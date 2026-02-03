from pydantic import BaseModel
from datetime import datetime, date
from typing import Optional


class TickerBase(BaseModel):
    symbol: str
    name: str
    cik: Optional[str] = None


class TickerCreate(TickerBase):
    pass


class Ticker(TickerBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class StockQuoteBase(BaseModel):
    price: float
    volume: int


class StockQuote(StockQuoteBase):
    id: int
    ticker_id: int
    fetched_at: datetime

    class Config:
        from_attributes = True


class OptionsSearchRequest(BaseModel):
    min_volume: int = 1000
    min_price: float = 20.0
    expiry_min_days: int = 30
    expiry_max_days: int = 40
    min_otm_percent: Optional[float] = None
    max_otm_percent: Optional[float] = None
    min_prob_otm: Optional[float] = None
    max_prob_otm: Optional[float] = None
    # Fundamental filters
    min_eps: Optional[float] = None
    max_eps: Optional[float] = None
    min_market_cap: Optional[int] = None
    max_market_cap: Optional[int] = None
    # Option filters
    option_type: Optional[str] = None  # "call", "put", or None for both
    ticker: Optional[str] = None  # Filter by specific ticker symbol
    min_yield: Optional[float] = None
    max_yield: Optional[float] = None
    min_bid: Optional[float] = None
    max_bid: Optional[float] = None
    min_ask: Optional[float] = None
    max_ask: Optional[float] = None


class OptionContract(BaseModel):
    symbol: str
    underlying: str
    underlying_price: float
    strike: float
    expiration: str
    option_type: str  # "call" or "put"
    bid: float
    ask: float
    volume: int
    open_interest: int
    implied_volatility: Optional[float] = None
    otm_percent: float
    prob_otm: Optional[float] = None
    premium_yield: float  # bid / underlying_price * 100
    dividend_yield: Optional[float] = None
    hv_20: Optional[float] = None  # 20-day historical volatility %
    hv_percentile: Optional[float] = None  # HV percentile (0-100)
    iv_percentile: Optional[float] = None  # IV percentile (0-100) if available
    next_earnings_date: Optional[str] = None  # Next earnings date (YYYY-MM-DD)
    earnings_before_expiry: Optional[bool] = None  # True if earnings falls before option expiry


class OptionsSearchResponse(BaseModel):
    results: list[OptionContract]
    total_count: int
    stocks_scanned: int


class DailyPriceBase(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int


class DailyPrice(DailyPriceBase):
    id: int
    ticker_id: int

    class Config:
        from_attributes = True


class PriceLoadProgress(BaseModel):
    status: str
    loaded: int
    skipped: int
    errors: int
    total_tickers: int
    remaining: int = 0
    current_ticker: Optional[str] = None
    error_details: list[str] = []
    message: Optional[str] = None


class FundamentalBase(BaseModel):
    eps: Optional[float] = None
    pe_ratio: Optional[float] = None
    peg_ratio: Optional[float] = None
    book_value: Optional[float] = None
    dividend_yield: Optional[float] = None
    profit_margin: Optional[float] = None
    market_cap: Optional[int] = None
    beta: Optional[float] = None
    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    moving_avg_50: Optional[float] = None
    moving_avg_200: Optional[float] = None
    shares_outstanding: Optional[int] = None


class Fundamental(FundamentalBase):
    id: int
    ticker_id: int
    updated_at: datetime

    class Config:
        from_attributes = True
