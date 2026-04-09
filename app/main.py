from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import espn
from app.pool_config import load_pool
from app.scoring import TeamStanding, compute_standings
from app.settings import settings

app = FastAPI(title="Golf Major Pool")

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")


def _get_config():
    path = settings.pool_path
    if not path.is_file():
        raise HTTPException(
            status_code=500,
            detail=f"Pool config not found at {path}. Copy data/pool.example.json to data/pool.json.",
        )
    return load_pool(path)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    cfg = _get_config()
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "tournament_name": cfg.tournament_name or "Pool",
            "rules_text": cfg.rules_text,
        },
    )


@app.get("/api/standings")
async def api_standings():
    cfg = _get_config()
    try:
        lb = await espn.fetch_leaderboard(cfg.tournament_id, settings.espn_cache_seconds)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"ESPN error: {e}") from e

    rows = compute_standings(cfg, lb)
    return JSONResponse(
        {
            "tournament_id": cfg.tournament_id,
            "tournament_name": lb.tournament_name,
            "espn_status": lb.status_text,
            "fetched_at_epoch": lb.fetched_at_epoch,
            "best_n": cfg.best_n,
            "min_cut_makers": cfg.min_cut_makers,
            "score_units": "to_par",
            "standings": [_serialize_team(r) for r in rows],
        }
    )


@app.post("/api/refresh")
async def api_refresh():
    espn.invalidate_cache()
    return await api_standings()


def _serialize_team(row: TeamStanding) -> dict:
    return {
        "team_name": row.team_name,
        "round_totals": row.round_totals,
        "cumulative_total": row.cumulative_total,
        "disqualified": row.disqualified,
        "cut_pending": row.cut_pending,
        "made_cut_count": row.made_cut_count,
        "tiebreaker_sunday_5th": row.tiebreaker_sunday_5th,
        "golfers": [
            {
                "name": g.name,
                "espn_id": g.espn_id,
                "matched": g.matched,
                "matched_display_name": g.matched_display_name,
                "round_to_par": g.round_to_par,
            }
            for g in row.golfers
        ],
        "notes": row.notes,
    }
