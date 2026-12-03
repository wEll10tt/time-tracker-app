"""Date math for work weeks and billing periods, plus small parse/format helpers.

Billing periods are built from the "invoice due days" setting (e.g. 15 and 31):
a period ENDS on a due day and STARTS the day after the previous due day.
  e.g. due days 15, 31  ->  11/01 - 11/15,  11/16 - 11/30,  12/01 - 12/15 ...
  (31 means the last day of the month)
"""
import calendar
import re
from datetime import date, datetime, timedelta

from .billing import billable_hours


# ------------------------------------------------------------------ parsing
def parse_days(text):
    """'15, 31' -> [15, 31]"""
    days = []
    for part in re.split(r"[,\s;/]+", text or ""):
        if part.strip().isdigit():
            n = int(part)
            if 1 <= n <= 31:
                days.append(n)
    return days


def _clamp_day(y, m, d):
    return date(y, m, min(d, calendar.monthrange(y, m)[1]))


def _add_months(y, m, k):
    m0 = m - 1 + k
    return y + m0 // 12, m0 % 12 + 1


def due_dates_around(ref, due_days, span=3):
    """All due dates from `span` months before to `span` months after ref."""
    out = []
    for k in range(-span, span + 1):
        y, m = _add_months(ref.year, ref.month, k)
        for d in due_days:
            out.append(_clamp_day(y, m, d))
    return sorted(set(out))


def billing_period_for(ref, due_days):
    """(start, end) of the billing period that contains date ref."""
    due_days = sorted(set(due_days)) or [15, calendar.monthrange(ref.year, ref.month)[1]]
    dates = due_dates_around(ref, due_days)
    end = next(d for d in dates if d >= ref)
    prev = max(d for d in dates if d < end)
    return prev + timedelta(days=1), end


def shift_period(start, end, due_days, step):
    """Move a billing period one step earlier (-1) or later (+1)."""
    if step < 0:
        return billing_period_for(start - timedelta(days=1), due_days)
    return billing_period_for(end + timedelta(days=1), due_days)


def payment_date_for(period_end, due_days, payment_days):
    """Due day i pairs with payment day i. If the payment day number is smaller
    than the due day, payment falls in the following month (24th -> 1st)."""
    due_days = sorted(set(due_days))
    if not payment_days or len(payment_days) != len(due_days):
        return None
    pairs = dict(zip(due_days, payment_days))
    # find the due day this period end corresponds to (handles short months)
    best = min(due_days, key=lambda d: abs(_clamp_day(period_end.year, period_end.month, d) - period_end))
    pay = pairs[best]
    y, m = period_end.year, period_end.month
    if pay < best:
        y, m = _add_months(y, m, 1)
    return _clamp_day(y, m, pay)


def week_of(ref):
    """(monday, friday) of the work week containing ref."""
    monday = ref - timedelta(days=ref.weekday())
    return monday, monday + timedelta(days=4)


# --------------------------------------------------------------- dates/times
DATE_FORMATS = ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%m-%d-%Y", "%m-%d-%y")


def parse_date(text):
    text = (text or "").strip()
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(text, f).date()
        except ValueError:
            pass
    raise ValueError(f"Couldn't read the date '{text}'. Use MM/DD/YYYY.")


def fmt_date(d):
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return d.strftime("%m/%d/%Y")


def parse_time(text):
    """Accepts 13:15, 1:15 PM, 1:15pm, 115pm, 9, 9am ... returns 'HH:MM'."""
    t = (text or "").strip().lower().replace(".", "")
    m = re.fullmatch(r"(\d{1,2})(?::?(\d{2}))?\s*(am|pm|a|p)?", t)
    if not m:
        raise ValueError(f"Couldn't read the time '{text}'. Try 1:15 PM or 13:15.")
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            raise ValueError(f"Couldn't read the time '{text}'.")
        h = h % 12 + (12 if ap.startswith("p") else 0)
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        raise ValueError(f"Couldn't read the time '{text}'.")
    return f"{h:02d}:{mi:02d}"


def fmt_time(hhmm):
    h, m = map(int, hhmm.split(":"))
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def fmt_hm(minutes):
    """95 -> '1h 35m'"""
    minutes = int(round(minutes))
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m"


def hours(minutes):
    """One entry's elapsed time as decimal hours, rounded to 2 places.

    For display only. Billing never adds these up: invoice lines round the
    line's total minutes once (see billing.py).
    """
    return float(billable_hours(minutes))


def money(x):
    return f"${x:,.2f}"
