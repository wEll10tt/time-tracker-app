"""Builds the numbers for invoices and weekly reports and writes the Word files."""
import os
from datetime import date

from . import billing, db
from .docx_fill import fill_docx
from .periods import fmt_date, fmt_hm, fmt_time, hours

TEMPLATE_DIR = os.path.join(db.APP_DIR, "templates")
INVOICE_TEMPLATE = os.path.join(TEMPLATE_DIR, "invoice_template.docx")
WEEKLY_TEMPLATE = os.path.join(TEMPLATE_DIR, "weekly_report_template.docx")


def num(x):
    return f"{x:,.2f}"


def output_dir(settings, sub):
    base = settings.get("output_folder") or os.path.join(db.APP_DIR, "output")
    path = os.path.join(base, sub)
    os.makedirs(path, exist_ok=True)
    return path


def _file_name(pattern, settings, d):
    name = settings.get("my_name", "") or "Invoice"
    try:
        return pattern.format(
            name=name, name_nospace=name.replace(" ", ""),
            mm=f"{d.month:02d}", dd=f"{d.day:02d}", yy=f"{d.year % 100:02d}", yyyy=d.year,
        )
    except (KeyError, IndexError, ValueError):
        return f"{name.replace(' ', '')}_{d.isoformat()}"


def _unique(path):
    root, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(path):
        path = f"{root} ({i}){ext}"
        i += 1
    return path


def _rate_label(rates, default_rate):
    """"40.00" when one rate was used, "varies" when several, the default rate when none."""
    if len(rates) == 1:
        return num(rates[0])
    return "varies" if rates else num(billing.to_rate(default_rate))


# ----------------------------------------------------------------- summaries
def summarize(con, start, end, group_by_invoice_line=False):
    """Billing lines and totals for a date range (all math lives in billing.py).

    group_by_invoice_line=True groups categories by their "invoice line"
    setting, the way the invoice does. False groups by category, the way the
    weekly report does.
    """
    entries = db.get_entries(con, start, end)
    cats = db.get_categories(con)
    order = {c["name"]: i for i, c in enumerate(cats)}
    if group_by_invoice_line:
        line_of = {c["name"]: (c["invoice_line"] or c["name"]) for c in cats}
        line_name = lambda e: line_of.get(e["category"], e["category"])  # noqa: E731
    else:
        line_name = None
    summ = billing.summarize(entries, line_name, order)
    for l in summ["lines"]:
        l["rate_text"] = num(l["rate"])
    summ["entries"] = entries
    summ["rate"] = _rate_label(summ["rates"], db.get_rate(con))
    return summ


def billable_totals(con, start=None, end=None):
    """Totals computed exactly the way the invoice computes them.

    Used by the Timer tab's summary boxes and the Entries tab footer, so they
    always match what an invoice for the same dates would say.
    """
    return summarize(con, start, end, group_by_invoice_line=True)


# ------------------------------------------------------------------- invoice
def invoice_number(settings):
    n = settings.get("next_invoice_number", "1").strip() or "1"
    try:
        digits = int(settings.get("invoice_number_digits") or 0)
    except ValueError:
        digits = 0
    return n.zfill(digits) if n.isdigit() else n


def generate_invoice(con, start, end, invoice_date, number, open_after=True, pdf=False):
    s = db.get_settings(con)
    summ = summarize(con, start, end, group_by_invoice_line=True)
    if not summ["lines"]:
        raise ValueError("There are no hours in this billing period.")
    values = {
        "my_name": s.get("my_name", ""),
        "my_address1": s.get("my_address1", ""),
        "my_address2": s.get("my_address2", ""),
        "my_phone": s.get("my_phone", ""),
        "my_email": s.get("my_email", ""),
        "payable_to": s.get("payable_to") or s.get("my_name", ""),
        "client_name": s.get("client_name", ""),
        "client_location": s.get("client_location", ""),
        "service_description": s.get("service_description", ""),
        "invoice_number": number,
        "invoice_date": fmt_date(invoice_date),
        "period_start": fmt_date(start),
        "period_end": fmt_date(end),
        "rate": summ["rate"],
        "total_hours": num(summ["total_hours"]),
        "total_amount": num(summ["total_amount"]),
    }
    rows = {"line_desc": [
        {"line_desc": l["name"], "line_hours": num(l["hours"]), "line_rate": l["rate_text"],
         "line_amount": num(l["amount"])} for l in summ["lines"]]}
    folder = output_dir(s, "Invoices")
    path = _unique(os.path.join(folder, _file_name(s.get("invoice_file_name", ""), s, invoice_date) + ".docx"))
    fill_docx(INVOICE_TEMPLATE, path, values, rows)

    db.record_invoice(con, number, invoice_date, start, end,
                      float(summ["total_hours"]), float(summ["total_amount"]), path)
    if number.isdigit():  # bump the counter for next time
        db.set_settings(con, {"next_invoice_number": str(int(number) + 1)})
    pdf_path = to_pdf(path) if pdf else None
    if open_after:
        open_file(pdf_path or path)
    return path, pdf_path, summ


# -------------------------------------------------------------- weekly report
def generate_weekly(con, monday, friday, notes="", open_after=True, pdf=False):
    s = db.get_settings(con)
    summ = summarize(con, monday, friday)
    if not summ["entries"]:
        raise ValueError("There are no hours logged for this week.")
    values = {
        "my_name": s.get("my_name", ""),
        "client_name": s.get("client_name", ""),
        "week_start": fmt_date(monday),
        "week_end": fmt_date(friday),
        "total_hm": fmt_hm(summ["total_minutes"]),
        "total_hours": num(summ["total_hours"]),
        "total_amount": num(summ["total_amount"]),
        "rate_text": f"${summ['rate']}/hr" if summ["rate"] != "varies" else "your rates",
        "notes": notes,
    }
    rows = {
        "cat_name": [{"cat_name": l["name"], "cat_hm": fmt_hm(l["minutes"]),
                      "cat_hours": num(l["hours"]), "cat_amount": num(l["amount"])}
                     for l in summ["lines"]],
        "e_date": [{"e_day": date.fromisoformat(e["date"]).strftime("%a"),
                    "e_date": date.fromisoformat(e["date"]).strftime("%m/%d"),
                    "e_time": f"{fmt_time(e['start'])} – {fmt_time(e['end'])}",
                    "e_hours": num(hours(e["minutes"])), "e_category": e["category"],
                    "e_desc": e["description"]} for e in summ["entries"]],
    }
    folder = output_dir(s, "Weekly Reports")
    path = _unique(os.path.join(folder, _file_name(s.get("weekly_file_name", ""), s, friday) + ".docx"))
    fill_docx(WEEKLY_TEMPLATE, path, values, rows)
    pdf_path = to_pdf(path) if pdf else None
    if open_after:
        open_file(pdf_path or path)
    return path, pdf_path, summ


# --------------------------------------------------------------------- utils
def to_pdf(docx_path):
    """Save a PDF copy using Microsoft Word (Windows only). Returns None if unavailable."""
    try:
        import win32com.client  # part of pywin32, included with Anaconda
    except ImportError:
        return None
    pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
    word = win32com.client.DispatchEx("Word.Application")
    try:
        doc = word.Documents.Open(os.path.abspath(docx_path), ReadOnly=True)
        doc.SaveAs(os.path.abspath(pdf_path), FileFormat=17)  # 17 = PDF
        doc.Close(False)
    finally:
        word.Quit()
    return pdf_path


def open_file(path):
    try:
        os.startfile(path)  # Windows
    except AttributeError:
        import subprocess
        import sys
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
