from pathlib import Path
from sqlalchemy.orm import Session

from ..models import Ticker

TICKERS_FILE = Path(__file__).parent.parent.parent.parent / "tickers"


async def fetch_and_sync_tickers(db: Session) -> dict:
    """Load tickers from local file and sync to database."""
    if not TICKERS_FILE.exists():
        raise FileNotFoundError(f"Tickers file not found: {TICKERS_FILE}")

    # Read tickers from file (one symbol per line)
    with open(TICKERS_FILE, "r") as f:
        symbols = [line.strip().upper() for line in f if line.strip()]

    # Filter out empty symbols and any with invalid characters
    symbols = [s for s in symbols if s and s.replace("/", "").isalnum()]

    inserted_count = 0
    updated_count = 0

    for symbol in symbols:
        existing = db.query(Ticker).filter(Ticker.symbol == symbol).first()
        if existing:
            updated_count += 1
        else:
            db.add(Ticker(symbol=symbol, name=symbol))
            inserted_count += 1

    db.commit()

    return {
        "total_fetched": len(symbols),
        "inserted": inserted_count,
        "updated": updated_count
    }
