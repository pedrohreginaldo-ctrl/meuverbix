"""SQLite session persistence for JID -> thread mapping."""

import sqlite3

from app.config import settings
from app.core.state import AppState


def ensure_jid_session_table(db_path: str) -> None:
    """Ensure the JID session table exists in the database."""
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jid_sessions (
                jid TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def get_thread_id(jid: str, state: AppState) -> str | None:
    """Get the existing thread_id for this JID, or None if it doesn't exist yet."""
    # In-memory cache first
    cached = state.jid_to_thread.get(jid)
    if cached:
        return cached

    # Lookup in persistent store
    with sqlite3.connect(str(settings.db_path)) as conn:
        row = conn.execute(
            "SELECT session_id FROM jid_sessions WHERE jid = ?",
            (jid,),
        ).fetchone()
        if row and row[0]:
            session_id = str(row[0])
            state.jid_to_thread[jid] = session_id
            return session_id

    # No existing thread
    return None


def save_thread_id(jid: str, thread_id: str, state: AppState) -> None:
    """Save the thread_id mapping for this JID."""
    state.jid_to_thread[jid] = thread_id

    with sqlite3.connect(str(settings.db_path)) as conn:
        conn.execute(
            """
            INSERT INTO jid_sessions (jid, session_id)
            VALUES (?, ?)
            ON CONFLICT(jid) DO UPDATE SET
                session_id=excluded.session_id,
                updated_at=CURRENT_TIMESTAMP
            """,
            (jid, thread_id),
        )
        conn.commit()


def reset_thread(jid: str, state: AppState) -> None:
    """Reset the thread mapping for this JID."""
    state.jid_to_thread.pop(jid, None)
    with sqlite3.connect(str(settings.db_path)) as conn:
        conn.execute("DELETE FROM jid_sessions WHERE jid = ?", (jid,))
        conn.commit()
