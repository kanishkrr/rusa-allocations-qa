"""FastAPI server for the Allocations Chatbot."""

import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
# ask.py and db.py live in scripts/, so add that folder to the import path.
sys.path.insert(0, str(ROOT / "scripts"))

from ask import answer_question
from db import recent_asks, save_ask, setup

app = FastAPI(title="RUSA Allocations Chatbot")
# The React page runs on Vite, a different origin from this API.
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


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/asks")
def asks() -> list[dict]:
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
