"""FastAPI dashboard server.

Run from repo root:
  uvicorn web.api.server:app --reload --port 8000

The React build (web/dist/) is served at / after npm run build.
In dev, run `cd web && npm run dev` (port 5173) — it proxies /api to :8000.
"""
from html import escape
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

import config

from .routes.leads import router as leads_router
from .routes.logs import router as logs_router
from .routes.messenger import router as messenger_router

app = FastAPI(title="Rental Leads Dashboard", docs_url="/api/docs", redoc_url=None)

# ── API routes (registered before catch-all) ──────────────────────────────────

app.include_router(leads_router, prefix="/api")
app.include_router(logs_router, prefix="/api")
app.include_router(messenger_router, prefix="/api")


@app.get("/api/health", tags=["health"])
def health():
    return {"ok": True}


_privacy = Path(__file__).parent.parent / "privacy.html"


@app.get("/privacy", include_in_schema=False)
async def serve_privacy():
    page = _privacy.read_text(encoding="utf-8")
    page = page.replace("{{BUSINESS_NAME}}", escape(config.BUSINESS_NAME))
    return HTMLResponse(page.replace("{{CONTACT_EMAIL}}", escape(config.OWNER_EMAIL)))


# ── Serve built React app ─────────────────────────────────────────────────────

_dist = Path(__file__).parent.parent / "dist"


def _dist_ready() -> bool:
    return (_dist / "index.html").exists()


if _dist_ready():
    # Hashed asset files (JS/CSS)
    if (_dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_dist / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        return FileResponse(str(_dist / "index.html"))
else:
    @app.get("/", include_in_schema=False)
    async def serve_placeholder():
        return {"message": "Run `cd web && npm install && npm run build` to build the dashboard UI."}
