import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library  # noqa: E402
from app import create_app  # noqa: E402
from db import FINE_PER_DAY, LOAN_DAYS, get_db  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)


def test_fine_is_zero_when_on_time():
    assert library.calculate_fine(date(2026, 1, 10), date(2026, 1, 10)) == 0


def test_fine_per_day_late():
    assert library.calculate_fine(date(2026, 1, 10), date(2026, 1, 13)) == 3 * FINE_PER_DAY


def test_issue_and_return_updates_availability(app):
    with app.app_context():
        db = get_db()
        before = library.available_copies(db, 3)
        due = library.issue_book(db, 3, 2, today=date(2026, 1, 1))
        assert due == date(2026, 1, 1) + timedelta(days=LOAN_DAYS)
        assert library.available_copies(db, 3) == before - 1

        tx_id = db.execute("SELECT id FROM transactions WHERE book_id = 3").fetchone()[0]
        fine = library.return_book(db, tx_id, today=due + timedelta(days=2))
        assert fine == 2 * FINE_PER_DAY
        assert library.available_copies(db, 3) == before


def test_cannot_issue_unavailable_book(app):
    with app.app_context():
        db = get_db()
        library.issue_book(db, 4, 2)  # "Clean Code" has 1 copy
        with pytest.raises(library.LibraryError):
            library.issue_book(db, 4, 3)


def test_cannot_return_twice(app):
    with app.app_context():
        db = get_db()
        library.issue_book(db, 5, 2)
        tx_id = db.execute("SELECT id FROM transactions WHERE book_id = 5").fetchone()[0]
        library.return_book(db, tx_id)
        with pytest.raises(library.LibraryError):
            library.return_book(db, tx_id)


def test_search_matches_title_author_and_category(app):
    with app.app_context():
        db = get_db()
        assert len(library.search_books(db, "clean")) == 1
        assert len(library.search_books(db, "Punmia")) == 1
        assert len(library.search_books(db, "Civil")) == 2


def test_overdue_report_and_reminders(app):
    with app.app_context():
        db = get_db()
        overdue = library.overdue_report(db)
        assert len(overdue) == 1 and overdue[0]["days_late"] == 4
        assert len(library.due_soon_reminders(db, member_id=2)) == 1


def test_login_and_role_protection(client):
    assert b"Invalid username" in login(client, "admin", "wrong").data
    page = login(client, "rahul", "student123")
    assert b"Due-date reminders" in page.data
    # Students cannot open admin pages
    assert b"do not have access" in client.get("/reports", follow_redirects=True).data


def test_admin_can_issue_through_web(client):
    login(client, "admin", "admin123")
    page = client.post("/issue", data={"book_id": 6, "member_id": 3}, follow_redirects=True)
    assert b"Book issued" in page.data
    assert b"Overdue books" in client.get("/reports").data
