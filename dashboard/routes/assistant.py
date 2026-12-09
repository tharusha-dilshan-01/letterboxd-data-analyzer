"""dashboard/routes/assistant.py
Gemini-powered AI Assistant endpoints for the Letterboxd dashboard.
Supports multi-turn chat with function calling against the local SQLite database.
"""

import os
import re
import sqlite3
from typing import Any, Literal, Optional

import requests
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.config import GEMINI_API_KEY, GEMINI_MODEL
from core.stats import compute_all_stats, query_movies
from dashboard.database import get_db

router = APIRouter(prefix="/api/assistant", tags=["AI Assistant"])

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_TOOL_ROUNDS = 6
MAX_SQL_ROWS = 50
MAX_MOVIE_ROWS = 30

_FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)

SYSTEM_INSTRUCTION = """You are Cinema Analytics AI, an insightful, concise, and friendly film data assistant embedded in the user's personal Letterboxd Data Analyzer dashboard.

You have tools to inspect the user's actual local Letterboxd SQLite database:
1. `get_stats_summary`: Get overall KPIs, rating distribution, top genres, directors, actors, actresses, countries, languages, diary stats, and taste divergence highlights.
2. `search_movies`: Filter and sort the user's watched films by title, genre, year, decade, director, actor, country, language, studio, liked status, or rating.
3. `run_readonly_sql`: Run a custom read-only SQLite `SELECT` (or `WITH ... SELECT`) query for any custom aggregation, comparison, or question not covered by the other tools.

Database schema for `run_readonly_sql`:
- `active_movies` (VIEW — prefer this over `movies` for all watched-film queries):
  `movie_id`, `uri`, `name`, `year`, `rating` (0.5–5.0 stars, NULL if unrated), `rated_date` (YYYY-MM-DD), `tmdb_id`, `imdb_id`, `runtime` (minutes), `original_language` (ISO 639-1 code like 'en', 'ja'), `collection_id`, `release_date`, `liked` (0 or 1)
- `imdb_ratings`: `imdb_id`, `rating` (0.0–10.0; divide by 2.0 to compare with Letterboxd 5-star scale), `votes`
- `diary`: `diary_id`, `movie_id`, `diary_uri`, `watched_date` (YYYY-MM-DD), `rating`, `rewatch` (0 or 1), `review` (0 or 1)
- `people`: `person_id`, `name`, `gender` (1=female, 2=male)
- `movie_directors`: `movie_id`, `person_id`
- `movie_cast`: `movie_id`, `person_id`, `billing_order`
- `movie_genres`: `movie_id`, `genre_id`, `genre_name`
- `movie_countries`: `movie_id`, `country_code`
- `countries`: `country_code`, `name`
- `companies`: `company_id`, `name`, `origin_country`
- `movie_companies`: `movie_id`, `company_id`
- `collections`: `collection_id`, `collection_name`, `total_movies`

Guidelines:
- Always ground your answers in real data from the tools when the user asks about their watched films, ratings, habits, or stats. Never invent stats or movie ratings.
- Format responses cleanly with Markdown (bold titles, bullet lists, concise tables when helpful).
- When citing ratings, show Letterboxd stars out of 5 (e.g., `4.5★`) and IMDb out of 10 (e.g., `8.2/10`).
- If the user asks for movie recommendations, first inspect their top-rated films/genres/directors using tools, then recommend films tailored to their taste (noting which ones they haven't logged if relevant).
"""

TOOL_DECLARATIONS = [
    {
        "functionDeclarations": [
            {
                "name": "get_stats_summary",
                "description": (
                    "Get a comprehensive summary of the user's Letterboxd statistics: "
                    "KPIs (total movies, watch time, avg rating, IMDb diff), rating distribution, "
                    "top genres, directors, actors, actresses, countries, languages, "
                    "taste divergence highlights, and diary overview."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {},
                },
            },
            {
                "name": "search_movies",
                "description": (
                    "Search and filter the user's watched movies. Returns up to 30 matching movies "
                    "with title, year, user rating, IMDb rating, runtime, genres, directors, and liked status."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "search": {"type": "STRING", "description": "Title substring to search for"},
                        "genre": {"type": "STRING", "description": "Genre name, e.g. 'Drama', 'Sci-Fi'"},
                        "year": {"type": "INTEGER", "description": "Exact release year"},
                        "decade": {"type": "INTEGER", "description": "Decade start year, e.g. 1990, 2000, 2010, 2020"},
                        "director_name": {"type": "STRING", "description": "Director name substring"},
                        "actor_name": {"type": "STRING", "description": "Actor/actress name substring"},
                        "country": {"type": "STRING", "description": "Country name or ISO code"},
                        "language": {"type": "STRING", "description": "ISO language code, e.g. 'en', 'ja', 'ko'"},
                        "company": {"type": "STRING", "description": "Production company/studio name substring"},
                        "rating": {"type": "NUMBER", "description": "Exact Letterboxd rating (0.5 to 5.0)"},
                        "liked": {"type": "BOOLEAN", "description": "Filter by liked status"},
                        "quick_filter": {
                            "type": "STRING",
                            "description": "Preset filter: 'five_stars', 'four_plus', 'unrated', 'divergent', 'franchise', 'liked'",
                        },
                        "sort_by": {
                            "type": "STRING",
                            "description": (
                                "Sort order: 'rated_date_desc', 'rating_desc', 'rating_asc', "
                                "'imdb_desc', 'year_desc', 'year_asc', 'runtime_desc', "
                                "'diff_desc', 'diff_asc', 'title_asc'"
                            ),
                        },
                        "limit": {"type": "INTEGER", "description": "Max results to return (1-30, default 15)"},
                    },
                },
            },
            {
                "name": "run_readonly_sql",
                "description": (
                    "Execute a read-only SQLite SELECT query against the Letterboxd database. "
                    "Use this for custom aggregations, counts, averages, year-over-year comparisons, "
                    "or complex joins. Returns up to 50 rows."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "sql": {
                            "type": "STRING",
                            "description": "A valid SQLite SELECT or WITH...SELECT query.",
                        }
                    },
                    "required": ["sql"],
                },
            },
        ]
    }
]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list)
    model: Optional[str] = None


def _get_api_key() -> Optional[str]:
    return os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY


def _get_model_name(requested_model: Optional[str] = None) -> str:
    if requested_model and requested_model.strip():
        return requested_model.strip()
    return os.getenv("GEMINI_MODEL") or GEMINI_MODEL or "gemini-2.5-flash"


def _summarize_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return a token-efficient summary of compute_all_stats for the LLM."""
    full = compute_all_stats(conn)

    def _top(items: list[dict] | None, n: int = 10) -> list[dict]:
        return (items or [])[:n]

    genres = full.get("genres") or {}
    countries = full.get("countries") or {}
    languages = full.get("languages") or {}
    directors = full.get("directors") or {}
    actors = full.get("actors") or {}
    actresses = full.get("actresses") or {}
    companies = full.get("companies") or {}
    diff = full.get("rating_differences") or {}
    diary = full.get("diary") or {}
    collections = full.get("collections") or []

    return {
        "kpi": full.get("kpi"),
        "rating_distribution": full.get("rating_distribution"),
        "top_genres_by_count": _top(genres.get("most_watched"), 10),
        "top_genres_by_rating": _top(genres.get("highest_rated"), 8),
        "top_directors_by_count": _top(directors.get("most_watched"), 10),
        "top_directors_by_rating": _top(directors.get("highest_rated"), 8),
        "top_actors_by_count": _top(actors.get("most_watched"), 8),
        "top_actresses_by_count": _top(actresses.get("most_watched"), 8),
        "top_countries_by_count": _top(countries.get("most_watched"), 10),
        "top_languages_by_count": _top(languages.get("most_watched"), 10),
        "top_companies_by_count": _top(companies.get("most_watched"), 8),
        "you_loved_more_than_imdb": _top(diff.get("you_loved_more"), 6),
        "imdb_loved_more_than_you": _top(diff.get("imdb_loved_more"), 6),
        "collections_summary": {
            "total_collections": len(collections),
            "top_collections": _top(collections, 8),
        },
        "diary_summary": {
            "overall": diary.get("overall"),
            "yearly_breakdown": diary.get("yearly"),
        },
    }


def _execute_search_movies(conn: sqlite3.Connection, args: dict[str, Any]) -> dict[str, Any]:
    limit = args.get("limit") or 15
    try:
        limit = max(1, min(int(limit), MAX_MOVIE_ROWS))
    except (TypeError, ValueError):
        limit = 15

    rows = query_movies(
        conn,
        rating=args.get("rating"),
        year=args.get("year"),
        decade=args.get("decade"),
        genre=args.get("genre"),
        country=args.get("country"),
        language=args.get("language"),
        director_name=args.get("director_name"),
        actor_name=args.get("actor_name"),
        company=args.get("company"),
        search=args.get("search"),
        quick_filter=args.get("quick_filter"),
        liked=args.get("liked"),
        sort_by=args.get("sort_by") or "rated_date_desc",
        limit=limit,
    )

    compact = [
        {
            "name": m.get("name"),
            "year": m.get("year"),
            "user_rating": m.get("rating"),
            "rated_date": m.get("rated_date"),
            "imdb_rating": m.get("imdb_rating"),
            "imdb_votes": m.get("imdb_votes"),
            "runtime": m.get("runtime"),
            "language": m.get("original_language"),
            "liked": bool(m.get("liked")),
            "genres": m.get("genres"),
            "directors": m.get("directors"),
            "collection": m.get("collection_name"),
        }
        for m in rows
    ]
    return {"count": len(compact), "movies": compact}


def _execute_readonly_sql(conn: sqlite3.Connection, sql: str) -> dict[str, Any]:
    cleaned = (sql or "").strip().rstrip(";").strip()
    if not cleaned:
        return {"error": "SQL query cannot be empty."}

    upper = cleaned.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        return {"error": "Only SELECT or WITH...SELECT queries are allowed."}

    if _FORBIDDEN_SQL_PATTERN.search(cleaned):
        return {"error": "Query contains forbidden write/DDL keywords."}

    if ";" in cleaned:
        return {"error": "Multiple SQL statements are not allowed."}

    try:
        conn.execute("PRAGMA query_only = ON;")
        cursor = conn.cursor()
        cursor.execute(cleaned)
        columns = [desc[0] for desc in (cursor.description or [])]
        rows = cursor.fetchmany(MAX_SQL_ROWS + 1)
        truncated = len(rows) > MAX_SQL_ROWS
        rows = rows[:MAX_SQL_ROWS]
        results = [dict(zip(columns, row)) for row in rows]
        return {
            "columns": columns,
            "row_count": len(results),
            "truncated": truncated,
            "rows": results,
        }
    except sqlite3.Error as exc:
        return {"error": f"SQLite error: {exc}"}
    finally:
        try:
            conn.execute("PRAGMA query_only = OFF;")
        except sqlite3.Error:
            pass


def _run_tool(conn: sqlite3.Connection, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "get_stats_summary":
        return _summarize_stats(conn)
    if name == "search_movies":
        return _execute_search_movies(conn, args or {})
    if name == "run_readonly_sql":
        return _execute_readonly_sql(conn, (args or {}).get("sql", ""))
    return {"error": f"Unknown tool: {name}"}


def _call_gemini(
    api_key: str,
    model_name: str,
    contents: list[dict[str, Any]],
) -> dict[str, Any]:
    url = f"{GEMINI_API_BASE}/{model_name}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": contents,
        "tools": TOOL_DECLARATIONS,
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 2048,
        },
    }
    try:
        resp = requests.post(
            url,
            params={"key": api_key},
            json=payload,
            timeout=45,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Failed to reach Gemini API: {exc}")

    if resp.status_code == 429:
        raise HTTPException(
            status_code=429,
            detail="Gemini API rate limit or quota exceeded. Please try again in a moment.",
        )

    if not resp.ok:
        try:
            err_data = resp.json()
            err_msg = err_data.get("error", {}).get("message", resp.text)
        except ValueError:
            err_msg = resp.text
        raise HTTPException(status_code=502, detail=f"Gemini API error ({resp.status_code}): {err_msg}")

    return resp.json()


@router.get("/status")
def assistant_status():
    """Check whether the Gemini API key is configured without exposing it."""
    api_key = _get_api_key()
    return {
        "configured": bool(api_key and api_key != "your_gemini_api_key_here"),
        "model": _get_model_name(),
    }


@router.post("/chat")
def assistant_chat(req: ChatRequest, conn: sqlite3.Connection = Depends(get_db)):
    """Process a user message with Gemini and optional database tool calls."""
    api_key = _get_api_key()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise HTTPException(
            status_code=400,
            detail="GEMINI_API_KEY is not configured. Add GEMINI_API_KEY=your_key to your .env file and restart the server.",
        )

    model_name = _get_model_name(req.model)
    contents: list[dict[str, Any]] = []

    for msg in req.history[-16:]:
        role = "model" if msg.role == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg.content}]})

    contents.append({"role": "user", "parts": [{"text": req.message}]})

    tools_used: list[str] = []

    for _ in range(MAX_TOOL_ROUNDS):
        data = _call_gemini(api_key, model_name, contents)
        candidates = data.get("candidates") or []
        if not candidates:
            raise HTTPException(status_code=502, detail="Gemini returned no response candidates.")

        content = candidates[0].get("content") or {}
        parts = content.get("parts") or []

        function_calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not function_calls:
            text_parts = [p.get("text", "") for p in parts if "text" in p]
            reply = "\n".join(t for t in text_parts if t).strip()
            if not reply:
                reply = "I couldn't generate a text response for that query."
            return {
                "reply": reply,
                "tools_used": list(dict.fromkeys(tools_used)),
                "model": model_name,
            }

        # Append the model's tool-call turn and execute each requested tool
        contents.append({"role": "model", "parts": parts})
        function_responses = []
        for fc in function_calls:
            tool_name = fc.get("name", "")
            tool_args = fc.get("args") or {}
            tools_used.append(tool_name)
            result = _run_tool(conn, tool_name, tool_args)
            function_responses.append(
                {
                    "functionResponse": {
                        "name": tool_name,
                        "response": result,
                    }
                }
            )
        contents.append({"role": "user", "parts": function_responses})

    raise HTTPException(
        status_code=502,
        detail="Assistant reached the maximum number of tool-call rounds without finishing.",
    )
