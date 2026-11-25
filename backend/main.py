from __future__ import annotations

import os
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from pymongo.errors import PyMongoError

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

mongodb_uri = os.getenv("MONGODB_URI")
mongodb_database = os.getenv("MONGODB_DATABASE", "vidya_vikas_pratishthan")
mongo_client = (
    MongoClient(mongodb_uri, serverSelectionTimeoutMS=2000) if mongodb_uri else None
)

app = FastAPI(title="Vidya Vikas Pratishthan API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> Dict[str, str]:
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MONGODB_URI is not configured")

    try:
        mongo_client.admin.command("ping")
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="MongoDB is unavailable") from error

    return {"status": "ok", "database": "connected", "database_name": mongodb_database}
