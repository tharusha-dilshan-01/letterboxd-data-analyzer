"""dashboard/routes/movies.py
Movie browsing, search, filtering, and detail endpoints.
"""

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from dashboard.database import get_db
from core.stats import query_movies, get_movie_details

router = APIRouter(prefix="/api/movies", tags=["Movies"])


@router.get("/")
def list_movies(
    # Direct column filters
    rating: Optional[float]       = Query(None, ge=0.5, le=5.0, description="Exact Letterboxd rating"),
    year: Optional[int]           = Query(None, ge=1888, description="Exact release year"),
    decade: Optional[int]         = Query(None, description="Decade (e.g. 1990, 2000)"),
    collection_id: Optional[int]  = Query(None, description="Collection / franchise ID"),
    language: Optional[str]       = Query(None, description="ISO language code (e.g. 'en', 'ja')"),

    # Relational filters
    genre: Optional[str]          = Query(None, description="Genre name (e.g. 'Action')"),
    country: Optional[str]        = Query(None, description="Country code or name"),
    director_id: Optional[int]    = Query(None, description="Person ID of director"),
    director_name: Optional[str]  = Query(None, description="Director name substring"),
    actor_id: Optional[int]       = Query(None, description="Person ID of actor / actress"),
    actor_name: Optional[str]     = Query(None, description="Actor / actress name substring"),
    company_id: Optional[int]     = Query(None, description="Company ID of production studio"),
    company: Optional[str]        = Query(None, description="Production company / studio name substring"),

    # Search & quick filters
    search: Optional[str]         = Query(None, description="Title search substring"),
    quick_filter: Optional[str]   = Query(None, description="Quick preset filter key"),
    liked: Optional[bool]         = Query(None, description="Filter by liked status"),

    # Sort & pagination
    sort_by: str                  = Query("rated_date_desc"),
    limit: Optional[int]          = Query(None, ge=1, le=1000),
    offset: int                   = Query(0, ge=0),

    conn: sqlite3.Connection = Depends(get_db)
):
    """
    Flexible movie query endpoint. Supports any combination of filters.
    Returns a filtered, sorted list of active movies.
    """
    # Require at least one filter to avoid unintentional full dumps when limit not set
    has_filter = any([
        rating, year, decade, collection_id, language,
        genre, country, director_id, director_name,
        actor_id, actor_name, company_id, company, search, quick_filter,
        liked is not None
    ])
    if not has_filter and limit is None:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one filter, or set a limit to retrieve all movies."
        )

    return query_movies(
        conn,
        rating=rating,
        year=year,
        decade=decade,
        genre=genre,
        country=country,
        language=language,
        director_id=director_id,
        director_name=director_name,
        actor_id=actor_id,
        actor_name=actor_name,
        company_id=company_id,
        company=company,
        collection_id=collection_id,
        search=search,
        quick_filter=quick_filter,
        liked=liked,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@router.get("/all")
def all_movies(
    sort_by: str = Query("rated_date_desc"),
    conn: sqlite3.Connection = Depends(get_db)
):
    """Return the full flat movie list (for Film Explorer initial load)."""
    return query_movies(conn, sort_by=sort_by)


@router.get("/{movie_id}")
def movie_detail(
    movie_id: int,
    conn: sqlite3.Connection = Depends(get_db)
):
    """Return full details for a single movie including cast, crew, and links."""
    movie = get_movie_details(conn, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail=f"Movie {movie_id} not found.")
    return movie
