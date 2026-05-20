from io import BytesIO
import os
from functools import wraps

from flask import Flask, redirect, render_template, request, send_file, session, url_for
from docx import Document
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
DB_PATH = "database.db"
DEFAULT_USERNAME = os.environ.get("DOC_GENERATOR_ADMIN_USERNAME", "matthew")
DEFAULT_PASSWORD = os.environ.get("DOC_GENERATOR_ADMIN_PASSWORD", "1499")


def get_connection():
    return sqlite3.connect(DB_PATH)


def ensure_column(cursor, table_name, column_name, definition):
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = {row[1] for row in cursor.fetchall()}
    if column_name not in columns:
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def ensure_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        address TEXT,
        sample_id INTEGER
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS samples (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sample_name TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_name TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_number TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pumps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pump_name TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS flow_rates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        calibrated_by_id INTEGER,
        flow_rate_date TEXT,
        flow_rate_time TEXT,
        client_id INTEGER,
        project_id INTEGER,
        pump_id INTEGER,
        flow_rate_1 REAL,
        flow_rate_2 REAL,
        flow_rate_3 REAL,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (calibrated_by_id) REFERENCES employees(id),
        FOREIGN KEY (client_id) REFERENCES clients(id),
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (pump_id) REFERENCES pumps(id)
    )
    """)

    ensure_column(cursor, "users", "sample_id", "INTEGER")
    ensure_column(cursor, "flow_rates", "user_id", "INTEGER")

    cursor.execute(
        """
        INSERT INTO app_users (username, password_hash)
        VALUES (?, ?)
        ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash
        """,
        (DEFAULT_USERNAME, generate_password_hash(DEFAULT_PASSWORD))
    )

    conn.commit()
    conn.close()


def optional_value(value):
    return value if value != "" else None


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "app_user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view

def fetch_all(query):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_samples():
    return fetch_all("SELECT id, sample_name FROM samples")

def get_employees():
    return fetch_all("SELECT id, employee_name FROM employees")

def get_clients():
    return fetch_all("SELECT id, client_name FROM clients")

def get_projects():
    return fetch_all("SELECT id, project_number FROM projects")

def get_pumps():
    return fetch_all("SELECT id, pump_name FROM pumps")


LOOKUP_TABLES = {
    "customer": {
        "title": "Customer",
        "table": "clients",
        "column": "client_name",
        "items": get_clients,
    },
    "project": {
        "title": "Project",
        "table": "projects",
        "column": "project_number",
        "items": get_projects,
    },
    "sample": {
        "title": "Sample",
        "table": "samples",
        "column": "sample_name",
        "items": get_samples,
    },
    "pump": {
        "title": "Pump",
        "table": "pumps",
        "column": "pump_name",
        "items": get_pumps,
    },
}

@app.route("/login", methods=["GET", "POST"])
def login():
    ensure_database()
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, password_hash FROM app_users WHERE username = ?",
            (username,)
        )
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[1], password):
            session.clear()
            session["app_user_id"] = user[0]
            session["username"] = username

            next_url = request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("index"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    ensure_database()
    return render_template(
        "index.html",
        samples=get_samples(),
        employees=get_employees(),
        clients=get_clients(),
        projects=get_projects(),
        pumps=get_pumps()
    )


@app.route("/add/<lookup_name>", methods=["GET", "POST"])
@login_required
def add_lookup(lookup_name):
    ensure_database()
    lookup = LOOKUP_TABLES.get(lookup_name)
    if lookup is None:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        value = request.form.get("value", "").strip()
        if value:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                f"INSERT INTO {lookup['table']} ({lookup['column']}) VALUES (?)",
                (value,)
            )
            conn.commit()
            conn.close()
            return redirect(url_for("add_lookup", lookup_name=lookup_name))

        error = f"{lookup['title']} is required."

    return render_template(
        "lookup_form.html",
        error=error,
        lookup_name=lookup_name,
        title=lookup["title"],
        items=lookup["items"]()
    )


@app.route("/generate", methods=["POST"])
@login_required
def generate():
    ensure_database()

    sample_id = optional_value(request.form.get("sample_id", ""))

    calibrated_by_id = optional_value(request.form.get("calibrated_by_id", ""))
    flow_rate_date = request.form.get("flow_rate_date", "")
    flow_rate_time = request.form.get("flow_rate_time", "")
    client_id = optional_value(request.form.get("client_id", ""))
    project_id = optional_value(request.form.get("project_id", ""))
    pump_id = optional_value(request.form.get("pump_id", ""))
    flow_rate_1 = optional_value(request.form.get("flow_rate_1", ""))
    flow_rate_2 = optional_value(request.form.get("flow_rate_2", ""))
    flow_rate_3 = optional_value(request.form.get("flow_rate_3", ""))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO users (sample_id) VALUES (?)",
        (sample_id,)
    )
    user_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO flow_rates (
            user_id, calibrated_by_id, flow_rate_date, flow_rate_time,
            client_id, project_id, pump_id,
            flow_rate_1, flow_rate_2, flow_rate_3
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, calibrated_by_id, flow_rate_date, flow_rate_time,
        client_id, project_id, pump_id,
        flow_rate_1, flow_rate_2, flow_rate_3
    ))

    conn.commit()
    conn.close()

    doc = Document()
    doc.add_heading("Sample Info", 0)
    doc.add_paragraph(f"Sample ID: {sample_id}")

    doc.add_heading("Pre Flow Rates", level=1)
    doc.add_paragraph(f"Calibrated By ID: {calibrated_by_id}")
    doc.add_paragraph(f"Date: {flow_rate_date}")
    doc.add_paragraph(f"Time: {flow_rate_time}")
    doc.add_paragraph(f"Customer ID: {client_id}")
    doc.add_paragraph(f"Project ID: {project_id}")
    doc.add_paragraph(f"Pump ID: {pump_id}")
    doc.add_paragraph(f"Flow Rate 1: {flow_rate_1}")
    doc.add_paragraph(f"Flow Rate 2: {flow_rate_2}")
    doc.add_paragraph(f"Flow Rate 3: {flow_rate_3}")

    output = BytesIO()
    doc.save(output)
    output.seek(0)

    filename = "document.docx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

if __name__ == "__main__":
    ensure_database()
    app.run(host="0.0.0.0", port=5000, debug=True)
