from __future__ import annotations

from dataclasses import dataclass, field

from app.espn import GolferState, LeaderboardData, match_golfer_to_espn
from app.pool_config import PoolConfig, Team


@dataclass
class GolferPickResult:
    name: str
    espn_id: str | None
    matched: bool
    matched_display_name: str | None
    round_strokes: list[float | None] = field(default_factory=lambda: [None, None, None, None])


@dataclass
class TeamStanding:
    team_name: str
    round_totals: list[float | None]
    cumulative_total: float | None
    golfers: list[GolferPickResult]
    notes: list[str]


def _best_n_sum(values: list[float | None], n: int) -> float | None:
    """
    Sum the best (lowest) n stroke counts for the round; ignore None.
    If fewer than n scores exist, sum all available scores.
    """
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    nums_sorted = sorted(nums)
    take = min(n, len(nums_sorted))
    use = nums_sorted[:take]
    return float(sum(use))


def score_team(
    team: Team,
    leaderboard: LeaderboardData,
    best_n: int,
) -> TeamStanding:
    picks: list[GolferPickResult] = []
    notes: list[str] = []

    for g in team.golfers:
        st = match_golfer_to_espn(g.name, g.espn_id, leaderboard)
        if st is None:
            picks.append(
                GolferPickResult(
                    name=g.name,
                    espn_id=g.espn_id,
                    matched=False,
                    matched_display_name=None,
                    round_strokes=[None, None, None, None],
                )
            )
            notes.append(f"No ESPN match for {g.name}.")
            continue
        picks.append(
            GolferPickResult(
                name=g.name,
                espn_id=g.espn_id,
                matched=True,
                matched_display_name=st.display_name,
                round_strokes=list(st.round_strokes),
            )
        )

    round_totals: list[float | None] = []
    for r in range(4):
        vals = [p.round_strokes[r] for p in picks if p.matched]
        rt = _best_n_sum(vals, best_n)
        round_totals.append(rt)

    cum: float | None = None
    parts = [x for x in round_totals if x is not None]
    if parts:
        cum = float(sum(parts))

    return TeamStanding(
        team_name=team.name,
        round_totals=round_totals,
        cumulative_total=cum,
        golfers=picks,
        notes=notes,
    )


def compute_standings(config: PoolConfig, leaderboard: LeaderboardData) -> list[TeamStanding]:
    rows = [score_team(t, leaderboard, config.best_n) for t in config.teams]

    def sort_key(row: TeamStanding) -> tuple[float, str]:
        total = row.cumulative_total
        if total is None:
            return (1e9, row.team_name)
        return (total, row.team_name)

    rows.sort(key=sort_key)
    return rows
