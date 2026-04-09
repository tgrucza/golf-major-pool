import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class Golfer(BaseModel):
    """One pick on a pool team."""

    name: str
    espn_id: str | None = None


class Team(BaseModel):
    name: str
    golfers: list[Golfer] = Field(default_factory=list)


class PoolConfig(BaseModel):
    tournament_id: str = "401811941"
    tournament_name: str | None = None
    rules_text: str = ""
    best_n: int = 4
    """Minimum roster golfers who must make the cut; fewer DQ's the entry."""
    min_cut_makers: int = 4
    teams: list[Team] = Field(default_factory=list)


def load_pool(path: Path) -> PoolConfig:
    raw = path.read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(raw)
    return PoolConfig.model_validate(data)
