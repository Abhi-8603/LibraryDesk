"""SQLite database helpers: connection, schema and demo data."""
import sqlite3
from datetime import date, timedelta

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'student'))
);

CREATE TABLE IF NOT EXISTS books (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    author       TEXT NOT NULL,
    isbn         TEXT UNIQUE,
    category     TEXT,
    total_copies INTEGER NOT NULL DEFAULT 1 CHECK (total_copies >= 0)
);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books(id),
    member_id   INTEGER NOT NULL REFERENCES members(id),
    issue_date  TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    return_date TEXT,
    fine        INTEGER NOT NULL DEFAULT 0
);
"""

LOAN_DAYS = 14
FINE_PER_DAY = 5  # rupees per day late


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed=True):
    db = get_db()
    db.executescript(SCHEMA)
    if seed and db.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0:
        seed_demo_data(db)
    db.commit()


def seed_demo_data(db):
    members = [
        ("Library Admin", "admin", "admin123", "admin"),
        ("Rahul Sharma", "rahul", "student123", "student"),
        ("Priya Singh", "priya", "student123", "student"),
    ]
    for name, username, pw, role in members:
        db.execute(
            "INSERT INTO members (name, username, password_hash, role) VALUES (?, ?, ?, ?)",
            (name, username, generate_password_hash(pw), role),
        )
    books = [
        ("Design of Reinforced Concrete Structures", "N. Subramanian", "9780199460502", "Civil", 3),
        ("Soil Mechanics and Foundations", "B. C. Punmia", "9788170087915", "Civil", 2),
        ("Introduction to Algorithms", "Cormen et al.", "9780262046305", "Computer Science", 2),
        ("Clean Code", "Robert C. Martin", "9780132350884", "Computer Science", 1),
        ("Python Crash Course", "Eric Matthes", "9781718502703", "Programming", 2),
        ("Engineering Mathematics", "B. S. Grewal", "9788174091956", "Mathematics", 4),
    ]
    db.executemany(
        "INSERT INTO books (title, author, isbn, category, total_copies) VALUES (?, ?, ?, ?, ?)",
        books,
    )
    # One overdue loan so the reports have something to show
    today = date.today()
    issued = today - timedelta(days=LOAN_DAYS + 4)
    db.execute(
        "INSERT INTO transactions (book_id, member_id, issue_date, due_date) VALUES (?, ?, ?, ?)",
        (1, 2, issued.isoformat(), (issued + timedelta(days=LOAN_DAYS)).isoformat()),
    )
