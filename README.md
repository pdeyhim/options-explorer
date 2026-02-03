# Options Explorer

Full-stack application to find and analyze options trades.

## Tech Stack

- **Frontend**: React + Vite + Tailwind CSS
- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Data Sources**: SEC (tickers), Alpha Vantage Premium (stock + options data)

## Setup

### 1. Configure Alpha Vantage API Key

Edit `backend/.env` and add your Alpha Vantage API key:

```
ALPHA_VANTAGE_API_KEY=your_actual_api_key
```

### 2. Backend Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API will be available at http://localhost:8000

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The app will be available at http://localhost:5173

## Usage

1. Click "Sync Tickers" to fetch company tickers from SEC
2. Set your search filters:
   - Min Volume: Minimum stock trading volume
   - Min Price: Minimum stock price
   - Expiry Min/Max Days: Options expiration range
3. Click "Search Options" to find matching options

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/tickers/sync` | Fetch SEC tickers → store in DB |
| GET | `/api/tickers` | List all tickers |
| GET | `/api/tickers/count` | Get ticker count |
| POST | `/api/options/search` | Search options with filters |
| GET | `/api/options/chain/{symbol}` | Get options chain for symbol |

## Project Structure

```
options-explorer/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI app entry
│   │   ├── database.py       # SQLAlchemy setup
│   │   ├── models.py         # DB models
│   │   ├── schemas.py        # Pydantic schemas
│   │   ├── routers/          # API routes
│   │   └── services/         # Business logic
│   ├── requirements.txt
│   └── .env
│
└── frontend/
    ├── src/
    │   ├── components/       # React components
    │   ├── services/         # API calls
    │   ├── App.jsx
    │   └── main.jsx
    ├── package.json
    └── vite.config.js
```
