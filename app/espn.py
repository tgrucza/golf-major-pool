from __future__ import annotations

import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import httpx

ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/golf/pga/scoreboard"

NAME_ALIASES: dict[str, str] = {
    "xabder schauffele": "xander schauffele",
}


def normalize_name(name: str) -> str:
    """Lowercase, collapse spaces, strip accents (e.g. Å -> A) for matching."""
    s = name.strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = re.sub(r"\s+", " ", s)
    return s


@dataclass
class GolferState:
    espn_id: str
    display_name: str
    to_par_display: str | None
    """Score vs par per round (R1..R4). Lower is better. None if no score yet."""
    round_to_par: list[float | None] = field(default_factory=lambda: [None, None, None, None])
    """Strokes per round — kept for cut detection when vs-par is missing."""
    round_strokes: list[float | None] = field(default_factory=lambda: [None, None, None, None])


@dataclass
class LeaderboardData:
    tournament_name: str
    status_text: str
    fetched_at_epoch: float
    raw_event: dict[str, Any]
    golfers: dict[str, GolferState]


_cache: tuple[float, LeaderboardData] | None = None


def parse_display_to_par(display: str | None) -> float | None:
    """Parse ESPN displayValue like '-5', 'E', '+2' to a number (vs par)."""
    if display is None:
        return None
    s = display.strip().upper().replace("−", "-")
    if s in ("E", "EVEN"):
        return 0.0
    if "CUT" in s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_round_strokes(linescores: list[dict[str, Any]] | None) -> list[float | None]:
    out: list[float | None] = [None, None, None, None]
    if not linescores:
        return out
    for i, ls in enumerate(linescores[:4]):
        val = ls.get("value")
        if val is None:
            continue
        try:
            out[i] = float(val)
        except (TypeError, ValueError):
            continue
    return out


def _parse_round_to_par(linescores: list[dict[str, Any]] | None) -> list[float | None]:
    out: list[float | None] = [None, None, None, None]
    if not linescores:
        return out
    for i, ls in enumerate(linescores[:4]):
        dv = ls.get("displayValue")
        p = parse_display_to_par(dv)
        if p is not None:
            out[i] = p
    return out


def parse_scoreboard_payload(data: dict[str, Any], fetched_at: float) -> LeaderboardData:
    events = data.get("events") or []
    if not events:
        raise ValueError("ESPN response has no events")

    ev = events[0]
    tournament_name = ev.get("name") or ev.get("shortName") or "Tournament"
    status = ev.get("status") or {}
    status_text = (
        status.get("type", {}).get("description")
        or status.get("detail")
        or ""
    )

    comps = (
        ev.get("competitions", [{}])[0]
        .get("competitors", [])
    )

    golfers: dict[str, GolferState] = {}
    for c in comps:
        if c.get("type") != "athlete":
            continue
        aid = str(c.get("id", ""))
        if not aid:
            continue
        athlete = c.get("athlete") or {}
        display = athlete.get("displayName") or athlete.get("fullName") or aid
        linescores = c.get("linescores")
        if not isinstance(linescores, list):
            linescores = []
        round_strokes = _parse_round_strokes(linescores)
        round_to_par = _parse_round_to_par(linescores)
        golfers[aid] = GolferState(
            espn_id=aid,
            display_name=display,
            to_par_display=c.get("score"),
            round_to_par=round_to_par,
            round_strokes=round_strokes,
        )

    return LeaderboardData(
        tournament_name=tournament_name,
        status_text=status_text,
        fetched_at_epoch=fetched_at,
        raw_event=ev,
        golfers=golfers,
    )


async def fetch_leaderboard(tournament_id: str, cache_seconds: float) -> LeaderboardData:
    global _cache
    now = time.time()
    if _cache is not None:
        ts, lb = _cache
        cached_id = lb.raw_event.get("id")
        if now - ts < cache_seconds and str(cached_id) == str(tournament_id):
            return lb

    params = {"event": tournament_id}
    async with httpx.AsyncClient(timeout=20.0, headers={"User-Agent": "golf-major-pool/1.0"}) as client:
        r = await client.get(ESPN_SCOREBOARD, params=params)
        r.raise_for_status()
        data = r.json()

    fetched_at = time.time()
    lb = parse_scoreboard_payload(data, fetched_at)
    _cache = (fetched_at, lb)
    return lb


def invalidate_cache() -> None:
    global _cache
    _cache = None


def match_golfer_to_espn(
    roster_name: str,
    roster_espn_id: str | None,
    leaderboard: LeaderboardData,
) -> GolferState | None:
    if roster_espn_id and roster_espn_id in leaderboard.golfers:
        return leaderboard.golfers[roster_espn_id]

    norm = normalize_name(roster_name)
    target = NAME_ALIASES.get(norm, norm)
    for g in leaderboard.golfers.values():
        if normalize_name(g.display_name) == target:
            return g
    for g in leaderboard.golfers.values():
        if target in normalize_name(g.display_name) or normalize_name(g.display_name) in target:
            return g
    return None
