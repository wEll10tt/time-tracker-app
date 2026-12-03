"""Billing math: the ONE place where hours and dollars are calculated.

Every screen, report, invoice and export gets its numbers from here, so they
always agree. Nothing in this module reads or changes the database.

The rules (also written up in the README under "How rounding works"):

1. Each time entry keeps its exact elapsed minutes and the hourly rate it was
   logged at. Those records are never rounded or changed.
2. Entries are grouped into billing lines. A line is one name (the category,
   or the category's "invoice line") at ONE hourly rate. If the same name was
   worked at two different rates in a period, it becomes two lines, labelled
   with the rate, e.g. "Meeting ($25.00/hr)".
3. A line's billable hours = the line's total exact minutes / 60, rounded once
   to 2 decimals (half up).
4. A line's amount = billable hours x that line's rate, rounded to the cent
   (half up). So every line checks out: hours shown x rate = amount shown.
5. Totals are the sums of the lines: total billable hours = sum of line
   hours, total amount = sum of line amounts.

Elapsed time (the real, unrounded duration) is reported separately as
total_minutes / elapsed_hours, and is labelled "elapsed" on screen.

All numbers are Decimal, so there are no floating-point surprises.
"""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
SIXTY = Decimal(60)


def exact_hours(minutes):
    """Elapsed hours with no rounding (e.g. 499 min -> 8.31666...)."""
    return Decimal(int(minutes)) / SIXTY


def billable_hours(minutes):
    """Hours rounded to 2 decimals, half up (499 min -> 8.32)."""
    return exact_hours(minutes).quantize(CENT, ROUND_HALF_UP)


def to_rate(rate):
    """Hourly rate as Decimal dollars and cents (40.0 -> 40.00)."""
    return Decimal(str(rate)).quantize(CENT, ROUND_HALF_UP)


def line_amount(hours, rate):
    """Billable hours x rate, rounded to the cent (half up)."""
    return (Decimal(hours) * to_rate(rate)).quantize(CENT, ROUND_HALF_UP)


def summarize(entries, line_name=None, order=None):
    """Group entries into billing lines and total them.

    entries:   dicts with at least "minutes", "rate" and "category".
    line_name: function entry -> line name. Default: the entry's category.
    order:     optional {category: position} so lines follow the Settings order.

    Returns a dict:
      lines          list of {name, base_name, rate, minutes, elapsed_hours,
                     hours, amount, entries}
      total_minutes  exact elapsed minutes (int)
      elapsed_hours  exact elapsed hours (Decimal, unrounded)
      total_hours    billable hours = sum of line hours
      total_amount   sum of line amounts
      rates          sorted list of distinct rates used
    """
    line_name = line_name or (lambda e: e["category"])
    order = order or {}

    groups = {}
    first_seen = {}
    for i, e in enumerate(entries):
        name = line_name(e)
        rate = to_rate(e["rate"])
        rank = order.get(e["category"], 10_000 + i)
        first_seen[name] = min(first_seen.get(name, rank), rank)
        g = groups.setdefault((name, rate), {"base_name": name, "rate": rate,
                                             "minutes": 0, "entries": []})
        g["minutes"] += int(e["minutes"])
        g["entries"].append(e)

    rates_per_name = {}
    for name, rate in groups:
        rates_per_name.setdefault(name, set()).add(rate)

    lines = []
    for (name, rate), g in sorted(groups.items(),
                                  key=lambda kv: (first_seen[kv[0][0]], kv[0][0], kv[0][1])):
        hours = billable_hours(g["minutes"])
        label = name if len(rates_per_name[name]) == 1 else f"{name} (${rate:,.2f}/hr)"
        lines.append({
            "name": label,
            "base_name": name,
            "rate": rate,
            "minutes": g["minutes"],
            "elapsed_hours": exact_hours(g["minutes"]),
            "hours": hours,
            "amount": line_amount(hours, rate),
            "entries": g["entries"],
        })

    total_minutes = sum(l["minutes"] for l in lines)
    return {
        "lines": lines,
        "total_minutes": total_minutes,
        "elapsed_hours": exact_hours(total_minutes),
        "total_hours": sum((l["hours"] for l in lines), Decimal("0.00")),
        "total_amount": sum((l["amount"] for l in lines), Decimal("0.00")),
        "rates": sorted({l["rate"] for l in lines}),
    }
