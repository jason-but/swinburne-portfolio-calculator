"""
portfolio_lib.py — Shared library for calculator-based assessment calculation
============================================================================
Provides
  PortfolioConfig      loads and validates a rubric TOML file
  AssessmentDef        one assessment definition (from TOML)
  PortfolioResult      all computed fields for one student
  PortfolioCalculator  computes base / bonus marks from task grades
  CanvasManager        Canvas LMS integration via the canvasapi library

Grade scale used throughout
  0 = X (not submitted)   1 = ✔ (pass)   2 = C   3 = D
  4 = HD   5 = HD+   6 = HD++
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

try:
    import tomllib                        # Python 3.11+
except ModuleNotFoundError:
    try:
        import tomli as tomllib           # pip install tomli
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "Python < 3.11 requires 'tomli': pip install tomli"
        ) from exc

from canvasapi import Canvas
from canvasapi.course import Course
from canvasapi.exceptions import (
    CanvasException,
    InvalidAccessToken,
    RateLimitExceeded,
    ResourceDoesNotExist,
    Unauthorized,
)
from canvasapi.user import User

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Grade scale helpers
# ─────────────────────────────────────────────────────────────────────────────

GRADE_LABELS: Dict[int, str] = {
    0: "X", 1: "✔", 2: "C", 3: "D", 4: "HD", 5: "HD+", 6: "HD++",
}
MAX_GRADE = 6


def grade_label(score: int) -> str:
    return GRADE_LABELS.get(max(0, min(score, MAX_GRADE)), str(score))


# ─────────────────────────────────────────────────────────────────────────────
# Config data classes
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class AssessmentDef:
    """One assessment entry loaded from the TOML [[assessments]] array."""
    name: str
    display: str
    canvas_column: str            # exact Canvas assignment name (strip ID suffix)
    graded: bool                  # True = 0-6 grade; False = binary 0/1
    in_summary: bool              # include in Results summary string
    freespin_eligible: bool       # can this task be dropped by the freespin?
    base_eligibility: List[int]   # [score_0..score_6] → eligibility 0-4
    fail_points: List[int]        # [score_0..score_6] → fail-grade pts
    pass_bonus: List[int]
    credit_bonus: List[int]
    distinction_bonus: List[int]
    hd_bonus: List[int]

    @property
    def max_score(self) -> int:
        return 1 if not self.graded else MAX_GRADE

    def eligibility(self, score: int) -> int:
        idx = max(0, min(score, MAX_GRADE))
        return self.base_eligibility[idx]

    def fail_pts(self, score: int) -> int:
        idx = max(0, min(score, MAX_GRADE))
        return self.fail_points[idx]

    def bonus(self, band_key: str, score: int) -> int:
        arr = {
            "pass":        self.pass_bonus,
            "credit":      self.credit_bonus,
            "distinction": self.distinction_bonus,
            "hd":          self.hd_bonus,
        }[band_key]
        idx = max(0, min(score, MAX_GRADE))
        return arr[idx]


@dataclass
class PortfolioConfig:
    """Fully parsed TOML rubric configuration."""
    subject_name: str
    subject_code: str
    term: str
    canvas_base_url: str
    canvas_course_id: int
    canvas_portfolio_base_assignment: str
    canvas_portfolio_bonus_assignment: str
    canvas_strip_id_pattern: str
    max_base_mark: int
    max_bonus_marks: int
    eligibility_marks: List[int]
    eligibility_labels: List[str]
    fail_mark_bands: List[int]
    freespin_enabled: bool
    freespin_drop_count: int
    bonus_max: int
    bonus_scaling: int
    bonus_thresholds: Dict[str, int]
    bonus_hd_direct: bool
    grade_labels: Dict[int, str]
    assessments: List[AssessmentDef]

    @classmethod
    def load(cls, path: Path | str) -> "PortfolioConfig":
        path = Path(path)
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)

        g      = raw.get("grading", {})
        f      = raw.get("freespin", {})
        b      = raw.get("bonus", {})
        canvas = raw.get("canvas", {})

        assessments = [
            AssessmentDef(
                name=a["name"],
                display=a["display"],
                canvas_column=a["canvas_column"],
                graded=a.get("graded", True),
                in_summary=a.get("in_summary", False),
                freespin_eligible=a.get("freespin_eligible", True),
                base_eligibility=a["base_eligibility"],
                fail_points=a["fail_points"],
                pass_bonus=a["pass_bonus"],
                credit_bonus=a["credit_bonus"],
                distinction_bonus=a["distinction_bonus"],
                hd_bonus=a["hd_bonus"],
            )
            for a in raw.get("assessments", [])
        ]

        gl_raw = raw.get("grade_labels", {})
        grade_labels_int = {int(k): v for k, v in gl_raw.items()}

        return cls(
            subject_name=raw["subject"]["name"],
            subject_code=raw["subject"]["code"],
            term=raw["subject"].get("term", ""),
            canvas_base_url=canvas.get("base_url", ""),
            canvas_course_id=canvas.get("course_id", 0),
            canvas_portfolio_base_assignment=canvas.get(
                "portfolio_base_assignment", "Portfolio Base"),
            canvas_portfolio_bonus_assignment=canvas.get(
                "portfolio_bonus_assignment", "Portfolio Bonus"),
            canvas_strip_id_pattern=canvas.get(
                "strip_id_pattern", r"\s*\(\d+\)\s*$"),
            max_base_mark=g.get("max_base_mark", 80),
            max_bonus_marks=g.get("max_bonus_marks", 15),
            eligibility_marks=g.get("eligibility_marks", [0, 50, 60, 70, 80]),
            eligibility_labels=g.get("eligibility_labels", ["N","P","C","D","HD"]),
            fail_mark_bands=g.get("fail_mark_bands", [0,20,25,30,35,40,45]),
            freespin_enabled=f.get("enabled", True),
            freespin_drop_count=f.get("drop_count", 1),
            bonus_max=b.get("max", 15),
            bonus_scaling=b.get("scaling", 9),
            bonus_thresholds={
                "pass":        b.get("pass", {}).get("threshold", 23),
                "credit":      b.get("credit", {}).get("threshold", 20),
                "distinction": b.get("distinction", {}).get("threshold", 10),
            },
            bonus_hd_direct=b.get("hd", {}).get("direct", True),
            grade_labels={**GRADE_LABELS, **grade_labels_int},
            assessments=assessments,
        )


# ─────────────────────────────────────────────────────────────────────────────
# Result dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class PortfolioResult:
    """All computed fields for one student's calculator."""
    scores: Dict[str, int]
    raw_base_eligibility: int
    freespin_eligibility: int
    freespin_used: bool
    freespin_task: Optional[str]
    base_eligibility: int
    base_mark: int
    grade_label: str
    bonus_points: int
    bonus_mark: int
    total_mark: int
    summary: str

    @property
    def is_passing(self) -> bool:
        return self.base_eligibility >= 1


# ─────────────────────────────────────────────────────────────────────────────
# Calculator
# ─────────────────────────────────────────────────────────────────────────────

class PortfolioCalculator:
    """
    Compute calculator base and bonus marks from a set of task grades.
    All logic is driven entirely by the loaded PortfolioConfig / TOML.
    """

    def __init__(self, config: PortfolioConfig):
        self.cfg = config
        self._by_name: Dict[str, AssessmentDef] = {
            a.name: a for a in config.assessments
        }

    # ── Public API ────────────────────────────────────────────────────────────

    def calculate(self, scores: Dict[str, int]) -> PortfolioResult:
        return self._compute(self._normalise(scores))

    def what_if(
        self,
        current: Dict[str, int],
        overrides: Dict[str, int],
    ) -> PortfolioResult:
        merged = {**self._normalise(current), **overrides}
        return self._compute(merged)

    def best_possible(self, current: Dict[str, int]) -> PortfolioResult:
        n = self._normalise(current)
        hyp = {
            name: (a.max_score if n.get(name, 0) == 0 else n[name])
            for name, a in self._by_name.items()
        }
        return self._compute(hyp)

    def minimum_pass(self, current: Dict[str, int]) -> PortfolioResult:
        n = self._normalise(current)
        hyp = {
            name: (1 if n.get(name, 0) == 0 else n[name])
            for name in self._by_name
        }
        return self._compute(hyp)

    def ungraded_tasks(self, current: Dict[str, int]) -> List[AssessmentDef]:
        n = self._normalise(current)
        return [a for a in self.cfg.assessments if n.get(a.name, 0) == 0]

    # ── Internal ──────────────────────────────────────────────────────────────

    def _normalise(self, scores: Dict[str, int]) -> Dict[str, int]:
        return {a.name: max(0, min(scores.get(a.name, 0), MAX_GRADE))
                for a in self.cfg.assessments}

    def _compute(self, scores: Dict[str, int]) -> PortfolioResult:
        cfg = self.cfg

        # Step 1: per-task eligibility
        task_elig: Dict[str, int] = {
            a.name: a.eligibility(scores.get(a.name, 0))
            for a in cfg.assessments
        }

        # Step 2: raw base (no freespin)
        raw_base_elig = min(task_elig.values()) if task_elig else 0

        # Step 3: freespin base
        # Mirrors Excel: =IF(MIN(all)>0, MIN(SMALL(fs_pool,2), MIN(protected)), 0)
        # Freespin-eligible pool = labs/orals/tests; protected = project/presentation
        freespin_elig = raw_base_elig
        freespin_task: Optional[str] = None

        if cfg.freespin_enabled:
            all_eligs = list(task_elig.values())
            if min(all_eligs) == 0:
                freespin_elig = 0           # any zero → outright fail
            else:
                fs_pool   = {k: v for k, v in task_elig.items()
                             if self._by_name[k].freespin_eligible}
                protected = {k: v for k, v in task_elig.items()
                             if not self._by_name[k].freespin_eligible}

                if fs_pool:
                    sorted_fs  = sorted(fs_pool.items(), key=lambda kv: kv[1])
                    freespin_task = sorted_fs[0][0]           # worst eligible task
                    fs_values  = sorted(fs_pool.values())
                    fs_result  = fs_values[1] if len(fs_values) >= 2 else fs_values[0]
                else:
                    fs_result = 4

                protected_min = min(protected.values()) if protected else fs_result
                freespin_elig = min(fs_result, protected_min)

        effective_elig = freespin_elig
        freespin_used  = freespin_elig > raw_base_elig

        # Step 4: base mark
        base_mark, grade_lbl = self._elig_to_mark(effective_elig, scores)

        # Step 5: bonus mark
        band_key  = self._elig_to_band_key(effective_elig)
        bonus_pts = (
            sum(a.bonus(band_key, scores.get(a.name, 0)) for a in cfg.assessments)
            if band_key else 0
        )
        bonus_mark = self._scale_bonus(bonus_pts, band_key)

        # Step 6: summary string
        summary = self._make_summary(scores)

        return PortfolioResult(
            scores=scores,
            raw_base_eligibility=raw_base_elig,
            freespin_eligibility=freespin_elig,
            freespin_used=freespin_used,
            freespin_task=freespin_task,
            base_eligibility=effective_elig,
            base_mark=base_mark,
            grade_label=grade_lbl,
            bonus_points=bonus_pts,
            bonus_mark=bonus_mark,
            total_mark=base_mark + bonus_mark,
            summary=summary,
        )

    def _elig_to_mark(self, eligibility: int, scores: Dict[str, int]) -> Tuple[int, str]:
        cfg = self.cfg
        if eligibility <= 0:
            fail_pts = sum(
                a.fail_pts(scores.get(a.name, 0)) for a in cfg.assessments
            )
            mark = 0
            for band in sorted(cfg.fail_mark_bands):
                if fail_pts >= band:
                    mark = band
            return mark, cfg.eligibility_labels[0]

        idx = max(0, min(eligibility, len(cfg.eligibility_marks) - 1))
        return cfg.eligibility_marks[idx], cfg.eligibility_labels[idx]

    def _elig_to_band_key(self, eligibility: int) -> Optional[str]:
        return {0: None, 1: "pass", 2: "credit", 3: "distinction", 4: "hd"}.get(
            eligibility
        )

    @staticmethod
    def _round_half_up(x: float) -> int:
        """Excel-style ROUND: 0.5 rounds UP (not Python banker's rounding)."""
        import math
        return math.floor(x + 0.5)

    def _scale_bonus(self, pts: int, band_key: Optional[str]) -> int:
        """
        Exact Excel bonus formula:
          if pts > threshold:
              MIN(max, 10 + ROUND(scaling × (pts − threshold) / threshold))
          else:
              MAX(0,  ROUND(scaling × pts / threshold))
        HD band uses direct sum (no scaling).
        """
        cfg = self.cfg
        if band_key is None:
            return 0
        if band_key == "hd" and cfg.bonus_hd_direct:
            return max(0, min(cfg.bonus_max, pts))

        threshold = cfg.bonus_thresholds.get(band_key, 1)
        if threshold == 0:
            return 0

        rhu = self._round_half_up
        if pts > threshold:
            return min(cfg.bonus_max, 10 + rhu(cfg.bonus_scaling * (pts - threshold) / threshold))
        else:
            return max(0, min(cfg.bonus_max, rhu(cfg.bonus_scaling * pts / threshold)))

    def _make_summary(self, scores: Dict[str, int]) -> str:
        parts = []
        for a in self.cfg.assessments:
            if not a.in_summary:
                continue
            lbl = grade_label(scores.get(a.name, 0))
            parts.append(f"{a.display}({lbl})")
        return " ".join(parts)


# ─────────────────────────────────────────────────────────────────────────────
# Canvas column name normaliser
# ─────────────────────────────────────────────────────────────────────────────

class CanvasGradeMapper:
    """
    Maps Canvas assignment names (which may have a trailing ' (685679)' ID
    suffix) to the stable assessment names defined in the TOML.

    Usage
    -----
    mapper = CanvasGradeMapper(config)
    adef   = mapper.assignment_by_canvas_name("Lab 1 - P (685679)")
    # → AssessmentDef(name="lab_1_pass", ...)
    """

    def __init__(self, config: PortfolioConfig):
        self.cfg       = config
        self._strip_re = re.compile(config.canvas_strip_id_pattern)
        # Build lookup: normalised_name → AssessmentDef
        self._by_norm: Dict[str, AssessmentDef] = {
            a.canvas_column: a for a in config.assessments
        }

    def normalise(self, name: str) -> str:
        """Strip trailing ' (12345)' from a Canvas assignment name."""
        return self._strip_re.sub("", str(name)).strip()

    def assessment_for(self, canvas_name: str) -> Optional[AssessmentDef]:
        """Return the AssessmentDef matching a Canvas assignment name, or None."""
        return self._by_norm.get(self.normalise(canvas_name))


# ─────────────────────────────────────────────────────────────────────────────
# Canvas manager — wraps canvasapi
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class StudentRecord:
    """Lightweight student data container returned by CanvasManager."""
    canvas_id: int
    name: str          # sortable "Last, First"
    sis_user_id: str   # Swinburne student ID
    sis_login_id: str
    email: str = ""

    @property
    def student_id(self) -> str:
        return self.sis_user_id or self.sis_login_id


class CanvasManager:
    """
    High-level Canvas operations built on top of the ``canvasapi`` library.

    Parameters
    ----------
    base_url  : str   Canvas institution URL, e.g. https://swinburne.instructure.com
    api_token : str   Personal access token from Canvas → Account → Settings
    config    : PortfolioConfig   Rubric config (used for name mapping)

    All methods are **synchronous** and safe to call from a thread pool
    (e.g. ``run.io_bound()`` in NiceGUI, or ``ThreadPoolExecutor`` elsewhere).

    Raises
    ------
    InvalidAccessToken   Bad or expired API token.
    Unauthorized         Token valid but not permitted for this resource.
    RateLimitExceeded    Canvas 429 — caller should wait and retry.
    ResourceDoesNotExist Course or assignment not found.
    CanvasException      Any other Canvas API error.
    """

    def __init__(
        self,
        base_url: str,
        api_token: str,
        config: PortfolioConfig,
    ) -> None:
        self._canvas = Canvas(base_url, api_token)
        self._config = config
        self._mapper = CanvasGradeMapper(config)

    # ── Convenience re-exports so callers need not import canvasapi directly ──

    @staticmethod
    def exceptions() -> tuple:
        """Return the tuple of canvasapi exceptions for use in except clauses."""
        return (
            InvalidAccessToken,
            Unauthorized,
            RateLimitExceeded,
            ResourceDoesNotExist,
            CanvasException,
        )

    # ── Identity ──────────────────────────────────────────────────────────────

    def whoami(self) -> User:
        """Return the canvasapi User object for the token owner."""
        return self._canvas.get_current_user()

    # ── Course ────────────────────────────────────────────────────────────────

    def get_course(self, course_id: int) -> Course:
        """Return the canvasapi Course object."""
        return self._canvas.get_course(course_id)

    # ── Students ──────────────────────────────────────────────────────────────

    def get_students(self, course_id: int) -> List[StudentRecord]:
        """
        Return all active students enrolled in ``course_id``,
        sorted by sortable name (Last, First).

        Uses ``Course.get_users`` with ``enrollment_type=student``.
        """
        course = self._canvas.get_course(course_id)
        students: List[StudentRecord] = []
        for u in course.get_users(
            enrollment_type=["student"],
            enrollment_state=["active"],
            include=["email", "sis_user_id", "sis_login_id"],
        ):
            students.append(StudentRecord(
                canvas_id=u.id,
                name=getattr(u, "sortable_name", None) or u.name,
                sis_user_id=str(getattr(u, "sis_user_id", "") or ""),
                sis_login_id=str(getattr(u, "sis_login_id", "") or ""),
                email=getattr(u, "email", "") or "",
            ))
        return sorted(students, key=lambda s: s.name.lower())

    # ── Assignments ───────────────────────────────────────────────────────────

    def get_assignment_map(self, course_id: int) -> Dict[int, AssessmentDef]:
        """
        Return ``{canvas_assignment_id: AssessmentDef}`` for all assignments
        in the course that match a TOML assessment by (normalised) name.

        Unmatched Canvas assignments are silently ignored.
        """
        course = self._canvas.get_course(course_id)
        result: Dict[int, AssessmentDef] = {}
        for ca in course.get_assignments():
            adef = self._mapper.assessment_for(ca.name)
            if adef is not None:
                result[ca.id] = adef
                logger.debug("Matched Canvas assignment %r → %s", ca.name, adef.name)

        matched   = len(result)
        expected  = len(self._config.assessments)
        logger.info("Matched %d / %d assessments in Canvas", matched, expected)
        if matched < expected:
            found = {a.name for a in result.values()}
            missing = [a.name for a in self._config.assessments if a.name not in found]
            logger.warning("Unmatched TOML assessments: %s", ", ".join(missing))

        return result

    # ── Submissions ───────────────────────────────────────────────────────────

    def get_all_scores(
        self,
        course_id: int,
        assignment_map: Dict[int, AssessmentDef],
    ) -> Dict[int, Dict[str, int]]:
        """
        Bulk-fetch every active student's submission scores for all
        assignments in ``assignment_map``.

        Uses ``Course.get_multiple_submissions`` (one paginated request)
        — far more efficient than per-assignment loops.

        Returns
        -------
        ``{canvas_student_id: {assessment_name: grade_score (0-6)}}``
        """
        course = self._canvas.get_course(course_id)

        subs = course.get_multiple_submissions(
            student_ids=["all"],
            assignment_ids=list(assignment_map.keys()),
            workflow_state="any",
        )

        scores: Dict[int, Dict[str, int]] = {}
        for sub in subs:
            aid  = sub.assignment_id
            uid  = sub.user_id
            adef = assignment_map.get(aid)
            if adef is None:
                continue
            raw = getattr(sub, "score", None)
            val = 0 if raw is None else max(0, min(MAX_GRADE, round(float(raw))))
            scores.setdefault(uid, {})[adef.name] = val

        logger.info(
            "Retrieved submission scores for %d students across %d assignments",
            len(scores),
            len(assignment_map),
        )
        return scores

    def get_my_scores(
        self,
        course_id: int,
        assignment_map: Dict[int, AssessmentDef],
        my_canvas_id: int,
    ) -> Dict[str, int]:
        """
        Fetch submission scores for a *single* student (the token owner).

        Uses ``Course.get_multiple_submissions`` with the student's own
        canvas ID so they cannot see other students' data.

        Returns
        -------
        ``{assessment_name: grade_score (0-6)}``
        """
        course = self._canvas.get_course(course_id)

        subs = course.get_multiple_submissions(
            student_ids=[my_canvas_id],
            assignment_ids=list(assignment_map.keys()),
            workflow_state="any",
        )

        scores: Dict[str, int] = {}
        for sub in subs:
            adef = assignment_map.get(sub.assignment_id)
            if adef is None:
                continue
            raw = getattr(sub, "score", None)
            scores[adef.name] = (
                0 if raw is None else max(0, min(MAX_GRADE, round(float(raw))))
            )

        return scores

    # ── Grade upload ──────────────────────────────────────────────────────────

    def _find_assignment_by_name(self, course_id: int, name: str) -> Optional[int]:
        """Return the Canvas assignment ID whose (normalised) name matches ``name``."""
        course = self._canvas.get_course(course_id)
        for ca in course.get_assignments():
            if self._mapper.normalise(ca.name) == name:
                return ca.id
        return None

    def push_portfolio_marks(
        self,
        course_id: int,
        students: List[StudentRecord],
        results: Dict[int, "PortfolioResult"],  # noqa: F821 (forward ref)
        dry_run: bool = False,
    ) -> Tuple[int, int]:
        """
        POST Portfolio Base and Bonus marks back to Canvas for every student.

        Locates the two upload assignments by name from the TOML
        (``canvas.portfolio_base_assignment`` and
        ``canvas.portfolio_bonus_assignment``).

        Parameters
        ----------
        dry_run : bool
            If True, calculate and log everything but do not call ``edit()``.

        Returns
        -------
        (ok_count, fail_count)
        """
        cfg = self._config

        # Locate upload assignment IDs
        base_aid  = self._find_assignment_by_name(
            course_id, cfg.canvas_portfolio_base_assignment
        )
        bonus_aid = self._find_assignment_by_name(
            course_id, cfg.canvas_portfolio_bonus_assignment
        )

        if base_aid is None:
            raise ResourceDoesNotExist(
                f"Canvas assignment '{cfg.canvas_portfolio_base_assignment}' not found."
            )
        if bonus_aid is None:
            raise ResourceDoesNotExist(
                f"Canvas assignment '{cfg.canvas_portfolio_bonus_assignment}' not found."
            )

        logger.info(
            "Uploading to Canvas — Base assignment: %d  Bonus assignment: %d%s",
            base_aid,
            bonus_aid,
            "  [DRY RUN]" if dry_run else "",
        )

        course = self._canvas.get_course(course_id)

        # Fetch assignment objects (needed to call get_submission().edit())
        base_asmt  = course.get_assignment(base_aid)
        bonus_asmt = course.get_assignment(bonus_aid)

        ok = fail = 0
        for student in students:
            result = results.get(student.canvas_id)
            if result is None:
                continue

            for asmt, value in (
                (base_asmt,  result.base_mark),
                (bonus_asmt, result.bonus_mark),
            ):
                try:
                    if not dry_run:
                        sub = asmt.get_submission(student.canvas_id)
                        sub.edit(submission={"posted_grade": value})
                    logger.debug(
                        "%s  %s → %d%s",
                        student.name,
                        asmt.name,
                        value,
                        " [DRY]" if dry_run else "",
                    )
                    ok += 1
                except CanvasException as exc:
                    logger.error(
                        "PUT failed for %s / %s: %s", student.name, asmt.name, exc
                    )
                    fail += 1

        logger.info("Push complete — %d OK, %d errors", ok, fail)
        return ok, fail
