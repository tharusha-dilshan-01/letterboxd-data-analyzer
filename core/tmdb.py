import requests
from core.config import TMDB_TOKEN, TMDB_BASE_URL

# Standard headers for TMDb v3 API
headers = {
    "Authorization": f"Bearer {TMDB_TOKEN}",
    "accept": "application/json",
}


def _fetch_search(query: str, year=None):
    """Execute a single TMDb search request."""
    url = f"{TMDB_BASE_URL}/search/movie"
    params = {"query": query}
    if year is not None:
        params["year"] = int(year)

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
        response.raise_for_status()
        return response.json().get("results", [])
    except Exception as e:
        print(f"  [TMDb Error] Search error for '{query}' ({year}): {e}")
        return []


def _pick_best_match(results, target_name: str, target_year: int | None = None):
    """Select the best TMDb match using title, year and popularity."""
    if not results:
        return None

    def normalize_title(title):
        return " ".join((title or "").strip().lower().split())

    clean_target = normalize_title(target_name)

    def score(item):
        title = normalize_title(item.get("title"))
        original_title = normalize_title(item.get("original_title"))

        # Prefer exact title matches
        exact_match = clean_target in (title, original_title)

        # Extract release year
        release_date = item.get("release_date") or ""
        item_year = (
            int(release_date[:4])
            if len(release_date) >= 4 and release_date[:4].isdigit()
            else None
        )

        # Prefer the closest release year
        if target_year is not None and item_year is not None:
            year_difference = abs(target_year - item_year)
        else:
            year_difference = float("inf")

        popularity = float(item.get("popularity") or 0.0)

        return (
            exact_match,
            year_difference == 0,
            year_difference == 1,
            -year_difference,
            popularity
        )

    best_match = max(results, key=score)
    return best_match["id"]


def search_movie(movie_name: str, movie_year: int | None = None):
    """Search TMDb by name and year, with an unrestricted fallback."""
    if not movie_name or not movie_name.strip():
        return None

    # 1. Search with the given year
    results = _fetch_search(movie_name, movie_year)

    if results:
        match_id = _pick_best_match(results, movie_name, movie_year)
        if match_id:
            return match_id

    # 2. Fallback search without year restriction
    if movie_year is not None:
        results = _fetch_search(movie_name, None)

        if results:
            return _pick_best_match(results, movie_name, movie_year)

    return None


def get_movie_details(movie_id: int):
    """Retrieve detailed information about a movie with credits appended."""
    url = f"{TMDB_BASE_URL}/movie/{movie_id}"
    params = {"append_to_response": "credits"}

    response = requests.get(url, headers=headers, params=params, timeout=15)
    response.raise_for_status()
    return response.json()


def get_collection_details(collection_id: int):
    """Retrieve information about a collection and its parts."""
    url = f"{TMDB_BASE_URL}/collection/{collection_id}"

    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()
    return response.json()
