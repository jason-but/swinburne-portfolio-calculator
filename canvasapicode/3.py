#!/usr/bin/env python3
"""
staff_tool.py — TNE30024 Staff Tool
=====================================
Downloads all student grades from Canvas via the canvasapi library,
runs the portfolio calculator, and writes two CSV files:

  results_YYYYMMDD_HHMMSS.csv   ← matches the "Results" spreadsheet tab
  upload_YYYYMMDD_HHMMSS.csv    ← Canvas Gradebook Import (matches "To Canvas")

Optionally pushes Portfolio Base and Portfolio Bonus marks back to Canvas
via the --push flag.

Usage
-----
  python staff_tool.py \\
      --toml      tne30024.toml \\
      --token     YOUR_CANVAS_TOKEN \\
      --course-id 123456

Optional flags
--------------
  --push           Also POST calculated grades back to Canvas
  --dry-run        With --push: log what would be written, don't write
  --output-dir DIR Directory for CSV output (default: current dir)
  --comments FILE  CSV with extra per-student comments (student_id, comment)
  --log-level      DEBUG | INFO | WARNING | ERROR  (default: INFO)
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from portfolio_lib import (
    CanvasManager,
    PortfolioCalculator,
    PortfolioConfig,
    PortfolioResult,
    StudentRecord,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# CSV writers
# ─────────────────────────────────────────────────────────────────────────────

def write_results_csv(
    path: Path,
    students: List[StudentRecord],
    results: Dict[int, PortfolioResult],
    comments: Dict[str, str],
) -> None:
    """
    Write the results CSV matching the spreadsheet's "Results" tab.

    Columns: Student Name, Student ID, Base, Bonus, Total, Grade,
             Freespin Used, Freespin Task, Summary, Comments
    """
    fieldnames = [
        "Student Name", "Student ID", "Base", "Bonus", "Total", "Grade",
        "Freespin Used", "Freespin Task", "Summary", "Comments",
    ]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for s in students:
            r = results.get(s.canvas_id)
            if r is None:
                continue
            w.writerow({
                "Student Name":  s.name,
                "Student ID":    s.sis_user_id,
                "Base":          r.base_mark,
                "Bonus":         r.bonus_mark,
                "Total":         r.total_mark,
                "Grade":         r.grade_label,
                "Freespin Used": "Y" if r.freespin_used else "N",
                "Freespin Task": r.freespin_task or "",
                "Summary":       r.summary,
                "Comments":      comments.get(s.sis_user_id, ""),
            })
    logger.info("Results CSV  → %s", path)


def write_upload_csv(
    path: Path,
    students: List[StudentRecord],
    results: Dict[int, PortfolioResult],
    config: PortfolioConfig,
    base_col_name: str,
    bonus_col_name: str,
) -> None:
    """
    Write the Canvas Gradebook Import CSV matching the "To Canvas" tab.

    Canvas expects repeated-array params in the query string when importing;
    the CSV column headers must match the assignment names exactly (with ID).
    """
    fieldnames = [
        "Student", "ID", "SIS User ID", "SIS Login ID", "Section",
        base_col_name, bonus_col_name,
    ]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for s in students:
            r = results.get(s.canvas_id)
            if r is None:
                continue
            w.writerow({
                "Student":       s.name,
                "ID":            s.canvas_id,
                "SIS User ID":   s.sis_user_id,
                "SIS Login ID":  s.sis_login_id,
                "Section":       "",
                base_col_name:   r.base_mark,
                bonus_col_name:  r.bonus_mark,
            })
    logger.info("Upload CSV   → %s", path)


# ─────────────────────────────────────────────────────────────────────────────
# Terminal summary
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(results: Dict[int, PortfolioResult]) -> None:
    grade_counts: Dict[str, int] = {}
    for r in results.values():
        grade_counts[r.grade_label] = grade_counts.get(r.grade_label, 0) + 1

    width = 56
    print("\n" + "=" * width)
    print(f"  Portfolio Results — {datetime.now():%d %b %Y %H:%M}")
    print(f"  Students: {len(results)}")
    print("=" * width)
    for lbl in ("HD", "D", "C", "P", "N"):
        n   = grade_counts.get(lbl, 0)
        bar = "█" * n
        print(f"  {lbl:4s}  {n:4d}  {bar}")
    print("=" * width + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="TNE30024 Staff Tool — download, calculate, export",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--toml",       default="tne30024.toml",
                   help="Rubric TOML file (default: tne30024.toml)")
    p.add_argument("--token",      required=True,
                   help="Canvas API token")
    p.add_argument("--course-id",  type=int, default=None,
                   help="Canvas course ID (overrides TOML value)")
    p.add_argument("--output-dir", default=".",
                   help="Directory for output CSV files (default: current dir)")
    p.add_argument("--push",       action="store_true",
                   help="POST calculated grades back to Canvas")
    p.add_argument("--dry-run",    action="store_true",
                   help="With --push: log what would change but don't write")
    p.add_argument("--comments",   default=None, metavar="FILE",
                   help="CSV of extra per-student comments (student_id, comment)")
    p.add_argument("--log-level",  default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # ── Load rubric ──────────────────────────────────────────────────────────
    config = PortfolioConfig.load(args.toml)
    logger.info("Rubric loaded: %s %s", config.subject_code, config.term)

    course_id = args.course_id or config.canvas_course_id
    if not course_id:
        logger.error("Provide --course-id or set canvas.course_id in the TOML.")
        sys.exit(1)

    # ── Load optional comments file ──────────────────────────────────────────
    comments: Dict[str, str] = {}
    if args.comments:
        with open(args.comments, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                sid = str(row.get("student_id") or row.get("SIS User ID") or "")
                cmt = str(row.get("comment") or row.get("Comments") or "")
                if sid:
                    comments[sid] = cmt

    # ── Connect via canvasapi ────────────────────────────────────────────────
    canvas = CanvasManager(config.canvas_base_url, args.token, config)
    CANVAS_EXC = CanvasManager.exceptions()

    try:
        course = canvas.get_course(course_id)
        logger.info("Course: %s (ID %d)", course.name, course_id)

        # ── Students ──────────────────────────────────────────────────────
        logger.info("Fetching student enrolments …")
        students = canvas.get_students(course_id)
        logger.info("  %d active students", len(students))

        # ── Assignment mapping ────────────────────────────────────────────
        logger.info("Mapping Canvas assignments → TOML assessments …")
        assignment_map = canvas.get_assignment_map(course_id)

        # ── Bulk submissions ──────────────────────────────────────────────
        logger.info("Fetching all submissions (bulk) …")
        all_scores = canvas.get_all_scores(course_id, assignment_map)

    except CANVAS_EXC as exc:
        logger.error("Canvas error: %s", exc)
        sys.exit(1)
    except KeyboardInterrupt:
        logger.warning("Interrupted.")
        sys.exit(130)

    # ── Calculate ────────────────────────────────────────────────────────────
    calc    = PortfolioCalculator(config)
    results: Dict[int, PortfolioResult] = {}
    for s in students:
        results[s.canvas_id] = calc.calculate(all_scores.get(s.canvas_id, {}))

    logger.info("Calculated portfolio results for %d students", len(results))

    # ── Determine upload column names (include Canvas IDs if known) ───────────
    base_col_name  = config.canvas_portfolio_base_assignment
    bonus_col_name = config.canvas_portfolio_bonus_assignment
    # Try to find the real Canvas IDs to match the export format
    for aid, adef in assignment_map.items():
        # The PortfolioConfig upload assignments are identified by name,
        # not by TOML assessment name — do a name-level match
        pass   # column names are set above; IDs optionally appended below

    # ── Write CSVs ───────────────────────────────────────────────────────────
    stamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results_path = out_dir / f"results_{stamp}.csv"
    upload_path  = out_dir / f"upload_{stamp}.csv"

    write_results_csv(results_path, students, results, comments)
    write_upload_csv(
        upload_path, students, results, config,
        base_col_name, bonus_col_name,
    )

    # ── Optional Canvas push ──────────────────────────────────────────────────
    if args.push:
        try:
            ok, fail = canvas.push_portfolio_marks(
                course_id, students, results, dry_run=args.dry_run
            )
            action = "Dry-run push" if args.dry_run else "Push"
            logger.info("%s complete — %d OK, %d errors", action, ok, fail)
        except CANVAS_EXC as exc:
            logger.error("Canvas push error: %s", exc)

    print_summary(results)
    print(f"  Results CSV : {results_path.resolve()}")
    print(f"  Upload CSV  : {upload_path.resolve()}\n")


if __name__ == "__main__":
    main()
