"""Data storage: time entries, categories and settings in one SQLite file.

The database lives at  data/timetracker.db  next to the app. Back it up by
copying that one file.
"""
import json
import os
import sqlite3
from datetime import date, datetime

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(APP_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "timetracker.db")

# Values used the very first time the app runs. After that, everything is
# edited on the Settings tab and stored in the database.
DEFAULT_SETTINGS = {
    "my_name": "",
    "my_address1": "",
    "my_address2": "",
    "my_phone": "",
    "my_email": "",
    "payable_to": "",
    "client_name": "",
    "client_location": "",
    "service_description": "Consultation services",
    "hourly_rate": "40.00",
    "next_invoice_number": "1",
    "invoice_number_digits": "6",
    "invoice_due_days": "15, 31",      # invoices are due on these days of the month
    "payment_days": "20, 5",          # matching payment day for each due day
    "invoice_file_name": "{name_nospace}_Invoice_{mm}-{dd}-{yy}",
    "weekly_file_name": "{name_nospace}_Weekly_Report_{mm}-{dd}-{yy}",
    "output_folder": "",              # blank = the app's own "output" folder
    "save_pdf_too": "0",
    "running_start": "",              # set while the timer is running
    "running_category": "",           # optional pre-fill for the stop popup
    "running_note": "",
}

DEFAULT_CATEGORIES = [
    # (name, line it rolls up to on the invoice)
    ("Onboarding/Training", "Onboarding/Training"),
    ("Meeting", "Meeting"),
    ("Business Research", "Business Research"),
    ("Data Verification", "Data Verification"),
    ("Data Entry/Maintenance", "Data Entry/Maintenance"),
    ("AI/Automation", "AI/Automation"),
    ("Administrative", "Other, Admin, Etc."),
    ("Other", "Other, Admin, Etc."),
]


def connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    _init(con)
    return con


def _init(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT NOT NULL,      -- YYYY-MM-DD
            start       TEXT NOT NULL,      -- HH:MM (24h)
            end         TEXT NOT NULL,      -- HH:MM (24h)
            minutes     INTEGER NOT NULL,
            category    TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            rate        REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_entries_date ON entries(date);
        CREATE TABLE IF NOT EXISTS categories (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT NOT NULL UNIQUE,
            invoice_line TEXT NOT NULL DEFAULT '',
            active       INTEGER NOT NULL DEFAULT 1,
            sort         INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            number        TEXT NOT NULL,
            invoice_date  TEXT NOT NULL,
            period_start  TEXT NOT NULL,
            period_end    TEXT NOT NULL,
            total_hours   REAL NOT NULL,
            total_amount  REAL NOT NULL,
            file_path     TEXT NOT NULL,
            created_at    TEXT NOT NULL
        );
        """
    )
    for k, v in DEFAULT_SETTINGS.items():
        con.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
    if con.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        for i, (name, line) in enumerate(DEFAULT_CATEGORIES):
            con.execute(
                "INSERT INTO categories(name, invoice_line, active, sort) VALUES (?,?,1,?)",
                (name, line, i),
            )
    con.commit()


# ---------------------------------------------------------------- settings
def get_settings(con):
    return {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM settings")}


def set_settings(con, values):
    for k, v in values.items():
        con.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, str(v)),
        )
    con.commit()


def get_rate(con):
    try:
        return float(get_settings(con).get("hourly_rate") or 0)
    except ValueError:
        return 0.0


# -------------------------------------------------------------- categories
def get_categories(con, active_only=False):
    sql = "SELECT * FROM categories"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY sort, id"
    return [dict(r) for r in con.execute(sql)]


def save_categories(con, cats):
    """Replace the category list. cats: list of dicts with name, invoice_line, active.

    Renaming a category also renames it on past entries (matched by id).
    """
    existing = {c["id"]: c for c in get_categories(con)}
    keep_ids = set()
    for i, c in enumerate(cats):
        cid = c.get("id")
        line = (c.get("invoice_line") or "").strip() or c["name"]
        if cid in existing:
            old = existing[cid]["name"]
            con.execute(
                "UPDATE categories SET name=?, invoice_line=?, active=?, sort=? WHERE id=?",
                (c["name"], line, int(c.get("active", 1)), i, cid),
            )
            if old != c["name"]:
                con.execute("UPDATE entries SET category=? WHERE category=?", (c["name"], old))
            keep_ids.add(cid)
        else:
            cur = con.execute(
                "INSERT INTO categories(name, invoice_line, active, sort) VALUES (?,?,?,?)",
                (c["name"], line, int(c.get("active", 1)), i),
            )
            keep_ids.add(cur.lastrowid)
    for cid in existing:
        if cid not in keep_ids:
            con.execute("DELETE FROM categories WHERE id=?", (cid,))
    con.commit()


# ----------------------------------------------------------------- entries
def minutes_between(start_hhmm, end_hhmm):
    sh, sm = map(int, start_hhmm.split(":"))
    eh, em = map(int, end_hhmm.split(":"))
    m = (eh * 60 + em) - (sh * 60 + sm)
    if m < 0:  # crossed midnight
        m += 24 * 60
    return m


def add_entry(con, d, start, end, category, description, rate=None, minutes=None):
    if rate is None:
        rate = get_rate(con)
    if minutes is None:
        minutes = minutes_between(start, end)
    cur = con.execute(
        "INSERT INTO entries(date, start, end, minutes, category, description, rate) "
        "VALUES (?,?,?,?,?,?,?)",
        (_d(d), start, end, int(minutes), category, description.strip(), float(rate)),
    )
    con.commit()
    return cur.lastrowid


def update_entry(con, entry_id, d, start, end, category, description, rate):
    con.execute(
        "UPDATE entries SET date=?, start=?, end=?, minutes=?, category=?, description=?, rate=? "
        "WHERE id=?",
        (_d(d), start, end, minutes_between(start, end), category, description.strip(),
         float(rate), entry_id),
    )
    con.commit()


def delete_entry(con, entry_id):
    con.execute("DELETE FROM entries WHERE id=?", (entry_id,))
    con.commit()


def get_entry(con, entry_id):
    r = con.execute("SELECT * FROM entries WHERE id=?", (entry_id,)).fetchone()
    return dict(r) if r else None


def get_entries(con, start=None, end=None):
    sql, args = "SELECT * FROM entries WHERE 1=1", []
    if start:
        sql += " AND date >= ?"
        args.append(_d(start))
    if end:
        sql += " AND date <= ?"
        args.append(_d(end))
    sql += " ORDER BY date, start, id"
    return [dict(r) for r in con.execute(sql, args)]


def entry_exists(con, d, start, end, description):
    return con.execute(
        "SELECT 1 FROM entries WHERE date=? AND start=? AND end=? AND description=?",
        (_d(d), start, end, description.strip()),
    ).fetchone() is not None


def record_invoice(con, number, invoice_date, p_start, p_end, hours, amount, path):
    con.execute(
        "INSERT INTO invoices(number, invoice_date, period_start, period_end, total_hours, "
        "total_amount, file_path, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (number, _d(invoice_date), _d(p_start), _d(p_end), hours, amount, path,
         datetime.now().isoformat(timespec="seconds")),
    )
    con.commit()


def _d(d):
    return d.isoformat() if isinstance(d, (date, datetime)) else str(d)


def to_json(obj):
    return json.dumps(obj, indent=2, default=str)
