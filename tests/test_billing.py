"""Regression tests for billing math.

Run them by double-clicking "Run Tests.bat", or from this folder with:
    python -m unittest discover -s tests -v

The tests use a temporary database. They never open or change
data/timetracker.db.
"""
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)

from tracker import billing, db, excel_io, reports  # noqa: E402
from tracker import periods as P  # noqa: E402

D = Decimal
DUE_DAYS = [15, 31]


_OPEN = []


def make_db():
    """A fresh in-memory database with the default categories and settings."""
    con = sqlite3.connect(":memory:")
    _OPEN.append(con)
    con.row_factory = sqlite3.Row
    db._init(con)
    return con


def add(con, d, start, minutes, category, rate=40.0, desc="work"):
    """Add an entry lasting `minutes`, starting at `start` (HH:MM)."""
    h, m = map(int, start.split(":"))
    end_min = (h * 60 + m + minutes) % (24 * 60)
    end = f"{end_min // 60:02d}:{end_min % 60:02d}"
    return db.add_entry(con, d, start, end, category, desc, rate)


def snapshot(con):
    return [tuple(r) for r in con.execute("SELECT * FROM entries ORDER BY id")]


def check_line_math(test, summ):
    """Every line reconciles, and the totals are the sums of the lines."""
    for l in summ["lines"]:
        test.assertEqual(l["hours"], billing.billable_hours(l["minutes"]))
        test.assertEqual(l["amount"], (l["hours"] * l["rate"]).quantize(D("0.01"), ROUND_HALF_UP))
        test.assertEqual(l["minutes"], sum(e["minutes"] for e in l["entries"]))
        test.assertEqual(len({billing.to_rate(e["rate"]) for e in l["entries"]}), 1,
                         "a line must never mix hourly rates")
    test.assertEqual(summ["total_hours"], sum(l["hours"] for l in summ["lines"]))
    test.assertEqual(summ["total_amount"], sum(l["amount"] for l in summ["lines"]))
    test.assertEqual(summ["total_minutes"], sum(l["minutes"] for l in summ["lines"]))
    test.assertEqual(summ["elapsed_hours"], D(summ["total_minutes"]) / 60)


class BasicRounding(unittest.TestCase):
    def test_hours_round_half_up_to_two_decimals(self):
        self.assertEqual(billing.billable_hours(50), D("0.83"))   # 0.8333
        self.assertEqual(billing.billable_hours(419), D("6.98"))  # 6.9833
        self.assertEqual(billing.billable_hours(499), D("8.32"))  # 8.3167
        self.assertEqual(billing.billable_hours(245), D("4.08"))  # 4.0833
        self.assertEqual(billing.billable_hours(1), D("0.02"))    # 0.0167
        self.assertEqual(billing.billable_hours(0), D("0.00"))

    def test_amount_rounds_half_up_to_the_cent(self):
        self.assertEqual(billing.line_amount(D("0.13"), 40.5), D("5.27"))   # 5.265 (half-even would give 5.26)
        self.assertEqual(billing.line_amount(D("1.10"), 40.3), D("44.33"))  # float-safe

    def test_display_hours_use_same_rounding(self):
        for m in range(0, 2000):
            self.assertEqual(D(str(P.hours(m))), billing.billable_hours(m))


class WorkedExample(unittest.TestCase):
    """The README example: 4 entries, 6h 30m elapsed, but 6.51 billable hours."""

    def setUp(self):
        self.con = make_db()
        add(self.con, date(2026, 12, 1), "09:00", 25, "Administrative")
        add(self.con, date(2026, 12, 1), "09:30", 40, "Meeting")
        add(self.con, date(2026, 12, 1), "10:30", 95, "Data Entry/Maintenance")
        add(self.con, date(2026, 12, 2), "09:00", 230, "Data Entry/Maintenance")
        self.a, self.b = date(2026, 12, 1), date(2026, 12, 15)

    def test_invoice_numbers(self):
        s = reports.summarize(self.con, self.a, self.b, group_by_invoice_line=True)
        self.assertEqual([(l["name"], l["hours"], l["amount"]) for l in s["lines"]], [
            ("Meeting", D("0.67"), D("26.80")),
            ("Data Entry/Maintenance", D("5.42"), D("216.80")),
            ("Other, Admin, Etc.", D("0.42"), D("16.80")),
        ])
        self.assertEqual(s["total_minutes"], 390)
        self.assertEqual(s["total_hours"], D("6.51"))
        self.assertEqual(s["total_amount"], D("260.40"))
        check_line_math(self, s)

    def test_every_screen_agrees_with_the_invoice(self):
        invoice = reports.summarize(self.con, self.a, self.b, group_by_invoice_line=True)
        footer = reports.billable_totals(self.con, self.a, self.b)   # Entries footer, Timer boxes
        weekly = reports.summarize(self.con, date(2026, 11, 30), date(2026, 12, 4))
        for s in (footer, weekly):
            self.assertEqual(s["total_hours"], invoice["total_hours"])
            self.assertEqual(s["total_amount"], invoice["total_amount"])
            self.assertEqual(s["total_minutes"], invoice["total_minutes"])

    def test_elapsed_is_kept_separate_from_billable(self):
        s = reports.billable_totals(self.con, self.a, self.b)
        self.assertEqual(P.fmt_hm(s["total_minutes"]), "6h 30m")
        self.assertEqual(f"{s['elapsed_hours']:.3f}", "6.500")
        self.assertEqual(s["total_hours"], D("6.51"))


class HistoricalRates(unittest.TestCase):
    def test_rate_change_inside_a_period_splits_lines(self):
        con = make_db()
        add(con, date(2026, 12, 1), "09:00", 50, "Meeting", rate=40.0)
        add(con, date(2026, 12, 3), "09:00", 50, "Meeting", rate=45.0)
        add(con, date(2026, 12, 3), "10:00", 95, "Business Research", rate=45.0)
        s = reports.summarize(con, date(2026, 12, 1), date(2026, 12, 15), True)
        self.assertEqual([(l["name"], l["hours"], l["rate"], l["amount"]) for l in s["lines"]], [
            ("Meeting ($40.00/hr)", D("0.83"), D("40.00"), D("33.20")),
            ("Meeting ($45.00/hr)", D("0.83"), D("45.00"), D("37.35")),
            ("Business Research", D("1.58"), D("45.00"), D("71.10")),
        ])
        self.assertEqual(s["rate"], "varies")
        self.assertEqual(s["total_amount"], D("141.65"))
        check_line_math(self, s)

    def test_changing_the_setting_does_not_touch_past_entries(self):
        con = make_db()
        add(con, date(2026, 12, 1), "09:00", 60, "Meeting", rate=40.0)
        before = snapshot(con)
        db.set_settings(con, {"hourly_rate": "60.00"})
        self.assertEqual(snapshot(con), before)
        s = reports.summarize(con, None, None, True)
        self.assertEqual(s["total_amount"], D("40.00"))
        self.assertEqual(s["rate"], "40.00")

    def test_odd_float_rates_are_exact(self):
        con = make_db()
        add(con, date(2026, 12, 1), "09:00", 70, "Meeting", rate=40.1)
        s = reports.summarize(con, None, None, True)
        self.assertEqual(s["lines"][0]["hours"], D("1.17"))
        self.assertEqual(s["total_amount"], D("46.92"))  # 1.17 x 40.10 = 46.917


class RandomizedConsistency(unittest.TestCase):
    """Many random entries, categories, rates and periods."""

    def setUp(self):
        rnd = random.Random(20261203)
        self.con = make_db()
        cats = [c["name"] for c in db.get_categories(self.con)]
        d = date(2026, 1, 1)
        while d < date(2026, 12, 31):
            for _ in range(rnd.randint(0, 4)):
                rate = rnd.choice([40.0, 40.0, 40.0, 45.0, 47.5])
                add(self.con, d, f"{rnd.randint(6, 20):02d}:{rnd.randint(0, 59):02d}",
                    rnd.randint(1, 300), rnd.choice(cats), rate)
            d += timedelta(days=1)
        self.before = snapshot(self.con)

    def periods(self):
        a, b = P.billing_period_for(date(2026, 1, 15), DUE_DAYS)
        while a < date(2026, 12, 31):
            yield a, b
            a, b = P.shift_period(a, b, DUE_DAYS, 1)

    def test_every_period_reconciles_on_every_screen(self):
        for a, b in self.periods():
            inv = reports.summarize(self.con, a, b, group_by_invoice_line=True)
            check_line_math(self, inv)
            foot = reports.billable_totals(self.con, a, b)
            self.assertEqual((foot["total_hours"], foot["total_amount"]),
                             (inv["total_hours"], inv["total_amount"]), f"{a}..{b}")
            cat = reports.summarize(self.con, a, b)
            check_line_math(self, cat)
            self.assertEqual(cat["total_minutes"], inv["total_minutes"])

    def test_periods_cover_every_entry_exactly_once(self):
        seen = []
        first_start = last_end = None
        for a, b in self.periods():
            first_start = first_start or a
            if last_end:
                self.assertEqual(a, last_end + timedelta(days=1), "gap or overlap between periods")
            last_end = b
            seen += [e["id"] for e in db.get_entries(self.con, a, b)]
        in_range = [e["id"] for e in db.get_entries(self.con, first_start, last_end)]
        self.assertEqual(sorted(seen), sorted(in_range))
        self.assertEqual(len(seen), len(set(seen)))

    def test_rounding_error_stays_within_a_cent_per_line(self):
        for a, b in self.periods():
            s = reports.summarize(self.con, a, b, True)
            exact = sum(D(e["minutes"]) / 60 * billing.to_rate(e["rate"]) for e in s["entries"])
            self.assertLessEqual(abs(s["total_amount"] - exact),
                                 D("0.0051") * max(r for r in s["rates"]) * len(s["lines"]))

    def test_summaries_never_change_records(self):
        for a, b in self.periods():
            reports.summarize(self.con, a, b, True)
            reports.summarize(self.con, a, b)
        self.assertEqual(snapshot(self.con), self.before)


class GeneratedFiles(unittest.TestCase):
    """The Word invoice, weekly report and Excel export carry the same numbers."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.con = make_db()
        db.set_settings(self.con, {"output_folder": self.tmp, "my_name": "Test Person"})
        add(self.con, date(2026, 12, 1), "10:00", 30, "Administrative")
        add(self.con, date(2026, 12, 1), "10:30", 50, "Meeting")
        add(self.con, date(2026, 12, 1), "11:30", 114, "Data Entry/Maintenance", rate=45.0)
        add(self.con, date(2026, 12, 2), "10:00", 305, "Data Entry/Maintenance")
        add(self.con, date(2026, 12, 2), "15:30", 20, "Other")
        self.a, self.b = date(2026, 12, 1), date(2026, 12, 15)
        self.before = snapshot(self.con)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @staticmethod
    def doc_text(path):
        with zipfile.ZipFile(path) as z:
            return z.read("word/document.xml").decode("utf8")

    def test_invoice_file_and_record_match_preview(self):
        preview = reports.summarize(self.con, self.a, self.b, True)
        path, _, summ = reports.generate_invoice(self.con, self.a, self.b, self.b, "000099",
                                                 open_after=False)
        self.assertEqual(summ["total_amount"], preview["total_amount"])
        xml = self.doc_text(path)
        for l in preview["lines"]:
            self.assertIn(f"{l['amount']:,.2f}", xml)
            self.assertIn(f"{l['hours']:,.2f}", xml)
        self.assertIn(f"{preview['total_amount']:,.2f}", xml)
        row = self.con.execute("SELECT total_hours, total_amount FROM invoices").fetchone()
        self.assertEqual((D(str(row[0])), D(str(row[1]))),
                         (preview["total_hours"], preview["total_amount"]))
        self.assertEqual(snapshot(self.con), self.before)

    def test_weekly_report_totals(self):
        path, _, summ = reports.generate_weekly(self.con, date(2026, 11, 30), date(2026, 12, 4),
                                                open_after=False)
        check_line_math(self, summ)
        self.assertIn(f"{summ['total_amount']:,.2f}", self.doc_text(path))
        self.assertEqual(snapshot(self.con), self.before)

    def test_excel_summary_matches_invoice(self):
        import openpyxl
        summ = reports.billable_totals(self.con, self.a, self.b)
        path = os.path.join(self.tmp, "log.xlsx")
        excel_io.export_entries(db.get_entries(self.con, self.a, self.b), path, summ)
        ws = openpyxl.load_workbook(path)["Billing Summary"]
        total_row = [r for r in ws.iter_rows(values_only=True) if r[0] == "TOTAL"][0]
        self.assertEqual(D(str(total_row[2])), summ["total_hours"])
        self.assertEqual(D(str(total_row[4])).quantize(D("0.01")), summ["total_amount"])


def tearDownModule():
    for con in _OPEN:
        con.close()


if __name__ == "__main__":
    unittest.main()
