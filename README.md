# LibraryDesk – Library Management System

A full-stack web app for librarians and students, built with **Python, Flask and SQLite**.

## Features
- **Login with roles:** admins manage the library; students see their own books
- **Book search** by title, author, category or ISBN, with live availability
- **Issue and return workflow** with a 14-day loan period and rule checks (no copies left, duplicate loans, double returns)
- **Late-return fines** of ₹5 per day, calculated automatically on return
- **Due-date reminders** on the student dashboard for books due within 3 days or overdue
- **Reports:** overdue books with fines so far, most popular titles, total fines collected
- **Unit tests** with pytest for the business logic and the web routes

## Tech stack
Python · Flask · SQLite · SQL · Jinja2 · Werkzeug password hashing · pytest · Git

## Database design
| Table | Key columns |
|---|---|
| `members` | id, name, username, password_hash, role (`admin` / `student`) |
| `books` | id, title, author, isbn, category, total_copies |
| `transactions` | id, book_id → books, member_id → members, issue_date, due_date, return_date, fine |

Availability is calculated as `total_copies − active loans`, so it never goes out of sync.

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. The database is created and filled with demo data on first run.

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Student | `rahul` | `student123` |

## Run the tests
```bash
pytest
```

## Project structure
```
app.py            Flask routes, login and role checks
library.py        business logic: issue, return, fines, search, reports
db.py             SQLite schema, connection and demo data
templates/        Jinja2 pages
static/style.css  styling
tests/            pytest tests
```
