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
    """Score vs par for each round (R1..R4). Lower is better."""
    round_to_par: list[float | None] = field(default_factory=lambda: [None, None, None, None])


@dataclass
class TeamStanding:
    team_name: str
    round_totals: list[float | None]
    cumulative_total: float | None
    golfers: list[GolferPickResult]
    notes: list[str]
    disqualified: bool = False
    """True until round-3 scores exist anywhere on the leaderboard (cut is known)."""
    cut_pending: bool = False
    made_cut_count: int = 0
    """5th-best (lowest) Sunday (R4) score vs par; tiebreaker when totals tie."""
    tiebreaker_sunday_5th: float | None = None


def _best_n_sum(values: list[float | None], n: int) -> float | None:
    """
    Sum the best (lowest) n scores vs par for the round; ignore None.
    If fewer than n scores exist, sum all available scores.
    """
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    nums_sorted = sorted(nums)
    take = min(n, len(nums_sorted))
    use = nums_sorted[:take]
    return float(sum(use))


def _cut_resolved(leaderboard: LeaderboardData) -> bool:
    """After at least one player has posted a round-3 score, the cut is determined."""
    for g in leaderboard.golfers.values():
        if g.round_strokes[2] is not None or g.round_to_par[2] is not None:
            return True
    return False


def _made_cut(st: GolferState) -> bool:
    r = st.round_strokes
    t = st.round_to_par
    return r[2] is not None or r[3] is not None or t[2] is not None or t[3] is not None


def _sunday_fifth_best_to_par(picks: list[GolferPickResult]) -> float | None:
    """Lowest R4 scores vs par; return 5th-lowest if at least five Sunday scores."""
    sun: list[float] = []
    for p in picks:
        if not p.matched:
            continue
        s = p.round_to_par[3]
        if s is not None:
            sun.append(float(s))
    if len(sun) < 5:
        return None
    sun.sort()
    return sun[4]


def score_team(
    team: Team,
    leaderboard: LeaderboardData,
    best_n: int,
    min_cut_makers: int,
) -> TeamStanding:
    picks: list[GolferPickResult] = []
    notes: list[str] = []

    made_cut_count = 0
    for g in team.golfers:
        st = match_golfer_to_espn(g.name, g.espn_id, leaderboard)
        if st is None:
            picks.append(
                GolferPickResult(
                    name=g.name,
                    espn_id=g.espn_id,
                    matched=False,
                    matched_display_name=None,
                    round_to_par=[None, None, None, None],
                )
            )
            notes.append(f"No ESPN match for {g.name}.")
            continue
        if _made_cut(st):
            made_cut_count += 1
        picks.append(
            GolferPickResult(
                name=g.name,
                espn_id=g.espn_id,
                matched=True,
                matched_display_name=st.display_name,
                round_to_par=list(st.round_to_par),
            )
        )

    cut_ok = _cut_resolved(leaderboard)

    disqualified = False
    if cut_ok and made_cut_count < min_cut_makers:
        disqualified = True
        notes.append(
            f"DQ: only {made_cut_count} golfer(s) made the cut; need {min_cut_makers}."
        )

    round_totals: list[float | None] = []
    for r in range(4):
        vals = [p.round_to_par[r] for p in picks if p.matched]
        rt = _best_n_sum(vals, best_n)
        round_totals.append(rt)

    cum: float | None = None
    parts = [x for x in round_totals if x is not None]
    if parts:
        cum = float(sum(parts))

    tiebreaker = _sunday_fifth_best_to_par(picks)

    if disqualified:
        cum = None

    return TeamStanding(
        team_name=team.name,
        round_totals=round_totals,
        cumulative_total=cum,
        golfers=picks,
        notes=notes,
        disqualified=disqualified,
        cut_pending=not cut_ok,
        made_cut_count=made_cut_count,
        tiebreaker_sunday_5th=tiebreaker if not disqualified else None,
    )


def _sort_key(row: TeamStanding) -> tuple:
    """Lower cumulative vs par wins; then lower Sunday 5th tiebreaker; DQ last."""
    name = row.team_name.lower()
    if row.disqualified:
        return (2, 1e12, 1e12, name)
    total = row.cumulative_total
    if total is None:
        t = 1e12
    else:
        t = float(total)
    tb = row.tiebreaker_sunday_5th
    if tb is None:
        tb_key = 1e12
    else:
        tb_key = float(tb)
    return (0, t, tb_key, name)


def compute_standings(config: PoolConfig, leaderboard: LeaderboardData) -> list[TeamStanding]:
    rows = [
        score_team(t, leaderboard, config.best_n, config.min_cut_makers)
        for t in config.teams
    ]
    rows.sort(key=_sort_key)
    return rows
