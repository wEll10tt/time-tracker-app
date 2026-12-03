"""The desktop window: Timer, Entries, Reports and Settings tabs."""
import os
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import filedialog, messagebox, ttk

from . import db, excel_io, reports
from . import periods as P

APP_TITLE = "Time Tracker"
FONT = "Segoe UI"
GREEN, RED = "#2e7d32", "#c62828"


# =============================================================== small helpers
def make_tree(parent, columns, height=10, selectmode="browse"):
    """columns: list of (key, heading, width, anchor, stretch)"""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        height=height, selectmode=selectmode)
    for key, head, width, anchor, stretch in columns:
        tree.heading(key, text=head, anchor=anchor)
        tree.column(key, width=width, anchor=anchor, stretch=stretch)
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, tree


def open_path(folder):
    os.makedirs(folder, exist_ok=True)
    reports.open_file(folder)


def centered(win, parent):
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_height()) // 3
    win.geometry(f"+{max(x, 0)}+{max(y, 0)}")


# ================================================================ entry dialog
class EntryDialog(tk.Toplevel):
    """Used when the timer stops, for manual entries, and for editing.

    mode: 'stop' | 'add' | 'edit'.  self.result is a dict, None (cancel) or 'discard'.
    """

    def __init__(self, app, mode, d=None, start=None, end=None, category="",
                 description="", rate=None):
        super().__init__(app)
        self.app, self.mode, self.result = app, mode, None
        self.title({"stop": "What did you work on?", "add": "Add time",
                    "edit": "Edit entry"}[mode])
        self.transient(app)
        self.resizable(True, False)
        pad = {"padx": 8, "pady": 4}

        f = ttk.Frame(self, padding=14)
        f.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)

        if mode == "stop":
            ttk.Label(f, text="Nice work! Log what you just did.",
                      font=(FONT, 12, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))

        self.v_date = tk.StringVar(value=P.fmt_date(d or date.today()))
        self.v_start = tk.StringVar(value=P.fmt_time(start) if start else "")
        self.v_end = tk.StringVar(value=P.fmt_time(end) if end else "")
        self.v_rate = tk.StringVar(value=f"{rate if rate is not None else db.get_rate(app.con):.2f}")
        self.v_dur = tk.StringVar()

        ttk.Label(f, text="Date").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.v_date, width=12).grid(row=1, column=1, sticky="w", **pad)
        times = ttk.Frame(f)
        times.grid(row=2, column=1, columnspan=3, sticky="w", **pad)
        ttk.Label(f, text="Time").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(times, textvariable=self.v_start, width=10).pack(side="left")
        ttk.Label(times, text="  to  ").pack(side="left")
        ttk.Entry(times, textvariable=self.v_end, width=10).pack(side="left")
        ttk.Label(times, textvariable=self.v_dur, foreground="#555").pack(side="left", padx=10)

        ttk.Label(f, text="Category").grid(row=3, column=0, sticky="w", **pad)
        names = [c["name"] for c in db.get_categories(app.con, active_only=True)]
        if category and category not in names:
            names.append(category)
        self.v_cat = tk.StringVar(value=category if category in names else "")
        self.cb = ttk.Combobox(f, textvariable=self.v_cat, values=names, state="readonly", width=30)
        self.cb.grid(row=3, column=1, columnspan=3, sticky="w", **pad)

        ttk.Label(f, text="Work performed").grid(row=4, column=0, sticky="nw", **pad)
        self.txt = tk.Text(f, width=56, height=5, wrap="word", font=(FONT, 10))
        self.txt.grid(row=4, column=1, columnspan=3, sticky="ew", **pad)
        self.txt.insert("1.0", description or "")

        ttk.Label(f, text="Rate ($/hr)").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.v_rate, width=10).grid(row=5, column=1, sticky="w", **pad)

        btns = ttk.Frame(f)
        btns.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        if mode == "stop":
            ttk.Button(btns, text="Discard this time", command=self._discard).pack(side="left")
            ttk.Label(btns, text="Cancel keeps the timer running", foreground="#777").pack(side="left", padx=10)
        ttk.Button(btns, text="Save", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=6)

        for v in (self.v_start, self.v_end):
            v.trace_add("write", lambda *a: self._update_duration())
        self._update_duration()
        self.bind("<Control-Return>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self.destroy())
        centered(self, app)
        self.grab_set()
        (self.cb if not self.v_cat.get() else self.txt).focus_set()

    def _update_duration(self):
        try:
            m = db.minutes_between(P.parse_time(self.v_start.get()), P.parse_time(self.v_end.get()))
            self.v_dur.set(f"= {P.fmt_hm(m)}  ({P.hours(m):.2f} h)")
        except ValueError:
            self.v_dur.set("")

    def _discard(self):
        if messagebox.askyesno("Discard time", "Throw away this time without saving it?", parent=self):
            self.result = "discard"
            self.destroy()

    def _save(self):
        try:
            d = P.parse_date(self.v_date.get())
            s, e = P.parse_time(self.v_start.get()), P.parse_time(self.v_end.get())
        except ValueError as ex:
            messagebox.showerror("Check the entry", str(ex), parent=self)
            return
        try:
            rate = float(self.v_rate.get().replace("$", "").strip())
        except ValueError:
            messagebox.showerror("Check the entry", "The rate should be a number, like 40.00", parent=self)
            return
        if not self.v_cat.get():
            messagebox.showerror("Check the entry", "Please pick a work category.", parent=self)
            return
        desc = self.txt.get("1.0", "end-1c").strip()
        if not desc and not messagebox.askyesno("No description",
                                                "Save without describing the work?", parent=self):
            return
        self.result = {"date": d, "start": s, "end": e, "category": self.v_cat.get(),
                       "description": desc, "rate": rate}
        self.destroy()


# =================================================================== timer tab
class TimerTab(ttk.Frame):
    def __init__(self, nb, app):
        super().__init__(nb, padding=20)
        self.app = app
        self.columnconfigure(0, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew")
        self.v_status = tk.StringVar()
        self.v_elapsed = tk.StringVar()
        ttk.Label(top, textvariable=self.v_status, font=(FONT, 13)).pack()
        ttk.Label(top, textvariable=self.v_elapsed, font=(FONT, 40, "bold")).pack(pady=(4, 10))
        self.btn = tk.Button(top, font=(FONT, 16, "bold"), fg="white", relief="flat", width=14,
                             cursor="hand2", command=self.toggle, bd=0, pady=8)
        self.btn.pack()
        ttk.Button(top, text="+ Add time manually", command=self.add_manual).pack(pady=(10, 0))

        stats = ttk.Frame(self)
        stats.grid(row=1, column=0, pady=20)
        self.stat_vars = []
        for i, title in enumerate(("Today", "This week", "This pay period")):
            box = ttk.LabelFrame(stats, text=title, padding=(16, 8))
            box.grid(row=0, column=i, padx=10)
            v1, v2 = tk.StringVar(), tk.StringVar()
            ttk.Label(box, textvariable=v1, font=(FONT, 16, "bold")).pack()
            ttk.Label(box, textvariable=v2, foreground="#555").pack()
            self.stat_vars.append((box, v1, v2))

        ttk.Label(self, text="Logged today", font=(FONT, 11, "bold")).grid(row=2, column=0, sticky="w")
        fr, self.tree = make_tree(self, [
            ("time", "Time", 150, "w", False), ("dur", "Duration", 80, "w", False),
            ("cat", "Category", 170, "w", False), ("desc", "Work performed", 400, "w", True)], height=6)
        fr.grid(row=3, column=0, sticky="nsew")
        self.rowconfigure(3, weight=1)
        self.tree.bind("<Double-1>", lambda e: self.app.edit_entry(self.tree.focus()))
        self.refresh()
        self._tick()

    def running_start(self):
        v = db.get_settings(self.app.con).get("running_start", "")
        try:
            return datetime.fromisoformat(v) if v else None
        except ValueError:
            return None

    def toggle(self):
        rs = self.running_start()
        if rs is None:
            db.set_settings(self.app.con, {"running_start": datetime.now().isoformat(timespec="seconds"),
                                           "running_category": "", "running_note": ""})
            self.refresh()
            return
        now = datetime.now()
        s = db.get_settings(self.app.con)
        dlg = EntryDialog(self.app, "stop", d=rs.date(), start=rs.strftime("%H:%M"),
                          end=now.strftime("%H:%M"), category=s.get("running_category", ""),
                          description=s.get("running_note", ""))
        self.wait_window(dlg)
        if dlg.result is None:
            return  # keep running
        if dlg.result != "discard":
            r = dlg.result
            db.add_entry(self.app.con, r["date"], r["start"], r["end"], r["category"],
                         r["description"], r["rate"])
        db.set_settings(self.app.con, {"running_start": "", "running_category": "", "running_note": ""})
        self.app.refresh_all()

    def add_manual(self):
        dlg = EntryDialog(self.app, "add")
        self.wait_window(dlg)
        if isinstance(dlg.result, dict):
            r = dlg.result
            db.add_entry(self.app.con, r["date"], r["start"], r["end"], r["category"],
                         r["description"], r["rate"])
            self.app.refresh_all()

    def _tick(self):
        rs = self.running_start()
        if rs:
            secs = int((datetime.now() - rs).total_seconds())
            h, rem = divmod(max(secs, 0), 3600)
            self.v_elapsed.set(f"{h:02d}:{rem // 60:02d}:{rem % 60:02d}")
        self.after(1000, self._tick)

    def refresh(self):
        con, today = self.app.con, date.today()
        rs = self.running_start()
        if rs:
            self.v_status.set(f"Working since {rs.strftime('%I:%M %p').lstrip('0')}"
                              + ("" if rs.date() == today else f" on {P.fmt_date(rs.date())}"))
            self.btn.configure(text="■  Stop", bg=RED, activebackground="#a31515")
        else:
            self.v_status.set("Not clocked in")
            self.v_elapsed.set("00:00:00")
            self.btn.configure(text="▶  Start", bg=GREEN, activebackground="#23692a")

        s = db.get_settings(con)
        monday = today - timedelta(days=today.weekday())
        p_start, p_end = P.billing_period_for(today, P.parse_days(s.get("invoice_due_days")))
        ranges = [(today, today, ""), (monday, monday + timedelta(days=6), ""),
                  (p_start, p_end, f"{p_start:%m/%d} – {p_end:%m/%d}")]
        for (box, v1, v2), (a, b, label) in zip(self.stat_vars, ranges):
            summ = reports.billable_totals(con, a, b)
            v1.set(P.fmt_hm(summ["total_minutes"]))  # elapsed (exact)
            v2.set(f"{summ['total_hours']:.2f} billable h  ·  {P.money(summ['total_amount'])}")
            if label:
                box.configure(text=f"This pay period ({label})")

        self.tree.delete(*self.tree.get_children())
        for e in db.get_entries(con, today, today):
            self.tree.insert("", "end", iid=str(e["id"]), values=(
                f"{P.fmt_time(e['start'])} – {P.fmt_time(e['end'])}", P.fmt_hm(e["minutes"]),
                e["category"], e["description"]))


# ================================================================= entries tab
class EntriesTab(ttk.Frame):
    def __init__(self, nb, app):
        super().__init__(nb, padding=12)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.v_from, self.v_to = tk.StringVar(), tk.StringVar()
        ttk.Label(bar, text="From").pack(side="left")
        ttk.Entry(bar, textvariable=self.v_from, width=11).pack(side="left", padx=4)
        ttk.Label(bar, text="To").pack(side="left")
        ttk.Entry(bar, textvariable=self.v_to, width=11).pack(side="left", padx=4)
        ttk.Button(bar, text="Show", command=self.refresh).pack(side="left", padx=4)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        for text, cmd in (("This week", self.this_week), ("This pay period", lambda: self.period(0)),
                          ("Last pay period", lambda: self.period(-1)), ("All", self.show_all)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=2)

        fr, self.tree = make_tree(self, [
            ("date", "Date", 95, "w", False), ("start", "Start", 75, "w", False),
            ("end", "End", 75, "w", False), ("hm", "Elapsed", 70, "w", False),
            ("hrs", "≈ Hours", 60, "e", False), ("cat", "Category", 160, "w", False),
            ("desc", "Work performed", 380, "w", True)], height=18, selectmode="extended")
        fr.grid(row=1, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.tree.bind("<Delete>", lambda e: self.delete())

        foot = ttk.Frame(self)
        foot.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(foot, text="Add", command=self.app.timer.add_manual).pack(side="left")
        ttk.Button(foot, text="Edit", command=self.edit).pack(side="left", padx=4)
        ttk.Button(foot, text="Delete", command=self.delete).pack(side="left")
        ttk.Button(foot, text="Export to Excel…", command=self.export).pack(side="left", padx=12)
        self.v_total = tk.StringVar()
        ttk.Label(foot, textvariable=self.v_total, font=(FONT, 10, "bold")).pack(side="right")
        self.period(0)

    def _set(self, a, b):
        self.v_from.set(P.fmt_date(a) if a else "")
        self.v_to.set(P.fmt_date(b) if b else "")
        self.refresh()

    def this_week(self):
        m, _ = P.week_of(date.today())
        self._set(m, m + timedelta(days=6))

    def period(self, step):
        days = P.parse_days(db.get_settings(self.app.con).get("invoice_due_days"))
        a, b = P.billing_period_for(date.today(), days)
        if step:
            a, b = P.shift_period(a, b, days, step)
        self._set(a, b)

    def show_all(self):
        self._set(None, None)

    def refresh(self):
        try:
            a = P.parse_date(self.v_from.get()) if self.v_from.get().strip() else None
            b = P.parse_date(self.v_to.get()) if self.v_to.get().strip() else None
        except ValueError as ex:
            messagebox.showerror("Date", str(ex), parent=self)
            return
        entries = db.get_entries(self.app.con, a, b)
        self.tree.delete(*self.tree.get_children())
        for e in entries:
            self.tree.insert("", "end", iid=str(e["id"]), values=(
                P.fmt_date(e["date"]), P.fmt_time(e["start"]), P.fmt_time(e["end"]),
                P.fmt_hm(e["minutes"]), f"{P.hours(e['minutes']):.2f}", e["category"],
                e["description"].replace("\n", " ")))
        if entries:
            self.tree.see(str(entries[-1]["id"]))
        summ = reports.billable_totals(self.app.con, a, b)
        self.v_total.set(f"{len(entries)} entries   ·   Elapsed {P.fmt_hm(summ['total_minutes'])}   ·   "
                         f"Billable {summ['total_hours']:.2f} h   ·   {P.money(summ['total_amount'])}")

    def edit(self):
        sel = self.tree.selection()
        if sel:
            self.app.edit_entry(sel[0])

    def delete(self):
        sel = self.tree.selection()
        if sel and messagebox.askyesno("Delete", f"Delete {len(sel)} selected entr"
                                       f"{'y' if len(sel) == 1 else 'ies'}?", parent=self):
            for iid in sel:
                db.delete_entry(self.app.con, int(iid))
            self.app.refresh_all()

    def export(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".xlsx",
                                            filetypes=[("Excel", "*.xlsx")],
                                            initialfile=f"Time_Log_{date.today():%m-%d-%y}.xlsx")
        if not path:
            return
        try:
            a = P.parse_date(self.v_from.get()) if self.v_from.get().strip() else None
            b = P.parse_date(self.v_to.get()) if self.v_to.get().strip() else None
            excel_io.export_entries(db.get_entries(self.app.con, a, b), path,
                                    reports.billable_totals(self.app.con, a, b))
            reports.open_file(path)
        except Exception as ex:  # noqa: BLE001 - show any problem to the user
            messagebox.showerror("Export failed", str(ex), parent=self)


# ================================================================= reports tab
class ReportsTab(ttk.Frame):
    def __init__(self, nb, app):
        super().__init__(nb, padding=12)
        self.app = app
        self.columnconfigure((0, 1), weight=1, uniform="c")
        self.rowconfigure(0, weight=1)
        today = date.today()

        # ---- weekly
        w = ttk.LabelFrame(self, text="Weekly report (Mon – Fri)", padding=10)
        w.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        w.columnconfigure(0, weight=1)
        self.week_monday, _ = P.week_of(today)
        nav = ttk.Frame(w)
        nav.grid(row=0, column=0, sticky="ew")
        ttk.Button(nav, text="◀", width=3, command=lambda: self.move_week(-1)).pack(side="left")
        self.v_week = tk.StringVar()
        ttk.Label(nav, textvariable=self.v_week, font=(FONT, 11, "bold"), width=24,
                  anchor="center").pack(side="left", padx=6)
        ttk.Button(nav, text="▶", width=3, command=lambda: self.move_week(1)).pack(side="left")
        ttk.Button(nav, text="This week", command=self.this_week).pack(side="left", padx=8)
        fr, self.wtree = make_tree(w, [
            ("cat", "Category", 170, "w", True), ("hm", "Elapsed", 70, "w", False),
            ("hrs", "Billable h", 70, "e", False), ("amt", "Amount", 80, "e", False)], height=9)
        fr.grid(row=1, column=0, sticky="nsew", pady=8)
        w.rowconfigure(1, weight=1)
        ttk.Label(w, text="Notes / plans for next week (optional)").grid(row=2, column=0, sticky="w")
        self.notes = tk.Text(w, height=4, wrap="word", font=(FONT, 10))
        self.notes.grid(row=3, column=0, sticky="ew", pady=(2, 8))
        ttk.Button(w, text="Generate weekly report", command=self.make_weekly).grid(row=4, column=0, sticky="e")

        # ---- invoice
        iv = ttk.LabelFrame(self, text="Invoice for billing period", padding=10)
        iv.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        iv.columnconfigure(1, weight=1)
        nav = ttk.Frame(iv)
        nav.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Button(nav, text="◀", width=3, command=lambda: self.move_period(-1)).pack(side="left")
        self.v_pstart, self.v_pend = tk.StringVar(), tk.StringVar()
        ttk.Entry(nav, textvariable=self.v_pstart, width=11).pack(side="left", padx=(6, 2))
        ttk.Label(nav, text="–").pack(side="left")
        ttk.Entry(nav, textvariable=self.v_pend, width=11).pack(side="left", padx=(2, 6))
        ttk.Button(nav, text="▶", width=3, command=lambda: self.move_period(1)).pack(side="left")
        ttk.Button(nav, text="Update", command=self.refresh_invoice).pack(side="left", padx=4)
        ttk.Button(nav, text="Current", command=self.current_period).pack(side="left")

        self.v_num, self.v_idate, self.v_due = tk.StringVar(), tk.StringVar(), tk.StringVar()
        ttk.Label(iv, text="Invoice #").grid(row=1, column=0, sticky="w", pady=(8, 2))
        ttk.Entry(iv, textvariable=self.v_num, width=12).grid(row=1, column=1, sticky="w", pady=(8, 2))
        ttk.Label(iv, text="Invoice date").grid(row=2, column=0, sticky="w")
        ttk.Entry(iv, textvariable=self.v_idate, width=12).grid(row=2, column=1, sticky="w")
        ttk.Label(iv, textvariable=self.v_due, foreground="#555").grid(row=3, column=0, columnspan=2, sticky="w", pady=4)
        fr, self.itree = make_tree(iv, [
            ("line", "Description", 170, "w", True), ("hrs", "Billable h", 70, "e", False),
            ("rate", "Rate", 60, "e", False), ("amt", "Amount", 80, "e", False)], height=7)
        fr.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=4)
        iv.rowconfigure(4, weight=1)
        self.v_inote = tk.StringVar()
        note = ttk.Label(iv, textvariable=self.v_inote, foreground="#777", justify="left", wraplength=440)
        note.grid(row=5, column=0, columnspan=2, sticky="ew")
        # re-wrap the note to whatever width the panel has, so it never runs off the edge
        note.bind("<Configure>", lambda e: note.configure(wraplength=max(e.width - 4, 200)))
        ttk.Button(iv, text="Generate invoice", command=self.make_invoice).grid(row=6, column=1, sticky="e", pady=(8, 0))

        # ---- bottom
        bottom = ttk.Frame(self)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.v_pdf = tk.BooleanVar(value=db.get_settings(app.con).get("save_pdf_too") == "1")
        ttk.Checkbutton(bottom, text="Also save a PDF copy (uses Word)", variable=self.v_pdf,
                        command=lambda: db.set_settings(app.con, {"save_pdf_too": "1" if self.v_pdf.get() else "0"})
                        ).pack(side="left")
        ttk.Button(bottom, text="Open reports folder",
                   command=lambda: open_path(reports.output_dir(db.get_settings(app.con), ""))
                   ).pack(side="right")
        self.current_period(refresh=False)
        self.refresh()

    # -- weekly
    def move_week(self, step):
        self.week_monday += timedelta(days=7 * step)
        self.refresh_week()

    def this_week(self):
        self.week_monday, _ = P.week_of(date.today())
        self.refresh_week()

    def refresh_week(self):
        fri = self.week_monday + timedelta(days=4)
        self.v_week.set(f"{self.week_monday:%m/%d/%Y} – {fri:%m/%d/%Y}")
        summ = reports.summarize(self.app.con, self.week_monday, fri)
        t = self.wtree
        t.delete(*t.get_children())
        for l in summ["lines"]:
            t.insert("", "end", values=(l["name"], P.fmt_hm(l["minutes"]), f"{l['hours']:.2f}", P.money(l["amount"])))
        t.insert("", "end", values=("TOTAL", P.fmt_hm(summ["total_minutes"]),
                                    f"{summ['total_hours']:.2f}", P.money(summ["total_amount"])))

    def make_weekly(self):
        fri = self.week_monday + timedelta(days=4)
        try:
            path, pdf, _ = reports.generate_weekly(self.app.con, self.week_monday, fri,
                                                   notes=self.notes.get("1.0", "end-1c").strip(),
                                                   pdf=self.v_pdf.get())
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("Weekly report", str(ex), parent=self)
            return
        self.app.status(f"Saved {os.path.basename(pdf or path)}")

    # -- invoice
    def _due_days(self):
        return P.parse_days(db.get_settings(self.app.con).get("invoice_due_days"))

    def current_period(self, refresh=True):
        a, b = P.billing_period_for(date.today(), self._due_days())
        self._set_period(a, b, refresh)

    def _set_period(self, a, b, refresh=True):
        self.v_pstart.set(P.fmt_date(a))
        self.v_pend.set(P.fmt_date(b))
        self.v_idate.set(P.fmt_date(b))
        if refresh:
            self.refresh_invoice()

    def _period(self):
        return P.parse_date(self.v_pstart.get()), P.parse_date(self.v_pend.get())

    def move_period(self, step):
        try:
            a, b = self._period()
        except ValueError:
            a, b = P.billing_period_for(date.today(), self._due_days())
        self._set_period(*P.shift_period(a, b, self._due_days(), step))

    def refresh_invoice(self):
        s = db.get_settings(self.app.con)
        self.v_num.set(reports.invoice_number(s))
        t = self.itree
        t.delete(*t.get_children())
        try:
            a, b = self._period()
        except ValueError as ex:
            self.v_due.set(str(ex))
            return
        pay = P.payment_date_for(b, self._due_days(), P.parse_days(s.get("payment_days")))
        self.v_due.set(f"Due {P.fmt_date(b)}" + (f"   ·   Expected payment {P.fmt_date(pay)}" if pay else ""))
        summ = reports.summarize(self.app.con, a, b, group_by_invoice_line=True)
        for l in summ["lines"]:
            t.insert("", "end", values=(l["name"], f"{l['hours']:.2f}", l["rate_text"], P.money(l["amount"])))
        t.insert("", "end", values=("TOTAL", f"{summ['total_hours']:.2f}", summ["rate"], P.money(summ["total_amount"])))
        self.v_inote.set(f"Elapsed time: {P.fmt_hm(summ['total_minutes'])} ({summ['elapsed_hours']:.3f} h). "
                         "Billable h = each line's time rounded once to 2 decimals; amount = billable h × rate. "
                         "Lines follow each category's \"invoice line\" in Settings.")

    def make_invoice(self):
        try:
            a, b = self._period()
            idate = P.parse_date(self.v_idate.get())
        except ValueError as ex:
            messagebox.showerror("Invoice", str(ex), parent=self)
            return
        number = self.v_num.get().strip()
        if not number:
            messagebox.showerror("Invoice", "Enter an invoice number.", parent=self)
            return
        if b > date.today() and not messagebox.askyesno(
                "Period not over yet", f"This billing period runs until {P.fmt_date(b)}.\n"
                "Create the invoice now anyway?", parent=self):
            return
        prev = self.app.con.execute("SELECT number FROM invoices WHERE period_start=? AND period_end=?",
                                    (a.isoformat(), b.isoformat())).fetchone()
        if prev and not messagebox.askyesno(
                "Already invoiced", f"Invoice #{prev['number']} was already made for this period.\n"
                "Make another one?", parent=self):
            return
        if number.isdigit():
            # keep the counter in step if the number was typed in by hand
            db.set_settings(self.app.con, {"next_invoice_number": number})
        try:
            path, pdf, summ = reports.generate_invoice(self.app.con, a, b, idate, number, pdf=self.v_pdf.get())
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("Invoice", str(ex), parent=self)
            return
        self.app.status(f"Saved invoice #{number}: {P.money(summ['total_amount'])}  →  {os.path.basename(pdf or path)}")
        self.refresh_invoice()

    def refresh(self):
        self.refresh_week()
        self.refresh_invoice()


# ================================================================ settings tab
SETTING_FIELDS = [
    ("Your info (top of the invoice)", [
        ("my_name", "Name"), ("my_address1", "Address line 1"), ("my_address2", "Address line 2"),
        ("my_phone", "Phone"), ("my_email", "Email"), ("payable_to", "Checks payable to")]),
    ("Bill to", [
        ("client_name", "Client name"), ("client_location", "Client location"),
        ("service_description", "Service (\"For:\")")]),
    ("Pay & schedule", [
        ("hourly_rate", "Hourly rate ($)"), ("next_invoice_number", "Next invoice #"),
        ("invoice_number_digits", "Invoice # digits"),
        ("invoice_due_days", "Invoices due on days"), ("payment_days", "Paid on days")]),
    ("Files", [
        ("output_folder", "Save reports to"), ("invoice_file_name", "Invoice file name"),
        ("weekly_file_name", "Weekly file name")]),
]
HINTS = {
    "invoice_due_days": "e.g. 15, 31  (31 = last day of the month)",
    "payment_days": "e.g. 20, 5  (in the same order as the due days)",
    "output_folder": "blank = the app's output folder",
    "invoice_file_name": "{name_nospace} {mm} {dd} {yy} {yyyy}",
    "payable_to": "blank = your name",
    "hourly_rate": "applies to new entries",
}


class SettingsTab(ttk.Frame):
    def __init__(self, nb, app):
        super().__init__(nb, padding=12)
        self.app = app
        self.vars = {}
        self.columnconfigure((0, 1), weight=1, uniform="c")
        self.rowconfigure(0, weight=1)

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.columnconfigure(0, weight=1)
        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        for gi, (title, fields) in enumerate(SETTING_FIELDS):
            # "Files" sits in the right column (row 1) so the left column fits a 700 px window
            parent, row = (right, 1) if title == "Files" else (left, gi)
            box = ttk.LabelFrame(parent, text=title, padding=(10, 4))
            box.grid(row=row, column=0, sticky="ew", pady=(8, 0) if parent is right else (0, 6))
            box.columnconfigure(1, weight=1)
            for fi, (key, label) in enumerate(fields):
                ttk.Label(box, text=label).grid(row=fi * 2, column=0, sticky="w", padx=(0, 8), pady=1)
                v = tk.StringVar()
                self.vars[key] = v
                cell = ttk.Frame(box)
                cell.grid(row=fi * 2, column=1, sticky="ew", pady=1)
                cell.columnconfigure(0, weight=1)
                ttk.Entry(cell, textvariable=v).grid(row=0, column=0, sticky="ew")
                if key == "output_folder":
                    ttk.Button(cell, text="Browse…", command=self.browse).grid(row=0, column=1, padx=(4, 0))
                if key in HINTS:
                    ttk.Label(box, text=HINTS[key], foreground="#888", font=(FONT, 8)).grid(
                        row=fi * 2 + 1, column=1, sticky="w")

        cbox = ttk.LabelFrame(right, text="Work categories", padding=10)
        cbox.grid(row=0, column=0, sticky="nsew")
        cbox.columnconfigure(0, weight=1)
        cbox.rowconfigure(1, weight=1)
        ttk.Label(cbox, text="\"Invoice line\" lets several categories share one line on the invoice.",
                  foreground="#777", wraplength=380).grid(row=0, column=0, columnspan=2, sticky="w")
        fr, self.ctree = make_tree(cbox, [
            ("name", "Category", 160, "w", True), ("line", "Invoice line", 150, "w", True),
            ("on", "Shown", 55, "center", False)], height=8)
        fr.grid(row=1, column=0, sticky="nsew", pady=6)
        self.ctree.bind("<Double-1>", lambda e: self.edit_cat())
        cb = ttk.Frame(cbox)
        cb.grid(row=1, column=1, sticky="n", padx=(6, 0), pady=6)
        for text, cmd in (("Add", self.add_cat), ("Edit", self.edit_cat), ("Hide/Show", self.toggle_cat),
                          ("Remove", self.remove_cat), ("Move up", lambda: self.move_cat(-1)),
                          ("Move down", lambda: self.move_cat(1))):
            ttk.Button(cb, text=text, width=11, command=cmd).pack(pady=2)

        tools = ttk.LabelFrame(right, text="Data", padding=10)
        tools.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(tools, text="Import from Excel…", command=self.import_excel).pack(side="left")
        ttk.Button(tools, text="Open templates folder",
                   command=lambda: open_path(reports.TEMPLATE_DIR)).pack(side="left", padx=6)
        ttk.Button(tools, text="Open data folder",
                   command=lambda: open_path(db.DATA_DIR)).pack(side="left")

        save = ttk.Frame(self)
        save.grid(row=1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(save, text="Undo changes", command=self.refresh).pack(side="left", padx=6)
        ttk.Button(save, text="Save settings", command=self.save).pack(side="left")
        self.refresh()

    # -- general
    def refresh(self):
        s = db.get_settings(self.app.con)
        for k, v in self.vars.items():
            v.set(s.get(k, ""))
        self.cats = db.get_categories(self.app.con)
        self._fill_cats()

    def browse(self):
        p = filedialog.askdirectory(parent=self)
        if p:
            self.vars["output_folder"].set(p)

    def save(self):
        vals = {k: v.get().strip() for k, v in self.vars.items()}
        try:
            float(vals["hourly_rate"].replace("$", ""))
        except ValueError:
            messagebox.showerror("Settings", "Hourly rate should be a number, like 40.00", parent=self)
            return
        vals["hourly_rate"] = vals["hourly_rate"].replace("$", "")
        due, pay = P.parse_days(vals["invoice_due_days"]), P.parse_days(vals["payment_days"])
        if not due:
            messagebox.showerror("Settings", "Enter at least one invoice due day, like 15, 31", parent=self)
            return
        if pay and len(pay) != len(due):
            messagebox.showerror("Settings", "Give one payment day for each due day.", parent=self)
            return
        if not self.cats:
            messagebox.showerror("Settings", "Keep at least one work category.", parent=self)
            return
        db.set_settings(self.app.con, vals)
        db.save_categories(self.app.con, self.cats)
        self.app.refresh_all()
        self.app.status("Settings saved")

    # -- categories (edited in memory, written on Save)
    def _fill_cats(self, select=None):
        t = self.ctree
        t.delete(*t.get_children())
        for i, c in enumerate(self.cats):
            t.insert("", "end", iid=str(i), values=(c["name"], c.get("invoice_line") or c["name"],
                                                    "yes" if c.get("active", 1) else "hidden"))
        if select is not None and 0 <= select < len(self.cats):
            t.selection_set(str(select))
            t.focus(str(select))

    def _sel(self):
        s = self.ctree.selection()
        return int(s[0]) if s else None

    def _cat_dialog(self, name="", line=""):
        win = tk.Toplevel(self)
        win.title("Category")
        win.transient(self.app)
        f = ttk.Frame(win, padding=14)
        f.pack(fill="both", expand=True)
        vn, vl = tk.StringVar(value=name), tk.StringVar(value=line)
        ttk.Label(f, text="Category name").grid(row=0, column=0, sticky="w", pady=3)
        e = ttk.Entry(f, textvariable=vn, width=34)
        e.grid(row=0, column=1, pady=3)
        ttk.Label(f, text="Invoice line").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(f, textvariable=vl, width=34).grid(row=1, column=1, pady=3)
        ttk.Label(f, text="Leave blank to use the category name", foreground="#888").grid(row=2, column=1, sticky="w")
        out = {}

        def ok(*_):
            n = vn.get().strip()
            if not n:
                return
            out["name"], out["line"] = n, vl.get().strip() or n
            win.destroy()

        b = ttk.Frame(f)
        b.grid(row=3, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Cancel", command=win.destroy).pack(side="left", padx=4)
        ttk.Button(b, text="OK", command=ok).pack(side="left")
        win.bind("<Return>", ok)
        centered(win, self.app)
        win.grab_set()
        e.focus_set()
        self.wait_window(win)
        return out or None

    def add_cat(self):
        r = self._cat_dialog()
        if r:
            if any(c["name"].lower() == r["name"].lower() for c in self.cats):
                messagebox.showerror("Category", "That category already exists.", parent=self)
                return
            self.cats.append({"name": r["name"], "invoice_line": r["line"], "active": 1})
            self._fill_cats(len(self.cats) - 1)

    def edit_cat(self):
        i = self._sel()
        if i is None:
            return
        c = self.cats[i]
        r = self._cat_dialog(c["name"], c.get("invoice_line") or c["name"])
        if r:
            c["name"], c["invoice_line"] = r["name"], r["line"]
            self._fill_cats(i)

    def toggle_cat(self):
        i = self._sel()
        if i is not None:
            self.cats[i]["active"] = 0 if self.cats[i].get("active", 1) else 1
            self._fill_cats(i)

    def remove_cat(self):
        i = self._sel()
        if i is None:
            return
        name = self.cats[i]["name"]
        used = self.app.con.execute("SELECT COUNT(*) FROM entries WHERE category=?", (name,)).fetchone()[0]
        if used:
            if messagebox.askyesno("Category in use",
                                   f"{used} entries use \"{name}\". Hide it from the list instead?\n"
                                   "(Hidden categories keep their history.)", parent=self):
                self.cats[i]["active"] = 0
                self._fill_cats(i)
            return
        del self.cats[i]
        self._fill_cats(min(i, len(self.cats) - 1))

    def move_cat(self, step):
        i = self._sel()
        if i is None or not 0 <= i + step < len(self.cats):
            return
        self.cats[i], self.cats[i + step] = self.cats[i + step], self.cats[i]
        self._fill_cats(i + step)

    def import_excel(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Excel", "*.xlsx *.xlsm")])
        if not path:
            return
        try:
            r = excel_io.import_tracker(self.app.con, path)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("Import", f"Couldn't import that file:\n{ex}", parent=self)
            return
        msg = f"Added {r['added']} entries."
        if r["duplicates"]:
            msg += f"\nSkipped {r['duplicates']} already in the app."
        if r["incomplete"]:
            msg += f"\nSkipped {r['incomplete']} rows missing a start or end time."
        if r["new_categories"]:
            msg += "\nNew categories: " + ", ".join(r["new_categories"])
        if r["running_started"]:
            msg += f"\nToday's open entry started the timer at {r['running_started']:%I:%M %p}."
        messagebox.showinfo("Import", msg, parent=self)
        self.app.refresh_all()


# ======================================================================= app
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1040x700")
        self.minsize(900, 600)
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure(".", font=(FONT, 10))
        style.configure("Treeview", rowheight=24)
        style.configure("TNotebook.Tab", padding=(16, 6), font=(FONT, 10, "bold"))

        self.con = db.connect()
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.timer = TimerTab(self.nb, self)
        self.entries = EntriesTab(self.nb, self)
        self.reports = ReportsTab(self.nb, self)
        self.settings = SettingsTab(self.nb, self)
        for tab, name in ((self.timer, "  Timer  "), (self.entries, "  Entries  "),
                          (self.reports, "  Reports & Invoice  "), (self.settings, "  Settings  ")):
            self.nb.add(tab, text=name)
        self.v_status = tk.StringVar()
        ttk.Label(self, textvariable=self.v_status, foreground="#555", padding=(10, 4)).pack(fill="x")
        self.nb.bind("<<NotebookTabChanged>>", self._tab_changed)
        if not db.get_settings(self.con).get("my_name"):
            self.nb.select(self.settings)
            self.status("Welcome! Fill in your details on the Settings tab, then click Save settings.")

    def _tab_changed(self, _=None):
        tab = self.nametowidget(self.nb.select())
        if tab in (self.timer, self.entries, self.reports):
            tab.refresh()

    def status(self, text):
        self.v_status.set(text)

    def refresh_all(self):
        self.timer.refresh()
        self.entries.refresh()
        self.reports.refresh()

    def edit_entry(self, iid):
        if not iid:
            return
        e = db.get_entry(self.con, int(iid))
        if not e:
            return
        dlg = EntryDialog(self, "edit", d=date.fromisoformat(e["date"]), start=e["start"], end=e["end"],
                          category=e["category"], description=e["description"], rate=e["rate"])
        self.wait_window(dlg)
        if isinstance(dlg.result, dict):
            r = dlg.result
            db.update_entry(self.con, e["id"], r["date"], r["start"], r["end"], r["category"],
                            r["description"], r["rate"])
            self.refresh_all()


def main():
    try:  # crisp text on high-resolution Windows screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001 - not Windows, or older Windows
        pass
    App().mainloop()
