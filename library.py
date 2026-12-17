"""Library business logic: availability, issue, return, fines and reports."""
from datetime import date, timedelta

from db import FINE_PER_DAY, LOAN_DAYS


class LibraryError(Exception):
    """Raised when an action breaks a library rule."""


def calculate_fine(due_date: date, return_date: date) -> int:
    days_late = (return_date - due_date).days
    return max(days_late, 0) * FINE_PER_DAY


def search_books(db, query=""):
    like = f"%{query.strip()}%"
    return db.execute(
        """
        SELECT b.*,
               b.total_copies - (SELECT COUNT(*) FROM transactions t
                                 WHERE t.book_id = b.id AND t.return_date IS NULL) AS available
        FROM books b
        WHERE b.title LIKE ? OR b.author LIKE ? OR b.category LIKE ? OR b.isbn LIKE ?
        ORDER BY b.title
        """,
        (like, like, like, like),
    ).fetchall()


def available_copies(db, book_id):
    row = db.execute(
        """
        SELECT b.total_copies - (SELECT COUNT(*) FROM transactions t
                                 WHERE t.book_id = b.id AND t.return_date IS NULL)
        FROM books b WHERE b.id = ?
        """,
        (book_id,),
    ).fetchone()
    if row is None:
        raise LibraryError("Book not found.")
    return row[0]


def issue_book(db, book_id, member_id, today=None):
    today = today or date.today()
    if available_copies(db, book_id) <= 0:
        raise LibraryError("No copies of this book are available.")
    already = db.execute(
        "SELECT 1 FROM transactions WHERE book_id = ? AND member_id = ? AND return_date IS NULL",
        (book_id, member_id),
    ).fetchone()
    if already:
        raise LibraryError("This member already has a copy of this book.")
    due = today + timedelta(days=LOAN_DAYS)
    db.execute(
        "INSERT INTO transactions (book_id, member_id, issue_date, due_date) VALUES (?, ?, ?, ?)",
        (book_id, member_id, today.isoformat(), due.isoformat()),
    )
    db.commit()
    return due


def return_book(db, transaction_id, today=None):
    today = today or date.today()
    tx = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,)).fetchone()
    if tx is None:
        raise LibraryError("Transaction not found.")
    if tx["return_date"]:
        raise LibraryError("This book has already been returned.")
    fine = calculate_fine(date.fromisoformat(tx["due_date"]), today)
    db.execute(
        "UPDATE transactions SET return_date = ?, fine = ? WHERE id = ?",
        (today.isoformat(), fine, transaction_id),
    )
    db.commit()
    return fine


def active_loans(db, member_id=None):
    sql = """
        SELECT t.*, b.title, m.name AS member_name
        FROM transactions t
        JOIN books b ON b.id = t.book_id
        JOIN members m ON m.id = t.member_id
        WHERE t.return_date IS NULL
    """
    params = ()
    if member_id is not None:
        sql += " AND t.member_id = ?"
        params = (member_id,)
    return db.execute(sql + " ORDER BY t.due_date", params).fetchall()


def overdue_report(db, today=None):
    today = today or date.today()
    rows = db.execute(
        """
        SELECT t.id, t.due_date, b.title, m.name AS member_name
        FROM transactions t
        JOIN books b ON b.id = t.book_id
        JOIN members m ON m.id = t.member_id
        WHERE t.return_date IS NULL AND t.due_date < ?
        ORDER BY t.due_date
        """,
        (today.isoformat(),),
    ).fetchall()
    return [
        {
            **dict(r),
            "days_late": (today - date.fromisoformat(r["due_date"])).days,
            "fine_so_far": calculate_fine(date.fromisoformat(r["due_date"]), today),
        }
        for r in rows
    ]


def popular_titles(db, limit=5):
    return db.execute(
        """
        SELECT b.title, b.author, COUNT(t.id) AS times_issued
        FROM books b JOIN transactions t ON t.book_id = b.id
        GROUP BY b.id ORDER BY times_issued DESC, b.title LIMIT ?
        """,
        (limit,),
    ).fetchall()


def due_soon_reminders(db, member_id, today=None, within_days=3):
    """Loans for this member that are due within the next few days, or already overdue."""
    today = today or date.today()
    cutoff = (today + timedelta(days=within_days)).isoformat()
    return [loan for loan in active_loans(db, member_id) if loan["due_date"] <= cutoff]
