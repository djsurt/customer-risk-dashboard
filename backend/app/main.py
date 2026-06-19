from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.db import init_db
from app.routers import customers, events, simulate, stream


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Nixo Customer Risk Dashboard", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # local dev only
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(customers.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(simulate.router, prefix="/api")
app.include_router(stream.router, prefix="/api")


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "use_llm": config.USE_LLM,
        "enrich_model": config.ENRICH_MODEL if config.USE_LLM else "deterministic-fallback",
        "synth_model": config.SYNTH_MODEL if config.USE_LLM else "deterministic-fallback",
    }
