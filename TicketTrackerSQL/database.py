"""
database.py - SQL layer for the IT Support Ticket Tracker.

Every function in this module builds an SQL statement, sends it to the SQLite
database through Python's built-in ``sqlite3`` library, and returns the result
so the rest of the program can use it. All user-supplied values are passed as
query parameters (the ``?`` placeholders) and never pasted into the SQL text,
which protects the program from SQL injection.

Tables:
    customers  - people or companies that open support tickets
    devices    - hardware that belongs to a customer (one customer, many devices)
    tickets    - support requests about one device (one device, many tickets)
"""

import sqlite3
from datetime import datetime

DB_FILE = "tickets.db"
PRIORITIES = ("low", "medium", "high")
STATUSES = ("open", "in_progress", "resolved")
DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# SQL that creates the three related tables. "IF NOT EXISTS" makes it safe to
# run every time the program starts. ON DELETE CASCADE removes child rows when
# a parent row is deleted (deleting a customer also removes their devices and
# tickets).
SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    company TEXT,
    email   TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS devices (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    model       TEXT NOT NULL,
    os          TEXT NOT NULL,
    serial      TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    description TEXT,
    priority    TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    status      TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'in_progress', 'resolved')),
    created_at  TEXT NOT NULL,
    resolved_at TEXT,
    hours_spent REAL NOT NULL DEFAULT 0 CHECK (hours_spent >= 0)
);
"""


# ----------------------------------------------------------------------------
# Connection and setup
# ----------------------------------------------------------------------------
def connect(db_path=DB_FILE):
    """Open (or create) the SQLite database file and return a connection.

    Rows are returned as sqlite3.Row objects so columns can be read by name.
    Foreign key enforcement is OFF by default in SQLite, so it is turned on here.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables(conn):
    """Create the customers, devices and tickets tables if they do not exist."""
    conn.executescript(SCHEMA)
    conn.commit()


# ----------------------------------------------------------------------------
# Small validation helpers
# ----------------------------------------------------------------------------
def _now():
    """Return the current local date and time as a 'YYYY-MM-DD HH:MM:SS' string."""
    return datetime.now().strftime(DATETIME_FORMAT)


def validate_date(text):
    """Check that text is a real date written as YYYY-MM-DD and return it.

    Raises ValueError if the text is not a valid date.
    """
    datetime.strptime(text, DATE_FORMAT)  # raises ValueError when invalid
    return text


# ----------------------------------------------------------------------------
# INSERT
# ----------------------------------------------------------------------------
def add_customer(conn, name, company, email):
    """Insert a new customer and return the new customer's id.

    Raises sqlite3.IntegrityError if the e-mail address already exists.
    """
    cur = conn.execute(
        "INSERT INTO customers (name, company, email) VALUES (?, ?, ?)",
        (name.strip(), company.strip() or None, email.strip().lower()),
    )
    conn.commit()
    return cur.lastrowid


def add_device(conn, customer_id, model, os_name, serial):
    """Insert a device that belongs to an existing customer; return its id.

    Raises sqlite3.IntegrityError if the customer does not exist or the serial
    number is already registered.
    """
    cur = conn.execute(
        "INSERT INTO devices (customer_id, model, os, serial) VALUES (?, ?, ?, ?)",
        (customer_id, model.strip(), os_name.strip(), serial.strip().upper()),
    )
    conn.commit()
    return cur.lastrowid


def add_ticket(conn, device_id, title, description, priority, created_at=None):
    """Insert a new open ticket for a device and return the new ticket id.

    created_at defaults to the current time; a value can be passed in to load
    historical data. Raises ValueError for an unknown priority and
    sqlite3.IntegrityError if the device does not exist.
    """
    if priority not in PRIORITIES:
        raise ValueError(f"Priority must be one of: {', '.join(PRIORITIES)}")
    cur = conn.execute(
        """INSERT INTO tickets (device_id, title, description, priority, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (device_id, title.strip(), description.strip(), priority,
         created_at or _now()),
    )
    conn.commit()
    return cur.lastrowid


# ----------------------------------------------------------------------------
# UPDATE
# ----------------------------------------------------------------------------
def update_ticket_status(conn, ticket_id, status, when=None):
    """Change a ticket's status and return how many rows were changed (0 or 1).

    Moving a ticket to 'resolved' stamps resolved_at with the current time (or
    the optional ``when`` value); any other status clears resolved_at.
    """
    if status not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(STATUSES)}")
    resolved_at = (when or _now()) if status == "resolved" else None
    cur = conn.execute(
        "UPDATE tickets SET status = ?, resolved_at = ? WHERE id = ?",
        (status, resolved_at, ticket_id),
    )
    conn.commit()
    return cur.rowcount


def log_hours(conn, ticket_id, hours):
    """Add worked hours to a ticket's running total; return rows changed.

    Raises ValueError if hours is not a positive number.
    """
    if hours <= 0:
        raise ValueError("Hours must be greater than zero.")
    cur = conn.execute(
        "UPDATE tickets SET hours_spent = hours_spent + ? WHERE id = ?",
        (hours, ticket_id),
    )
    conn.commit()
    return cur.rowcount


# ----------------------------------------------------------------------------
# DELETE
# ----------------------------------------------------------------------------
def delete_ticket(conn, ticket_id):
    """Delete one ticket and return how many rows were removed (0 or 1)."""
    cur = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    conn.commit()
    return cur.rowcount


def delete_customer(conn, customer_id):
    """Delete a customer and, through ON DELETE CASCADE, their devices and tickets.

    Returns how many customer rows were removed (0 or 1).
    """
    cur = conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
    conn.commit()
    return cur.rowcount


# ----------------------------------------------------------------------------
# SELECT (retrieve / query)
# ----------------------------------------------------------------------------
def list_customers(conn):
    """Return every customer ordered by name."""
    return conn.execute(
        "SELECT id, name, company, email FROM customers ORDER BY name"
    ).fetchall()


def list_devices(conn, customer_id=None):
    """Return devices joined with their owner, optionally for one customer."""
    sql = """SELECT d.id, d.model, d.os, d.serial, c.name AS owner
             FROM devices d JOIN customers c ON d.customer_id = c.id"""
    params = []
    if customer_id is not None:
        sql += " WHERE c.id = ?"
        params.append(customer_id)
    return conn.execute(sql + " ORDER BY d.id", params).fetchall()


def find_tickets(conn, status=None, priority=None, customer=None,
                 start_date=None, end_date=None):
    """Return tickets, optionally filtered; each filter left as None is skipped.

    The WHERE clause is assembled piece by piece from the filters that were
    given. This query JOINs all three tables so each row shows the ticket, the
    device it is about and the customer who owns that device. start_date and
    end_date (YYYY-MM-DD) filter on the ticket's creation date, inclusive.
    """
    sql = """SELECT t.id, t.title, t.priority, t.status, t.created_at,
                    t.hours_spent, d.model, c.name AS customer
             FROM tickets t
             JOIN devices d   ON t.device_id = d.id
             JOIN customers c ON d.customer_id = c.id"""
    clauses, params = [], []
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if priority:
        clauses.append("t.priority = ?")
        params.append(priority)
    if customer:
        clauses.append("c.name LIKE ?")
        params.append(f"%{customer}%")
    if start_date:
        clauses.append("t.created_at >= ?")
        params.append(f"{validate_date(start_date)} 00:00:00")
    if end_date:
        clauses.append("t.created_at <= ?")
        params.append(f"{validate_date(end_date)} 23:59:59")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY t.created_at DESC, t.id DESC"
    return conn.execute(sql, params).fetchall()


# ----------------------------------------------------------------------------
# Aggregate reports (COUNT, SUM, AVG, MAX)
# ----------------------------------------------------------------------------
def summary_by_status(conn):
    """Return ticket count, total hours and average hours for each status."""
    return conn.execute(
        """SELECT status,
                  COUNT(*)                       AS tickets,
                  ROUND(SUM(hours_spent), 1)     AS total_hours,
                  ROUND(AVG(hours_spent), 2)     AS avg_hours
           FROM tickets
           GROUP BY status
           ORDER BY tickets DESC"""
    ).fetchall()


def summary_by_customer(conn):
    """Return per-customer ticket count, total hours and longest ticket.

    A LEFT JOIN keeps customers that have no tickets (their totals show as 0).
    """
    return conn.execute(
        """SELECT c.name,
                  COUNT(t.id)                          AS tickets,
                  COALESCE(SUM(t.hours_spent), 0)      AS total_hours,
                  COALESCE(MAX(t.hours_spent), 0)      AS longest_ticket
           FROM customers c
           LEFT JOIN devices d ON d.customer_id = c.id
           LEFT JOIN tickets t ON t.device_id = d.id
           GROUP BY c.id
           ORDER BY total_hours DESC, c.name"""
    ).fetchall()


def average_resolution_hours(conn):
    """Return the average hours between creation and resolution of resolved tickets.

    Uses SQLite's julianday() to subtract two date-time values. Returns None
    when there are no resolved tickets yet.
    """
    row = conn.execute(
        """SELECT ROUND(AVG((julianday(resolved_at) - julianday(created_at)) * 24), 1)
                  AS hours
           FROM tickets WHERE status = 'resolved' AND resolved_at IS NOT NULL"""
    ).fetchone()
    return row["hours"]
