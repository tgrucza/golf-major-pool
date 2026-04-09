"""
Read pool entries from an Excel file and write data/pool.json with ESPN athlete ids.

Usage (from project root):
  python scripts/import_pool_xlsx.py "path/to/file.xlsx"
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import openpyxl

# Project root (parent of scripts/)
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.espn import ESPN_SCOREBOARD, normalize_name, parse_scoreboard_payload  # noqa: E402


def fetch_leaderboard_sync(tournament_id: str) -> dict:
    url = f"{ESPN_SCOREBOARD}?event={tournament_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "golf-major-pool-import/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_name_to_id_map(tournament_id: str) -> dict[str, str]:
    data = fetch_leaderboard_sync(tournament_id)
    lb = parse_scoreboard_payload(data, 0.0)
    by_norm: dict[str, str] = {}
    for aid, g in lb.golfers.items():
        key = normalize_name(g.display_name)
        if key not in by_norm:
            by_norm[key] = aid
    return by_norm


ALIASES: dict[str, str] = {
    "xabder schauffele": "xander schauffele",
}


def resolve_id(name: str, by_norm: dict[str, str]) -> str | None:
    key = normalize_name(name)
    key = ALIASES.get(key, key)
    if key in by_norm:
        return by_norm[key]
    for k, aid in by_norm.items():
        if key in k or k in key:
            return aid
    return None


RULES = """Scoring:
• At the end of each round, the best four scores of your selected golfers will be totaled
• The best cumulative 4 day score will be the winner
• All entries must have at least 4 selected golfers make the cut or the entry will be DQ'd
• Tiebreaker -- In the event of a tie for the total pool, the entrants 5th best golfer score on Sunday will be used to determine the winner. If the tie is not broken after this, the money will be split between the tied participants.
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx_path", type=Path)
    ap.add_argument("--tournament-id", default="401811941")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "pool.json")
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.xlsx_path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise SystemExit("empty sheet")

    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    if header[0].lower() != "entrant":
        raise SystemExit(f"unexpected header: {header}")

    by_norm = build_name_to_id_map(args.tournament_id)
    teams: list[dict] = []
    unmatched: list[str] = []

    for row in rows[1:]:
        if not row or row[0] is None:
            continue
        entrant = str(row[0]).strip()
        if not entrant:
            continue
        golfers: list[dict] = []
        for cell in row[1:7]:
            if cell is None:
                continue
            name = str(cell).strip()
            if not name:
                continue
            gid = resolve_id(name, by_norm)
            if gid is None:
                unmatched.append(name)
                golfers.append({"name": name})
            else:
                golfers.append({"name": name, "espn_id": gid})

        if golfers:
            teams.append({"name": entrant, "golfers": golfers})

    if unmatched:
        uniq = sorted(set(unmatched))
        print("WARNING: could not resolve ESPN id for:", ", ".join(uniq), file=sys.stderr)

    out = {
        "tournament_id": args.tournament_id,
        "tournament_name": "Masters Tournament 2026",
        "rules_text": RULES.strip(),
        "best_n": 4,
        "min_cut_makers": 4,
        "teams": teams,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(teams)} teams to {args.out}")


if __name__ == "__main__":
    main()
