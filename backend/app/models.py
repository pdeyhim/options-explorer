from sqlalchemy import Column, Integer, String, Float, DateTime, Date, BigInteger, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


class Ticker(Base):
    __tablename__ = "tickers"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    cik = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    quotes = relationship("StockQuote", back_populates="ticker")
    daily_prices = relationship("DailyPrice", back_populates="ticker")
    fundamental = relationship("Fundamental", back_populates="ticker", uselist=False)
    daily_ivs = relationship("DailyIV", back_populates="ticker")


class StockQuote(Base):
    __tablename__ = "stock_quotes"

    id = Column(Integer, primary_key=True, index=True)
    ticker_id = Column(Integer, ForeignKey("tickers.id"), nullable=False)
    price = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False)
    fetched_at = Column(DateTime(timezone=True), server_default=func.now())

    ticker = relationship("Ticker", back_populates="quotes")


class DailyPrice(Base):
    __tablename__ = "daily_prices"
    __table_args__ = (
        UniqueConstraint("ticker_id", "date", name="uq_ticker_date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    ticker_id = Column(Integer, ForeignKey("tickers.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(BigInteger, nullable=False)

    ticker = relationship("Ticker", back_populates="daily_prices")


class Fundamental(Base):
    __tablename__ = "fundamentals"
    __table_args__ = (
        UniqueConstraint("ticker_id", name="uq_fundamental_ticker"),
    )

    id = Column(Integer, primary_key=True, index=True)
    ticker_id = Column(Integer, ForeignKey("tickers.id"), nullable=False, index=True)
    eps = Column(Float, nullable=True)
    pe_ratio = Column(Float, nullable=True)
    peg_ratio = Column(Float, nullable=True)
    book_value = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    profit_margin = Column(Float, nullable=True)
    market_cap = Column(BigInteger, nullable=True)
    beta = Column(Float, nullable=True)
    week_52_high = Column(Float, nullable=True)
    week_52_low = Column(Float, nullable=True)
    moving_avg_50 = Column(Float, nullable=True)
    moving_avg_200 = Column(Float, nullable=True)
    shares_outstanding = Column(BigInteger, nullable=True)
    next_earnings_date = Column(Date, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    ticker = relationship("Ticker", back_populates="fundamental")


class DailyIV(Base):
    """Store daily implied volatility for IV percentile calculation."""
    __tablename__ = "daily_iv"
    __table_args__ = (
        UniqueConstraint("ticker_id", "date", name="uq_ticker_iv_date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    ticker_id = Column(Integer, ForeignKey("tickers.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    iv = Column(Float, nullable=False)  # ATM implied volatility

    ticker = relationship("Ticker", back_populates="daily_ivs")
