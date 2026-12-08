"""Letterboxd Data Analyzer - Core Statistics & Analytics Engine
Pure SQLite-based statistical calculations and query builders.
Does NOT import from any legacy or temporary folders.
"""

import sqlite3
from typing import Any, Dict, List, Optional
from datetime import datetime

from core.localization import get_language_name


def compute_kpi_summary(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Compute top-level KPI metrics."""
    cursor = conn.cursor()

    # Total movies & average rating & runtime
    cursor.execute("""
        SELECT 
            COUNT(*),
            ROUND(AVG(rating), 2),
            SUM(COALESCE(runtime, 0)),
            MIN(year),
            MAX(year)
        FROM active_movies
    """)
    row = cursor.fetchone()
    total_movies = row[0] or 0
    avg_rating = row[1] or 0.0
    total_runtime = row[2] or 0
    min_year = row[3] or 0
    max_year = row[4] or 0

    # IMDb average on 5-star scale
    cursor.execute("""
        SELECT ROUND(AVG(ir.rating / 2.0), 2)
        FROM active_movies m
        JOIN imdb_ratings ir ON m.imdb_id = ir.imdb_id
        WHERE ir.rating IS NOT NULL
    """)
    row_imdb = cursor.fetchone()
    avg_imdb_rating = row_imdb[0] if (row_imdb and row_imdb[0]) else 0.0

    # Entity counts
    cursor.execute("SELECT COUNT(DISTINCT genre_id) FROM movie_genres mg JOIN active_movies m ON mg.movie_id = m.movie_id")
    total_genres = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT country_code) FROM movie_countries mc JOIN active_movies m ON mc.movie_id = m.movie_id")
    total_countries = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT person_id) FROM movie_directors md JOIN active_movies m ON md.movie_id = m.movie_id")
    total_directors = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT person_id) FROM movie_cast mc JOIN active_movies m ON mc.movie_id = m.movie_id")
    total_actors = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT company_id) FROM movie_companies mc JOIN active_movies m ON mc.movie_id = m.movie_id")
    total_companies = cursor.fetchone()[0]

    # 5-star and 4+-star counts
    cursor.execute("SELECT COUNT(*) FROM active_movies WHERE rating = 5.0")
    five_star_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM active_movies WHERE rating >= 4.0")
    four_plus_count = cursor.fetchone()[0]

    # Watch time calculation
    total_minutes = int(total_runtime)
    days = total_minutes // (24 * 60)
    hours = (total_minutes % (24 * 60)) // 60
    watch_time_days_hours = f"{days} days {hours} hours"
    imdb_diff = round(avg_rating - avg_imdb_rating, 2)

    # Top genre
    cursor.execute("""
        SELECT mg.genre_name, COUNT(*) 
        FROM movie_genres mg 
        JOIN active_movies m ON mg.movie_id = m.movie_id 
        GROUP BY mg.genre_name 
        ORDER BY COUNT(*) DESC 
        LIMIT 1
    """)
    top_genre_row = cursor.fetchone()
    top_genre_name = top_genre_row[0] if top_genre_row else "-"
    top_genre_count = top_genre_row[1] if top_genre_row else 0

    return {
        "total_movies": total_movies,
        "avg_rating": avg_rating,
        "avg_imdb_rating": avg_imdb_rating,
        "imdb_diff": imdb_diff,
        "total_runtime_minutes": total_runtime,
        "watch_time_days_hours": watch_time_days_hours,
        "top_genre_name": top_genre_name,
        "top_genre_count": top_genre_count,
        "total_genres": total_genres,
        "total_countries": total_countries,
        "total_directors": total_directors,
        "total_actors": total_actors,
        "total_companies": total_companies,
        "five_star_count": five_star_count,
        "four_plus_count": four_plus_count,
        "min_year": min_year,
        "max_year": max_year,
        "last_updated": datetime.now().strftime("%b %d, %Y %I:%M %p"),
    }


def compute_rating_distribution(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Count movies per half-star step (0.5 to 5.0), including 0-count steps."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT rating, COUNT(*) 
        FROM active_movies 
        WHERE rating IS NOT NULL 
        GROUP BY rating
    """)
    counts_map = {row[0]: row[1] for row in cursor.fetchall()}

    cursor.execute("SELECT COUNT(*) FROM active_movies WHERE rating IS NOT NULL")
    total_rated = cursor.fetchone()[0] or 1

    steps = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    result = []
    for step in steps:
        cnt = counts_map.get(step, 0)
        stars = "★" * int(step) + ("½" if step % 1 != 0 else "")
        pct = round((cnt / total_rated) * 100, 1)
        result.append({
            "rating": step,
            "label": f"{step:0.1f}★",
            "stars": stars,
            "count": cnt,
            "total": cnt,  # alias for frontend compatibility
            "percentage": pct
        })

    return result


def compute_year_and_decade_distribution(
    conn: sqlite3.Connection,
    group_by: Optional[str] = None
) -> Any:
    """Compute release distribution by year and by decade."""
    cursor = conn.cursor()

    if group_by == "year":
        cursor.execute("""
            SELECT 
                year,
                COUNT(*) AS count,
                ROUND(AVG(rating), 2) AS avg_rating
            FROM active_movies
            WHERE year > 1800
            GROUP BY year
            ORDER BY year ASC
        """)
        return [
            {
                "period": row[0],
                "year": row[0],
                "label": str(row[0]),
                "count": row[1],
                "total": row[1],
                "avg_rating": row[2] or 0.0
            }
            for row in cursor.fetchall()
        ]
    elif group_by == "decade":
        cursor.execute("""
            SELECT 
                (CAST(year AS INTEGER) / 10) * 10 AS decade,
                COUNT(*) AS count,
                ROUND(AVG(rating), 2) AS avg_rating
            FROM active_movies
            WHERE year > 1800
            GROUP BY decade
            ORDER BY decade ASC
        """)
        return [
            {
                "period": row[0],
                "decade": row[0],
                "label": f"{row[0]}s",
                "count": row[1],
                "total": row[1],
                "avg_rating": row[2] or 0.0
            }
            for row in cursor.fetchall()
        ]

    # Default: return both
    years = compute_year_and_decade_distribution(conn, group_by="year")
    decades = compute_year_and_decade_distribution(conn, group_by="decade")
    return {
        "years": years,
        "decades": decades
    }


def compute_genres(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 5,
    limit: int = 20
) -> Dict[str, Any]:
    """Compute most watched and highest rated genres."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            mg.genre_name,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_genres mg
        JOIN active_movies m ON mg.movie_id = m.movie_id
        GROUP BY mg.genre_name
        ORDER BY cnt DESC, avg_rating DESC
        LIMIT ?
    """, (limit,))
    most_watched = [
        {"name": row[0], "count": row[1], "avg_rating": row[2] or 0.0}
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            mg.genre_name,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_genres mg
        JOIN active_movies m ON mg.movie_id = m.movie_id
        WHERE m.rating IS NOT NULL
        GROUP BY mg.genre_name
        HAVING cnt >= ?
        ORDER BY avg_rating DESC, cnt DESC
        LIMIT ?
    """, (min_count_for_avg, limit))
    highest_rated = [
        {"name": row[0], "count": row[1], "avg_rating": row[2] or 0.0}
        for row in cursor.fetchall()
    ]

    return {
        "most_watched": most_watched,
        "highest_rated": highest_rated,
        "min_count": min_count_for_avg
    }


def compute_countries(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 3,
    limit: int = 20
) -> Dict[str, Any]:
    """Compute most watched and highest rated countries."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            COALESCE(c.name, mc.country_code) AS country_name,
            mc.country_code,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_countries mc
        LEFT JOIN countries c ON mc.country_code = c.country_code
        JOIN active_movies m ON mc.movie_id = m.movie_id
        GROUP BY mc.country_code
        ORDER BY cnt DESC, avg_rating DESC
        LIMIT ?
    """, (limit,))
    most_watched = [
        {"name": row[0], "code": row[1], "count": row[2], "avg_rating": row[3] or 0.0}
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            COALESCE(c.name, mc.country_code) AS country_name,
            mc.country_code,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_countries mc
        LEFT JOIN countries c ON mc.country_code = c.country_code
        JOIN active_movies m ON mc.movie_id = m.movie_id
        WHERE m.rating IS NOT NULL
        GROUP BY mc.country_code
        HAVING cnt >= ?
        ORDER BY avg_rating DESC, cnt DESC
        LIMIT ?
    """, (min_count_for_avg, limit))
    highest_rated = [
        {"name": row[0], "code": row[1], "count": row[2], "avg_rating": row[3] or 0.0}
        for row in cursor.fetchall()
    ]

    return {
        "most_watched": most_watched,
        "highest_rated": highest_rated,
        "min_count": min_count_for_avg
    }


def compute_companies(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 3,
    limit: int = 20
) -> Dict[str, Any]:
    """Compute most watched and highest rated production companies / studios."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            c.company_id,
            c.name,
            c.logo_path,
            c.origin_country,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_companies mc
        JOIN companies c ON mc.company_id = c.company_id
        JOIN active_movies m ON mc.movie_id = m.movie_id
        GROUP BY c.company_id, c.name
        ORDER BY cnt DESC, avg_rating DESC, c.name ASC
        LIMIT ?
    """, (limit,))
    most_watched = [
        {
            "id": row[0],
            "company_id": row[0],
            "name": row[1],
            "logo_path": row[2] or "",
            "origin_country": row[3] or "",
            "count": row[4],
            "avg_rating": row[5] or 0.0
        }
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            c.company_id,
            c.name,
            c.logo_path,
            c.origin_country,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_companies mc
        JOIN companies c ON mc.company_id = c.company_id
        JOIN active_movies m ON mc.movie_id = m.movie_id
        WHERE m.rating IS NOT NULL
        GROUP BY c.company_id, c.name
        HAVING cnt >= ?
        ORDER BY avg_rating DESC, cnt DESC, c.name ASC
        LIMIT ?
    """, (min_count_for_avg, limit))
    highest_rated = [
        {
            "id": row[0],
            "company_id": row[0],
            "name": row[1],
            "logo_path": row[2] or "",
            "origin_country": row[3] or "",
            "count": row[4],
            "avg_rating": row[5] or 0.0
        }
        for row in cursor.fetchall()
    ]

    return {
        "most_watched": most_watched,
        "highest_rated": highest_rated,
        "min_count": min_count_for_avg
    }


def compute_languages(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 3,
    limit: int = 20
) -> Dict[str, Any]:
    """Compute most watched and highest rated original languages."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            original_language,
            COUNT(*) AS cnt,
            ROUND(AVG(rating), 2) AS avg_rating
        FROM active_movies
        WHERE original_language IS NOT NULL AND original_language != ''
        GROUP BY original_language
        ORDER BY cnt DESC, avg_rating DESC
        LIMIT ?
    """, (limit,))
    most_watched = [
        {
            "code": row[0],
            "name": get_language_name(row[0]),
            "count": row[1],
            "avg_rating": row[2] or 0.0
        }
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            original_language,
            COUNT(*) AS cnt,
            ROUND(AVG(rating), 2) AS avg_rating
        FROM active_movies
        WHERE original_language IS NOT NULL AND original_language != '' AND rating IS NOT NULL
        GROUP BY original_language
        HAVING cnt >= ?
        ORDER BY avg_rating DESC, cnt DESC
        LIMIT ?
    """, (min_count_for_avg, limit))
    highest_rated = [
        {
            "code": row[0],
            "name": get_language_name(row[0]),
            "count": row[1],
            "avg_rating": row[2] or 0.0
        }
        for row in cursor.fetchall()
    ]

    return {
        "most_watched": most_watched,
        "highest_rated": highest_rated,
        "min_count": min_count_for_avg
    }


def compute_directors(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 3,
    limit: int = 20
) -> Dict[str, Any]:
    """Compute most watched and highest rated directors."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            p.person_id,
            p.name,
            p.profile_paths,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_directors md
        JOIN people p ON md.person_id = p.person_id
        JOIN active_movies m ON md.movie_id = m.movie_id
        GROUP BY p.person_id, p.name
        ORDER BY cnt DESC, avg_rating DESC, p.name ASC
        LIMIT ?
    """, (limit,))
    most_watched = [
        {"id": row[0], "name": row[1], "profile_path": row[2] or "", "count": row[3], "avg_rating": row[4] or 0.0}
        for row in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT 
            p.person_id,
            p.name,
            p.profile_paths,
            COUNT(*) AS cnt,
            ROUND(AVG(m.rating), 2) AS avg_rating
        FROM movie_directors md
        JOIN people p ON md.person_id = p.person_id
        JOIN active_movies m ON md.movie_id = m.movie_id
        WHERE m.rating IS NOT NULL
        GROUP BY p.person_id, p.name
        HAVING cnt >= ?
        ORDER BY avg_rating DESC, cnt DESC, p.name ASC
        LIMIT ?
    """, (min_count_for_avg, limit))
    highest_rated = [
        {"id": row[0], "name": row[1], "profile_path": row[2] or "", "count": row[3], "avg_rating": row[4] or 0.0}
        for row in cursor.fetchall()
    ]

    return {
        "most_watched": most_watched,
        "highest_rated": highest_rated,
        "min_count": min_count_for_avg
    }


def compute_cast(
    conn: sqlite3.Connection,
    min_count_for_avg: int = 3,
    limit: int = 15
) -> Dict[str, Any]:
    """Compute performers separated by gender:
    - gender = 1: Actresses
    - gender = 2: Actors
    """
    cursor = conn.cursor()

    def _query_gender(gender_val: int):
        cursor.execute("""
            SELECT 
                p.person_id,
                p.name,
                p.profile_paths,
                COUNT(*) AS cnt,
                ROUND(AVG(m.rating), 2) AS avg_rating
            FROM movie_cast mc
            JOIN people p ON mc.person_id = p.person_id
            JOIN active_movies m ON mc.movie_id = m.movie_id
            WHERE p.gender = ?
            GROUP BY p.person_id, p.name
            ORDER BY cnt DESC, avg_rating DESC, p.name ASC
            LIMIT ?
        """, (gender_val, limit))
        most_watched = [
            {"id": row[0], "name": row[1], "profile_path": row[2] or "", "count": row[3], "avg_rating": row[4] or 0.0}
            for row in cursor.fetchall()
        ]

        cursor.execute("""
            SELECT 
                p.person_id,
                p.name,
                p.profile_paths,
                COUNT(*) AS cnt,
                ROUND(AVG(m.rating), 2) AS avg_rating
            FROM movie_cast mc
            JOIN people p ON mc.person_id = p.person_id
            JOIN active_movies m ON mc.movie_id = m.movie_id
            WHERE p.gender = ? AND m.rating IS NOT NULL
            GROUP BY p.person_id, p.name
            HAVING cnt >= ?
            ORDER BY avg_rating DESC, cnt DESC, p.name ASC
            LIMIT ?
        """, (gender_val, min_count_for_avg, limit))
        highest_rated = [
            {"id": row[0], "name": row[1], "profile_path": row[2] or "", "count": row[3], "avg_rating": row[4] or 0.0}
            for row in cursor.fetchall()
        ]

        return {
            "most_watched": most_watched,
            "highest_rated": highest_rated,
            "min_count": min_count_for_avg
        }

    actresses = _query_gender(1)
    actors = _query_gender(2)

    return {
        "actresses": actresses,
        "actors": actors
    }


def compute_rating_differences(
    conn: sqlite3.Connection,
    min_votes: int = 1000,
    limit: int = 10
) -> Dict[str, Any]:
    """Compute top movies you rated higher than IMDb,
    and top movies IMDb rated higher than you.
    Diff scale: (Your Rating - (IMDb Rating / 2.0)).
    """
    cursor = conn.cursor()

    # You loved more
    cursor.execute("""
        SELECT 
            m.movie_id,
            m.name,
            m.year,
            m.rating AS your_rating,
            ir.rating AS imdb_rating,
            ir.votes AS imdb_votes,
            ROUND(m.rating - (ir.rating / 2.0), 2) AS diff,
            m.poster_path,
            m.uri
        FROM active_movies m
        JOIN imdb_ratings ir ON m.imdb_id = ir.imdb_id
        WHERE ir.votes >= ? 
          AND m.rating IS NOT NULL 
          AND ir.rating IS NOT NULL
        ORDER BY diff DESC, ir.votes DESC
        LIMIT ?
    """, (min_votes, limit))

    you_loved_more = [
        {
            "id": row[0],
            "movie_id": row[0],
            "title": row[1],
            "name": row[1],
            "year": row[2],
            "your_rating": row[3],
            "rating": row[3],
            "imdb_rating": row[4],
            "imdb_scaled": round(row[4] / 2.0, 2),
            "imdb_votes": row[5],
            "diff": row[6],
            "poster_path": row[7] or "",
            "uri": row[8] or ""
        }
        for row in cursor.fetchall()
    ]

    # IMDb loved more
    cursor.execute("""
        SELECT 
            m.movie_id,
            m.name,
            m.year,
            m.rating AS your_rating,
            ir.rating AS imdb_rating,
            ir.votes AS imdb_votes,
            ROUND(m.rating - (ir.rating / 2.0), 2) AS diff,
            m.poster_path,
            m.uri
        FROM active_movies m
        JOIN imdb_ratings ir ON m.imdb_id = ir.imdb_id
        WHERE ir.votes >= ? 
          AND m.rating IS NOT NULL 
          AND ir.rating IS NOT NULL
        ORDER BY diff ASC, ir.votes DESC
        LIMIT ?
    """, (min_votes, limit))

    imdb_loved_more = [
        {
            "id": row[0],
            "movie_id": row[0],
            "title": row[1],
            "name": row[1],
            "year": row[2],
            "your_rating": row[3],
            "rating": row[3],
            "imdb_rating": row[4],
            "imdb_scaled": round(row[4] / 2.0, 2),
            "imdb_votes": row[5],
            "diff": row[6],
            "poster_path": row[7] or "",
            "uri": row[8] or ""
        }
        for row in cursor.fetchall()
    ]

    return {
        "you_loved_more": you_loved_more,
        "imdb_loved_more": imdb_loved_more,
        "min_votes": min_votes
    }


def compute_collections(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Compute franchise / collection progress for collections with watched movies."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            col.collection_id,
            col.collection_name,
            COUNT(m.movie_id) AS watched_count,
            col.total_movies,
            col.poster_path,
            col.backdrop_path
        FROM collections col
        JOIN active_movies m ON col.collection_id = m.collection_id
        WHERE COALESCE(col.total_movies, 0) > 1
        GROUP BY col.collection_id, col.collection_name
        ORDER BY watched_count DESC, col.collection_name ASC
    """)
    rows = cursor.fetchall()

    collections = []
    for r in rows:
        cid, cname, watched, total_movies, poster, backdrop = r
        total = total_movies if (total_movies and total_movies > 0) else watched
        if watched > total:
            total = watched
        percent = min(100, round((watched / float(total)) * 100))

        cursor.execute("""
            SELECT movie_id, name, year, rating, poster_path
            FROM active_movies
            WHERE collection_id = ?
            ORDER BY year ASC, name ASC
        """, (cid,))
        movie_items = [
            {
                "id": mrow[0],
                "movie_id": mrow[0],
                "title": mrow[1],
                "name": mrow[1],
                "year": mrow[2],
                "rating": mrow[3],
                "poster_path": mrow[4] or ""
            }
            for mrow in cursor.fetchall()
        ]

        collections.append({
            "id": cid,
            "collection_id": cid,
            "name": cname,
            "watched_count": watched,
            "total_movies": total,
            "percent": percent,
            "poster_path": poster or "",
            "backdrop_path": backdrop or "",
            "movies": movie_items
        })

    collections.sort(key=lambda c: (0 if c["percent"] == 100 else 1, -c["percent"], -c["watched_count"], c["name"]))
    return collections


def query_movies(
    conn: sqlite3.Connection,
    rating: Optional[float] = None,
    year: Optional[int] = None,
    decade: Optional[int] = None,
    genre: Optional[str] = None,
    country: Optional[str] = None,
    language: Optional[str] = None,
    director_id: Optional[int] = None,
    director_name: Optional[str] = None,
    actor_id: Optional[int] = None,
    actor_name: Optional[str] = None,
    company_id: Optional[int] = None,
    company: Optional[str] = None,
    collection_id: Optional[int] = None,
    search: Optional[str] = None,
    quick_filter: Optional[str] = None,
    liked: Optional[bool] = None,
    sort_by: Optional[str] = "rated_date_desc",
    limit: Optional[int] = None,
    offset: Optional[int] = 0
) -> List[Dict[str, Any]]:
    """Dynamic query engine for active movies supporting multi-filter combinations."""
    cursor = conn.cursor()

    joins = []
    filters = []
    params: List[Any] = []

    # Direct column filters
    if rating is not None:
        filters.append("m.rating = ?")
        params.append(rating)

    if year is not None:
        filters.append("m.year = ?")
        params.append(year)

    if decade is not None:
        filters.append("(CAST(m.year AS INTEGER) / 10) * 10 = ?")
        params.append(decade)

    if collection_id is not None:
        filters.append("m.collection_id = ?")
        params.append(collection_id)

    if language:
        filters.append("LOWER(m.original_language) = LOWER(?)")
        params.append(language)

    if liked is not None:
        filters.append("m.liked = ?")
        params.append(1 if liked else 0)

    if search:
        filters.append("m.name LIKE ?")
        params.append(f"%{search.strip()}%")

    # Relational joins
    if genre:
        joins.append("JOIN movie_genres mg ON m.movie_id = mg.movie_id")
        filters.append("LOWER(mg.genre_name) = LOWER(?)")
        params.append(genre)

    if country:
        joins.append("JOIN movie_countries mc ON m.movie_id = mc.movie_id")
        joins.append("LEFT JOIN countries co ON mc.country_code = co.country_code")
        filters.append("(LOWER(mc.country_code) = LOWER(?) OR LOWER(co.name) = LOWER(?))")
        params.extend([country, country])

    if company_id:
        joins.append("JOIN movie_companies mcomp ON m.movie_id = mcomp.movie_id")
        filters.append("mcomp.company_id = ?")
        params.append(company_id)
    elif company:
        joins.append("JOIN movie_companies mcomp ON m.movie_id = mcomp.movie_id")
        joins.append("JOIN companies comp ON mcomp.company_id = comp.company_id")
        filters.append("LOWER(comp.name) = LOWER(?)")
        params.append(company)

    if director_id:
        joins.append("JOIN movie_directors md ON m.movie_id = md.movie_id")
        filters.append("md.person_id = ?")
        params.append(director_id)
    elif director_name:
        joins.append("JOIN movie_directors md ON m.movie_id = md.movie_id")
        joins.append("JOIN people pd ON md.person_id = pd.person_id")
        filters.append("LOWER(pd.name) LIKE LOWER(?)")
        params.append(f"%{director_name.strip()}%")

    if actor_id:
        joins.append("JOIN movie_cast mcast ON m.movie_id = mcast.movie_id")
        filters.append("mcast.person_id = ?")
        params.append(actor_id)
    elif actor_name:
        joins.append("JOIN movie_cast mcast ON m.movie_id = mcast.movie_id")
        joins.append("JOIN people pa ON mcast.person_id = pa.person_id")
        filters.append("LOWER(pa.name) LIKE LOWER(?)")
        params.append(f"%{actor_name.strip()}%")

    # Quick filters
    if quick_filter == "five_stars":
        filters.append("m.rating = 5.0")
    elif quick_filter == "four_plus":
        filters.append("m.rating >= 4.0")
    elif quick_filter == "loved_more":
        filters.append("ROUND(m.rating - (ir.rating / 2.0), 2) >= 1.0")
    elif quick_filter == "imdb_loved":
        filters.append("ROUND(m.rating - (ir.rating / 2.0), 2) <= -1.0")
    elif quick_filter == "unrated":
        filters.append("m.rating IS NULL")
    elif quick_filter == "liked":
        filters.append("m.liked = 1")

    where_clause = "WHERE " + " AND ".join(filters) if filters else ""

    # Sort order
    order_clause = "ORDER BY m.rated_date DESC, m.movie_id DESC"
    if sort_by == "rated_date_asc":
        order_clause = "ORDER BY m.rated_date ASC, m.movie_id ASC"
    elif sort_by == "rating_desc":
        order_clause = "ORDER BY m.rating DESC, m.year DESC"
    elif sort_by == "rating_asc":
        order_clause = "ORDER BY m.rating ASC, m.year ASC"
    elif sort_by == "year_desc":
        order_clause = "ORDER BY m.year DESC, m.name ASC"
    elif sort_by == "year_asc":
        order_clause = "ORDER BY m.year ASC, m.name ASC"
    elif sort_by == "name_asc":
        order_clause = "ORDER BY m.name ASC"
    elif sort_by == "imdb_desc":
        order_clause = "ORDER BY ir.rating DESC"
    elif sort_by == "diff_desc":
        order_clause = "ORDER BY diff DESC, ir.votes DESC"
    elif sort_by == "diff_asc":
        order_clause = "ORDER BY diff ASC, ir.votes DESC"
    elif sort_by == "runtime_desc":
        order_clause = "ORDER BY m.runtime DESC"

    # Pagination
    limit_clause = ""
    if limit is not None:
        limit_clause = f"LIMIT {int(limit)} OFFSET {int(offset or 0)}"

    # Check whether release_date and liked columns exist
    cursor.execute("PRAGMA table_info(movies);")
    cols = [col[1] for col in cursor.fetchall()]
    has_rel_date = "release_date" in cols
    has_liked = "liked" in cols

    rel_date_select = "m.release_date," if has_rel_date else "NULL AS release_date,"
    liked_select = "m.liked," if has_liked else "0 AS liked,"

    query = f"""
        SELECT DISTINCT
            m.movie_id,
            m.name,
            m.year,
            m.rating,
            m.rated_date,
            ir.rating AS imdb_rating,
            ir.votes AS imdb_votes,
            m.runtime,
            m.original_language,
            m.poster_path,
            m.backdrop_path,
            m.collection_id,
            col.collection_name,
            m.uri,
            {rel_date_select}
            ROUND(m.rating - (ir.rating / 2.0), 2) AS diff,
            {liked_select.rstrip(',')}
        FROM active_movies m
        LEFT JOIN imdb_ratings ir ON m.imdb_id = ir.imdb_id
        LEFT JOIN collections col ON m.collection_id = col.collection_id
        {" ".join(joins)}
        {where_clause}
        {order_clause}
        {limit_clause};
    """

    cursor.execute(query, params)
    rows = cursor.fetchall()

    movie_ids = [r[0] for r in rows]

    # Pre-fetch genres, directors, cast, countries, and companies for the retrieved movies
    genres_by_id = {}
    directors_by_id = {}
    cast_by_id = {}
    countries_by_id = {}
    companies_by_id = {}
    if movie_ids:
        placeholders = ",".join("?" for _ in movie_ids)
        cursor.execute(f"""
            SELECT movie_id, genre_name FROM movie_genres WHERE movie_id IN ({placeholders})
        """, movie_ids)
        for mid, gname in cursor.fetchall():
            genres_by_id.setdefault(mid, []).append(gname)

        cursor.execute(f"""
            SELECT md.movie_id, p.name 
            FROM movie_directors md 
            JOIN people p ON md.person_id = p.person_id 
            WHERE md.movie_id IN ({placeholders})
        """, movie_ids)
        for mid, dname in cursor.fetchall():
            directors_by_id.setdefault(mid, []).append(dname)

        cursor.execute(f"""
            SELECT mc.movie_id, p.name, mc.billing_order
            FROM movie_cast mc
            JOIN people p ON mc.person_id = p.person_id
            WHERE mc.movie_id IN ({placeholders})
            ORDER BY mc.movie_id, mc.billing_order ASC
        """, movie_ids)
        for mid, pname, order in cursor.fetchall():
            cast_by_id.setdefault(mid, []).append(pname)

        cursor.execute(f"""
            SELECT mc.movie_id, COALESCE(co.name, mc.country_code)
            FROM movie_countries mc
            LEFT JOIN countries co ON mc.country_code = co.country_code
            WHERE mc.movie_id IN ({placeholders})
        """, movie_ids)
        for mid, cname in cursor.fetchall():
            countries_by_id.setdefault(mid, []).append(cname)

        cursor.execute(f"""
            SELECT mc.movie_id, comp.name
            FROM movie_companies mc
            JOIN companies comp ON mc.company_id = comp.company_id
            WHERE mc.movie_id IN ({placeholders})
        """, movie_ids)
        for mid, compname in cursor.fetchall():
            companies_by_id.setdefault(mid, []).append(compname)

    results = []
    for r in rows:
        mid = r[0]
        lang_code = r[8] or ""
        release_date = r[14] or ""
        diff_val = r[15]
        results.append({
            "id": mid,
            "movie_id": mid,
            "title": r[1],
            "name": r[1],
            "year": r[2],
            "rating": r[3],
            "rated_date": r[4] or "",
            "imdb_rating": r[5],
            "imdb_scaled": round(r[5] / 2.0, 2) if r[5] is not None else None,
            "imdb_votes": r[6] or 0,
            "runtime": r[7] or 0,
            "original_language": lang_code,
            "language": get_language_name(lang_code) if lang_code else "",
            "poster_path": r[9] or "",
            "backdrop_path": r[10] or "",
            "collection_id": r[11],
            "collection_name": r[12] or "",
            "uri": r[13] or "",
            "release_date": release_date,
            "diff": diff_val,
            "liked": bool(r[16]),
            "genres": genres_by_id.get(mid, []),
            "directors": directors_by_id.get(mid, []),
            "cast": cast_by_id.get(mid, []),
            "countries": countries_by_id.get(mid, []),
            "companies": companies_by_id.get(mid, [])
        })

    return results


def get_movie_details(conn: sqlite3.Connection, movie_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve full details, cast, crew, genres, companies, and metadata for a single movie."""
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(movies);")
    cols = [col[1] for col in cursor.fetchall()]
    has_rel_date = "release_date" in cols
    has_liked = "liked" in cols
    rel_date_select = "m.release_date," if has_rel_date else "NULL AS release_date,"
    liked_select = "m.liked," if has_liked else "0 AS liked,"

    cursor.execute(f"""
        SELECT 
            m.movie_id,
            m.name,
            m.year,
            m.rating,
            m.rated_date,
            ir.rating AS imdb_rating,
            ir.votes AS imdb_votes,
            m.imdb_id,
            m.runtime,
            m.original_language,
            m.poster_path,
            m.backdrop_path,
            m.collection_id,
            col.collection_name,
            col.poster_path AS collection_poster,
            m.uri,
            {rel_date_select}
            ROUND(m.rating - (ir.rating / 2.0), 2) AS diff,
            {liked_select.rstrip(',')}
        FROM active_movies m
        LEFT JOIN imdb_ratings ir ON m.imdb_id = ir.imdb_id
        LEFT JOIN collections col ON m.collection_id = col.collection_id
        WHERE m.movie_id = ?
        LIMIT 1
    """, (movie_id,))
    row = cursor.fetchone()
    if not row:
        return None

    lang_code = row[9] or ""
    release_date = row[16] or ""
    diff_val = row[17]

    # Genres
    cursor.execute("""
        SELECT genre_id, genre_name 
        FROM movie_genres 
        WHERE movie_id = ?
        ORDER BY genre_id ASC
    """, (movie_id,))
    genres = [{"id": r[0], "name": r[1]} for r in cursor.fetchall()]

    # Directors
    cursor.execute("""
        SELECT p.person_id, p.name, p.profile_paths 
        FROM movie_directors md 
        JOIN people p ON md.person_id = p.person_id 
        WHERE md.movie_id = ?
        ORDER BY p.name ASC
    """, (movie_id,))
    directors = [{"id": r[0], "name": r[1], "profile_path": r[2] or ""} for r in cursor.fetchall()]

    # Cast (up to 12 actors)
    cursor.execute("""
        SELECT p.person_id, p.name, p.profile_paths, mc.billing_order 
        FROM movie_cast mc 
        JOIN people p ON mc.person_id = p.person_id 
        WHERE mc.movie_id = ?
        ORDER BY mc.billing_order ASC 
        LIMIT 12
    """, (movie_id,))
    cast = [
        {"id": r[0], "name": r[1], "profile_path": r[2] or "", "billing_order": r[3]}
        for r in cursor.fetchall()
    ]

    # Countries
    cursor.execute("""
        SELECT mc.country_code, COALESCE(c.name, mc.country_code) 
        FROM movie_countries mc 
        LEFT JOIN countries c ON mc.country_code = c.country_code 
        WHERE mc.movie_id = ?
    """, (movie_id,))
    countries = [{"code": r[0], "name": r[1]} for r in cursor.fetchall()]

    # Production Companies
    cursor.execute("""
        SELECT comp.company_id, comp.name, comp.logo_path, comp.origin_country
        FROM movie_companies mc 
        JOIN companies comp ON mc.company_id = comp.company_id 
        WHERE mc.movie_id = ?
    """, (movie_id,))
    companies = [{"id": r[0], "name": r[1], "logo_path": r[2] or "", "origin_country": r[3] or ""} for r in cursor.fetchall()]

    return {
        "id": row[0],
        "movie_id": row[0],
        "title": row[1],
        "name": row[1],
        "year": row[2],
        "rating": row[3],
        "rated_date": row[4] or "",
        "imdb_rating": row[5],
        "imdb_scaled": round(row[5] / 2.0, 2) if row[5] is not None else None,
        "imdb_votes": row[6] or 0,
        "imdb_id": row[7] or "",
        "runtime": row[8] or 0,
        "original_language": lang_code,
        "language": get_language_name(lang_code) if lang_code else "",
        "poster_path": row[10] or "",
        "backdrop_path": row[11] or "",
        "collection_id": row[12],
        "collection_name": row[13] or "",
        "collection_poster": row[14] or "",
        "uri": row[15] or "",
        "release_date": release_date,
        "diff": diff_val,
        "liked": bool(row[18]),
        "genres": genres,
        "directors": directors,
        "cast": cast,
        "countries": countries,
        "companies": companies
    }


def _ordinal_label(n: int) -> str:
    """Return English ordinal string like 1st, 50th, 100th."""
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _format_watch_time(total_minutes: int) -> str:
    """Format minutes as 'X days Y hours' or 'X hours Y mins'."""
    total_minutes = int(total_minutes or 0)
    days = total_minutes // (24 * 60)
    hours = (total_minutes % (24 * 60)) // 60
    mins = total_minutes % 60
    if days > 0:
        return f"{days} days {hours} hours"
    if hours > 0:
        return f"{hours} hours {mins} mins"
    return f"{mins} mins"


def _compute_diary_scope(conn: sqlite3.Connection, year: Optional[str] = None) -> Dict[str, Any]:
    """Compute diary statistics for either overall or a specific watched_date year."""
    cursor = conn.cursor()
    where_clause = "WHERE substr(d.watched_date, 1, 4) = ?" if year else ""
    params = (year,) if year else ()

    # Summary KPIs
    cursor.execute(f"""
        SELECT
            COUNT(*),
            COUNT(DISTINCT d.movie_id),
            SUM(CASE WHEN d.review = 1 THEN 1 ELSE 0 END),
            SUM(CASE WHEN d.rewatch = 1 THEN 1 ELSE 0 END),
            ROUND(AVG(d.rating), 2),
            SUM(COALESCE(m.runtime, 0)),
            MIN(d.watched_date),
            MAX(d.watched_date)
        FROM diary d
        JOIN movies m ON d.movie_id = m.movie_id
        {where_clause}
    """, params)
    row = cursor.fetchone()
    total_entries = row[0] or 0
    unique_movies = row[1] or 0
    total_reviews = row[2] or 0
    total_rewatches = row[3] or 0
    avg_rating = row[4] if row[4] is not None else 0.0
    total_runtime = row[5] or 0
    first_entry_date = row[6] or ""
    last_entry_date = row[7] or ""

    # Rating distribution (0.5 to 5.0)
    cursor.execute(f"""
        SELECT d.rating, COUNT(*)
        FROM diary d
        {where_clause + " AND" if where_clause else "WHERE"} d.rating IS NOT NULL
        GROUP BY d.rating
    """, params)
    counts_map = {r[0]: r[1] for r in cursor.fetchall()}

    cursor.execute(f"""
        SELECT COUNT(*)
        FROM diary d
        {where_clause + " AND" if where_clause else "WHERE"} d.rating IS NOT NULL
    """, params)
    total_rated = cursor.fetchone()[0] or 1

    steps = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    rating_distribution = []
    for step in steps:
        cnt = counts_map.get(step, 0)
        stars = "★" * int(step) + ("½" if step % 1 != 0 else "")
        pct = round((cnt / total_rated) * 100, 1)
        rating_distribution.append({
            "rating": step,
            "label": f"{step:0.1f}★",
            "stars": stars,
            "count": cnt,
            "total": cnt,
            "percentage": pct,
        })

    # Milestones: 1st entry and every 50th entry (50, 100, 150, ...)
    cursor.execute(f"""
        SELECT
            d.diary_id,
            d.movie_id,
            m.name,
            m.year,
            m.poster_path,
            d.watched_date,
            d.rating,
            d.rewatch,
            d.review,
            d.diary_uri
        FROM diary d
        JOIN movies m ON d.movie_id = m.movie_id
        {where_clause}
        ORDER BY d.watched_date ASC, d.diary_id ASC
    """, params)
    ordered_entries = cursor.fetchall()

    milestone_positions = [1]
    pos = 50
    while pos <= len(ordered_entries):
        milestone_positions.append(pos)
        pos += 50

    milestones = []
    for m_pos in milestone_positions:
        if 1 <= m_pos <= len(ordered_entries):
            entry = ordered_entries[m_pos - 1]
            milestones.append({
                "entry_number": m_pos,
                "label": f"{_ordinal_label(m_pos)} Entry",
                "diary_id": entry[0],
                "movie_id": entry[1],
                "name": entry[2],
                "year": entry[3],
                "poster_path": entry[4] or "",
                "watched_date": entry[5],
                "rating": entry[6],
                "rewatch": bool(entry[7]),
                "review": bool(entry[8]),
                "diary_uri": entry[9] or "",
            })

    next_target = ((len(ordered_entries) // 50) + 1) * 50
    next_milestone = {
        "target": next_target,
        "label": f"{_ordinal_label(next_target)} Entry",
        "current": len(ordered_entries),
        "remaining": next_target - len(ordered_entries),
    }

    # Most watched movies (count >= 2, fallback to top entries if none rewatched)
    cursor.execute(f"""
        SELECT
            d.movie_id,
            m.name,
            m.year,
            m.poster_path,
            COUNT(*) AS watch_count,
            SUM(d.rewatch) AS rewatch_count,
            ROUND(AVG(d.rating), 2) AS avg_rating,
            MAX(d.watched_date) AS latest_watched_date
        FROM diary d
        JOIN movies m ON d.movie_id = m.movie_id
        {where_clause}
        GROUP BY d.movie_id
        HAVING COUNT(*) > 1
        ORDER BY watch_count DESC, latest_watched_date DESC, m.name ASC
        LIMIT 10
    """, params)
    most_watched_rows = cursor.fetchall()
    most_watched = [
        {
            "movie_id": r[0],
            "name": r[1],
            "year": r[2],
            "poster_path": r[3] or "",
            "watch_count": r[4],
            "rewatch_count": r[5] or 0,
            "avg_rating": r[6],
            "latest_watched_date": r[7] or "",
        }
        for r in most_watched_rows
    ]

    return {
        "kpi": {
            "total_entries": total_entries,
            "unique_movies": unique_movies,
            "total_reviews": total_reviews,
            "total_rewatches": total_rewatches,
            "avg_rating": avg_rating,
            "total_runtime_minutes": total_runtime,
            "watch_time_days_hours": _format_watch_time(total_runtime),
            "first_entry_date": first_entry_date,
            "last_entry_date": last_entry_date,
        },
        "rating_distribution": rating_distribution,
        "milestones": milestones,
        "next_milestone": next_milestone,
        "most_watched": most_watched,
    }


def compute_diary_stats(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Compute overall and per-year diary statistics."""
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='diary' LIMIT 1")
    if cursor.fetchone() is None:
        return {
            "years": [],
            "overall": _compute_diary_scope(conn) if False else {
                "kpi": {
                    "total_entries": 0,
                    "unique_movies": 0,
                    "total_reviews": 0,
                    "total_rewatches": 0,
                    "avg_rating": 0.0,
                    "total_runtime_minutes": 0,
                    "watch_time_days_hours": "0 mins",
                    "first_entry_date": "",
                    "last_entry_date": "",
                },
                "rating_distribution": [],
                "milestones": [],
                "next_milestone": {"target": 50, "label": "50th Entry", "current": 0, "remaining": 50},
                "most_watched": [],
            },
            "by_year": {},
        }

    cursor.execute("""
        SELECT DISTINCT substr(watched_date, 1, 4) AS y
        FROM diary
        WHERE watched_date IS NOT NULL AND length(watched_date) >= 4
        ORDER BY y DESC
    """)
    years = [row[0] for row in cursor.fetchall() if row[0] and row[0].isdigit()]

    overall = _compute_diary_scope(conn)
    by_year = {y: _compute_diary_scope(conn, year=y) for y in years}

    return {
        "years": years,
        "overall": overall,
        "by_year": by_year,
    }


def compute_all_stats(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Compile the complete statistical payload in one dictionary."""
    kpi = compute_kpi_summary(conn)
    rating_dist = compute_rating_distribution(conn)
    year_decade_dist = compute_year_and_decade_distribution(conn)
    genres = compute_genres(conn)
    countries = compute_countries(conn)
    languages = compute_languages(conn)
    directors = compute_directors(conn)
    cast = compute_cast(conn)
    companies = compute_companies(conn)
    rating_differences = compute_rating_differences(conn)
    collections = compute_collections(conn)
    diary = compute_diary_stats(conn)

    return {
        "kpi": kpi,
        "rating_distribution": rating_dist,
        "year_decade_distribution": year_decade_dist,
        "genres": genres,
        "countries": countries,
        "languages": languages,
        "directors": directors,
        "cast": cast,
        "actors": cast["actors"],
        "actresses": cast["actresses"],
        "companies": companies,
        "rating_differences": rating_differences,
        "collections": collections,
        "diary": diary,
    }
