"""Fill the app with fictional demo data so you can try it out.

Run from the project folder:
    python examples/load_demo_data.py

It creates data/timetracker.db (if needed), fills Settings with a made-up
person and client, and imports examples/sample_time_log.xlsx. Everything in it
is fictional. It refuses to run if the database already has time entries, so
it can't mix demo data into real records.
"""
import os
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)

from tracker import db, excel_io  # noqa: E402

DEMO_SETTINGS = {
    "my_name": "Alex Example",
    "my_address1": "123 Sample Street",
    "my_address2": "Springfield, ST 00000",
    "my_phone": "(555) 010-0100",
    "my_email": "alex@example.com",
    "payable_to": "",
    "client_name": "Example Client LLC",
    "client_location": "Anytown, USA",
    "service_description": "Consultation services",
    "hourly_rate": "40.00",
    "next_invoice_number": "1",
    "invoice_due_days": "15, 31",
    "payment_days": "20, 5",
}


def main():
    con = db.connect()
    count = con.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    if count:
        sys.exit(f"{db.DB_PATH} already has {count} entries. Demo data was NOT loaded.\n"
                 "Move that file somewhere safe first if you want a fresh demo.")
    db.set_settings(con, DEMO_SETTINGS)
    result = excel_io.import_tracker(con, os.path.join(APP_DIR, "examples", "sample_time_log.xlsx"))
    print(f"Loaded {result['added']} fictional entries into {db.DB_PATH}")
    print("Now start the app with 'Start Time Tracker.bat' (or: python TimeTracker.pyw).")


if __name__ == "__main__":
    main()
