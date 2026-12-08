import sys
import time
from datetime import datetime
from pathlib import Path

# Force UTF-8 stdout/stderr on Windows to avoid cp1252 UnicodeEncodeError
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import pandas as pd

from core.config import EXPORTS_DIR, PROJECT_DIR
from core.database import (
    get_connection,
    create_tables,
    set_metadata,
    find_movie_by_uri,
    find_movie_by_name_year,
)
from core.imdb import setup_imdb_ratings
from core.enrichment import enrich_movie
from core.export_selector import (
    select_export_folder,
    get_latest_export_folder,
    save_stored_export_folder,
)


def step_1_setup(conn):
    """Step 1:
    - Runs PRAGMA foreign_keys=ON (handled by get_connection)
    - Creates any missing tables, indexes, and active_movies view
    - Ensures IMDb dataset is available, gunzipped, and loaded into imdb_ratings
    """
    print("=" * 60)
    print("STEP 1: Database Setup & IMDb Ratings Initialization")
    print("=" * 60)

    # 1. Create missing tables and view
    create_tables(conn)
    print("[DB] Tables and views verified.")

    # 2. Check / update IMDb ratings dataset
    setup_imdb_ratings(conn)


def _read_csv_safe(csv_path: Path):
    """Read a Letterboxd CSV file into a DataFrame, returning None if missing or empty."""
    if not csv_path.exists():
        return None
    try:
        df = pd.read_csv(csv_path)
        return None if df.empty else df
    except Exception as e:
        print(f"Error parsing CSV {csv_path.name}: {e}")
        return None


def _parse_csv_row(row):
    """Extract normalized movie fields from a Letterboxd CSV row."""
    uri = str(row["Letterboxd URI"]).strip() if pd.notna(row.get("Letterboxd URI")) else ""
    name = str(row["Name"]).strip() if pd.notna(row.get("Name")) else ""
    year = int(row["Year"]) if pd.notna(row.get("Year")) else 0
    rated_date = str(row["Date"]).strip() if pd.notna(row.get("Date")) else ""

    rating_raw = row.get("Rating")
    rating = float(rating_raw) if pd.notna(rating_raw) and str(rating_raw).strip() != "" else None
    return uri, name, year, rated_date, rating


def step_2_import_csv(conn, export_path: Path):
    """Step 2:
    - Load watched.csv, ratings.csv, and likes/films.csv from the export folder.
    - Merge entries by URI (with name + year fallback):
      - Movies in watched.csv but not ratings.csv keep rating = NULL.
      - Movies in likes/films.csv get liked = 1; others get liked = 0.
    - For each merged entry: query movies by URI, fallback to name + year.
      - If found: compare rating, rated_date, uri, liked; UPDATE if different.
      - If not found: INSERT with fetch_status = 'pending'.
    - After loop: set is_active = 1 for active URIs, 0 for others.
    - Commit the transaction once.
    """
    folder = export_path.parent if export_path.is_file() else export_path
    watched_csv = folder / "watched.csv"
    ratings_csv = folder / "ratings.csv"
    likes_csv = folder / "likes" / "films.csv"

    print("=" * 60)
    print(f"STEP 2: Importing Letterboxd CSVs from {folder.name}")
    print("=" * 60)

    watched_df = _read_csv_safe(watched_csv)
    ratings_df = _read_csv_safe(ratings_csv)
    likes_df = _read_csv_safe(likes_csv)

    if watched_df is None and ratings_df is None and likes_df is None:
        print("No watched.csv, ratings.csv, or likes/films.csv data found. Skipping Step 2.")
        return

    # Collect liked URIs and (name, year) fallbacks
    liked_uris = set()
    liked_name_years = set()
    if likes_df is not None:
        for _, row in likes_df.iterrows():
            uri, name, year, _, _ = _parse_csv_row(row)
            if uri:
                liked_uris.add(uri)
            if name:
                liked_name_years.add((name.lower(), year))

    # Merge watched -> ratings -> likes (ratings take precedence for rating & date)
    merged_movies = {}
    for df in (watched_df, ratings_df, likes_df):
        if df is None:
            continue
        for _, row in df.iterrows():
            uri, name, year, rated_date, rating = _parse_csv_row(row)
            key = uri if uri else (name.lower(), year)
            existing = merged_movies.get(key)
            if existing is None:
                merged_movies[key] = {
                    "uri": uri,
                    "name": name,
                    "year": year,
                    "rated_date": rated_date,
                    "rating": rating,
                }
            else:
                if rating is not None:
                    existing["rating"] = rating
                if rated_date and (df is ratings_df or not existing["rated_date"]):
                    existing["rated_date"] = rated_date

    active_csv_uris = set()
    cursor = conn.cursor()

    inserted_count = 0
    updated_count = 0
    unchanged_count = 0

    for entry in merged_movies.values():
        uri = entry["uri"]
        name = entry["name"]
        year = entry["year"]
        rated_date = entry["rated_date"]
        rating = entry["rating"]
        liked = 1 if (uri and uri in liked_uris) or (name and (name.lower(), year) in liked_name_years) else 0

        if uri:
            active_csv_uris.add(uri)

        # 1. Query by URI
        db_movie = find_movie_by_uri(conn, uri)
        # 2. Fallback to name + year
        if not db_movie:
            db_movie = find_movie_by_name_year(conn, name, year)

        if db_movie:
            movie_id, db_name, db_year, db_rating, db_rated_date, db_uri, db_liked = db_movie

            # Compare rating, rated_date, uri, and liked
            rating_differs = False
            if rating is None and db_rating is not None:
                rating_differs = True
            elif rating is not None and db_rating is None:
                rating_differs = True
            elif rating is not None and db_rating is not None and abs(rating - db_rating) > 0.001:
                rating_differs = True

            date_differs = (rated_date != (db_rated_date or ""))
            uri_differs = (uri != (db_uri or ""))
            liked_differs = (liked != int(db_liked or 0))

            if rating_differs or date_differs or uri_differs or liked_differs:
                cursor.execute("""
                    UPDATE movies
                    SET rating = ?, rated_date = ?, uri = ?, liked = ?
                    WHERE movie_id = ?
                """, (rating, rated_date, uri, liked, movie_id))
                updated_count += 1
            else:
                unchanged_count += 1
        else:
            cursor.execute("""
                INSERT INTO movies (name, year, rating, rated_date, uri, liked, fetch_status, is_active)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', 1)
            """, (name, year, rating, rated_date, uri, liked))
            inserted_count += 1

    # After loop: update is_active for all movies using temp table
    cursor.execute("CREATE TEMP TABLE IF NOT EXISTS temp_active_uris (uri TEXT PRIMARY KEY);")
    cursor.execute("DELETE FROM temp_active_uris;")
    cursor.executemany("INSERT INTO temp_active_uris VALUES (?)", [(u,) for u in active_csv_uris])

    cursor.execute("""
        UPDATE movies
        SET is_active = CASE
            WHEN uri IN (SELECT uri FROM temp_active_uris) THEN 1
            ELSE 0
        END;
    """)
    cursor.execute("DROP TABLE temp_active_uris;")

    # Record last_csv_import timestamp
    set_metadata(conn, "last_csv_import", datetime.now().isoformat())

    # Single commit after the loop and is_active update
    conn.commit()

    print(f"[OK] CSVs processed: {inserted_count} inserted, {updated_count} updated, {unchanged_count} unchanged.")
    print(f"[OK] {len(active_csv_uris)} movies marked active ({len(liked_uris)} liked).\n")


# --------------------------------------------------------------------------
# MIGRATION ENRICHMENT BEHAVIOR CONFIGURATION
# --------------------------------------------------------------------------

"""
When True, it searches TMDb to re-resolve TMDb IDs AND fetches full movie details.
When False, it reuses the current tmdb_id directly to update movie details without repeating TMDb searches.
"""

FORCE_SEARCH_TMDB = False


def step_3_tmdb_fetch(conn):
    """Step 3:
    - For every row with fetch_status pending, failed, or not_found:
      - Enrich movie using enrich_movie helper (TMDb search/details, collection, people, countries, companies)
      - Sets fetch_status to ok, not_found, or failed.
    """
    print("=" * 60)
    print("STEP 3: TMDb Metadata Enrichment & Link Tables Population")
    print("=" * 60)

    cursor = conn.cursor()
    cursor.execute("""
        SELECT movie_id, name, year, tmdb_id
        FROM movies
        WHERE fetch_status IN ('pending', 'failed', 'not_found')
            AND is_active = 1
        ORDER BY movie_id ASC
    """)
    pending_movies = cursor.fetchall()
    total = len(pending_movies)

    if total == 0:
        print("[OK] All movies are updated. Nothing to fetch.\n")
        return

    print(f"Found {total} movies to fetch.\n")

    success_count = 0
    not_found_count = 0
    failed_count = 0

    for i, (movie_id, name, year, existing_tmdb_id) in enumerate(pending_movies, start=1):
        print(f"[{i}/{total}] '{name}' ({year})...", end=" ", flush=True)

        try:
            tmdb_id_param = None if FORCE_SEARCH_TMDB else existing_tmdb_id
            status = enrich_movie(conn, movie_id, name, year, existing_tmdb_id=tmdb_id_param)
            if status == "ok":
                success_count += 1
                print("[OK]")
            elif status == "not_found":
                not_found_count += 1
                print("[NOT FOUND on TMDb]")
            else:
                failed_count += 1
                print(f"[{status.upper()}]")
        except Exception as e:
            print(f"[FAILED] Error: {e}")
            cursor.execute("UPDATE movies SET fetch_status = 'failed' WHERE movie_id = ?", (movie_id,))
            conn.commit()
            failed_count += 1

        # Rate limit safety delay
        time.sleep(0.1)

    print("\n" + "=" * 60)
    print(f"Step 3 Complete: {success_count} ok, {not_found_count} not found, {failed_count} failed.")
    print("=" * 60 + "\n")


def run_pipeline(export_folder: Path = None, interactive: bool = False, refresh_stats: bool = True):
    """Run the complete ingestion, enrichment, and stats export pipeline without CLI argparse."""
    conn = get_connection()

    try:
        # Step 1: Database Setup, Schema & IMDb Ratings
        step_1_setup(conn)

        # Determine export folder
        folder = export_folder
        if not folder:
            folder = get_latest_export_folder()
        if not folder and interactive:
            folder = select_export_folder(conn, interactive=True)

        if folder:
            save_stored_export_folder(conn, folder)
            has_csv = any((
                (folder / "ratings.csv").exists(),
                (folder / "watched.csv").exists(),
                (folder / "likes" / "films.csv").exists(),
            ))
            if has_csv:
                # Step 2: Letterboxd CSV Import with active URIs
                step_2_import_csv(conn, folder)

                # Step 3: TMDb API Enrichment & Link Tables
                step_3_tmdb_fetch(conn)
            else:
                print(f"Notice: No Letterboxd CSVs found in {folder}. Skipping CSV import.")
        else:
            print("Notice: No export folder selected. Skipping CSV import.")

    finally:
        conn.close()


def main():
    """Main pipeline entrypoint without argparse."""
    run_pipeline(interactive=False, refresh_stats=True)


if __name__ == "__main__":
    main()
