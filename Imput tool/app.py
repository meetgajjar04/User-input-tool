"""
Flask app demonstrating:
  - A public user panel (HTML form) that submits data
  - A REST API endpoint (/api/submit) that stores that data in a SQL (SQLite) database
  - An admin panel (login-protected) that lists all submitted records
  - An "Export to Excel" button/endpoint in the admin panel

Run:
    pip install -r requirements.txt
    python app.py

Then open:
    http://127.0.0.1:5000/          -> user form
    http://127.0.0.1:5000/admin     -> admin login (default user: admin / admin123)

IMPORTANT: change SECRET_KEY and the admin password before using this anywhere
other than your own machine for testing.
"""

import io
import os
import sqlite3
from datetime import datetime
from functools import wraps

import pandas as pd
from flask import (
    Flask, request, jsonify, render_template, redirect,
    url_for, session, send_file, flash, g
)

# --------------------------------------------------------------------------
# App configuration
# --------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "data.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")

# Default admin credentials (override with env vars in production)
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


# --------------------------------------------------------------------------
# Database helpers (plain sqlite3 — no extra ORM dependency required)
# --------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            message TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def row_to_dict(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "message": row["message"],
        "created_at": row["created_at"],
    }


# --------------------------------------------------------------------------
# Auth helper for the admin panel
# --------------------------------------------------------------------------
def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)
    return wrapper


# --------------------------------------------------------------------------
# Public user panel
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------------------------------
# API — this is what the user panel (or any external client) calls
# --------------------------------------------------------------------------
@app.route("/api/submit", methods=["POST"])
def api_submit():
    """
    Accepts JSON or form-encoded data:
        { "name": "...", "email": "...", "phone": "...", "message": "..." }
    Stores it in the SQL database.
    """
    data = request.get_json(silent=True) or request.form

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    phone = (data.get("phone") or "").strip()
    message = (data.get("message") or "").strip()

    if not name or not email:
        return jsonify({"success": False, "error": "name and email are required"}), 400

    created_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    db = get_db()
    cur = db.execute(
        "INSERT INTO entries (name, email, phone, message, created_at) VALUES (?, ?, ?, ?, ?)",
        (name, email, phone, message, created_at),
    )
    db.commit()

    new_row = db.execute("SELECT * FROM entries WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"success": True, "entry": row_to_dict(new_row)}), 201


@app.route("/api/entries", methods=["GET"])
@admin_required
def api_entries():
    """JSON list of all entries — used by the admin dashboard / for integrations."""
    db = get_db()
    rows = db.execute("SELECT * FROM entries ORDER BY id DESC").fetchall()
    return jsonify([row_to_dict(r) for r in rows])


# --------------------------------------------------------------------------
# Admin panel
# --------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid username or password", "error")
    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    rows = db.execute("SELECT * FROM entries ORDER BY id DESC").fetchall()
    entries = [row_to_dict(r) for r in rows]
    return render_template("admin.html", entries=entries)


@app.route("/admin/export")
@admin_required
def admin_export():
    """Exports all entries to an .xlsx file the browser will download."""
    db = get_db()
    rows = db.execute("SELECT * FROM entries ORDER BY id DESC").fetchall()
    entries = [row_to_dict(r) for r in rows]

    df = pd.DataFrame(entries)
    if df.empty:
        df = pd.DataFrame(columns=["id", "name", "email", "phone", "message", "created_at"])

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Entries")
    buffer.seek(0)

    filename = f"entries_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/admin/delete/<int:entry_id>", methods=["POST"])
@admin_required
def admin_delete(entry_id):
    db = get_db()
    db.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
    db.commit()
    return redirect(url_for("admin_dashboard"))


# --------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
