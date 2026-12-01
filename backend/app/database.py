"""
database.py – SQLite setup using the standard library sqlite3.
All tables are created on first run; no migration tool required for MVP.
"""
import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "roadguard.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row          # rows accessible as dicts
    conn.execute("PRAGMA journal_mode=WAL")  # safe concurrent reads
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    """Create tables if they do not already exist."""
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            email         TEXT    NOT NULL UNIQUE,
            password_hash TEXT    NOT NULL,
            role          TEXT    NOT NULL DEFAULT 'citizen'
                                  CHECK(role IN ('citizen', 'admin')),
            created_at    TEXT    NOT NULL
                                  DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
        );

        CREATE TABLE IF NOT EXISTS complaints (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_number TEXT    NOT NULL UNIQUE,
            user_id          INTEGER NOT NULL REFERENCES users(id),
            image_path       TEXT,
            latitude         REAL,
            longitude        REAL,
            address          TEXT,
            authority        TEXT,
            description      TEXT,
            detection_count  INTEGER NOT NULL DEFAULT 0,
            detection_data   TEXT    NOT NULL DEFAULT '{}',
            severity         TEXT    NOT NULL DEFAULT 'low'
                                     CHECK(severity IN ('low','medium','high')),
            status           TEXT    NOT NULL DEFAULT 'SUBMITTED'
                                     CHECK(status IN (
                                         'SUBMITTED','ACKNOWLEDGED',
                                         'IN_PROGRESS','RESOLVED','REJECTED'
                                     )),
            created_at       TEXT    NOT NULL
                                     DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
            updated_at       TEXT    NOT NULL
                                     DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
            admin_notes      TEXT
        );

        CREATE TABLE IF NOT EXISTS complaint_evidence (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
            user_id      INTEGER NOT NULL REFERENCES users(id),
            image_path   TEXT    NOT NULL,
            uploaded_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
        );
        """)
