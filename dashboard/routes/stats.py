"""dashboard/routes/stats.py
All statistics API endpoints — powered by core.stats query functions.
"""

import sqlite3
from fastapi import APIRouter, Depends, Query
from dashboard.database import get_db
from core.stats import (
    compute_kpi_summary,
    compute_rating_distribution,
    compute_year_and_decade_distribution,
    compute_genres,
    compute_countries,
    compute_languages,
    compute_directors,
    compute_cast,
    compute_companies,
    compute_rating_differences,
    compute_collections,
    compute_diary_stats,
    compute_all_stats,
)

router = APIRouter(prefix="/api/stats", tags=["Statistics"])


@router.get("/")
def all_stats(conn: sqlite3.Connection = Depends(get_db)):
    """Full precomputed stats payload (used by dashboard on load / refresh)."""
    return compute_all_stats(conn)


@router.get("/kpi")
def kpi_summary(conn: sqlite3.Connection = Depends(get_db)):
    return compute_kpi_summary(conn)


@router.get("/ratings")
def rating_distribution(conn: sqlite3.Connection = Depends(get_db)):
    return compute_rating_distribution(conn)


@router.get("/years")
def year_distribution(
    group_by: str = Query("year", pattern="^(year|decade|both)$"),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_year_and_decade_distribution(conn, group_by=group_by if group_by != "both" else None)


@router.get("/genres")
def genres(
    min_count: int = Query(5, ge=1),
    limit: int = Query(20, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_genres(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/countries")
def countries(
    min_count: int = Query(3, ge=1),
    limit: int = Query(20, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_countries(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/companies")
def companies(
    min_count: int = Query(3, ge=1),
    limit: int = Query(20, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_companies(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/languages")
def languages(
    min_count: int = Query(3, ge=1),
    limit: int = Query(20, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_languages(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/directors")
def directors(
    min_count: int = Query(3, ge=1),
    limit: int = Query(20, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_directors(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/cast")
def cast(
    min_count: int = Query(3, ge=1),
    limit: int = Query(15, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_cast(conn, min_count_for_avg=min_count, limit=limit)


@router.get("/divergence")
def rating_divergence(
    min_votes: int = Query(1000, ge=0),
    limit: int = Query(10, ge=1, le=50),
    conn: sqlite3.Connection = Depends(get_db)
):
    return compute_rating_differences(conn, min_votes=min_votes, limit=limit)


@router.get("/collections")
def collections(conn: sqlite3.Connection = Depends(get_db)):
    return compute_collections(conn)


@router.get("/diary")
def diary(conn: sqlite3.Connection = Depends(get_db)):
    return compute_diary_stats(conn)
