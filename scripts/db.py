"""Save each question and answer in Postgres."""

import os

import psycopg


def connect():
    # Read the URL at connect time so .env can load before the first query.
    return psycopg.connect(os.getenv("DATABASE_URL", "postgresql:///rusa_allocations"))


def setup() -> None:
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS asks (
                id SERIAL PRIMARY KEY,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                sources TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def save_ask(question: str, answer: str, sources: list[str]) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO asks (question, answer, sources) VALUES (%s, %s, %s)",
            (question, answer, " · ".join(sources)),
        )


def recent_asks(limit: int = 20) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT question, answer, sources, created_at
            FROM asks
            ORDER BY id DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
    return [
        {
            "question": question,
            "answer": answer,
            "sources": sources,
            "created_at": created_at.isoformat(),
        }
        for question, answer, sources, created_at in rows
    ]
