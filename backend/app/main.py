"""Margia v2 — FastAPI backend for Centro de Mando de Margen y Descuentos."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import date

from app.routers import meta, policy, alerts, margins, discounts, costs, simulator, chat, drafts

app = FastAPI(
    title="Margia API",
    description="Centro de Mando de Margen y Descuentos — TORVALIA. Solo lectura.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in [meta.router, policy.router, alerts.router, margins.router,
          discounts.router, costs.router, simulator.router, chat.router, drafts.router]:
    app.include_router(r)


@app.get("/api/health")
async def health():
    return {"status": "ok", "today": str(date.today()), "version": "2.0.0"}


@app.exception_handler(Exception)
async def generic_handler(request, exc):
    return JSONResponse(status_code=500, content={"error": str(exc)})
