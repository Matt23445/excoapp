import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("database.db")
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

def ensure_column(table_name, column_name, definition):
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = {row[1] for row in cursor.fetchall()}
    if column_name not in columns:
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


ensure_column("users", "sample_id", "INTEGER")
ensure_column("flow_rates", "user_id", "INTEGER")

cursor.execute(
    """
    INSERT INTO app_users (username, password_hash)
    VALUES (?, ?)
    ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash
    """,
    ("matthew", generate_password_hash("1499"))
)

conn.commit()
conn.close()
print("Database initialized.")
