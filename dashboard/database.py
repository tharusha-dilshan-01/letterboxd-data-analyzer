from core.database import get_connection


def get_db():
    """Provide a database connection and close it after use."""
    conn = get_connection()

    try:
        yield conn

    finally:
        conn.close()
