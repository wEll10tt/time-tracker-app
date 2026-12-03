# Screenshots

Every image here uses the **fictional** demo data from `examples/`.

| File | Shows |
|---|---|
| `app_timer.png` | Timer tab: today / this week / this pay period totals and today's entries |
| `app_entries.png` | Entries tab: the work log with elapsed time, billable hours and totals |
| `app_reports_invoice.png` | Reports & Invoice tab: weekly report and invoice previews |
| `app_settings.png` | Settings tab: details, client, rate, schedule and categories |
| `sample_invoice.png` | Page 1 of `examples/sample_invoice.pdf` |
| `sample_weekly_report.png` | Page 1 of `examples/sample_weekly_report.pdf` |

## Retaking app screenshots

Only capture the app while it's running on demo data, never a real database:

1. In a copy of this repository with no `data/` folder, run `python examples/load_demo_data.py`.
2. Start the app with **Start Time Tracker.bat**.
3. Capture each tab (Win+Shift+S) and save it under the file name above.
4. Before committing, check that each image shows only the fictional "Alex Example" / "Example Client LLC" details, and that no folder path shows your Windows user name.
