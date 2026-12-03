# Screenshots

`sample_invoice.png` and `sample_weekly_report.png` are rendered from the fictional files in `examples/`.

## Capturing app screenshots

Only capture the app while it's running on **demo data**, never your real database:

1. In a fresh copy of this repository (with no `data/` folder), run `python examples/load_demo_data.py`.
2. Start the app with **Start Time Tracker.bat**.
3. Capture each tab with Win+Shift+S and save it here:
   - `timer.png`: Timer tab, ideally with the timer running
   - `entries.png`: Entries tab, "This pay period"
   - `reports_invoice.png`: Reports & Invoice tab (go back to November 2026 with the ◀ buttons)
   - `settings.png`: Settings tab
4. Before committing, check that every image shows only the fictional "Alex Example" / "Example Client LLC" details and that the **Save reports to** path doesn't show your Windows user name or real folders.
