"""
main.py - Command-line interface for the IT Support Ticket Tracker.

Run it with:
    python main.py            interactive menu (uses tickets.db)
    python main.py --demo     builds a fresh sample database and shows every
                              SQL feature automatically (good for a walkthrough)

All database work lives in database.py; this file only asks the user for
input, calls those functions and prints the results.
"""

import os
import sqlite3
import sys

import database as db

DEMO_DB_FILE = "demo_tickets.db"


# ----------------------------------------------------------------------------
# Input / output helpers
# ----------------------------------------------------------------------------
def ask_text(prompt, required=True):
    """Prompt until the user types something (or allow an empty answer)."""
    while True:
        value = input(prompt).strip()
        if value or not required:
            return value
        print("  This field cannot be empty.")


def ask_int(prompt):
    """Prompt until the user types a whole number and return it."""
    while True:
        try:
            return int(input(prompt).strip())
        except ValueError:
            print("  Please enter a whole number.")


def ask_float(prompt):
    """Prompt until the user types a positive number and return it."""
    while True:
        try:
            value = float(input(prompt).strip())
            if value > 0:
                return value
            print("  The number must be greater than zero.")
        except ValueError:
            print("  Please enter a number, for example 1.5")


def ask_choice(prompt, options, allow_blank=False):
    """Prompt until the answer is one of the options (blank allowed if asked)."""
    while True:
        value = input(f"{prompt} ({'/'.join(options)}): ").strip().lower()
        if value in options or (allow_blank and value == ""):
            return value
        print("  Please choose one of the listed options.")


def print_table(rows, columns):
    """Print a list of sqlite3.Row objects as a simple aligned text table.

    columns is a list of (heading, row_key) pairs that sets the column order.
    """
    if not rows:
        print("  (no rows found)")
        return
    table = [[str(row[key]) if row[key] is not None else "-" for _, key in columns]
             for row in rows]
    widths = [max(len(head), *(len(r[i]) for r in table))
              for i, (head, _) in enumerate(columns)]
    line = "  " + "  ".join(head.ljust(widths[i]) for i, (head, _) in enumerate(columns))
    print(line)
    print("  " + "  ".join("-" * w for w in widths))
    for r in table:
        print("  " + "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(r)))


TICKET_COLUMNS = [("ID", "id"), ("Title", "title"), ("Priority", "priority"),
                  ("Status", "status"), ("Created", "created_at"),
                  ("Hours", "hours_spent"), ("Device", "model"),
                  ("Customer", "customer")]


# ----------------------------------------------------------------------------
# Menu actions (each one collects input, then calls the SQL layer)
# ----------------------------------------------------------------------------
def menu_add_customer(conn):
    """Ask for customer details and insert them into the customers table."""
    name = ask_text("Customer name: ")
    company = ask_text("Company (optional): ", required=False)
    email = ask_text("E-mail: ")
    new_id = db.add_customer(conn, name, company, email)
    print(f"  Customer added with id {new_id}.")


def menu_add_device(conn):
    """Show customers, then insert a device that belongs to the chosen one."""
    print_table(db.list_customers(conn), [("ID", "id"), ("Name", "name"),
                                          ("Company", "company")])
    customer_id = ask_int("Customer id: ")
    model = ask_text("Device model: ")
    os_name = ask_text("Operating system: ")
    serial = ask_text("Serial number: ")
    new_id = db.add_device(conn, customer_id, model, os_name, serial)
    print(f"  Device added with id {new_id}.")


def menu_add_ticket(conn):
    """Show devices, then insert a new support ticket for the chosen device."""
    print_table(db.list_devices(conn), [("ID", "id"), ("Model", "model"),
                                        ("OS", "os"), ("Owner", "owner")])
    device_id = ask_int("Device id: ")
    title = ask_text("Ticket title: ")
    description = ask_text("Description (optional): ", required=False)
    priority = ask_choice("Priority", db.PRIORITIES)
    new_id = db.add_ticket(conn, device_id, title, description, priority)
    print(f"  Ticket #{new_id} created.")


def menu_list_tickets(conn):
    """Ask for optional filters (blank skips one) and print matching tickets."""
    print("Leave a filter blank to skip it.")
    status = ask_choice("Status", db.STATUSES, allow_blank=True)
    priority = ask_choice("Priority", db.PRIORITIES, allow_blank=True)
    customer = ask_text("Customer name contains: ", required=False)
    start = ask_text("Created on/after (YYYY-MM-DD): ", required=False)
    end = ask_text("Created on/before (YYYY-MM-DD): ", required=False)
    rows = db.find_tickets(conn, status or None, priority or None,
                           customer or None, start or None, end or None)
    print_table(rows, TICKET_COLUMNS)
    print(f"  {len(rows)} ticket(s) found.")


def menu_update_status(conn):
    """Change the status of one ticket."""
    ticket_id = ask_int("Ticket id: ")
    status = ask_choice("New status", db.STATUSES)
    changed = db.update_ticket_status(conn, ticket_id, status)
    print("  Ticket updated." if changed else "  No ticket with that id.")


def menu_log_hours(conn):
    """Add worked hours to one ticket."""
    ticket_id = ask_int("Ticket id: ")
    hours = ask_float("Hours worked: ")
    changed = db.log_hours(conn, ticket_id, hours)
    print("  Hours logged." if changed else "  No ticket with that id.")


def menu_delete_ticket(conn):
    """Delete one ticket after the user confirms."""
    ticket_id = ask_int("Ticket id to delete: ")
    if ask_choice("Are you sure?", ("yes", "no")) == "yes":
        removed = db.delete_ticket(conn, ticket_id)
        print("  Ticket deleted." if removed else "  No ticket with that id.")


def menu_delete_customer(conn):
    """Delete a customer (and their devices and tickets) after confirmation."""
    customer_id = ask_int("Customer id to delete: ")
    print("  Warning: this also deletes that customer's devices and tickets.")
    if ask_choice("Are you sure?", ("yes", "no")) == "yes":
        removed = db.delete_customer(conn, customer_id)
        print("  Customer deleted." if removed else "  No customer with that id.")


def show_reports(conn):
    """Print the aggregate reports (COUNT, SUM, AVG, MAX)."""
    print("\nTickets by status:")
    print_table(db.summary_by_status(conn),
                [("Status", "status"), ("Tickets", "tickets"),
                 ("Total hours", "total_hours"), ("Avg hours", "avg_hours")])
    print("\nWork by customer:")
    print_table(db.summary_by_customer(conn),
                [("Customer", "name"), ("Tickets", "tickets"),
                 ("Total hours", "total_hours"), ("Longest ticket", "longest_ticket")])
    avg = db.average_resolution_hours(conn)
    shown = f"{avg} hours" if avg is not None else "n/a (no resolved tickets yet)"
    print(f"\nAverage time to resolve a ticket: {shown}")


# ----------------------------------------------------------------------------
# Sample data and automatic demo
# ----------------------------------------------------------------------------
def load_sample_data(conn):
    """Fill an empty database with sample customers, devices and tickets.

    Dates are fixed (instead of 'now') so the date-range query in the demo
    always returns the same, easy-to-explain results.
    """
    ana = db.add_customer(conn, "Ana Souza", "Blue Wave School", "ana@bluewave.example")
    bruno = db.add_customer(conn, "Bruno Lima", "Lima Dental", "bruno@limadental.example")
    carla = db.add_customer(conn, "Carla Mendes", "Mendes Design", "carla@mendes.example")
    db.add_customer(conn, "Diego Alves", "", "diego@alves.example")  # no devices yet

    ipad1 = db.add_device(conn, ana, "iPad 10th gen", "iPadOS 18", "DMPA1001")
    mac1 = db.add_device(conn, ana, "MacBook Air M2", "macOS 15", "C02AA2001")
    mac2 = db.add_device(conn, bruno, "MacBook Pro 14", "macOS 15", "C02BB3002")
    ipad2 = db.add_device(conn, carla, "iPad Pro 11", "iPadOS 18", "DMPC4003")

    t1 = db.add_ticket(conn, ipad1, "Cannot install school apps", "App install fails.",
                       "high", "2026-10-05 09:15:00")
    t2 = db.add_ticket(conn, mac1, "Wi-Fi drops every hour", "Needs profile review.",
                       "medium", "2026-10-12 14:30:00")
    t3 = db.add_ticket(conn, mac2, "Password reset request", "Locked out of account.",
                       "low", "2026-10-20 08:00:00")
    t4 = db.add_ticket(conn, ipad2, "Screen will not rotate", "Rotation lock stuck.",
                       "low", "2026-11-03 16:45:00")
    t5 = db.add_ticket(conn, mac2, "Printer not found on network", "Needs driver.",
                       "medium", "2026-11-10 10:20:00")
    t6 = db.add_ticket(conn, ipad1, "Battery drains quickly", "Check background apps.",
                       "high", "2026-11-18 11:05:00")

    db.log_hours(conn, t1, 2.5)
    db.log_hours(conn, t2, 1.0)
    db.log_hours(conn, t3, 0.5)
    db.log_hours(conn, t4, 0.75)
    db.log_hours(conn, t5, 1.5)
    db.update_ticket_status(conn, t1, "resolved", "2026-10-05 17:15:00")
    db.update_ticket_status(conn, t3, "resolved", "2026-10-20 08:40:00")
    db.update_ticket_status(conn, t4, "resolved", "2026-11-04 09:00:00")
    db.update_ticket_status(conn, t5, "in_progress")
    return t6  # an open ticket the demo can modify and delete


def run_demo():
    """Create a fresh database and walk through every SQL operation in order."""
    if os.path.exists(DEMO_DB_FILE):
        os.remove(DEMO_DB_FILE)
    conn = db.connect(DEMO_DB_FILE)
    db.create_tables(conn)
    print(f"Created database file '{DEMO_DB_FILE}' with 3 related tables.\n")

    open_ticket = load_sample_data(conn)
    print("1) INSERT + JOIN: all tickets with their device and customer")
    print_table(db.find_tickets(conn), TICKET_COLUMNS)

    print("\n2) UPDATE: move the open ticket to 'in_progress' and log 2 hours")
    db.update_ticket_status(conn, open_ticket, "in_progress")
    db.log_hours(conn, open_ticket, 2)
    print_table(db.find_tickets(conn, status="in_progress"), TICKET_COLUMNS)

    print("\n3) FILTER BY DATE RANGE: tickets created 2026-10-01 to 2026-10-31")
    print_table(db.find_tickets(conn, start_date="2026-10-01", end_date="2026-10-31"),
                TICKET_COLUMNS)

    print("\n4) AGGREGATES (COUNT, SUM, AVG, MAX)")
    show_reports(conn)

    print("\n5) DELETE: remove the ticket about the screen rotation")
    removed = db.delete_ticket(conn, 4)
    print(f"  Rows deleted: {removed}")
    print_table(db.find_tickets(conn, customer="Carla"), TICKET_COLUMNS)

    print("\n6) DELETE CASCADE: remove customer Bruno Lima (device and tickets go too)")
    db.delete_customer(conn, 2)
    print_table(db.find_tickets(conn), TICKET_COLUMNS)
    conn.close()
    print(f"\nDemo finished. Open '{DEMO_DB_FILE}' with any SQLite viewer to inspect it.")


# ----------------------------------------------------------------------------
# Main menu
# ----------------------------------------------------------------------------
MENU = """
===== IT Support Ticket Tracker =====
 1. Add customer
 2. Add device
 3. Add ticket
 4. List / search tickets
 5. Update ticket status
 6. Log hours on a ticket
 7. Delete ticket
 8. Delete customer
 9. Reports
 0. Exit
"""

ACTIONS = {
    "1": menu_add_customer, "2": menu_add_device, "3": menu_add_ticket,
    "4": menu_list_tickets, "5": menu_update_status, "6": menu_log_hours,
    "7": menu_delete_ticket, "8": menu_delete_customer, "9": show_reports,
}


def main():
    """Start the program: run the demo, or open the database and loop the menu."""
    if "--demo" in sys.argv:
        run_demo()
        return
    conn = db.connect()
    db.create_tables(conn)
    try:
        while True:
            print(MENU)
            choice = input("Choose an option: ").strip()
            if choice == "0":
                break
            action = ACTIONS.get(choice)
            if action is None:
                print("  Invalid option.")
                continue
            try:
                action(conn)
            except sqlite3.IntegrityError as error:
                # Duplicate e-mail/serial, or a customer/device id that does not exist.
                print(f"  Could not save that: {error}")
            except ValueError as error:
                print(f"  Invalid value: {error}")
    except (EOFError, KeyboardInterrupt):
        print()  # Ctrl+C or Ctrl+D: leave quietly instead of showing a traceback
    finally:
        conn.close()
    print("Goodbye!")


if __name__ == "__main__":
    main()
