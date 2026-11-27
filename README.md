# 🎬 Letterboxd Data Analyzer

An interactive analytics dashboard for your personal [Letterboxd](https://letterboxd.com) film diary. Built with **Python**, **SQLite**, **FastAPI**, **TMDb metadata**, **Chart.js**, and modern HTML/CSS/JavaScript.

---

## Features

- **KPI Hero Strip** — Total films logged, average rating, IMDb consensus comparison, total watch time, top genres, directors, and performers.
- **Interactive Chart.js Visualizations** — Click-to-drill-down charts:
  - **Rating Distribution** — 0.5★ to 5.0★ half-star breakdown.
  - **Release Timeline** — Toggle between Decades and Individual Years.
  - **Genres Breakdown** — Toggle between *Most Watched* and *Highest Rated*.
  - **Directors & Performers** — Toggle between *Most Watched* and *Highest Rated*.
  - **World Cinema** — Production countries breakdown.
- **Taste Divergence (You vs. IMDb)** — Films you rated significantly higher or lower than the IMDb crowd.
- **Franchise & Saga Tracker** — Progress bars for movie collections with click-to-filter.
- **Film Explorer** — Live multi-field search, sorting, poster grid / table view toggle, and rich modal with TMDb backdrops, cast chips, and links to Letterboxd & IMDb.
- **In-Dashboard Updates** — Refresh stats or run a full data update without leaving the browser.

---

## Architecture

```
data_exports/           ← Your Letterboxd CSV exports (ratings.csv, etc.)
imdb_dataset/           ← Auto-downloaded IMDb ratings TSV (title.ratings.tsv.gz)
database/letterboxd.db  ← SQLite database (auto-created)
        │
        ▼
core/main.py            ← Ingestion pipeline (CSV import + TMDb enrichment)
core/stats.py           ← Analytics & query engine
        │
        ▼
dashboard/api.py        ← FastAPI server
dashboard/frontend/     ← index.html + app.js + style.css (Chart.js SPA)
```

---

## Prerequisites

- **Python 3.11+**
- A **TMDb API Read Access Token** (free — see below)
- Your **Letterboxd data export** (see [Exporting your data](#exporting-your-letterboxd-data))

---

## Getting a TMDb API Token

The app uses the [TMDb API](https://www.themoviedb.org/) to enrich your film diary with posters, backdrops, cast, genres, runtime, and collection data.

1. Create a free account at [themoviedb.org](https://www.themoviedb.org/signup).
2. Go to **Settings → API** → [https://www.themoviedb.org/settings/api](https://www.themoviedb.org/settings/api).
3. Under **API Read Access Token**, copy the long Bearer token (starts with `eyJ...`).

> [!NOTE]
> The TMDb API is **free** for personal, non-commercial use. No credit card required.

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/your-username/letterboxd-data-analyzer.git
cd letterboxd-data-analyzer
```

### 2. Create a virtual environment & install dependencies

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure your environment

Copy `.env.example` to `.env` and paste your TMDb token:

```bash
cp .env.example .env   # macOS / Linux
copy .env.example .env # Windows
```

Edit `.env`:

```env
TMDB_TOKEN=your_tmdb_read_access_token_here
```

### 4. Add your Letterboxd export

See [Exporting your Letterboxd data](#exporting-your-letterboxd-data) below.  
Place the extracted export folder inside the `data_exports/` directory:

```
data_exports/
└── letterboxd-username-2024-01-01-12-00-utc/
    ├── ratings.csv
    ├── diary.csv
    ├── watchlist.csv
    └── ...
```

---

## Usage

### Interactive launcher (recommended)

```bash
python run.py
```

This shows a menu:

```
==========================================================
        🎬 LETTERBOXD DATA ANALYZER LAUNCHER
==========================================================
  [1] Ingest Data & Open Dashboard (Default)
  [2] Open Dashboard Directly (View Previous Data)
  [3] Ingest Data Only (Run pipeline without Dashboard)
  [4] Exit
==========================================================
```

### Command-line flags

| Flag | Description |
|------|-------------|
| `python run.py -d` / `--dashboard` | Launch dashboard only (skip ingestion) |
| `python run.py -i` / `--ingest` | Run ingestion pipeline only |
| `python run.py -a` / `--all` | Ingest + open dashboard |

### PowerShell launcher (Windows)

```powershell
.\run.ps1
```

### Dashboard URL

Once running, the dashboard is available at:

```
http://127.0.0.1:8000
```

---

## Ingestion Pipeline

Running the ingestion pipeline (`core/main.py`) performs three steps:

1. **Database Setup** — Creates SQLite tables and downloads/updates the IMDb ratings dataset (`imdb_dataset/title.ratings.tsv.gz`).
2. **CSV Import** — Reads your Letterboxd `ratings.csv`, inserts new films, updates changed ratings, and marks removed films as inactive.
3. **TMDb Enrichment** — Fetches poster, backdrop, runtime, genres, cast, directors, production countries, companies, and collection data for any new or pending films via the TMDb API.

---

## Exporting your Letterboxd data

1. Log in to [letterboxd.com](https://letterboxd.com).
2. Go to **Settings → Data → Export your data**.
3. Click **Export** and download the ZIP file.
4. Extract the ZIP and move the resulting folder into the `data_exports/` directory of this project.

---

## Project Structure

```
letterboxd-data-analyzer/
├── core/
│   ├── config.py          # Paths, tokens, and constants
│   ├── database.py        # SQLite connection and schema
│   ├── migrations.py      # Schema version migrations
│   ├── main.py            # Ingestion pipeline entry point
│   ├── enrichment.py      # TMDb metadata enrichment logic
│   ├── tmdb.py            # TMDb API client
│   ├── imdb.py            # IMDb dataset download & loader
│   ├── stats.py           # Analytics & query engine
│   ├── export_selector.py # Letterboxd export folder picker
│   └── localization.py    # ISO language code → name mapping
├── dashboard/
│   ├── api.py             # FastAPI application & endpoints
│   ├── database.py        # DB dependency injection for FastAPI
│   ├── frontend/
│   │   ├── index.html     # Dashboard SPA shell
│   │   ├── app.js         # Chart.js, filters, modal logic
│   │   ├── dashboard.js   # Dashboard initialisation
│   │   └── style.css      # Styles
│   └── routes/
│       ├── movies.py      # /api/movies/* endpoints
│       └── stats.py       # /api/stats/* endpoints
├── data_exports/          # Your Letterboxd export folders (gitignored)
├── database/              # SQLite DB file (gitignored)
├── imdb_dataset/          # IMDb TSV dataset (gitignored)
├── .env                   # Your secrets (gitignored)
├── .env.example           # Template — copy to .env
├── requirements.txt
├── run.py                 # Cross-platform launcher
└── run.ps1                # PowerShell launcher (Windows)
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Dashboard SPA |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/database` | DB summary |
| `GET` | `/api/stats` | Full stats payload |
| `POST` | `/api/refresh-stats` | Recompute stats from DB |
| `POST` | `/api/update-database` | Run full pipeline in background |
| `GET` | `/api/status` | Background job status |
| `GET` | `/api/movies/` | Filtered & paginated movie list |
| `GET` | `/api/movies/all` | Full movie list |
| `GET` | `/api/movies/{id}` | Single movie detail |
| `GET` | `/api/stats/kpi` | KPI metrics |
| `GET` | `/api/stats/ratings` | Rating distribution |
| `GET` | `/api/stats/genres` | Genre breakdown |
| `GET` | `/api/stats/directors` | Director stats |
| `GET` | `/api/stats/collections` | Franchise / collection data |

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `fastapi` | Web framework & REST API |
| `uvicorn[standard]` | ASGI server |
| `requests` | TMDb & IMDb HTTP calls |
| `pandas` | CSV parsing |
| `python-dotenv` | `.env` file loading |
| `pycountry` | ISO language code resolution |

---

## License

This project is for personal use. TMDb data is used under the [TMDb API Terms of Use](https://www.themoviedb.org/documentation/api/terms-of-use). IMDb data is provided by [IMDb](https://www.imdb.com/interfaces/) for personal, non-commercial use.
