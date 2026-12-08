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

    # Import diary.csv and reviews.csv into diary table
    _import_diary_and_reviews(conn, folder)


def _import_diary_and_reviews(conn, folder: Path):
    """Parse diary.csv and reviews.csv and sync entries into the diary table."""
    diary_csv = folder / "diary.csv"
    reviews_csv = folder / "reviews.csv"

    diary_df = _read_csv_safe(diary_csv)
    reviews_df = _read_csv_safe(reviews_csv)

    if diary_df is None and reviews_df is None:
        print("No diary.csv or reviews.csv found. Skipping diary import.\n")
        return

    review_uris = set()
    review_name_date = set()
    if reviews_df is not None:
        for _, row in reviews_df.iterrows():
            has_review_text = pd.notna(row.get("Review")) and str(row.get("Review")).strip() != ""
            if not has_review_text:
                continue
            r_uri = str(row["Letterboxd URI"]).strip() if pd.notna(row.get("Letterboxd URI")) else ""
            if r_uri:
                review_uris.add(r_uri)
            r_name = str(row["Name"]).strip().lower() if pd.notna(row.get("Name")) else ""
            r_year = int(row["Year"]) if pd.notna(row.get("Year")) else 0
            r_date = str(row["Watched Date"]).strip() if pd.notna(row.get("Watched Date")) else ""
            if r_name and r_date:
                review_name_date.add((r_name, r_year, r_date))

    entries = []
    seen_uris = set()

    if diary_df is not None:
        # Sort chronologically so diary_id reflects watch order
        diary_df = diary_df.copy()
        diary_df["_sort_watched"] = diary_df["Watched Date"].fillna(diary_df.get("Date", "")).astype(str)
        diary_df["_sort_date"] = diary_df["Date"].fillna("").astype(str) if "Date" in diary_df.columns else ""
        diary_df = diary_df.sort_values(["_sort_watched", "_sort_date"], kind="mergesort")

        for _, row in diary_df.iterrows():
            diary_uri = str(row["Letterboxd URI"]).strip() if pd.notna(row.get("Letterboxd URI")) else ""
            name = str(row["Name"]).strip() if pd.notna(row.get("Name")) else ""
            year = int(row["Year"]) if pd.notna(row.get("Year")) else 0
            watched_date = (
                str(row["Watched Date"]).strip()
                if pd.notna(row.get("Watched Date")) and str(row.get("Watched Date")).strip()
                else (str(row["Date"]).strip() if pd.notna(row.get("Date")) else "")
            )
            rating_raw = row.get("Rating")
            rating = float(rating_raw) if pd.notna(rating_raw) and str(rating_raw).strip() != "" else None
            rewatch_raw = row.get("Rewatch")
            rewatch = 1 if pd.notna(rewatch_raw) and str(rewatch_raw).strip().lower() in ("yes", "1", "true") else 0
            has_review = 1 if (
                (diary_uri and diary_uri in review_uris)
                or (name and watched_date and (name.lower(), year, watched_date) in review_name_date)
            ) else 0

            if diary_uri:
                seen_uris.add(diary_uri)
            entries.append((diary_uri or None, name, year, watched_date, rating, rewatch, has_review))

    # Also include any review rows not present in diary.csv
    if reviews_df is not None:
        for _, row in reviews_df.iterrows():
            diary_uri = str(row["Letterboxd URI"]).strip() if pd.notna(row.get("Letterboxd URI")) else ""
            if diary_uri and diary_uri in seen_uris:
                continue
            name = str(row["Name"]).strip() if pd.notna(row.get("Name")) else ""
            year = int(row["Year"]) if pd.notna(row.get("Year")) else 0
            watched_date = (
                str(row["Watched Date"]).strip()
                if pd.notna(row.get("Watched Date")) and str(row.get("Watched Date")).strip()
                else (str(row["Date"]).strip() if pd.notna(row.get("Date")) else "")
            )
            if not watched_date:
                continue
            rating_raw = row.get("Rating")
            rating = float(rating_raw) if pd.notna(rating_raw) and str(rating_raw).strip() != "" else None
            rewatch_raw = row.get("Rewatch")
            rewatch = 1 if pd.notna(rewatch_raw) and str(rewatch_raw).strip().lower() in ("yes", "1", "true") else 0
            if diary_uri:
                seen_uris.add(diary_uri)
            entries.append((diary_uri or None, name, year, watched_date, rating, rewatch, 1))

    cursor = conn.cursor()
    upserted = 0
    skipped = 0

    for diary_uri, name, year, watched_date, rating, rewatch, has_review in entries:
        db_movie = find_movie_by_name_year(conn, name, year)
        if not db_movie:
            skipped += 1
            continue
        movie_id = db_movie[0]

        if diary_uri:
            cursor.execute("""
                INSERT INTO diary (movie_id, diary_uri, watched_date, rating, rewatch, review)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(diary_uri) DO UPDATE SET
                    movie_id = excluded.movie_id,
                    watched_date = excluded.watched_date,
                    rating = excluded.rating,
                    rewatch = excluded.rewatch,
                    review = excluded.review
            """, (movie_id, diary_uri, watched_date, rating, rewatch, has_review))
        else:
            cursor.execute("""
                INSERT INTO diary (movie_id, diary_uri, watched_date, rating, rewatch, review)
                VALUES (?, NULL, ?, ?, ?, ?)
            """, (movie_id, watched_date, rating, rewatch, has_review))
        upserted += 1

    # Remove stale diary entries no longer in the export
    if seen_uris:
        cursor.execute("CREATE TEMP TABLE IF NOT EXISTS temp_diary_uris (uri TEXT PRIMARY KEY);")
        cursor.execute("DELETE FROM temp_diary_uris;")
        cursor.executemany("INSERT INTO temp_diary_uris VALUES (?)", [(u,) for u in seen_uris])
        cursor.execute("DELETE FROM diary WHERE diary_uri IS NOT NULL AND diary_uri NOT IN (SELECT uri FROM temp_diary_uris);")
        cursor.execute("DROP TABLE temp_diary_uris;")

    conn.commit()
    print(f"[OK] Diary synced: {upserted} entries stored ({skipped} unmatched).\n")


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
                (folder / "diary.csv").exists(),
                (folder / "reviews.csv").exists(),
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
