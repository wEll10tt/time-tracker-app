# Requirements

## Goal

Replace a manual spreadsheet time log with a small desktop app. It should make tracking hours effortless and produce accurate weekly reports and invoices at the end of each pay period.

## Functional requirements

### Time tracking
- **FR-1** Start and stop a timer with one click. On stop, ask for a work category and a description.
- **FR-2** Keep a running timer through the app closing, crashes and PC restarts.
- **FR-3** Allow time to be added manually and existing entries to be edited or deleted.
- **FR-4** Count entries that cross midnight correctly.
- **FR-5** Show today, this week and this pay period totals on the main screen.

### Records
- **FR-6** Store each entry's date, start, end, exact elapsed minutes, category, description and hourly rate.
- **FR-7** Filter the log by date range, this week, this pay period, last pay period or all.
- **FR-8** Export the log to Excel. Import an existing Excel time log and skip rows that are already present.

### Reports and invoices
- **FR-9** Generate a weekly (Monday–Friday) status report: totals by category, every entry, and optional notes.
- **FR-10** Work out billing periods and expected payment dates from configurable due and payment days.
- **FR-11** Generate an invoice for any billing period. Group categories into invoice lines and number invoices automatically.
- **FR-12** Fill documents from user-editable Word templates, keeping the user's formatting.
- **FR-13** Optionally save a PDF copy of each generated document.
- **FR-14** Warn before invoicing a period that hasn't ended or has already been invoiced.

### Billing accuracy
- **FR-15** Calculate all hours and amounts with one shared method across every screen, report, invoice and export.
- **FR-16** Never round or change the stored elapsed minutes or rates.
- **FR-17** Every invoice line must reconcile: billable hours × rate = amount. Totals equal the sum of the lines.
- **FR-18** Bill each entry at the rate it was logged at. When rates differ within a line, split it into one line per rate.
- **FR-19** Label actual elapsed time separately from rounded billable hours.

### Configuration
- **FR-20** Edit personal and client details, rate, invoice numbering, schedule, categories, invoice grouping and output folder without touching code.

## Non-functional requirements

- **NFR-1 Easy install:** runs on Windows with a standard Anaconda install and nothing extra to install. Microsoft Word is optional, for PDF only.
- **NFR-2 Privacy:** all data stays on the user's computer. No network access.
- **NFR-3 Reliability:** startup errors are logged and shown. Errors during an operation appear in a message box and don't crash the app. Every change is saved immediately.
- **NFR-4 Data safety:** generated files never overwrite earlier ones. Categories in use can be hidden but not deleted. Backup is one file.
- **NFR-5 Usability:** plain-language error messages with examples of valid input. Confirmations before anything destructive.
- **NFR-6 Maintainability:** billing math isolated in one tested module. Automated regression tests can run with one double-click.

## Out of scope

- Multiple users, sync or cloud storage
- Multiple clients with separate invoice sequences
- Taxes, discounts or expenses on invoices
- macOS or Linux packaging (the core works, but the launchers and PDF export are Windows-specific)
