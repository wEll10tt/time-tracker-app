"""Import from the old Excel tracker, and export entries back to Excel.

Needs the openpyxl package (included with Anaconda).
"""
from datetime import date, datetime, time

from . import db
from .periods import fmt_date, fmt_time, hours


def _as_time(v):
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, time):
        return v
    return None


def import_tracker(con, path):
    """Read the 'Time Log' sheet (Date, Start, End, Hours, Category, Description, Rate).

    Skips rows already in the app. A row from today with a start time but no end
    time becomes the running timer. Returns a dict summary.
    """
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=False)
    ws = wb["Time Log"] if "Time Log" in wb.sheetnames else wb.worksheets[0]
    known = {c["name"] for c in db.get_categories(con)}
    added = skipped_dup = skipped_incomplete = 0
    new_cats, running = [], None
    default_rate = db.get_rate(con)

    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        d = row[0].date() if isinstance(row[0], datetime) else row[0]
        if not isinstance(d, date):
            continue
        st, en = _as_time(row[1]), _as_time(row[2] if len(row) > 2 else None)
        cat = (row[4] if len(row) > 4 else None) or "Other"
        desc = str((row[5] if len(row) > 5 else None) or "").strip()
        rate = row[6] if len(row) > 6 and isinstance(row[6], (int, float)) else default_rate
        if st and not en:
            if d == date.today():
                running = (datetime.combine(d, st), cat, desc)
            else:
                skipped_incomplete += 1
            continue
        if not st or not en:
            skipped_incomplete += 1
            continue
        s, e = st.strftime("%H:%M"), en.strftime("%H:%M")
        if db.entry_exists(con, d, s, e, desc):
            skipped_dup += 1
            continue
        if cat not in known:
            known.add(cat)
            new_cats.append(cat)
        db.add_entry(con, d, s, e, cat, desc, rate)
        added += 1

    if new_cats:
        cats = db.get_categories(con)
        cats += [{"name": c, "invoice_line": c, "active": 1} for c in new_cats]
        db.save_categories(con, cats)
    if running and not db.get_settings(con).get("running_start"):
        db.set_settings(con, {"running_start": running[0].isoformat(timespec="seconds"),
                              "running_category": running[1], "running_note": running[2]})
    else:
        running = None
    return {
        "added": added,
        "duplicates": skipped_dup,
        "incomplete": skipped_incomplete,
        "new_categories": new_cats,
        "running_started": running[0] if running else None,
    }


def export_entries(entries, path, summary=None):
    """Write the time log, plus a "Billing Summary" sheet when summary is given.

    The Time Log sheet lists each entry's exact elapsed time. Dollar amounts
    appear only on the Billing Summary sheet, which uses the same billing
    lines and rounding as the invoice (see billing.py), so its totals match an
    invoice for the same dates.
    """
    import openpyxl
    from openpyxl.styles import Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Time Log"
    ws.append(["Date", "Start Time", "End Time", "Elapsed (h:mm)", "Elapsed minutes",
               "≈ Hours", "Category", "Work Description", "Rate"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for e in entries:
        ws.append([fmt_date(e["date"]), fmt_time(e["start"]), fmt_time(e["end"]),
                   f"{e['minutes'] // 60}:{e['minutes'] % 60:02d}", int(e["minutes"]),
                   hours(e["minutes"]), e["category"], e["description"], e["rate"]])
    n = len(entries) + 1
    ws.append([])
    ws.append(["Total elapsed", "", "", "", f"=SUM(E2:E{n})"])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    for col, w in zip("ABCDEFGHI", (12, 11, 11, 14, 15, 9, 24, 70, 8)):
        ws.column_dimensions[col].width = w

    if summary is not None:
        bs = wb.create_sheet("Billing Summary")
        bs.append(["Line", "Elapsed (h:mm)", "Billable hours", "Rate", "Amount"])
        for c in bs[1]:
            c.font = Font(bold=True)
        for l in summary["lines"]:
            m = l["minutes"]
            bs.append([l["name"], f"{m // 60}:{m % 60:02d}", float(l["hours"]),
                       float(l["rate"]), float(l["amount"])])
        tm = summary["total_minutes"]
        bs.append(["TOTAL", f"{tm // 60}:{tm % 60:02d}", float(summary["total_hours"]), "",
                   float(summary["total_amount"])])
        bs.cell(bs.max_row, 1).font = Font(bold=True)
        bs.append([])
        bs.append(["Billable hours = each line's exact minutes / 60, rounded once to 2 decimals. "
                   "Amount = billable hours x rate, rounded to the cent. Totals = sum of lines."])
        for col, w in zip("ABCDE", (34, 14, 14, 9, 12)):
            bs.column_dimensions[col].width = w
        for row in bs.iter_rows(min_row=2, min_col=3, max_col=5):
            for c in row:
                c.number_format = "0.00"
    wb.save(path)
