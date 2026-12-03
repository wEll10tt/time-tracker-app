# Architecture

Time Tracker is a single-user desktop application with a layered design. The UI only talks to the storage and reporting modules. All billing arithmetic is isolated in one module with no dependencies, so it can be tested on its own.

```
            ┌──────────────────────────────────────────────┐
            │  ui.py  (Tkinter: Timer, Entries, Reports,   │
            │          Settings tabs; dialogs)             │
            └───────┬───────────────┬──────────────┬───────┘
                    │               │              │
             ┌──────▼─────┐  ┌──────▼──────┐ ┌─────▼──────┐
             │ reports.py │  │ excel_io.py │ │ periods.py │
             └──┬───┬─────┘  └──────┬──────┘ └─────┬──────┘
                │   │               │              │
   ┌────────────▼┐ ┌▼───────────┐   │        ┌─────▼──────┐
   │ docx_fill.py│ │ billing.py │◄──┼────────┤ (hours())  │
   └─────────────┘ └────────────┘   │        └────────────┘
                                    │
                  ┌─────────────────▼──────────┐
                  │  db.py  (SQLite)           │
                  │  data/timetracker.db       │
                  └────────────────────────────┘
```

## Modules

| Module | Responsibility | Depends on |
|---|---|---|
| `TimeTracker.pyw` | Entry point. Catches startup errors, writes them to `data/error_log.txt` and shows a message box | `tracker.ui` |
| `tracker/ui.py` | Tkinter/ttk window and dialogs. Input checking, confirmations, calling the other modules | all modules below |
| `tracker/billing.py` | **All hours and dollar math.** Groups entries into billing lines, rounds hours and amounts, totals them. Pure functions on `Decimal`, no I/O | standard library only |
| `tracker/reports.py` | Builds invoice and weekly-report data from the database, fills Word templates, records invoices, optional PDF export | `db`, `billing`, `docx_fill`, `periods` |
| `tracker/periods.py` | Billing periods from due days, payment dates, work weeks, date/time parsing and formatting | `billing` (display rounding) |
| `tracker/db.py` | SQLite schema, default settings and categories, all reads and writes | standard library only |
| `tracker/docx_fill.py` | Replaces `{{placeholders}}` in `.docx` files and repeats table rows. Works directly on the document XML with `zipfile` | standard library only |
| `tracker/excel_io.py` | Imports an existing Excel time log; exports the log plus a billing summary | `openpyxl`, `db`, `periods` |

## Data model

One SQLite file, `data/timetracker.db`, created automatically on first run.

| Table | Columns | Notes |
|---|---|---|
| `entries` | `id`, `date` (YYYY-MM-DD), `start`, `end` (HH:MM, 24h), `minutes` (int), `category`, `description`, `rate` | `minutes` is the exact elapsed time; `rate` is the hourly rate when the entry was logged. Never rounded by billing |
| `categories` | `id`, `name` (unique), `invoice_line`, `active`, `sort` | `invoice_line` lets several categories share one invoice line. Categories in use are hidden, not deleted |
| `settings` | `key`, `value` | Your details, client, rate, invoice numbering, schedule, file naming, and the running-timer state |
| `invoices` | `id`, `number`, `invoice_date`, `period_start`, `period_end`, `total_hours`, `total_amount`, `file_path`, `created_at` | A record of every invoice generated; used to warn before invoicing the same period twice |

The running timer is stored in `settings` (`running_start`, `running_category`, `running_note`). That's what lets it survive the app closing or the PC restarting.

## Key flows

**Stop the timer.** `TimerTab.toggle` opens `EntryDialog` with the start and end times filled in. Once the input passes its checks, `db.add_entry` saves the entry. `db.minutes_between` handles entries that cross midnight.

**Preview or generate an invoice.** `ReportsTab` → `reports.summarize(con, start, end, group_by_invoice_line=True)` → `billing.summarize(entries, ...)` returns the lines and totals → the preview table. When you generate, `reports.generate_invoice` fills `templates/invoice_template.docx`, saves it to a unique file name, writes a row to `invoices`, and increases the invoice number.

**Totals on screen.** The Timer tab boxes and the Entries footer call `reports.billable_totals`, which uses the same path as the invoice. That's why the numbers always match.

## Billing rules

Implemented in `tracker/billing.py`:

1. Group entries by (line name, hourly rate). The line name is the category, or its invoice line for invoices.
2. Line billable hours = `round_half_up(total_minutes / 60, 2)`.
3. Line amount = `round_half_up(billable_hours × rate, 2)`.
4. Totals = sum of line hours and sum of line amounts.
5. Elapsed time (`total_minutes`, `elapsed_hours`) is reported separately and never rounded.

A name worked at more than one rate in a period gets one line per rate, labelled for example `Meeting ($45.00/hr)`.

## Billing periods

Periods come from the **invoice due days** setting (e.g. `15, 31`). Each period ends on a due day and starts the day after the previous one. A due day past the end of a month, like 31, means the last day of that month. The matching entry in **payment days** gives the expected payment date for each due day.

## Word templates

Placeholders are written as `{{name}}`. Word sometimes splits a placeholder across several text runs; `docx_fill` joins them back together before replacing.

**Invoice** (`templates/invoice_template.docx`): `{{my_name}} {{my_address1}} {{my_address2}} {{my_phone}} {{my_email}} {{payable_to}} {{client_name}} {{client_location}} {{service_description}} {{invoice_number}} {{invoice_date}} {{period_start}} {{period_end}} {{rate}} {{total_hours}} {{total_amount}}`. The row containing `{{line_desc}}` repeats per line with `{{line_hours}} {{line_rate}} {{line_amount}}`.

**Weekly report** (`templates/weekly_report_template.docx`): `{{my_name}} {{client_name}} {{week_start}} {{week_end}} {{total_hm}} {{total_hours}} {{total_amount}} {{rate_text}} {{notes}}`. The row containing `{{cat_name}}` repeats per category (`{{cat_hm}} {{cat_hours}} {{cat_amount}}`). The row containing `{{e_date}}` repeats per entry (`{{e_day}} {{e_time}} {{e_hours}} {{e_category}} {{e_desc}}`).

## Design decisions

- **Tkinter instead of a heavier GUI framework.** It comes with Python, so the app runs on a stock Anaconda install with nothing to install.
- **SQLite file instead of a spreadsheet.** Changes are saved immediately, there are no file-lock problems with Excel, and backing up means copying one file. Excel is still supported for import and export.
- **Filling templates directly instead of python-docx.** Working on the XML keeps all of a user's Word formatting and needs no extra package.
- **Decimal money math.** It avoids floating-point surprises such as `1.1 × 22 = 24.200000000000003`.
- **Round per line, then sum.** An invoice reader can check every line by hand (hours × rate = amount), and the total is exactly the sum of the lines.
