"""Database connection and table creation."""
import sqlite3
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent.parent / "data" / "messmate.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    student_id TEXT UNIQUE,
    email TEXT NOT NULL UNIQUE,
    hostel TEXT,
    room TEXT,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'admin')));
CREATE TABLE IF NOT EXISTS menu (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    meal_type TEXT NOT NULL,
    items TEXT NOT NULL,
    UNIQUE (date, meal_type));
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    menu_id INTEGER NOT NULL REFERENCES menu(id),
    taste INTEGER NOT NULL CHECK (taste BETWEEN 1 AND 5),
    quality INTEGER NOT NULL CHECK (quality BETWEEN 1 AND 5),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 5),
    hygiene INTEGER NOT NULL CHECK (hygiene BETWEEN 1 AND 5),
    overall REAL NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    is_anonymous INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, menu_id));
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    menu_id INTEGER REFERENCES menu(id),
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    is_anonymous INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Open',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
"""


def connect(path=DB_FILE):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db
