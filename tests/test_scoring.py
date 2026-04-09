from app.espn import GolferState, LeaderboardData, parse_scoreboard_payload
from app.pool_config import Golfer, PoolConfig, Team
from app.scoring import _best_n_sum, score_team


def test_best_n_sum_picks_lowest_four():
    vals = [72.0, 71.0, 70.0, 69.0, 68.0, 80.0]
    assert _best_n_sum(vals, 4) == 68 + 69 + 70 + 71


def test_best_n_sum_fewer_than_n():
    vals = [72.0, 71.0, None]
    assert _best_n_sum(vals, 4) == 72 + 71


def test_score_team_synthetic():
    lb = LeaderboardData(
        tournament_name="Test",
        status_text="In Progress",
        fetched_at_epoch=0.0,
        raw_event={},
        golfers={
            "1": GolferState(
                espn_id="1",
                display_name="A",
                to_par_display="E",
                round_strokes=[70.0, None, None, None],
            ),
            "2": GolferState(
                espn_id="2",
                display_name="B",
                to_par_display="E",
                round_strokes=[71.0, None, None, None],
            ),
            "3": GolferState(
                espn_id="3",
                display_name="C",
                to_par_display="E",
                round_strokes=[72.0, None, None, None],
            ),
            "4": GolferState(
                espn_id="4",
                display_name="D",
                to_par_display="E",
                round_strokes=[73.0, None, None, None],
            ),
            "5": GolferState(
                espn_id="5",
                display_name="E",
                to_par_display="E",
                round_strokes=[80.0, None, None, None],
            ),
        },
    )
    team = Team(
        name="T1",
        golfers=[
            Golfer(name="A", espn_id="1"),
            Golfer(name="B", espn_id="2"),
            Golfer(name="C", espn_id="3"),
            Golfer(name="D", espn_id="4"),
            Golfer(name="E", espn_id="5"),
        ],
    )
    row = score_team(team, lb, 4, 4)
    assert row.round_totals[0] == 70 + 71 + 72 + 73
    assert row.cumulative_total == row.round_totals[0]
    assert row.cut_pending is True
    assert row.disqualified is False


def test_parse_scoreboard_minimal():
    payload = {
        "events": [
            {
                "id": "401811941",
                "name": "Masters Tournament",
                "status": {
                    "type": {"description": "In Progress"},
                },
                "competitions": [
                    {
                        "competitors": [
                            {
                                "id": "1",
                                "type": "athlete",
                                "athlete": {"displayName": "Test Player"},
                                "score": "-1",
                                "linescores": [
                                    {"value": 71.0, "period": 1},
                                ],
                            }
                        ]
                    }
                ],
            }
        ]
    }
    lb = parse_scoreboard_payload(payload, 0.0)
    assert lb.tournament_name == "Masters Tournament"
    assert "1" in lb.golfers
    assert lb.golfers["1"].round_strokes[0] == 71.0


def test_dq_when_under_four_made_cut():
    lb = LeaderboardData(
        tournament_name="Test",
        status_text="In Progress",
        fetched_at_epoch=0.0,
        raw_event={},
        golfers={
            "1": GolferState(
                espn_id="1",
                display_name="A",
                to_par_display="E",
                round_strokes=[70.0, 70.0, 72.0, None],
            ),
            "2": GolferState(
                espn_id="2",
                display_name="B",
                to_par_display="E",
                round_strokes=[71.0, 71.0, 73.0, None],
            ),
            "3": GolferState(
                espn_id="3",
                display_name="C",
                to_par_display="E",
                round_strokes=[72.0, 72.0, 74.0, None],
            ),
        },
    )
    team = Team(
        name="T1",
        golfers=[
            Golfer(name="A", espn_id="1"),
            Golfer(name="B", espn_id="2"),
            Golfer(name="C", espn_id="3"),
        ],
    )
    row = score_team(team, lb, 4, 4)
    assert row.cut_pending is False
    assert row.made_cut_count == 3
    assert row.disqualified is True
    assert row.cumulative_total is None


def test_pool_config_roundtrip():
    cfg = PoolConfig(
        tournament_id="401811941",
        rules_text="x",
        best_n=4,
        teams=[Team(name="A", golfers=[Golfer(name="P", espn_id="1")])],
    )
    assert cfg.teams[0].golfers[0].name == "P"
