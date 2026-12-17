"""LibraryDesk: a library management web app built with Flask and SQLite."""
import os
from datetime import date
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import library
from db import close_db, get_db, init_db


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("You do not have access to that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        DATABASE=os.path.join(app.root_path, "library.db"),
    )
    if test_config:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db(seed=app.config.get("SEED", True))

    # ---------- Auth ----------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = get_db().execute(
                "SELECT * FROM members WHERE username = ?", (request.form["username"].strip(),)
            ).fetchone()
            if user and check_password_hash(user["password_hash"], request.form["password"]):
                session.clear()
                session.update(user_id=user["id"], name=user["name"], role=user["role"])
                return redirect(url_for("dashboard"))
            flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ---------- Pages ----------
    @app.route("/")
    @login_required()
    def dashboard():
        db = get_db()
        if session["role"] == "admin":
            return render_template(
                "admin_dashboard.html",
                loans=library.active_loans(db),
                overdue=library.overdue_report(db),
            )
        member_id = session["user_id"]
        return render_template(
            "student_dashboard.html",
            loans=library.active_loans(db, member_id),
            reminders=library.due_soon_reminders(db, member_id),
            today=date.today().isoformat(),
        )

    @app.route("/books")
    @login_required()
    def books():
        q = request.args.get("q", "")
        return render_template("books.html", books=library.search_books(get_db(), q), q=q)

    @app.route("/books/add", methods=["POST"])
    @login_required("admin")
    def add_book():
        f = request.form
        try:
            copies = int(f.get("total_copies", 1))
            if not f["title"].strip() or not f["author"].strip() or copies < 1:
                raise ValueError
        except (ValueError, KeyError):
            flash("Title, author and at least 1 copy are required.", "error")
            return redirect(url_for("books"))
        db = get_db()
        db.execute(
            "INSERT INTO books (title, author, isbn, category, total_copies) VALUES (?, ?, ?, ?, ?)",
            (f["title"].strip(), f["author"].strip(), f.get("isbn") or None, f.get("category"), copies),
        )
        db.commit()
        flash(f"Added \u201c{f['title'].strip()}\u201d.", "success")
        return redirect(url_for("books"))

    @app.route("/issue", methods=["GET", "POST"])
    @login_required("admin")
    def issue():
        db = get_db()
        if request.method == "POST":
            try:
                due = library.issue_book(db, int(request.form["book_id"]), int(request.form["member_id"]))
                flash(f"Book issued. Due on {due.isoformat()}.", "success")
            except library.LibraryError as e:
                flash(str(e), "error")
            return redirect(url_for("issue"))
        return render_template(
            "issue.html",
            books=library.search_books(db),
            members=db.execute("SELECT * FROM members WHERE role = 'student' ORDER BY name").fetchall(),
        )

    @app.route("/return/<int:tx_id>", methods=["POST"])
    @login_required("admin")
    def return_book(tx_id):
        try:
            fine = library.return_book(get_db(), tx_id)
            flash(f"Book returned. Late fine: \u20b9{fine}." if fine else "Book returned on time.", "success")
        except library.LibraryError as e:
            flash(str(e), "error")
        return redirect(url_for("dashboard"))

    @app.route("/members", methods=["GET", "POST"])
    @login_required("admin")
    def members():
        db = get_db()
        if request.method == "POST":
            f = request.form
            try:
                db.execute(
                    "INSERT INTO members (name, username, password_hash, role) VALUES (?, ?, ?, 'student')",
                    (f["name"].strip(), f["username"].strip(), generate_password_hash(f["password"])),
                )
                db.commit()
                flash("Student added.", "success")
            except Exception:
                flash("That username is already taken.", "error")
            return redirect(url_for("members"))
        return render_template("members.html", members=db.execute("SELECT * FROM members ORDER BY role, name").fetchall())

    @app.route("/reports")
    @login_required("admin")
    def reports():
        db = get_db()
        return render_template(
            "reports.html",
            overdue=library.overdue_report(db),
            popular=library.popular_titles(db),
            total_fines=db.execute("SELECT COALESCE(SUM(fine), 0) FROM transactions").fetchone()[0],
        )

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
