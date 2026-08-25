#!/usr/bin/env python3
"""
student_tool.py — TNE30024 Student Portfolio Tool (NiceGUI)
============================================================
A browser-based GUI application that lets a student:

  1. Enter their Canvas URL, Course ID and API token
  2. Download their current grades from Canvas
  3. See their full grade breakdown with colour-coded labels

  Tabs
  ────
  📋 Grades   — current grades, freespin indicator, portfolio result banner
  🎲 What-If  — change any grade to see the instant portfolio impact
  📊 Summary  — side-by-side Current / Best Possible / Minimum Pass scenarios

Usage
-----
  python student_tool.py [options]

  --toml FILE        Rubric TOML  (default: tne30024.toml)
  --token TOKEN      Pre-fill Canvas API token
  --course-id ID     Pre-fill Canvas course ID
  --url URL          Override Canvas base URL from TOML
  --port PORT        Web server port (default: 8080)
  --native           Run as a desktop window (no browser needed)
  --no-reload        Disable auto-reload on file changes

How to get a Canvas API token
  Canvas → Account (avatar) → Settings → + New Access Token
"""

from __future__ import annotations

import argparse
import sys
from typing import Any, Dict, List, Optional

from nicegui import app, run, ui

try:
    from portfolio_lib import (
        CanvasAPIError,
        CanvasClient,
        CanvasGradeMapper,
        PortfolioCalculator,
        PortfolioConfig,
        RateLimitError,
        grade_label,
        GRADE_LABELS,
        MAX_GRADE,
    )
except ImportError as exc:
    print(f"[ERROR] Cannot import portfolio_lib: {exc}")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# Grade colour palette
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
    "X":   "#7f0000",
    "✔":   "#333333",
    "C":   "#5c5200",
    "D":   "#1a4a2e",
    "HD":  "#003366",
    "HD+": "#002244",
    "HD++":"#001122",
}
SCENARIO_BG: Dict[str, str] = {
    "Current":       "#EBF5FB",
    "Best Possible": "#EAFAF1",
    "Min Pass (all ✔)": "#FEF9E7",
}

ALL_GRADE_OPTIONS: List[str] = list(GRADE_LABELS.values())   # X ✔ C D HD HD+ HD++
BINARY_OPTIONS:    List[str] = ["X", "✔"]

# JS function passed to aggrid :cellStyle — colours each grade cell
_CELL_STYLE_JS = (
    "(params) => {"
    "  const c = {'X':'#FFCCCC','✔':'#FFFFFF','C':'#FFFACD',"
    "             'D':'#D4EDDA','HD':'#CCE5FF','HD+':'#9FC5E8','HD++':'#6FA8DC'};"
    "  return {backgroundColor: c[params.value] || '#FFFFFF',"
    "          fontWeight:'bold', textAlign:'center', color:'#222'};"
    "}"
)

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _lbl_to_score(lbl: str) -> int:
    return {v: k for k, v in GRADE_LABELS.items()}.get(lbl, 0)


def _badge_html(lbl: str, extra_style: str = "") -> str:
    """Return an inline-styled HTML span for a grade label."""
    bg = GRADE_BG.get(lbl, "#FFFFFF")
    fg = GRADE_FG.get(lbl, "#333333")
    return (
        f'<span style="background:{bg};color:{fg};border:1px solid #aaa;'
        f"border-radius:5px;padding:2px 10px;font-weight:bold;"
        f'min-width:48px;display:inline-block;text-align:center;{extra_style}">'
        f"{lbl}</span>"
    )


def _banner_html(grade: str, base: int, bonus: int, total: int, fs_note: str) -> str:
    bg = GRADE_BG.get(grade, "#FFF")
    fg = GRADE_FG.get(grade, "#333")
    return (
        f'<div style="background:{bg};color:{fg};border-radius:8px;'
        f"padding:10px 18px;font-size:1.15em;font-weight:bold;"
        f'border:1px solid #aaa;">'
        f"Grade: {grade}  ·  Base: {base}  ·  Bonus: {bonus}  ·  Total: {total}"
        f"{fs_note}</div>"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Background download (runs in a thread via run.io_bound)
# ─────────────────────────────────────────────────────────────────────────────

def _fetch_canvas_grades(
    url: str,
    token: str,
    course_id: int,
    config: PortfolioConfig,
) -> tuple[str, str, Dict[str, int]]:
    """
    Synchronous function — called via run.io_bound so it doesn't block the
    NiceGUI event loop.

    Returns (student_name, sis_id, {assessment_name: grade_score})
    """
    client = CanvasClient(url, token)

    # Who am I?
    me = client.whoami()
    my_canvas_id = me["id"]
    my_name  = me.get("sortable_name") or me.get("name") or "Unknown"
    my_sid   = str(me.get("sis_user_id") or me.get("login_id") or "")

    # Map Canvas assignment names → assessment names from TOML
    mapper           = CanvasGradeMapper(config)
    canvas_asmts     = client.get_assignments(course_id)
    id_to_name: Dict[int, str] = {}
    for ca in canvas_asmts:
        norm = mapper.normalise_col(ca.get("name", ""))
        adef = next((a for a in config.assessments if a.canvas_column == norm), None)
        if adef:
            id_to_name[ca["id"]] = adef.name

    # Fetch my submissions
    subs = client.get_student_submissions(
        course_id, str(my_canvas_id), list(id_to_name.keys())
    )

    scores: Dict[str, int] = {}
    for sub in subs:
        aid = sub["assignment_id"]
        if aid not in id_to_name:
            continue
        raw = sub.get("score")
        scores[id_to_name[aid]] = (
            0 if raw is None else max(0, min(MAX_GRADE, round(float(raw))))
        )

    return my_name, my_sid, scores


# ─────────────────────────────────────────────────────────────────────────────
# Per-client page state
# ─────────────────────────────────────────────────────────────────────────────

class StudentApp:
    """
    Instantiated once per browser client.  Builds the entire NiceGUI page
    and owns all mutable state for that session.
    """

    def __init__(self, config: PortfolioConfig, args: argparse.Namespace):
        self.config = config
        self.calc   = PortfolioCalculator(config)
        self.args   = args

        # Runtime state
        self.current_scores: Dict[str, int] = {}
        self.student_name:   str = ""
        self.student_id:     str = ""

        # What-if widget refs
        self._wi_selects:    Dict[str, ui.select] = {}
        self._wi_eff_html:   Dict[str, ui.html]   = {}

        # Summary scenario label refs
        self._scenario_refs: Dict[str, Dict[str, ui.label]] = {}

        self._build_ui()

    # ── Page layout ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        ui.page_title(f"{self.config.subject_code} Portfolio")

        # Global page padding & max-width centring
        with ui.column().classes("w-full items-center q-pa-md gap-4"):
            self._build_header()
            self._build_notebook()

    # ── Header / connection card ──────────────────────────────────────────

    def _build_header(self) -> None:
        with ui.card().classes("w-full").style("max-width:920px"):

            # Title row
            with ui.row().classes("items-center gap-2 q-mb-sm"):
                ui.icon("school", size="2em").classes("text-primary")
                ui.label(self.config.subject_name).classes(
                    "text-h5 text-weight-bold"
                )
                ui.space()
                ui.label(self.config.term).classes("text-caption text-grey-6")

            # Connection inputs
            with ui.grid(columns=3).classes("w-full gap-3"):
                self._url_in = ui.input(
                    label="Canvas URL",
                    value=self.args.url or self.config.canvas_base_url,
                ).props("outlined dense").classes("col-span-1")

                self._cid_in = ui.input(
                    label="Course ID",
                    value=str(
                        self.args.course_id or self.config.canvas_course_id or ""
                    ),
                ).props("outlined dense").classes("col-span-1")

                self._tok_in = ui.input(
                    label="API Token",
                    value=self.args.token or "",
                    password=True,
                    password_toggle_button=True,
                ).props("outlined dense").classes("col-span-1")

            # Action row
            with ui.row().classes("items-center gap-4 q-mt-sm"):
                self._fetch_btn = ui.button(
                    "Fetch My Grades",
                    on_click=self._on_fetch,
                    icon="download",
                ).props("color=primary")

                self._spinner = ui.spinner("dots", size="md").classes("hidden")

                self._status_lbl = ui.label(
                    "Enter your Canvas details above, then click Fetch."
                ).classes("text-grey-7 text-body2")

    # ── Tab notebook ──────────────────────────────────────────────────────

    def _build_notebook(self) -> None:
        with ui.card().classes("w-full").style("max-width:920px"):

            with ui.tabs().classes("w-full") as self._tabs:
                self._tab_grades  = ui.tab("grades",  label="Grades",   icon="grade")
                self._tab_whatif  = ui.tab("whatif",  label="What-If",  icon="tune")
                self._tab_summary = ui.tab("summary", label="Summary",  icon="bar_chart")

            ui.separator()

            with ui.tab_panels(self._tabs, value=self._tab_grades).classes(
                "w-full"
            ):
                with ui.tab_panel(self._tab_grades):
                    self._build_grades_panel()

                with ui.tab_panel(self._tab_whatif):
                    self._build_whatif_panel()

                with ui.tab_panel(self._tab_summary):
                    self._build_summary_panel()

    # ── Grades panel ──────────────────────────────────────────────────────

    def _build_grades_panel(self) -> None:
        # Placeholder shown before data loads
        self._grades_ph = ui.label(
            "Your grades will appear here after fetching."
        ).classes("text-grey-6 q-pa-md")

        # Content shown after data loads
        self._grades_col = ui.column().classes("w-full gap-3")
        self._grades_col.visible = False

        with self._grades_col:
            # Portfolio result banner (updated on load)
            self._banner_html_el = ui.html("").classes("w-full")

            # Main grade table
            self._grades_grid = ui.aggrid(
                {
                    "columnDefs": [
                        {
                            "headerName": "Assessment",
                            "field": "name",
                            "flex": 3,
                            "minWidth": 200,
                        },
                        {
                            "headerName": "Score",
                            "field": "score",
                            "flex": 1,
                            "minWidth": 70,
                            "type": "numericColumn",
                        },
                        {
                            "headerName": "Grade",
                            "field": "grade",
                            "flex": 1,
                            "minWidth": 90,
                            ":cellStyle": _CELL_STYLE_JS,
                        },
                        {
                            "headerName": "Note",
                            "field": "note",
                            "flex": 2,
                            "minWidth": 130,
                        },
                    ],
                    "rowData": [],
                    "defaultColDef": {"resizable": True, "sortable": True},
                    "domLayout": "autoHeight",
                }
            ).classes("w-full")

    # ── What-If panel ─────────────────────────────────────────────────────

    def _build_whatif_panel(self) -> None:
        self._wi_ph = ui.label(
            "Load your grades first, then adjust the dropdowns to explore scenarios."
        ).classes("text-grey-6 q-pa-md")

        self._wi_col = ui.column().classes("w-full gap-2")
        self._wi_col.visible = False

        with self._wi_col:
            # ── Sticky result card ────────────────────────────────────────
            with ui.card().classes("w-full").style("background:#EBF5FB;"):
                ui.label("What-If Portfolio Result").classes(
                    "text-subtitle1 text-weight-bold q-mb-xs"
                )
                with ui.row().classes("items-center gap-6 flex-wrap"):
                    # Base
                    with ui.column().classes("items-center gap-0"):
                        ui.label("Base").classes("text-caption text-grey-6")
                        self._wi_base = ui.label("—").classes("text-h6")
                    # Bonus
                    with ui.column().classes("items-center gap-0"):
                        ui.label("Bonus").classes("text-caption text-grey-6")
                        self._wi_bonus = ui.label("—").classes("text-h6")
                    # Total
                    with ui.column().classes("items-center gap-0"):
                        ui.label("Total").classes("text-caption text-grey-6")
                        self._wi_total = ui.label("—").classes("text-h6 text-weight-bold")
                    # Grade (colour-coded)
                    with ui.column().classes("items-center gap-0"):
                        ui.label("Grade").classes("text-caption text-grey-6")
                        self._wi_grade_html = ui.html(
                            _badge_html("—", "font-size:1.2em;padding:4px 14px;")
                        )
                    # Freespin badge
                    self._wi_fs_badge = ui.badge(
                        "⚡ Freespin", color="orange"
                    ).classes("hidden self-center")

                with ui.row().classes("gap-2 q-mt-xs"):
                    ui.button(
                        "Reset to Current",
                        icon="restart_alt",
                        on_click=self._wi_reset,
                    ).props("flat dense color=grey-7 size=sm")
                    ui.button(
                        "Set All to Best",
                        icon="star",
                        on_click=self._wi_set_best,
                    ).props("flat dense color=positive size=sm")
                    ui.button(
                        "Set All to Min Pass",
                        icon="check",
                        on_click=self._wi_set_min,
                    ).props("flat dense color=warning size=sm")

            # ── Assessment rows (rebuilt on each fetch) ───────────────────
            self._wi_rows_col = ui.column().classes("w-full gap-0")

    # ── Summary panel ─────────────────────────────────────────────────────

    def _build_summary_panel(self) -> None:
        self._sum_ph = ui.label(
            "Load your grades first to see a full scenario comparison."
        ).classes("text-grey-6 q-pa-md")

        self._sum_col = ui.column().classes("w-full gap-4")
        self._sum_col.visible = False

        with self._sum_col:
            # Three scenario cards
            with ui.grid(columns=3).classes("w-full gap-3"):
                for scenario, bg in SCENARIO_BG.items():
                    refs: Dict[str, ui.label] = {}
                    with ui.card().classes("w-full").style(f"background:{bg}"):
                        ui.label(scenario).classes(
                            "text-subtitle1 text-weight-bold"
                        )
                        ui.separator().classes("q-my-xs")
                        with ui.grid(columns=2).classes("gap-x-3 gap-y-1"):
                            for key, label_text in [
                                ("base",  "Base mark"),
                                ("bonus", "Bonus marks"),
                                ("total", "Total"),
                                ("grade", "Grade band"),
                            ]:
                                ui.label(f"{label_text}:").classes(
                                    "text-caption text-grey-7 self-center"
                                )
                                refs[key] = ui.label("—").classes(
                                    "text-weight-bold self-center"
                                )
                    self._scenario_refs[scenario] = refs

            # Task breakdown grid
            with ui.card().classes("w-full"):
                ui.label("Task Breakdown").classes("text-h6 q-mb-sm")
                self._sum_grid = ui.aggrid(
                    {
                        "columnDefs": [
                            {
                                "headerName": "Assessment",
                                "field": "name",
                                "flex": 3,
                                "minWidth": 200,
                            },
                            {
                                "headerName": "Current",
                                "field": "current",
                                "flex": 1,
                                "minWidth": 90,
                                ":cellStyle": _CELL_STYLE_JS,
                            },
                            {
                                "headerName": "Best",
                                "field": "best",
                                "flex": 1,
                                "minWidth": 90,
                                ":cellStyle": _CELL_STYLE_JS,
                            },
                            {
                                "headerName": "Min Pass",
                                "field": "minpass",
                                "flex": 1,
                                "minWidth": 90,
                                ":cellStyle": _CELL_STYLE_JS,
                            },
                            {
                                "headerName": "Note",
                                "field": "note",
                                "flex": 2,
                                "minWidth": 140,
                            },
                        ],
                        "rowData": [],
                        "defaultColDef": {"resizable": True},
                        "domLayout": "autoHeight",
                    }
                ).classes("w-full")

    # ── Fetch handler ──────────────────────────────────────────────────────

    async def _on_fetch(self) -> None:
        url   = self._url_in.value.strip()
        token = self._tok_in.value.strip()
        cid_s = self._cid_in.value.strip()

        if not url or not token or not cid_s:
            ui.notify(
                "Canvas URL, Course ID and API Token are all required.",
                type="negative",
            )
            return
        try:
            course_id = int(cid_s)
        except ValueError:
            ui.notify("Course ID must be a number.", type="negative")
            return

        # Show loading state
        self._fetch_btn.disable()
        self._spinner.classes(remove="hidden")
        self._status_lbl.set_text("Connecting to Canvas …")

        try:
            name, sid, scores = await run.io_bound(
                _fetch_canvas_grades, url, token, course_id, self.config
            )
        except RateLimitError:
            ui.notify(
                "Canvas rate limit hit — wait ~60 s then retry.",
                type="negative",
            )
            return
        except CanvasAPIError as exc:
            ui.notify(f"Canvas API error: {exc}", type="negative", multi_line=True)
            return
        except Exception as exc:
            ui.notify(
                f"Unexpected error: {exc}", type="negative", multi_line=True
            )
            return
        finally:
            self._fetch_btn.enable()
            self._spinner.classes(add="hidden")

        # Store state
        self.current_scores = scores
        self.student_name   = name
        self.student_id     = sid

        self._status_lbl.set_text(
            f"✓  {name}  ·  ID: {sid}  ·  {len(scores)} grades downloaded"
        )

        # Show tab content
        self._grades_ph.visible = False
        self._wi_ph.visible     = False
        self._sum_ph.visible    = False
        self._grades_col.visible = True
        self._wi_col.visible     = True
        self._sum_col.visible    = True

        # Populate all panels
        self._refresh_grades()
        self._rebuild_whatif()
        self._refresh_summary()

        ui.notify(f"Grades loaded for {name}", type="positive", position="top-right")

    # ── Grades tab refresh ─────────────────────────────────────────────────

    def _refresh_grades(self) -> None:
        r = self.calc.calculate(self.current_scores)

        # Banner
        fs_note = (
            f"  ·  ⚡ Freespin dropped {r.freespin_task}"
            if r.freespin_used
            else ""
        )
        self._banner_html_el.set_content(
            _banner_html(r.grade_label, r.base_mark, r.bonus_mark, r.total_mark, fs_note)
        )

        # Grid rows
        rows = []
        for a in self.config.assessments:
            sc  = self.current_scores.get(a.name, 0)
            lbl = grade_label(sc)
            note = ""
            if r.freespin_used and r.freespin_task == a.name:
                note = "⚡ Dropped by freespin"
            elif sc == 0:
                note = "Not submitted"
            rows.append({"name": a.display, "score": sc, "grade": lbl, "note": note})

        self._grades_grid.options["rowData"] = rows
        self._grades_grid.update()

    # ── What-If tab rebuild ────────────────────────────────────────────────

    def _rebuild_whatif(self) -> None:
        """Recreate all assessment rows (called once per fetch)."""
        self._wi_selects.clear()
        self._wi_eff_html.clear()
        self._wi_rows_col.clear()

        with self._wi_rows_col:
            # Column header row
            with ui.row().classes(
                "w-full items-center gap-2 q-px-sm q-pb-xs"
            ).style("border-bottom:2px solid #1976D2; margin-bottom:4px;"):
                ui.label("Assessment").classes(
                    "text-weight-bold text-blue-8"
                ).style("min-width:200px; flex:2;")
                ui.label("Current").classes(
                    "text-weight-bold text-blue-8 text-center"
                ).style("min-width:60px;")
                ui.label("What-If").classes(
                    "text-weight-bold text-blue-8 text-center"
                ).style("min-width:110px;")
                ui.label("Result").classes(
                    "text-weight-bold text-blue-8 text-center"
                ).style("min-width:60px;")

            # One row per assessment
            for a in self.config.assessments:
                sc      = self.current_scores.get(a.name, 0)
                cur_lbl = grade_label(sc)
                opts    = BINARY_OPTIONS if not a.graded else ALL_GRADE_OPTIONS

                with ui.row().classes(
                    "w-full items-center gap-2 q-px-sm q-py-xs"
                ).style("border-bottom:1px solid #f0f0f0;"):

                    # Assessment name
                    ui.label(a.display).classes("text-body2").style(
                        "min-width:200px; flex:2;"
                    )

                    # Current grade badge (static)
                    ui.html(_badge_html(cur_lbl)).style(
                        "min-width:60px; text-align:center;"
                    )

                    # What-If dropdown
                    sel = ui.select(
                        options=opts,
                        value=cur_lbl,
                        on_change=self._recalc_whatif,
                    ).props("dense outlined").style("min-width:110px;")
                    self._wi_selects[a.name] = sel

                    # Effective result badge (updated by _recalc_whatif)
                    eff = ui.html(_badge_html(cur_lbl)).style(
                        "min-width:60px; text-align:center;"
                    )
                    self._wi_eff_html[a.name] = eff

        self._recalc_whatif()

    def _recalc_whatif(self, _: Any = None) -> None:
        """Recompute what-if result from current select values."""
        overrides = {
            name: _lbl_to_score(sel.value)
            for name, sel in self._wi_selects.items()
        }
        r = self.calc.what_if(self.current_scores, overrides)

        # Update result bar
        self._wi_base.set_text(str(r.base_mark))
        self._wi_bonus.set_text(str(r.bonus_mark))
        self._wi_total.set_text(str(r.total_mark))
        self._wi_grade_html.set_content(
            _badge_html(r.grade_label, "font-size:1.15em; padding:4px 14px;")
        )

        if r.freespin_used:
            self._wi_fs_badge.classes(remove="hidden")
        else:
            self._wi_fs_badge.classes(add="hidden")

        # Update per-row effective badge
        for a in self.config.assessments:
            eff = self._wi_eff_html.get(a.name)
            if eff is None:
                continue
            sel_lbl = self._wi_selects[a.name].value
            eff.set_content(_badge_html(sel_lbl))

    # ── What-If quick-set helpers ─────────────────────────────────────────

    def _wi_reset(self) -> None:
        """Reset all dropdowns to current downloaded grades."""
        for name, sel in self._wi_selects.items():
            sc = self.current_scores.get(name, 0)
            sel.set_value(grade_label(sc))
        self._recalc_whatif()

    def _wi_set_best(self) -> None:
        """Set all dropdowns to their maximum possible grade."""
        for name, sel in self._wi_selects.items():
            adef = next(a for a in self.config.assessments if a.name == name)
            sel.set_value(grade_label(adef.max_score))
        self._recalc_whatif()

    def _wi_set_min(self) -> None:
        """Set all unsubmitted dropdowns to ✔ (minimum pass level)."""
        for name, sel in self._wi_selects.items():
            if self.current_scores.get(name, 0) == 0:
                sel.set_value("✔")
        self._recalc_whatif()

    # ── Summary tab refresh ────────────────────────────────────────────────

    def _refresh_summary(self) -> None:
        r_cur  = self.calc.calculate(self.current_scores)
        r_best = self.calc.best_possible(self.current_scores)
        r_minp = self.calc.minimum_pass(self.current_scores)

        for scenario, result in [
            ("Current",           r_cur),
            ("Best Possible",     r_best),
            ("Min Pass (all ✔)", r_minp),
        ]:
            refs = self._scenario_refs.get(scenario, {})
            bg = GRADE_BG.get(result.grade_label, "#FFF")
            fg = GRADE_FG.get(result.grade_label, "#333")
            refs["base"].set_text(str(result.base_mark))
            refs["bonus"].set_text(str(result.bonus_mark))
            refs["total"].set_text(str(result.total_mark))
            refs["grade"].set_text(result.grade_label)
            refs["grade"].style(
                f"background:{bg}; color:{fg}; border-radius:4px; padding:1px 8px;"
            )

        # Breakdown grid
        best_scores  = r_best.scores
        minp_scores  = r_minp.scores
        rows = []
        for a in self.config.assessments:
            sc_c = self.current_scores.get(a.name, 0)
            sc_b = best_scores.get(a.name, sc_c)
            sc_m = minp_scores.get(a.name, sc_c)
            note = ""
            if sc_c == 0:
                note = "Not yet submitted"
            elif r_cur.freespin_used and r_cur.freespin_task == a.name:
                note = "⚡ Freespin dropped this task"
            rows.append({
                "name":    a.display,
                "current": grade_label(sc_c),
                "best":    grade_label(sc_b),
                "minpass": grade_label(sc_m),
                "note":    note,
            })

        self._sum_grid.options["rowData"] = rows
        self._sum_grid.update()


# ─────────────────────────────────────────────────────────────────────────────
# CLI + entry point
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="TNE30024 Student Portfolio Tool (NiceGUI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--toml",      default="tne30024.toml",
                   help="Rubric TOML file (default: tne30024.toml)")
    p.add_argument("--token",     default="",
                   help="Pre-fill Canvas API token in the GUI")
    p.add_argument("--course-id", type=int, default=None,
                   help="Pre-fill Canvas course ID in the GUI")
    p.add_argument("--url",       default=None,
                   help="Override Canvas base URL from the TOML")
    p.add_argument("--port",      type=int, default=8080,
                   help="Web server port (default: 8080)")
    p.add_argument("--native",    action="store_true",
                   help="Run as a native desktop window (no browser needed)")
    p.add_argument("--no-reload", action="store_true",
                   help="Disable hot-reload on file changes")
    return p.parse_args()


def main() -> None:
    args = parse_args()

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

    # NiceGUI calls this function for every new browser tab / client
    @ui.page("/")
    def page() -> None:
        StudentApp(config, args)

    ui.run(
        title=f"{config.subject_code} Portfolio",
        port=args.port,
        native=args.native,
        reload=not args.no_reload,
        dark=False,
        favicon="🎓",
        show=not args.native,   # browser auto-opens unless native mode
    )


if __name__ == "__main__":
    main()
