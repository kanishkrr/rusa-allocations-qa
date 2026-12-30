"""FastAPI server for the Allocations Chatbot."""

import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"
# ask.py and db.py live in scripts/, so add that folder to the import path.
sys.path.insert(0, str(ROOT / "scripts"))

from ask import answer_question, load_env
from db import recent_asks, save_ask, setup
from index import ensure_index

load_env()

app = FastAPI(title="RUSA Allocations Chatbot")
# Local Vite is a different origin. A production build is served from this same app.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.on_event("startup")
def startup() -> None:
    setup()
    ensure_index()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/asks")
def asks(request: Request) -> list[dict]:
    # Recent questions stay private unless ASKS_TOKEN is set and sent back.
    token = os.getenv("ASKS_TOKEN", "").strip()
    if not token or request.headers.get("x-asks-token") != token:
        raise HTTPException(status_code=404, detail="Not found.")
    return recent_asks()


@app.post("/ask")
def ask(payload: AskRequest) -> dict:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required.")
    try:
        result = answer_question(question)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    # Save after a successful answer so Postgres keeps a history of asks.
    save_ask(question, result["answer"], result.get("sources") or [])
    return result


if DIST.exists():
    assets = DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        file_path = DIST / full_path
        if full_path and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(DIST / "index.html")
