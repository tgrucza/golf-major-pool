# Golf Major Pool

Local web dashboard for a fantasy-style golf pool: it reads your team rosters from `data/pool.json`, pulls live scores from ESPN’s public JSON endpoints (unofficial, not a documented API), and ranks teams using **best four scores vs par per round**, **cumulative** across rounds 1–4 (lower cumulative vs par wins).

## Setup

1. Install Python 3.11+.
2. Create a virtual environment and install dependencies:

```powershell
cd C:\Users\tonyg\golf-major-pool
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Configure your pool. Copy `data/pool.example.json` to `data/pool.json` if you do not already have one, then edit team names, golfer names, and optional `espn_id` fields. IDs are the most reliable way to match players; you can copy them from ESPN player URLs or from the tournament leaderboard JSON.

### Import from Excel

If you have a spreadsheet with columns `Entrant`, `Golfer 1` … `Golfer 6`, generate `data/pool.json` (and resolve ESPN ids from the live leaderboard) with:

```powershell
python scripts/import_pool_xlsx.py "C:\path\to\your\sheet.xlsx"
```

Add typo aliases in `scripts/import_pool_xlsx.py` (`ALIASES`) if a name does not match ESPN.

4. Set `tournament_id` to the ESPN event id for the tournament you are tracking (for the 2026 Masters, the id is `401811941`).

Optional: copy `.env.example` to `.env` and set `POOL_PATH`, `PORT`, or `ESPN_CACHE_SECONDS`.

## Run

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use **Refresh** to bypass the short server cache, or enable **Auto-refresh**.

## API

- `GET /api/standings` — JSON leaderboard (uses cached ESPN response when fresh).
- `POST /api/refresh` — clears the cache and returns fresh standings.

## Tests

```powershell
pytest
```

## Deploy on Railway

The repo includes a [`Procfile`](Procfile) and [`runtime.txt`](runtime.txt) so [Railway](https://railway.app) can build and run the app without code changes.

1. Push this project to **GitHub** (or GitLab) if it is not already remote.
2. In Railway: **New project** → **Deploy from GitHub** → select the repo. Root directory is the project root (where `requirements.txt` lives).
3. Railway sets **`PORT`** automatically. The **Procfile** runs:
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. **`data/pool.json`** is part of the repo and is copied into the deploy. After you edit teams or rules, **commit and push** (or trigger **Redeploy** in Railway) so the live site picks up changes.
5. Open the **public HTTPS URL** Railway shows (e.g. `*.up.railway.app`) and share it with your pool.

**Optional environment variables** (Railway → service → **Variables**):

| Variable | Purpose |
|----------|---------|
| `ESPN_CACHE_SECONDS` | Override cache TTL (default in app). |
| `POOL_PATH` | Only if you change where `pool.json` lives in the image. |

You do not need to set `PORT` manually.

## Notes

- ESPN may change or restrict these endpoints; errors are surfaced in the UI.
- If a golfer cannot be matched, they are omitted from that team’s scoring for the fetch; add `espn_id` to fix ambiguous names.
