# Overview

As a software engineer I want to be confident working with relational databases, because almost every real application stores its data in one. **IT Support Ticket Tracker** is a command-line program written in Python that stores customers, their devices, and the support tickets opened for those devices in a SQLite relational database. The program builds every SQL statement itself, sends it to the database, receives the rows that come back, and uses them to print reports.

What the program can do:

- **Insert** customers, devices and tickets.
- **Modify** a ticket's status (resolving a ticket stamps the resolution time) and log hours worked on it.
- **Delete** a ticket, or delete a customer together with all of their devices and tickets.
- **Retrieve** tickets with a three-table `JOIN`, filtered by status, priority, customer name, or a creation-date range.
- **Summarize** the data with the aggregate functions `COUNT`, `SUM`, `AVG` and `MAX`, plus the average time it takes to resolve a ticket.

How to use it:

```bash
python main.py            # interactive menu (creates tickets.db the first time)
python main.py --demo     # builds a sample database and runs every feature automatically
python -m unittest discover -s tests -v    # run the automated tests
```

My purpose for writing this software was to practice designing a small normalized schema, enforcing data integrity with constraints and foreign keys, and writing parameterized SQL (using `?` placeholders instead of string concatenation) so the program stays safe from SQL injection.

[Software Demo Video](https://youtu.be/JJ354WM4WV8)

# Relational Database

The program uses **SQLite**, a lightweight relational database engine that stores the whole database in a single file (`tickets.db`) and needs no separate server. It is accessed from Python through the built-in `sqlite3` module.

The database has three tables connected by foreign keys (one customer has many devices, and one device has many tickets):

```
customers 1 ──< devices 1 ──< tickets
```

| Table | Columns | Notes |
|-------|---------|-------|
| `customers` | `id` (PK), `name`, `company`, `email` | `email` is `UNIQUE` |
| `devices` | `id` (PK), `customer_id` (FK), `model`, `os`, `serial` | `serial` is `UNIQUE`; deleting a customer cascades |
| `tickets` | `id` (PK), `device_id` (FK), `title`, `description`, `priority`, `status`, `created_at`, `resolved_at`, `hours_spent` | `CHECK` constraints limit `priority` to low/medium/high and `status` to open/in_progress/resolved; `hours_spent` cannot be negative |

Dates and times are stored as `YYYY-MM-DD HH:MM:SS` text, which sorts correctly and lets the program filter by date range and calculate resolution times with SQLite's `julianday()` function.

# Development Environment

- Python 3.10 or newer (tested with Python 3.12); no third-party packages are required.
- SQLite through Python's standard `sqlite3` library.
- Visual Studio Code as the editor, with the terminal used to run the program.
- Python's built-in `unittest` module for the automated tests (11 tests).
- Git and GitHub for version control and publishing.

Project files:

- `database.py` - every SQL statement (schema, insert, update, delete, select, aggregates).
- `main.py` - the menu, the input validation, the printed reports, and the `--demo` mode.
- `tests/test_database.py` - unit tests that run against a temporary in-memory database.

# Useful Websites

- [Python sqlite3 module documentation](https://docs.python.org/3/library/sqlite3.html)
- [SQLite documentation](https://www.sqlite.org/docs.html)
- [SQLite foreign key support](https://www.sqlite.org/foreignkeys.html)
- [SQLite aggregate functions](https://www.sqlite.org/lang_aggfunc.html)
- [SQLite date and time functions](https://www.sqlite.org/lang_datefunc.html)
- [Python unittest documentation](https://docs.python.org/3/library/unittest.html)

# Future Work

- Add a `technicians` table so tickets can be assigned to a person and workload can be reported per technician.
- Add a ticket comment history table (one ticket, many comments) with another join.
- Let the user edit customer and device details, not only tickets.
- Export reports to a CSV file.
- Add a simple graphical or web interface on top of `database.py`.
