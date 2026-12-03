# Time Tracker

A Windows desktop app for hourly contractors. Track time with a one-click timer, keep a searchable work log, and generate weekly status reports and invoices from your own Word templates, with billing math you can check line by line.

Python · Tkinter · SQLite · 16 automated regression tests

![Timer tab showing today, this week and this pay period totals (fictional demo data)](screenshots/app_timer.png)

---

## Contents

- [The business problem](#the-business-problem)
- [Screenshots](#screenshots)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Installation](#installation)
- [Usage](#usage)
- [Application architecture](#application-architecture)
- [Data storage and integrity safeguards](#data-storage-and-integrity-safeguards)
- [Billing calculation methodology](#billing-calculation-methodology)
- [Testing and validation](#testing-and-validation)
- [AI-assisted development methodology](#ai-assisted-development-methodology)
- [Known limitations](#known-limitations)
- [Data and privacy](#data-and-privacy)

---

## The business problem

An independent consultant billing a client by the hour kept time in a spreadsheet. Each pay period meant:

- typing start and end times and descriptions by hand, often after the fact
- totaling hours per work category with spreadsheet formulas
- copying those totals into a Word invoice, retyping the invoice number, dates and billing period
- writing a separate weekly status report for the client

The process was repetitive and easy to get slightly wrong: a missed row, a stale formula, or hours rounded differently in two places. Even small differences matter on an invoice someone else will check.

**Goal:** capture time as the work happens, keep one reliable record, and produce the invoice and weekly report from that record in a couple of clicks, calculated the same way everywhere.

**Estimated time savings: about 20–30 minutes per week** of administrative work (logging, totaling, and preparing invoices and reports). *This is the author's estimate from personal use, not a measured result.*

## Screenshots

All screenshots use the fictional demo data from `examples/`.

| Entries | Reports & Invoice |
|---|---|
| ![Entries tab: filterable work log with elapsed time, billable hours and totals](screenshots/app_entries.png) | ![Reports & Invoice tab: weekly report preview and invoice preview for a billing period](screenshots/app_reports_invoice.png) |
| **Settings** | **Generated invoice (Word/PDF)** |
| ![Settings tab: your details, client, rate, pay schedule and work categories](screenshots/app_settings.png) | ![Sample invoice generated from the demo data](screenshots/sample_invoice.png) |

A sample weekly report is in [screenshots/sample_weekly_report.png](screenshots/sample_weekly_report.png). The original files are in [examples/](examples/).

## Features

- **One-click timer.** Start and Stop, then pick a category and describe the work. The running timer is saved to disk, so closing the app or restarting the PC doesn't lose it.
- **Manual entry and editing.** Add forgotten time, and edit or delete entries. Entries that cross midnight are counted correctly.
- **Work log.** Filter by date range, this week, this pay period or last pay period. Export to Excel, or import an existing Excel time log (duplicates are skipped).
- **Weekly status report.** A Monday–Friday summary by category, every entry, and optional notes for next week.
- **Invoices.** Works out the current billing period and expected payment date from configurable due and payment days. Groups categories into invoice lines, numbers invoices automatically, and warns before invoicing an unfinished or already-invoiced period.
- **Your own templates.** Invoices and reports are filled into `.docx` templates you can restyle in Word. An optional PDF copy is saved through Microsoft Word.
- **No-code settings.** Your details, client, rate, invoice numbering, pay schedule, categories and invoice grouping are all edited in the app.
- **Elapsed vs. billable.** The real elapsed time and the rounded billable hours are labeled separately on every screen.

## Technology stack

| Area | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Already on the target machine through Anaconda |
| GUI | Tkinter / ttk (standard library) | No GUI framework to install |
| Storage | SQLite (`sqlite3`, standard library) | One file, saved immediately, easy to back up |
| Money math | `decimal` (standard library) | Exact cents; no floating-point errors |
| Word documents | Direct `.docx` XML templating (`zipfile`, standard library) | Keeps the user's Word formatting; no extra package |
| Excel | `openpyxl` | Import and export of time logs |
| PDF (optional) | `pywin32` driving Microsoft Word | Faithful PDF of the user's own template |
| Tests | `unittest` (standard library) | Runs anywhere Python runs |

## Installation

**Requirements:** Windows 10 or 11 and Python 3.11 or newer (tested on 3.11, 3.12 and 3.13). Microsoft Word is only needed for the optional PDF copies.

### 1. Get the code

```bash
git clone https://github.com/wEll10tt/time-tracker-app.git
cd time-tracker-app
```

No Git? On the [repository page](https://github.com/wEll10tt/time-tracker-app), click **Code → Download ZIP** and unzip it anywhere.

### 2. Set up Python (pick one)

**Option A: Anaconda or Miniconda.** [Anaconda](https://www.anaconda.com/download) already includes everything the app needs. With Miniconda, run `conda install openpyxl pywin32` once.

**Option B: Python from python.org.** Install [Python](https://www.python.org/downloads/) and keep the default options, which include Tkinter (tick "Add python.exe to PATH"). Then, in the `time-tracker-app` folder:

```bat
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

### 3. Start the app

Double-click **Start Time Tracker.bat**. It looks for Python in this order and uses the first it finds:

1. a `.venv` in the project folder
2. Anaconda or Miniconda in a standard install location
3. `pythonw` on PATH
4. the Windows `py` launcher

You can also run `python TimeTracker.pyw` from a terminal where Python is active. Run **Create Desktop Shortcut.bat** once for a desktop shortcut.

On first launch the app creates `data/timetracker.db` in the project folder and starts with blank settings. It doesn't depend on any particular user name, drive or folder. Unless you choose another output folder, everything stays inside the project folder.

### 4. (Optional) Try it with fictional demo data

```bash
python examples/load_demo_data.py          # Option B: .venv\Scripts\python examples\load_demo_data.py
```

This fills a **new, empty** database with a made-up consultant ("Alex Example"), a made-up client, and 72 sample entries from November–December 2026. It refuses to run if the database already has entries, so it can never mix into real records.

## Usage

| Tab | What you do there |
|---|---|
| **Timer** | Start/Stop the timer, add time manually, see today, this week and this pay period (elapsed and billable) |
| **Entries** | Filter, edit (double-click), delete, export to Excel |
| **Reports & Invoice** | Preview and generate the weekly report and the invoice for any billing period. Optionally save a PDF copy |
| **Settings** | Your info, client, hourly rate, next invoice #, due/payment days, categories and invoice lines, output folder, Excel import |

Generated files are saved to `output/Invoices` and `output/Weekly Reports`, or a folder you choose. They open automatically.

**Customizing documents:** open `templates/invoice_template.docx` or `templates/weekly_report_template.docx` in Word and restyle them freely. Keep the `{{placeholder}}` words. The full placeholder list is in [docs/architecture.md](docs/architecture.md#word-templates).

## Application architecture

The app is layered. The window talks to small modules with one job each, and all money math sits in one dependency-free module that is tested on its own.

```
ui.py (Tkinter tabs and dialogs)
  ├── reports.py ──► billing.py   (ALL hours and dollar math)
  │      └────────► docx_fill.py  (fills Word templates)
  ├── excel_io.py ─► billing.py   (Excel import/export)
  ├── periods.py                  (billing periods, dates, formatting)
  └── db.py                       (SQLite: entries, categories, settings, invoices)
```

```
time-tracker-app/
├── TimeTracker.pyw            Entry point (logs startup errors)
├── Start Time Tracker.bat     Launcher (finds .venv, Anaconda or Python)
├── Create Desktop Shortcut.bat
├── Run Tests.bat
├── tracker/                   Application source (about 1,800 lines)
├── templates/                 Word templates for invoice and weekly report
├── tests/                     16 regression tests
├── examples/                  Fictional demo data, loader, and sample output
├── screenshots/               README images (fictional data only)
└── docs/                      Architecture, requirements, testing
```

More detail, including the data model and design decisions, is in [docs/architecture.md](docs/architecture.md).

## Data storage and integrity safeguards

All data lives in one local SQLite file, `data/timetracker.db`. Nothing is sent over the network. Backing up means copying that one file.

| Safeguard | How |
|---|---|
| Exact records | Each entry stores its exact elapsed minutes and the hourly rate at the time it was logged. Billing reads these and never rounds or rewrites them |
| Rate history | Changing the hourly rate affects new entries only. Past entries keep their rate |
| Timer survives restarts | The running timer's start time is saved in the database, not held in memory |
| Immediate saves | Every change is committed right away |
| Input checks | Dates, times and rates are checked before saving, with plain-language messages (e.g. "Use MM/DD/YYYY") |
| Confirmations | Before deleting, discarding time, saving without a description, invoicing an unfinished period, or invoicing a period twice |
| No overwriting | Generated invoices and reports get a unique file name and never replace earlier files |
| Category history | A category with entries can be hidden but not deleted |
| Duplicate-safe import | Excel import skips rows already in the database |
| Startup failures | Logged to `data/error_log.txt` and shown in a message box instead of failing silently |
| Schema rules | Required fields are `NOT NULL`; category names are `UNIQUE` |
| Version control | `.gitignore` excludes the database, logs, generated documents, spreadsheets and environment files |

## Billing calculation methodology

All hours and dollar math lives in [`tracker/billing.py`](tracker/billing.py). The timer totals, entry totals, invoice, weekly report and Excel export all use it, so the **calculation method is the same everywhere**. Screens that group entries the same way as the invoice (the Timer tab totals, the Entries footer and the Excel billing summary) show the same totals as an invoice for the same dates.

**Weekly reports and invoices can differ slightly.** The method is the same, but the groupings aren't: a weekly report has one line per *category*, while an invoice has one line per *invoice line*, and several categories can share an invoice line (e.g. Administrative + Other → "Other, Admin, Etc."). Each line is rounded on its own, so adding up weekly reports can differ from the invoice for the same period by a few hundredths of an hour (a cent or two per line). Each document is internally consistent: its lines reconcile and its total is the sum of its lines.

1. **Records are never rounded.** Entries keep exact elapsed minutes and their logged rate.
2. **Group into lines.** A line is one category (weekly report) or one invoice line (invoice) **at one hourly rate**. If the rate changed during a period, that line appears once per rate, e.g. `Meeting ($40.00/hr)` and `Meeting ($45.00/hr)`.
3. **Billable hours per line** = line minutes ÷ 60, rounded **once** to 2 decimals (half up).
4. **Amount per line** = billable hours × rate, rounded to the cent (half up). Every line reconciles on paper.
5. **Totals** = the sum of the lines.

**Worked example (fictional, $40/hr):**

| Line | Elapsed | Billable h | Amount |
|---|---|---|---|
| Meeting | 40 min | 0.67 | $26.80 |
| Data Entry/Maintenance | 325 min | 5.42 | $216.80 |
| Other, Admin, Etc. | 25 min | 0.42 | $16.80 |
| **Total** | **6h 30m (6.50 h)** | **6.51** | **$260.40** |

Elapsed time is 6.50 h, but billable is 6.51 h because each line is rounded on its own. The app shows both figures, labeled. Rounding moves each line by at most 0.005 h. It rounds up as often as down, so it doesn't favor either party over time.

## Testing and validation

Verification is split into three kinds, and this README only claims what each one actually showed.

### 1. Automated regression tests (16 tests)

```bash
python -m unittest discover -s tests -v
```

Or double-click **Run Tests.bat**. The tests use an in-memory database and temporary folders, and never touch `data/`.

| Area | What's checked |
|---|---|
| Rounding rules | Half-up to 2 decimals for hours and to the cent for amounts, including cases where half-even would differ; floating-point safety |
| Worked example | Exact expected lines and totals; screen totals and the invoice agree, and so does the weekly report (no categories share an invoice line in this example); elapsed reported separately from billable |
| Historical rates | A rate change partway through a period splits lines correctly; changing the setting leaves past entries untouched |
| Randomized year | Seeded random entries across all categories, 3 rates and every billing period: every line reconciles, periods have no gaps or overlaps, and every entry is billed exactly once |
| Generated files | The Word invoice, saved invoice record, weekly report and Excel billing summary all match the preview; no records change |

**Result:** all 16 pass locally on the project owner's Windows computer, and on Python 3.11, 3.12 and 3.13 in the development environment.

### 2. Scripted end-to-end checks (run during development, not part of the suite)

- On a fresh copy: created an empty database, loaded the demo data, then generated an invoice, a weekly report and an Excel export. The invoice total matched the on-screen totals.
- After the billing logic was centralized, every past billing period in the original (private) database was recalculated. All invoice totals and lines were identical to before.

### 3. Manual checks on Windows (by the project owner)

| Check | Status |
|---|---|
| All 16 automated tests pass locally on Windows | Verified |
| App starts and all four tabs display with demo data | Verified (see [Screenshots](#screenshots)) |
| Running timer is restored when the app is reopened | Verified |
| Timer tab totals match the weekly-report and invoice previews for the same dates | Verified (screenshots) |
| Reports & Invoice tab: invoice note wraps to the panel width | Verified |
| Settings tab: layout fits the window, and previously clipped controls display in full | Verified |
| Updated application screenshots captured and published | Verified |
| PDF export through Microsoft Word | Verified in the private working copy of the app (same export code) |
| `Start Time Tracker.bat` / `Run Tests.bat` Python detection on a clean machine | Verified on the project owner's Windows computer |

The Tkinter window and PDF export aren't covered by automated tests. See [docs/testing.md](docs/testing.md).

## AI-assisted development methodology

This project was built through human-directed, AI-assisted development.

**My role (project owner):**

- Defined the **functional requirements** and the **business rules**: billing periods and payment schedule, invoice line grouping, how hours are rounded, and how historical rates are handled.
- Designed the **application workflows**: timer → entry → weekly report → invoice.
- Set the **acceptance criteria**, e.g. every invoice line must reconcile (hours × rate = amount), every screen must use the same calculation method, and historical records must never change.
- **Directed testing and defect fixing.** During acceptance testing I found that one screen's total hours differed from the invoice by 0.01 h, and identified it as a rounding inconsistency between screens. I approved the fix approach and set further requirements for it: keep line-level invoice rounding, put all billing math in one module, keep exact elapsed minutes untouched, label elapsed vs. billable time, handle historical rates, document the method, and add regression tests.
- Reviewed the deliverables and directed preparation of this public version: removing personal and client data, adding fictional demo data, and writing documentation.

**Claude Code (Anthropic) supported the software implementation:** writing and revising the Python source, templates, tests and documentation according to those requirements, and running the test suite and checks.

Every requirement, business rule and acceptance decision came from the project owner. The AI was used as an implementation tool, with its output checked against those criteria.

## Known limitations

- **Windows-focused.** The launchers, desktop shortcut and PDF export are Windows-specific. The core logic and tests run on any OS.
- **One user, one client.** There's a single invoice sequence and client profile. Multiple clients aren't supported.
- **No automatic backups.** Back up `data/timetracker.db` yourself, for example with OneDrive or File History.
- **No overlap detection.** The app doesn't warn if two entries overlap in time.
- **Minute precision.** Times are recorded to the minute, and a single entry can't be longer than 24 hours.
- **Invoices only cover hours.** No taxes, discounts, expenses or online payment links.
- **Weekly report vs. invoice totals.** The calculation method is the same, but weekly reports round per category and invoices round per invoice line. When categories share an invoice line, adding up weekly reports can differ from the invoice by a cent or two per line. See [Billing calculation methodology](#billing-calculation-methodology).
- **UI not automatically tested.** The Tkinter window and PDF export are checked by hand.
- **PDF needs Microsoft Word.** Without Word, only `.docx` files are produced.

## Data and privacy

All names, addresses and figures in `examples/`, `screenshots/` and `tests/` are fictional. Your own database (`data/`), generated documents (`output/`) and logs are excluded by `.gitignore`.
