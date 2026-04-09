from app.espn import parse_display_to_par


def test_parse_display_to_par():
    assert parse_display_to_par("E") == 0.0
    assert parse_display_to_par("-5") == -5.0
    assert parse_display_to_par("+2") == 2.0
    assert parse_display_to_par(None) is None
