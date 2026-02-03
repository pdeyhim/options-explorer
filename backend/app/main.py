import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from dotenv import load_dotenv

from .database import engine, Base
from .routers import tickers, options

load_dotenv()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Options Explorer API",
    description="API for finding and analyzing options trades",
    version="1.0.0"
)

# CORS - allow localhost for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tickers.router, prefix="/api/tickers", tags=["tickers"])
app.include_router(options.router, prefix="/api/options", tags=["options"])

# Serve static frontend files in production
STATIC_DIR = Path(__file__).parent.parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(request: Request, full_path: str):
        # Don't serve frontend for API routes
        if full_path.startswith("api/"):
            return {"detail": "Not Found"}
        # Serve index.html for all other routes (SPA)
        return FileResponse(STATIC_DIR / "index.html")
