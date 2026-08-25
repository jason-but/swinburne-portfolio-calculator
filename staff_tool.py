#!/usr/bin/env python3
"""
staff_tool.py — TNE30024 Staff Tool
=====================================
Downloads all student grades from Canvas, runs the portfolio calculator,
and writes two CSV files:

  results_YYYYMMDD.csv
    Matches the "Results" spreadsheet tab:
    Name, Student ID, Base, Bonus, Grade, Freespin Used, Freespin Task,
    Oral1-3, Oral4-7, Test1, Test2, Project, Pres, Comments

  upload_YYYYMMDD.csv
    Canvas Gradebook Import format (matches "To Canvas" tab):
    Student, ID, SIS User ID, SIS Login ID, Section,
    Portfolio Base (<id>), Portfolio Bonus (<id>)

Optionally push Portfolio Base and Portfolio Bonus back to Canvas via
the --push flag.

Usage
-----
  python staff_tool.py \\
      --toml   tne30024.toml \\
      --token  YOUR_API_TOKEN \\
      --course-id 123456

Optional
--------
  --push                   Also POST grades back to Canvas
  --output-dir DIR         Where to write CSVs  (default: current dir)
  --comments FILE          CSV with extra comments per student (SIS ID, comment)
  --log-level LEVEL        DEBUG|INFO|WARNING|ERROR  (default INFO)
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import pandas as pd
except ImportError:
    pd = None   # pandas is optional; we fall back to csv module

from portfolio_lib import (
    CanvasAPIError,
    CanvasClient,
    CanvasGradeMapper,
    CanvasStudent,
    PortfolioCalculator,
    PortfolioConfig,
    PortfolioResult,
    RateLimitError,
    grade_label,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Canvas download
# ─────────────────────────────────────────────────────────────────────────────

def download_grades(
    client: CanvasClient,
    course_id: int,
    config: PortfolioConfig,
) -> Tuple[List[CanvasStudent], Dict[int, Dict[str, int]]]:
    """
    Download the gradebook via Canvas Submissions API.

    Returns
    -------
    students : list of CanvasStudent (sorted by name)
    grade_map : {canvas_id: {assessment_name: score}}
    """
    logger.info("Fetching student enrolments …")
    students = client.get_students(course_id)
    logger.info("  %d active students", len(students))

    logger.info("Fetching assignment list …")
    canvas_assignments = client.get_assignments(course_id)

    mapper = CanvasGradeMapper(config)

    # Build {canvas_assignment_id: assessment_name}
    wanted_cols = {a.canvas_column for a in config.assessments}
    id_to_name: Dict[int, str] = {}
    for ca in canvas_assignments:
        norm = mapper.normalise_col(ca.get("name", ""))
        if norm in {a.canvas_column for a in config.assessments}:
            adef = next(
                (a for a in config.assessments if a.canvas_column == norm), None
            )
            if adef:
                id_to_name[ca["id"]] = adef.name

    logger.info(
        "  Matched %d/%d assessments in Canvas",
        len(id_to_name), len(config.assessments),
    )
    if len(id_to_name) < len(config.assessments):
        matched = set(id_to_name.values())
        missing = [a.name for a in config.assessments if a.name not in matched]
        logger.warning("  Unmatched assessments: %s", ", ".join(missing))

    logger.info("Fetching submissions (bulk) …")
    subs = client.get_all_submissions(course_id, list(id_to_name.keys()))
    logger.info("  %d submission records", len(subs))

    # Aggregate: {student_canvas_id: {assessment_name: score}}
    grade_map: Dict[int, Dict[str, int]] = {}
    for sub in subs:
        sid = sub["user_id"]
        aid = sub["assignment_id"]
        if aid not in id_to_name:
            continue
        score = sub.get("score")
        aname = id_to_name[aid]
        adef = next(a for a in config.assessments if a.name == aname)
        if score is None:
            val = 0
        else:
            val = max(0, min(6, round(float(score))))
        grade_map.setdefault(sid, {})[aname] = val

    return students, grade_map


# ─────────────────────────────────────────────────────────────────────────────
# CSV writers
# ─────────────────────────────────────────────────────────────────────────────

def write_results_csv(
    path: Path,
    students: List[CanvasStudent],
    results: Dict[int, PortfolioResult],
    comments: Dict[str, str],
) -> None:
    """
    Write the results CSV matching the spreadsheet's "Results" tab.
    Columns:
      Student Name, Student ID, Base, Bonus, Total, Grade,
      Freespin Used, Freespin Task, <summary graded task columns>, Comments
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
    logger.info("Results CSV → %s", path)


def write_upload_csv(
    path: Path,
    students: List[CanvasStudent],
    results: Dict[int, PortfolioResult],
    config: PortfolioConfig,
    base_canvas_id: Optional[int],
    bonus_canvas_id: Optional[int],
) -> None:
    """
    Write the Canvas Gradebook Import CSV matching the "To Canvas" tab.
    Uses Canvas assignment IDs in column headers when available.
    """
    base_col = (
        f"{config.canvas_portfolio_base_assignment} ({base_canvas_id})"
        if base_canvas_id
        else config.canvas_portfolio_base_assignment
    )
    bonus_col = (
        f"{config.canvas_portfolio_bonus_assignment} ({bonus_canvas_id})"
        if bonus_canvas_id
        else config.canvas_portfolio_bonus_assignment
    )

    fieldnames = ["Student", "ID", "SIS User ID", "SIS Login ID",
                  "Section", base_col, bonus_col]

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
                base_col:        r.base_mark,
                bonus_col:       r.bonus_mark,
            })
    logger.info("Upload CSV  → %s", path)


# ─────────────────────────────────────────────────────────────────────────────
# Canvas push
# ─────────────────────────────────────────────────────────────────────────────

def push_to_canvas(
    client: CanvasClient,
    course_id: int,
    students: List[CanvasStudent],
    results: Dict[int, PortfolioResult],
    base_assignment_id: int,
    bonus_assignment_id: int,
    dry_run: bool = False,
) -> None:
    """POST Portfolio Base and Bonus grades back to Canvas."""
    ok = fail = 0
    for s in students:
        r = results.get(s.canvas_id)
        if r is None:
            continue
        for aid, val in (
            (base_assignment_id, r.base_mark),
            (bonus_assignment_id, r.bonus_mark),
        ):
            try:
                if not dry_run:
                    client.put_grade(course_id, aid, s.canvas_id, val)
                ok += 1
            except CanvasAPIError as exc:
                logger.error("PUT failed for %s (assignment %d): %s", s.name, aid, exc)
                fail += 1

    logger.info(
        "Canvas push: %d updates (%s), %d errors",
        ok, "DRY RUN" if dry_run else "real", fail,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Summary to terminal
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(
    students: List[CanvasStudent],
    results: Dict[int, PortfolioResult],
) -> None:
    grade_counts: Dict[str, int] = {}
    for r in results.values():
        grade_counts[r.grade_label] = grade_counts.get(r.grade_label, 0) + 1

    print("\n" + "=" * 56)
    print(f"  Portfolio Results — {datetime.now():%d %b %Y %H:%M}")
    print(f"  Students: {len(results)}")
    print("=" * 56)
    for lbl in ("HD", "D", "C", "P", "N"):
        n = grade_counts.get(lbl, 0)
        bar = "█" * n
        print(f"  {lbl:4s}  {n:4d}  {bar}")
    print("=" * 56 + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="TNE30024 Staff Tool — download, calculate, export",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--toml", default="tne30024.toml",
                   help="Path to rubric TOML file (default: tne30024.toml)")
    p.add_argument("--token", required=True,
                   help="Canvas API token")
    p.add_argument("--course-id", type=int, default=None,
                   help="Canvas course ID (overrides TOML value)")
    p.add_argument("--output-dir", default=".",
                   help="Directory for output CSV files (default: current dir)")
    p.add_argument("--push", action="store_true",
                   help="Push calculated grades back to Canvas")
    p.add_argument("--dry-run", action="store_true",
                   help="With --push: calculate but don't actually write to Canvas")
    p.add_argument("--comments", default=None, metavar="FILE",
                   help="CSV file with extra comments (columns: student_id, comment)")
    p.add_argument("--log-level", default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # ── Load config ──────────────────────────────────────────────────────────
    config = PortfolioConfig.load(args.toml)
    logger.info("Loaded rubric: %s %s", config.subject_code, config.term)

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

    # ── Connect ──────────────────────────────────────────────────────────────
    client = CanvasClient(config.canvas_base_url, args.token)

    try:
        course = client.get_course(course_id)
        logger.info("Course: %s", course.get("name", "?"))

        # ── Download ──────────────────────────────────────────────────────
        students, grade_map = download_grades(client, course_id, config)

        # ── Find Canvas IDs for portfolio assignments ──────────────────────
        base_cid: Optional[int] = None
        bonus_cid: Optional[int] = None
        for ca in client.get_assignments(course_id):
            name = ca.get("name", "")
            if config.canvas_portfolio_base_assignment in name:
                base_cid = ca["id"]
            if config.canvas_portfolio_bonus_assignment in name:
                bonus_cid = ca["id"]

        logger.info(
            "Portfolio assignment IDs — Base: %s  Bonus: %s", base_cid, bonus_cid
        )

    except RateLimitError:
        logger.error("Canvas rate limit. Wait ~60 s and retry.")
        sys.exit(1)
    except CanvasAPIError as exc:
        logger.error("Canvas API error: %s", exc)
        sys.exit(1)
    except KeyboardInterrupt:
        logger.warning("Interrupted.")
        sys.exit(130)

    # ── Calculate ────────────────────────────────────────────────────────────
    calc = PortfolioCalculator(config)
    results: Dict[int, PortfolioResult] = {}
    for s in students:
        scores = grade_map.get(s.canvas_id, {})
        results[s.canvas_id] = calc.calculate(scores)

    logger.info("Calculated results for %d students", len(results))

    # ── Write CSVs ───────────────────────────────────────────────────────────
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results_path = out_dir / f"results_{stamp}.csv"
    upload_path  = out_dir / f"upload_{stamp}.csv"

    write_results_csv(results_path, students, results, comments)
    write_upload_csv(upload_path, students, results, config, base_cid, bonus_cid)

    # ── Optional push ─────────────────────────────────────────────────────
    if args.push:
        if not base_cid or not bonus_cid:
            logger.error(
                "Cannot push: portfolio assignment IDs not found in Canvas. "
                "Ensure assignment names match TOML canvas section."
            )
        else:
            logger.info(
                "%s to Canvas …", "Dry-run push" if args.dry_run else "Pushing"
            )
            push_to_canvas(
                client, course_id, students, results,
                base_cid, bonus_cid, dry_run=args.dry_run,
            )

    print_summary(students, results)
    print(f"  Results CSV : {results_path.resolve()}")
    print(f"  Upload CSV  : {upload_path.resolve()}\n")


if __name__ == "__main__":
    main()
