# Testing

## Running the tests

```bash
python -m unittest discover -s tests -v
```

Or double-click **Run Tests.bat** on Windows. No extra test packages are needed; the suite uses the standard library's `unittest`. openpyxl is needed for the Excel export test.

The tests build an in-memory SQLite database and write generated files to a temporary folder. They never read or change `data/timetracker.db`.

## Latest results

All 16 tests pass locally on the project owner's Windows computer, and on Python 3.11, 3.12 and 3.13 in the development environment. They were also run against a fresh copy of the repository: a new database was created, the demo data loaded, and an invoice, weekly report and Excel export generated, with the totals matching the on-screen preview.

## What's covered

The suite (`tests/test_billing.py`, 16 tests) focuses on billing correctness, because errors there cost real money.

| Test class | What it checks |
|---|---|
| `BasicRounding` | Hours round half up to 2 decimals. Amounts round half up to the cent, where half-even rounding would give a different answer. Results don't suffer from floating-point errors. The display helper `periods.hours()` matches `billing.billable_hours()` for every minute value from 0 to 1999 |
| `WorkedExample` | A known period (6h 30m elapsed, 6.51 billable h, $260.40) gives the exact expected lines. The invoice and the screen totals agree, and so does the weekly report, because no two categories in this example share an invoice line. Elapsed and billable are reported separately |
| `HistoricalRates` | A rate change partway through a period splits a line into one line per rate, each of which reconciles. Changing the hourly-rate setting doesn't touch past entries. Unusual rates (e.g. 40.10) are calculated exactly |
| `RandomizedConsistency` | A full year of seeded random entries across all categories, three rates and every billing period. Every line reconciles and totals are the sums of the lines. The screen totals match the invoice. Periods have no gaps or overlaps, so every entry is billed exactly once. Rounding stays within a cent's worth of hours per line. Summaries never change records |
| `GeneratedFiles` | The generated Word invoice contains every line's hours and amount and the total. The saved invoice record matches the preview. The weekly report's totals reconcile. The Excel "Billing Summary" sheet matches the invoice. Generating files doesn't change the entries |

## Shared check

Most tests run their results through `check_line_math`, which asserts that for every line:

- billable hours = `round_half_up(line minutes / 60, 2)`
- amount = `round_half_up(hours × rate, 2)`
- the line's minutes equal the sum of its entries' minutes
- a line never mixes hourly rates

and that the total hours, amount and minutes equal the sums of the lines.

## Manual and scripted verification

Automated tests cover the billing logic and the generated files. Everything else was checked separately, and is listed here so it's clear which kind of check backs each claim.

**Scripted end-to-end checks** (run during development, not part of the test suite):

- On a fresh copy: database created, demo data loaded, then an invoice, weekly report and Excel export generated. The invoice total matched the on-screen totals.
- After the billing logic was centralized, every past billing period in the original private database was recalculated with the old and new code. The results were identical.

**Manual checks on Windows** (by the project owner):

| Check | Status |
|---|---|
| All 16 automated tests pass locally on Windows | Verified |
| App starts; Timer, Entries, Reports & Invoice and Settings tabs display with demo data | Verified (screenshots in `screenshots/`) |
| Running timer is restored when the app is reopened | Verified |
| Timer tab totals match the weekly-report and invoice previews for the same dates | Verified (screenshots) |
| Reports & Invoice tab: invoice note wraps to the panel width | Verified |
| Settings tab: layout fits the window, and previously clipped controls display in full | Verified |
| Updated application screenshots captured and published | Verified |
| PDF export through Microsoft Word | Verified in the private working copy of the app, which uses the same export code |
| Launcher Python detection (`Start Time Tracker.bat`, `Run Tests.bat`) on a clean machine | **Not yet verified** |

## Calculation method vs. totals

The tests confirm that every view uses the same calculation method (`tracker/billing.py`). Totals only match exactly when two views group entries the same way. The Timer tab, Entries footer and Excel billing summary group like the invoice, and the tests check that they match it. A weekly report groups by category instead of invoice line, so when categories share an invoice line its totals can differ from the invoice by a cent or two per line. Each document's own lines always reconcile, and that is what the tests check for weekly reports.

## Not covered by automated tests

- The Tkinter window itself. Changes to `ui.py` are checked by hand: open each tab, then start and stop the timer, add, edit and delete an entry, and generate a report and an invoice.
- PDF export, which drives Microsoft Word through COM and only runs on Windows with Word installed. It has been verified by hand (see above).
