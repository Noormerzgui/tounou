
import os
import hmac
import json
import secrets
import re
import sys
import time
import sqlite3
from datetime import date, datetime, timedelta
from calendar import month_name

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, g, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "tounou.db")
SETTINGS_FILE = os.path.join(BASE_DIR, "tracker_settings.json")
CURRENCIES = ["TND", "USD", "EUR", "GBP", "MAD", "DZD", "EGP", "SAR", "AED", "CAD"]
FAILED = {}
SECRET_FILE = os.path.join(BASE_DIR, "secret_key.txt")


def load_secret_key():
    try:
        with open(SECRET_FILE, "x", encoding="utf-8") as file:
            file.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    with open(SECRET_FILE, encoding="utf-8") as file:
        return file.read().strip()


app.secret_key = load_secret_key()
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE="PYTHONANYWHERE_DOMAIN" in os.environ,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30)
)

CATEGORIES = [
    "Food",
    "Transportation",
    "Shopping",
    "Living",
    "Entertainment"
]

DEFAULT_SETTINGS = {
    "monthly_budget": 450.0,
    "category_limits": {
        "Food": 150.0,
        "Transportation": 80.0,
        "Shopping": 70.0,
        "Living": 100.0,
        "Entertainment": 50.0
    }
}


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            currency TEXT NOT NULL DEFAULT 'TND',
            settings TEXT,
            recovery_hash TEXT)""")
        columns = [row["name"] for row in connection.execute("PRAGMA table_info(users)")]
        if "recovery_hash" not in columns:
            connection.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT")
        connection.execute("""CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL)""")


def get_all_expenses():
    with get_db_connection() as connection:
        return connection.execute("""
            SELECT * FROM expenses WHERE user_id = ?
            ORDER BY date DESC, id DESC
        """, (g.user["id"],)).fetchall()


def get_month_expenses(year=None, month=None):
    today = date.today()
    year = year or today.year
    month = month or today.month

    with get_db_connection() as connection:
        return connection.execute("""
            SELECT * FROM expenses
            WHERE user_id = ? AND strftime('%Y-%m', date) = ?
            ORDER BY date DESC, id DESC
        """, (g.user["id"], f"{year:04d}-{month:02d}")).fetchall()


def get_expense_by_id(expense_id):
    with get_db_connection() as connection:
        return connection.execute(
            "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, g.user["id"])
        ).fetchone()


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

def load_settings():
    settings = {
        "monthly_budget": DEFAULT_SETTINGS["monthly_budget"],
        "category_limits": DEFAULT_SETTINGS["category_limits"].copy()
    }

    try:
        saved = json.loads(g.user["settings"] or "{}")
        settings["monthly_budget"] = saved.get("monthly_budget", settings["monthly_budget"])
        settings["category_limits"].update(saved.get("category_limits", {}))
    except (ValueError, TypeError, AttributeError):
        pass

    try:
        settings["monthly_budget"] = max(
            0.01, float(settings["monthly_budget"])
        )
    except (ValueError, TypeError):
        settings["monthly_budget"] = DEFAULT_SETTINGS["monthly_budget"]

    for category in CATEGORIES:
        try:
            settings["category_limits"][category] = max(
                0.0,
                float(settings["category_limits"].get(category, 0))
            )
        except (ValueError, TypeError):
            settings["category_limits"][category] = 0.0

    return settings


def save_settings(settings):
    with get_db_connection() as connection:
        connection.execute("UPDATE users SET settings = ? WHERE id = ?",
                           (json.dumps(settings), g.user["id"]))


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_expense(amount, category, description, expense_date):
    try:
        amount = float(amount)
    except (ValueError, TypeError):
        return None, "Please enter a valid amount."

    if not 0 < amount <= 1_000_000_000:
        return None, "Enter an amount greater than zero."

    if category not in CATEGORIES:
        return None, "Please select a valid category."

    description = (description or "").strip()

    if len(description) > 200:
        return None, "Description must be 200 characters or fewer."

    try:
        parsed_date = datetime.strptime(
            expense_date, "%Y-%m-%d"
        ).date()
    except (ValueError, TypeError):
        return None, "Please enter a valid date."

    if parsed_date > date.today() + timedelta(days=1):
        return None, "Future dates are not allowed."

    return {
        "amount": round(amount, 2),
        "category": category,
        "description": description,
        "date": parsed_date.isoformat()
    }, None


# --------------------------------------------------
# DASHBOARD DATA
# --------------------------------------------------

def build_dashboard_context(
    expenses=None,
    search_query="",
    selected_category=""
):
    today = date.today()
    settings = load_settings()

    all_expenses = get_all_expenses()
    month_expenses = get_month_expenses()

    monthly_total = sum(float(item["amount"]) for item in month_expenses)
    monthly_budget = settings["monthly_budget"]
    remaining = monthly_budget - monthly_total

    budget_percentage = (
        round(monthly_total / monthly_budget * 100, 1)
        if monthly_budget else 0
    )

    category_totals = {
        category: sum(
            float(item["amount"])
            for item in month_expenses
            if item["category"] == category
        )
        for category in CATEGORIES
    }

    category_data = []

    for category in CATEGORIES:
        total = category_totals[category]
        limit = settings["category_limits"].get(category, 0)
        percentage = round(total / limit * 100, 1) if limit else 0

        category_data.append({
            "name": category,
            "total": round(total, 2),
            "limit": round(limit, 2),
            "percentage": min(percentage, 100),
            "actual_percentage": percentage
        })

    daily_totals = {}

    for expense in month_expenses:
        expense_day = expense["date"]
        daily_totals[expense_day] = (
            daily_totals.get(expense_day, 0)
            + float(expense["amount"])
        )

    sorted_dates = sorted(daily_totals)

    chart_data = {
        "currency": g.user["currency"],
        "categories": CATEGORIES,
        "category_amounts": [
            round(category_totals[category], 2)
            for category in CATEGORIES
        ],
        "daily_dates": sorted_dates,
        "daily_amounts": [
            round(daily_totals[item], 2)
            for item in sorted_dates
        ]
    }

    displayed_expenses = (
        expenses if expenses is not None else all_expenses
    )

    return {
        "expenses": displayed_expenses,
        "recent_expenses": displayed_expenses[:8],
        "total_expenses": len(all_expenses),
        "monthly_total": round(monthly_total, 2),
        "monthly_budget": round(monthly_budget, 2),
        "remaining": round(remaining, 2),
        "budget_percentage": budget_percentage,
        "category_data": category_data,
        "chart_data": chart_data,
        "categories": CATEGORIES,
        "current_month": month_name[today.month],
        "current_year": today.year,
        "today": today.isoformat(),
        "search_query": search_query,
        "selected_category": selected_category,
        "is_search": bool(search_query or selected_category)
    }


# --------------------------------------------------
# ACCOUNTS
# --------------------------------------------------

@app.before_request
def protect():
    if request.endpoint == "static":
        return None
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST" and not hmac.compare_digest(
            request.form.get("csrf", "").encode(), session["csrf"].encode()):
        abort(400)
    g.user = None
    if session.get("user_id"):
        with get_db_connection() as connection:
            g.user = connection.execute(
                "SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if g.user is not None and session.get("v") != g.user["password_hash"][-16:]:
        session.pop("user_id", None)
        g.user = None
    if g.user is None and request.endpoint not in ("login", "register", "forgot"):
        return redirect(url_for("login"))


@app.context_processor
def shared_values():
    user = g.get("user")
    return {"csrf": session.get("csrf", ""), "currency": user["currency"] if user else "TND"}


def sign_in(user_id):
    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    with get_db_connection() as connection:
        row = connection.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    session["v"] = row["password_hash"][-16:]


def hash_secret(value):
    return generate_password_hash(value, "pbkdf2:sha256:600000")


def new_recovery_code(user_id):
    """Store only the hash; the code itself is shown once."""
    code = "-".join(secrets.token_hex(2) for _ in range(4)).upper()
    with get_db_connection() as connection:
        connection.execute("UPDATE users SET recovery_hash = ? WHERE id = ?", (hash_secret(code), user_id))
    return code


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    error = None
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        code = request.form.get("code", "").strip().upper()
        password = request.form.get("password", "")
        key = "reset:" + name.lower()
        count, since = FAILED.get(key, (0, 0))
        if time.time() - since > 300:
            count = 0
        with get_db_connection() as connection:
            user = connection.execute("SELECT * FROM users WHERE username = ?", (name,)).fetchone()
        if count >= 5:
            error = "Too many tries. Wait 5 minutes."
        elif not 8 <= len(password) <= 128:
            error = "Password: at least 8 characters."
        elif user and user["recovery_hash"] and check_password_hash(user["recovery_hash"], code):
            with get_db_connection() as connection:
                connection.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                                   (hash_secret(password), user["id"]))
            FAILED.pop(key, None)
            FAILED.pop(name.lower(), None)
            sign_in(user["id"])
            return render_template("recovery.html", code=new_recovery_code(user["id"]))
        else:
            FAILED[key] = (count + 1, time.time())
            error = "Wrong username or recovery code."
    return render_template("login.html", mode="forgot", error=error, currencies=CURRENCIES)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        count, since = FAILED.get(name.lower(), (0, 0))
        if time.time() - since > 300:
            count = 0
        with get_db_connection() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE username = ?", (name,)).fetchone()
        if count >= 5:
            error = "Too many tries. Wait 5 minutes."
        elif user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            FAILED.pop(name.lower(), None)
            sign_in(user["id"])
            return redirect(url_for("dashboard"))
        else:
            FAILED[name.lower()] = (count + 1, time.time())
            error = "Wrong username or password."
    return render_template("login.html", mode="login", error=error, currencies=CURRENCIES)


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        chosen = request.form.get("currency")
        if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", name):
            error = "Username: 3 to 20 letters, numbers or _."
        elif not 8 <= len(password) <= 128:
            error = "Password: at least 8 characters."
        elif chosen not in CURRENCIES:
            error = "Choose a currency."
        else:
            try:
                with get_db_connection() as connection:
                    user_id = connection.execute(
                        "INSERT INTO users (username, password_hash, currency) VALUES (?, ?, ?)",
                        (name, generate_password_hash(password, "pbkdf2:sha256:600000"), chosen)
                    ).lastrowid
                sign_in(user_id)
                return render_template("recovery.html", code=new_recovery_code(user_id))
            except sqlite3.IntegrityError:
                error = "That username is taken."
    return render_template("login.html", mode="register", error=error, currencies=CURRENCIES)


@app.route("/account", methods=["GET", "POST"])
def account():
    error = None
    if request.method == "POST":
        action = request.form.get("action")
        if action == "logout":
            session.clear()
            return redirect(url_for("login"))
        if action == "code":
            if check_password_hash(g.user["password_hash"], request.form.get("password", "")):
                return render_template("recovery.html", code=new_recovery_code(g.user["id"]))
            error = "Wrong password."
        if action == "currency" and request.form.get("currency") in CURRENCIES:
            with get_db_connection() as connection:
                connection.execute("UPDATE users SET currency = ? WHERE id = ?",
                                   (request.form["currency"], g.user["id"]))
            return redirect(url_for("dashboard"))
        if action == "delete":
            if check_password_hash(g.user["password_hash"], request.form.get("password", "")):
                with get_db_connection() as connection:
                    connection.execute("DELETE FROM expenses WHERE user_id = ?", (g.user["id"],))
                    connection.execute("DELETE FROM users WHERE id = ?", (g.user["id"],))
                session.clear()
                return redirect(url_for("register"))
            error = "Wrong password."
    return render_template("account.html", error=error, currencies=CURRENCIES)


# --------------------------------------------------
# ROUTES
# --------------------------------------------------

@app.route("/")
def dashboard():
    return render_template(
        "index.html",
        **build_dashboard_context()
    )


@app.route("/add", methods=["POST"])
def add_expense():
    data, error = validate_expense(
        request.form.get("amount"),
        request.form.get("category"),
        request.form.get("description", ""),
        request.form.get("date")
    )

    if error:
        flash(error, "error")
        return redirect(url_for("dashboard") + "#add-expense")

    with get_db_connection() as connection:
        connection.execute("""
            INSERT INTO expenses (user_id, amount, category, description, date)
            VALUES (?, ?, ?, ?, ?)
        """, (
            g.user["id"],
            data["amount"],
            data["category"],
            data["description"],
            data["date"]
        ))

    flash("Your expense has been added.", "success")
    return redirect(url_for("dashboard") + "#transactions")


@app.route("/edit/<int:expense_id>", methods=["POST"])
def edit_expense(expense_id):
    if get_expense_by_id(expense_id) is None:
        flash("That expense could not be found.", "error")
        return redirect(url_for("dashboard"))

    data, error = validate_expense(
        request.form.get("amount"),
        request.form.get("category"),
        request.form.get("description", ""),
        request.form.get("date")
    )

    if error:
        flash(error, "error")
        return redirect(url_for("dashboard") + "#transactions")

    with get_db_connection() as connection:
        connection.execute("""
            UPDATE expenses
            SET amount = ?, category = ?, description = ?, date = ?
            WHERE id = ? AND user_id = ?
        """, (
            data["amount"],
            data["category"],
            data["description"],
            data["date"],
            expense_id,
            g.user["id"]
        ))

    flash("Your changes have been saved.", "success")
    return redirect(url_for("dashboard") + "#transactions")


@app.route("/delete/<int:expense_id>", methods=["POST"])
def delete_expense(expense_id):
    with get_db_connection() as connection:
        result = connection.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, g.user["id"])
        )
        deleted = result.rowcount

    if deleted:
        flash("Expense deleted.", "success")
    else:
        flash("That expense could not be found.", "error")

    return redirect(url_for("dashboard") + "#transactions")


@app.route("/settings", methods=["POST"])
def update_settings():
    settings = load_settings()

    try:
        budget = float(request.form.get("monthly_budget", ""))

        if not 0 < budget <= 1_000_000_000:
            raise ValueError

        new_limits = {}

        for category in CATEGORIES:
            value = float(request.form.get(f"limit_{category}", ""))

            if not 0 <= value <= 1_000_000_000:
                raise ValueError

            new_limits[category] = round(value, 2)

        settings["monthly_budget"] = round(budget, 2)
        settings["category_limits"] = new_limits
        save_settings(settings)

        flash("Your budget settings are saved.", "success")

    except (ValueError, TypeError):
        flash("Please enter valid budget amounts.", "error")

    return redirect(url_for("dashboard") + "#settings")


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()

    if category not in CATEGORIES:
        category = ""

    sql = "SELECT * FROM expenses WHERE user_id = ?"
    parameters = [g.user["id"]]

    if query:
        sql += " AND (description LIKE ? OR category LIKE ?)"
        parameters.extend([f"%{query}%", f"%{query}%"])

    if category:
        sql += " AND category = ?"
        parameters.append(category)

    sql += " ORDER BY date DESC, id DESC"

    with get_db_connection() as connection:
        filtered_expenses = connection.execute(
            sql, parameters
        ).fetchall()

    context = build_dashboard_context(
        expenses=filtered_expenses,
        search_query=query,
        selected_category=category
    )

    return render_template("index.html", **context)


# --------------------------------------------------
# STARTUP
# --------------------------------------------------

initialize_database()

def import_old_expenses(username):
    """Copy the old tracker.db expenses into one account (run once)."""
    old = sqlite3.connect(os.path.join(BASE_DIR, "tracker.db"))
    rows = old.execute("SELECT amount, category, description, date FROM expenses").fetchall()
    old.close()
    with get_db_connection() as connection:
        user = connection.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            sys.exit("Create that account first.")
        connection.executemany(
            "INSERT INTO expenses (user_id, amount, category, description, date) VALUES (?, ?, ?, ?, ?)",
            [(user["id"], *row) for row in rows])
    print(f"Imported {len(rows)} expenses.")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "import":
        import_old_expenses(sys.argv[2])
    else:
        app.run(host="0.0.0.0", port=5000, debug=False)
