#!/usr/bin/env python3
"""
student_tool.py — TNE30024 Student Portfolio Tool
===================================================
A GUI application that lets a student:
  1. Connect to Canvas with their own API token
  2. Download their current grades
  3. See their Current result, Best Possible result, and Minimum Pass
  4. Run "what-if" scenarios by choosing hypothetical grades for any task

Requirements
------------
  pip install requests
  (tkinter is included in standard Python)

Usage
-----
  python student_tool.py [--toml tne30024.toml] [--token T] [--course-id N]
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, scrolledtext, ttk
from typing import Dict, List, Optional, Tuple

try:
    from portfolio_lib import (
        CanvasAPIError,
        CanvasClient,
        PortfolioCalculator,
        PortfolioConfig,
        PortfolioResult,
        RateLimitError,
        grade_label,
        MAX_GRADE,
        GRADE_LABELS,
    )
except ImportError as exc:
    print(f"[ERROR] Cannot import portfolio_lib: {exc}")
    sys.exit(1)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Colour palette
# ─────────────────────────────────────────────────────────────────────────────

GRADE_BG: Dict[str, str] = {
    "X":   "#FFCCCC",
    "✔":   "#FFFFFF",
    "C":   "#FFFACD",
    "D":   "#D4EDDA",
    "HD":  "#CCE5FF",
    "HD+": "#9FC5E8",
    "HD++":"#6FA8DC",
}
GRADE_FG: Dict[str, str] = {
    "X": "#990000", "✔": "#333333", "C": "#666600",
    "D": "#1a5e2a", "HD": "#003d80", "HD+": "#002d60", "HD++": "#001d40",
}
BAND_BG: Dict[str, str] = {
    "N": "#FFCCCC", "P": "#FFFFFF", "C": "#FFFACD",
    "D": "#D4EDDA", "HD": "#CCE5FF",
}

ALL_GRADE_OPTIONS: List[str] = list(GRADE_LABELS.values())   # X ✔ C D HD HD+ HD++
BINARY_OPTIONS: List[str] = ["X", "✔"]

_TOML_DEFAULT = "tne30024.toml"


# ─────────────────────────────────────────────────────────────────────────────
# Download helper (runs in a background thread)
# ─────────────────────────────────────────────────────────────────────────────

def _label_to_score(lbl: str) -> int:
    inv = {v: k for k, v in GRADE_LABELS.items()}
    return inv.get(lbl, 0)


def download_grades(
    client: CanvasClient,
    course_id: int,
    config: PortfolioConfig,
    my_canvas_id: Optional[int] = None,
) -> Tuple[str, str, Dict[str, int]]:
    """
    Fetch the logged-in student's grades.

    Returns (student_name, student_id, {assessment_name: score})
    """
    # ── Who am I? ─────────────────────────────────────────────────────────
    me = client.whoami()
    my_id_str = str(me.get("sis_user_id") or me.get("login_id") or "")
    my_canvas_id = me["id"]
    my_name = me.get("sortable_name") or me.get("name") or "Unknown"

    # ── Get assignment IDs from Canvas ────────────────────────────────────
    from portfolio_lib import CanvasGradeMapper
    mapper = CanvasGradeMapper(config)
    canvas_assignments = client.get_assignments(course_id)

    id_to_name: Dict[int, str] = {}
    for ca in canvas_assignments:
        norm = mapper.normalise_col(ca.get("name", ""))
        adef = next(
            (a for a in config.assessments if a.canvas_column == norm), None
        )
        if adef:
            id_to_name[ca["id"]] = adef.name

    # ── Fetch my submissions ──────────────────────────────────────────────
    subs = client.get_student_submissions(
        course_id, str(my_canvas_id), list(id_to_name.keys())
    )

    scores: Dict[str, int] = {}
    for sub in subs:
        aid = sub["assignment_id"]
        if aid not in id_to_name:
            continue
        raw = sub.get("score")
        val = 0 if raw is None else max(0, min(MAX_GRADE, round(float(raw))))
        scores[id_to_name[aid]] = val

    return my_name, my_id_str, scores


# ─────────────────────────────────────────────────────────────────────────────
# Result panel helper
# ─────────────────────────────────────────────────────────────────────────────

def _fmt_result(r: PortfolioResult, label: str) -> str:
    band = r.grade_label
    fs = " (Freespin)" if r.freespin_used else ""
    return (
        f"{label}: Base={r.base_mark}  Bonus={r.bonus_mark}  "
        f"Total={r.total_mark}  Grade={band}{fs}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Main Application
# ─────────────────────────────────────────────────────────────────────────────

class StudentPortfolioApp(tk.Tk):
    def __init__(self, config: PortfolioConfig, args: argparse.Namespace):
        super().__init__()
        self.cfg = config
        self.calc = PortfolioCalculator(config)
        self._args = args

        self.title(f"{config.subject_code} Portfolio Calculator")
        self.resizable(True, True)
        self.minsize(900, 620)

        # State
        self._current_scores: Dict[str, int] = {}
        self._student_name = tk.StringVar(value="(not loaded)")
        self._student_id   = tk.StringVar(value="")
        self._status_var   = tk.StringVar(value="Enter Canvas details and click Fetch.")

        # What-if combobox vars: assessment_name → StringVar
        self._whatif_vars: Dict[str, tk.StringVar] = {}

        self._build_ui()
        self._apply_defaults()

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_header()
        self._build_body()
        self._build_footer()

    def _build_header(self):
        hdr = ttk.Frame(self, padding=8)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.columnconfigure(1, weight=1)
        hdr.columnconfigure(3, weight=1)

        ttk.Label(hdr, text="Canvas URL:").grid(row=0, column=0, sticky="e", padx=4)
        self._url_var = tk.StringVar(value=self.cfg.canvas_base_url)
        ttk.Entry(hdr, textvariable=self._url_var, width=38).grid(
            row=0, column=1, sticky="ew", padx=4)

        ttk.Label(hdr, text="Course ID:").grid(row=0, column=2, sticky="e", padx=4)
        self._cid_var = tk.StringVar(
            value=str(self._args.course_id or self.cfg.canvas_course_id or ""))
        ttk.Entry(hdr, textvariable=self._cid_var, width=10).grid(
            row=0, column=3, sticky="w", padx=4)

        ttk.Label(hdr, text="API Token:").grid(row=1, column=0, sticky="e", padx=4)
        self._token_var = tk.StringVar(value=self._args.token or "")
        ttk.Entry(hdr, textvariable=self._token_var, show="*", width=38).grid(
            row=1, column=1, sticky="ew", padx=4)

        self._fetch_btn = ttk.Button(hdr, text="⬇  Fetch My Grades",
                                     command=self._fetch_async)
        self._fetch_btn.grid(row=1, column=2, columnspan=2, padx=8, pady=4, sticky="w")

        ttk.Separator(hdr, orient="horizontal").grid(
            row=2, column=0, columnspan=6, sticky="ew", pady=6)

        info = ttk.Frame(hdr)
        info.grid(row=3, column=0, columnspan=6, sticky="w")
        ttk.Label(info, text="Student:").pack(side="left", padx=4)
        ttk.Label(info, textvariable=self._student_name,
                  font=("", 10, "bold")).pack(side="left", padx=2)
        ttk.Label(info, text="  ID:").pack(side="left")
        ttk.Label(info, textvariable=self._student_id).pack(side="left", padx=2)

    def _build_body(self):
        nb = ttk.Notebook(self, padding=4)
        nb.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self._notebook = nb

        self._results_frame  = ttk.Frame(nb)
        self._whatif_frame   = ttk.Frame(nb)
        self._summary_frame  = ttk.Frame(nb)

        nb.add(self._results_frame, text="📋  Current Grades")
        nb.add(self._whatif_frame,  text="🎲  What-If")
        nb.add(self._summary_frame, text="📊  Summary")

        self._build_results_tab()
        self._build_whatif_tab()
        self._build_summary_tab()

    def _build_results_tab(self):
        f = self._results_frame
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)

        cols = ("Assessment", "Score", "Grade", "Freespin?")
        self._results_tree = ttk.Treeview(f, columns=cols, show="headings",
                                          selectmode="none")
        for c, w in zip(cols, (260, 70, 80, 80)):
            self._results_tree.heading(c, text=c)
            self._results_tree.column(c, width=w, anchor="center")
        self._results_tree.column("Assessment", anchor="w")

        sb = ttk.Scrollbar(f, orient="vertical",
                           command=self._results_tree.yview)
        self._results_tree.configure(yscrollcommand=sb.set)
        self._results_tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

        # Tag colours
        for lbl, bg in GRADE_BG.items():
            self._results_tree.tag_configure(f"grade_{lbl}", background=bg)

    def _build_whatif_tab(self):
        f = self._whatif_frame
        f.columnconfigure(1, weight=1)
        f.rowconfigure(1, weight=1)

        # Instructions
        inst = ttk.Label(
            f, wraplength=720,
            text=(
                "Adjust grades below to explore 'What-If' scenarios. "
                "Tasks with score X are those not yet submitted. "
                "The result updates instantly."
            ),
        )
        inst.grid(row=0, column=0, columnspan=3, sticky="w", padx=8, pady=6)

        # Scrollable canvas for the combo boxes
        canvas = tk.Canvas(f, borderwidth=0, highlightthickness=0)
        sb     = ttk.Scrollbar(f, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        canvas.grid(row=1, column=0, columnspan=2, sticky="nsew")
        sb.grid(row=1, column=2, sticky="ns")

        inner = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        # Header row
        for col, text in enumerate(("Assessment", "Current", "What-If", "Result Grade")):
            ttk.Label(inner, text=text, font=("", 9, "bold")).grid(
                row=0, column=col, padx=8, pady=4, sticky="w")

        self._whatif_inner = inner
        self._whatif_canvas = canvas
        self._whatif_result_labels: Dict[str, ttk.Label] = {}

        # Result box
        res_lf = ttk.LabelFrame(f, text="What-If Portfolio Result", padding=6)
        res_lf.grid(row=2, column=0, columnspan=3, sticky="ew", padx=8, pady=6)
        self._whatif_result_var = tk.StringVar(value="Load grades first.")
        ttk.Label(res_lf, textvariable=self._whatif_result_var,
                  font=("", 11, "bold")).pack(anchor="w")

    def _build_summary_tab(self):
        f = self._summary_frame
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)

        self._summary_text = scrolledtext.ScrolledText(
            f, width=80, height=20, state="disabled",
            font=("Courier New", 10),
        )
        self._summary_text.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

        btn_f = ttk.Frame(f)
        btn_f.grid(row=1, column=0, sticky="e", padx=6, pady=4)
        ttk.Button(btn_f, text="Refresh Summary",
                   command=self._refresh_summary).pack()

    def _build_footer(self):
        sf = ttk.Frame(self, padding=(6, 2))
        sf.grid(row=2, column=0, sticky="ew")
        ttk.Label(sf, textvariable=self._status_var,
                  foreground="#444").pack(side="left")

    # ── Defaults ─────────────────────────────────────────────────────────────

    def _apply_defaults(self):
        if self._args.token:
            self._token_var.set(self._args.token)
        if self._args.course_id:
            self._cid_var.set(str(self._args.course_id))
        if self._args.url:
            self._url_var.set(self._args.url)

    # ── Fetch grades (async) ─────────────────────────────────────────────────

    def _fetch_async(self):
        self._fetch_btn.configure(state="disabled")
        self._status_var.set("Downloading from Canvas …")
        t = threading.Thread(target=self._fetch_worker, daemon=True)
        t.start()

    def _fetch_worker(self):
        try:
            client = CanvasClient(
                self._url_var.get().strip(), self._token_var.get().strip()
            )
            cid = int(self._cid_var.get().strip())
            name, sid, scores = download_grades(client, cid, self.cfg)
            self.after(0, self._fetch_done, name, sid, scores, None)
        except (CanvasAPIError, RateLimitError, ValueError) as exc:
            self.after(0, self._fetch_done, "", "", {}, str(exc))
        except Exception as exc:
            self.after(0, self._fetch_done, "", "", {}, f"Unexpected error: {exc}")

    def _fetch_done(
        self,
        name: str,
        sid: str,
        scores: Dict[str, int],
        error: Optional[str],
    ):
        self._fetch_btn.configure(state="normal")
        if error:
            self._status_var.set(f"Error: {error}")
            messagebox.showerror("Download Failed", error)
            return
        self._current_scores = scores
        self._student_name.set(name)
        self._student_id.set(sid)
        self._status_var.set(f"Loaded {len(scores)} grades for {name}")
        self._populate_results()
        self._populate_whatif()
        self._refresh_summary()
        self._notebook.select(0)

    # ── Populate tabs ────────────────────────────────────────────────────────

    def _populate_results(self):
        tree = self._results_tree
        for item in tree.get_children():
            tree.delete(item)

        r = self.calc.calculate(self._current_scores)

        for a in self.cfg.assessments:
            sc = self._current_scores.get(a.name, 0)
            lbl = grade_label(sc)
            is_fs_task = r.freespin_used and r.freespin_task == a.name
            fs_str = "⚡ YES" if is_fs_task else ""
            tag = f"grade_{lbl}"
            tree.insert("", "end",
                        values=(a.display, sc, lbl, fs_str),
                        tags=(tag,))

    def _populate_whatif(self):
        inner = self._whatif_inner
        # Clear previous rows
        for w in inner.winfo_children():
            if int(w.grid_info().get("row", 0)) > 0:
                w.destroy()
        self._whatif_vars.clear()
        self._whatif_result_labels.clear()

        current = self._current_scores

        for row_idx, a in enumerate(self.cfg.assessments, start=1):
            sc = current.get(a.name, 0)
            current_lbl = grade_label(sc)

            # Assessment name
            ttk.Label(inner, text=a.display, width=32, anchor="w").grid(
                row=row_idx, column=0, padx=8, pady=2, sticky="w")

            # Current grade label
            bg = GRADE_BG.get(current_lbl, "#FFFFFF")
            fg = GRADE_FG.get(current_lbl, "#000000")
            tk.Label(inner, text=current_lbl, width=8,
                     bg=bg, fg=fg, relief="solid", bd=1).grid(
                row=row_idx, column=1, padx=6, pady=2)

            # What-if combobox
            var = tk.StringVar(value=current_lbl)
            self._whatif_vars[a.name] = var
            opts = BINARY_OPTIONS if not a.graded else ALL_GRADE_OPTIONS

            cb = ttk.Combobox(inner, textvariable=var, values=opts,
                              width=8, state="readonly")
            cb.grid(row=row_idx, column=2, padx=6, pady=2)
            cb.bind("<<ComboboxSelected>>", lambda e: self._recalc_whatif())

            # Result grade label (updates on change)
            res_lbl = tk.Label(inner, text="", width=8,
                               relief="solid", bd=1, anchor="center")
            res_lbl.grid(row=row_idx, column=3, padx=6, pady=2)
            self._whatif_result_labels[a.name] = res_lbl

        self._recalc_whatif()

    def _recalc_whatif(self):
        """Recompute the what-if result from current combobox states."""
        overrides = {
            name: _label_to_score(var.get())
            for name, var in self._whatif_vars.items()
        }
        r = self.calc.what_if(self._current_scores, overrides)

        # Update per-task result labels
        for a in self.cfg.assessments:
            lbl_widget = self._whatif_result_labels.get(a.name)
            if not lbl_widget:
                continue
            effective_score = overrides.get(a.name, self._current_scores.get(a.name, 0))
            lbl = grade_label(effective_score)
            bg = GRADE_BG.get(lbl, "#FFFFFF")
            fg = GRADE_FG.get(lbl, "#000000")
            lbl_widget.configure(text=lbl, bg=bg, fg=fg)

        band = r.grade_label
        fs_note = " (Freespin applied)" if r.freespin_used else ""
        self._whatif_result_var.set(
            f"Base: {r.base_mark}   Bonus: {r.bonus_mark}   "
            f"Total: {r.total_mark}   Grade: {band}{fs_note}"
        )

    def _refresh_summary(self):
        current  = self.calc.calculate(self._current_scores)
        best     = self.calc.best_possible(self._current_scores)
        min_pass = self.calc.minimum_pass(self._current_scores)

        lines = [
            f"{'=' * 56}",
            f"  {self.cfg.subject_name}  —  {self.cfg.term}",
            f"  Student: {self._student_name.get()}  ({self._student_id.get()})",
            f"{'=' * 56}",
            "",
            f"  {'SCENARIO':<24}  {'BASE':>6}  {'BONUS':>6}  {'TOTAL':>6}  {'GRADE':>5}",
            f"  {'-' * 52}",
            f"  {'Current':24}  {current.base_mark:6}  {current.bonus_mark:6}  "
            f"{current.total_mark:6}  {current.grade_label:>5}",
            f"  {'Best Possible (all max)':24}  {best.base_mark:6}  {best.bonus_mark:6}  "
            f"{best.total_mark:6}  {best.grade_label:>5}",
            f"  {'Min Pass (all ✔)':24}  {min_pass.base_mark:6}  {min_pass.bonus_mark:6}  "
            f"{min_pass.total_mark:6}  {min_pass.grade_label:>5}",
            "",
            f"{'=' * 56}",
            f"  GRADE BREAKDOWN (Current)",
            f"{'=' * 56}",
            f"  {'Assessment':<32}  {'Score':>5}  {'Label':>6}",
            f"  {'-' * 48}",
        ]

        for a in self.cfg.assessments:
            sc  = self._current_scores.get(a.name, 0)
            lbl = grade_label(sc)
            fs  = " ⚡" if (current.freespin_used and current.freespin_task == a.name) else ""
            lines.append(f"  {a.display + fs:<32}  {sc:5}  {lbl:>6}")

        lines += [
            "",
            f"  Summary  : {current.summary}",
            f"  Freespin : {'Used on ' + (current.freespin_task or '?') if current.freespin_used else 'Not needed'}",
            f"{'=' * 56}",
        ]

        text = "\n".join(lines)
        self._summary_text.configure(state="normal")
        self._summary_text.delete("1.0", "end")
        self._summary_text.insert("end", text)
        self._summary_text.configure(state="disabled")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="TNE30024 Student Portfolio Tool (GUI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--toml", default=_TOML_DEFAULT,
                   help=f"Rubric TOML file (default: {_TOML_DEFAULT})")
    p.add_argument("--token", default="",
                   help="Canvas API token (pre-fills the field)")
    p.add_argument("--course-id", type=int, default=None,
                   help="Canvas course ID (pre-fills the field)")
    p.add_argument("--url", default=None,
                   help="Canvas base URL (overrides TOML)")
    p.add_argument("--log-level", default="WARNING",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


def main():
    args = parse_args()
    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    try:
        config = PortfolioConfig.load(args.toml)
    except FileNotFoundError:
        print(f"[ERROR] TOML file not found: {args.toml}")
        sys.exit(1)
    except Exception as exc:
        print(f"[ERROR] Could not load TOML: {exc}")
        sys.exit(1)

    if args.url:
        config.canvas_base_url = args.url

    app = StudentPortfolioApp(config, args)
    app.mainloop()


if __name__ == "__main__":
    main()
