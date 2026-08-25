"""
portfolio_lib.py — Shared library for portfolio-based assessment calculation
============================================================================
Provides
  PortfolioConfig      loads and validates a rubric TOML file
  AssessmentDef        one assessment definition (from TOML)
  PortfolioResult      all computed fields for one student
  PortfolioCalculator  computes base / bonus marks from task grades
  CanvasClient         paginated Canvas LMS REST API (GET + PUT)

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
from urllib.parse import urlencode

try:
    import tomllib                        # Python 3.11+
except ModuleNotFoundError:
    try:
        import tomli as tomllib           # pip install tomli
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "Python < 3.11 requires 'tomli': pip install tomli"
        ) from exc

import requests

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Grade scale helpers
# ─────────────────────────────────────────────────────────────────────────────

GRADE_LABELS: Dict[int, str] = {0: "X", 1: "✔", 2: "C", 3: "D", 4: "HD", 5: "HD+", 6: "HD++",}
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
    canvas_column: str
    graded: bool                    # True = 0-6 grade; False = binary 0/1
    in_summary: bool                # include in Results summary string
    freespin_eligible: bool         # can this task be dropped by the freespin?
    base_eligibility: List[int]     # [score_0..score_6] → eligibility 0-4
    fail_points: List[int]          # [score_0..score_6] → fail-grade pts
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
            "pass": self.pass_bonus,
            "credit": self.credit_bonus,
            "distinction": self.distinction_bonus,
            "hd": self.hd_bonus,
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
    eligibility_marks: List[int]      # index = eligibility level 0-4
    eligibility_labels: List[str]
    fail_mark_bands: List[int]
    freespin_enabled: bool
    freespin_drop_count: int
    bonus_max: int
    bonus_scaling: int
    bonus_thresholds: Dict[str, int]  # "pass"|"credit"|"distinction"
    bonus_hd_direct: bool
    grade_labels: Dict[int, str]
    assessments: List[AssessmentDef]

    @classmethod
    def load(cls, path: Path | str) -> "PortfolioConfig":
        path = Path(path)
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)

        g = raw.get("grading", {})
        f = raw.get("freespin", {})
        b = raw.get("bonus", {})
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
    """All computed fields for one student's portfolio."""
    # Scores that were fed in (name → 0-6)
    scores: Dict[str, int]

    # Base calculation
    raw_base_eligibility: int      # min eligibility before freespin
    freespin_eligibility: int      # min eligibility after freespin
    freespin_used: bool            # did freespin actually improve things?
    freespin_task: Optional[str]   # which assessment was dropped

    base_eligibility: int          # effective eligibility (=freespin_eligibility)
    base_mark: int                 # 0-80 (or 20-45 for N)
    grade_label: str               # N / P / C / D / HD

    # Bonus calculation
    bonus_points: int              # raw points for relevant band
    bonus_mark: int                # 0-15

    # Totals
    total_mark: int                # base + bonus

    # Summary string (graded tasks only, e.g. "Test1(D) Test2(C) ...")
    summary: str

    @property
    def is_passing(self) -> bool:
        return self.base_eligibility >= 1


# ─────────────────────────────────────────────────────────────────────────────
# Calculator
# ─────────────────────────────────────────────────────────────────────────────

class PortfolioCalculator:
    """
    Compute portfolio base and bonus marks from a set of task grades.

    Parameters
    ----------
    config : PortfolioConfig
        Loaded rubric configuration.
    """

    def __init__(self, config: PortfolioConfig):
        self.cfg = config
        # Map assessment name → definition for O(1) lookup
        self._by_name: Dict[str, AssessmentDef] = {
            a.name: a for a in config.assessments
        }

    # ── Public API ────────────────────────────────────────────────────────────

    def calculate(self, scores: Dict[str, int]) -> PortfolioResult:
        """
        Compute the portfolio result for a student.

        Parameters
        ----------
        scores : dict
            {assessment_name: grade_score (0-6)}.
            Missing assessments are treated as score=0.

        Returns
        -------
        PortfolioResult
        """
        scores = self._normalise(scores)
        return self._compute(scores)

    def what_if(
        self,
        current: Dict[str, int],
        overrides: Dict[str, int],
    ) -> PortfolioResult:
        """
        Return a result assuming hypothetical grades for some assessments.

        Parameters
        ----------
        current : dict
            Current downloaded grades.
        overrides : dict
            Hypothetical grades to substitute (assessment_name → score).
        """
        merged = {**self._normalise(current), **overrides}
        return self._compute(merged)

    def best_possible(self, current: Dict[str, int]) -> PortfolioResult:
        """
        Return result assuming all assessments not yet done reach their max score.
        "Not yet done" = current score is 0.
        """
        n = self._normalise(current)
        hyp = {
            name: (a.max_score if n.get(name, 0) == 0 else n[name])
            for name, a in self._by_name.items()
        }
        return self._compute(hyp)

    def minimum_pass(self, current: Dict[str, int]) -> PortfolioResult:
        """
        Return result assuming all assessments not yet done receive exactly
        the minimum score needed to keep Pass eligibility (score=1).
        """
        n = self._normalise(current)
        hyp = {
            name: (1 if n.get(name, 0) == 0 else n[name])
            for name in self._by_name
        }
        return self._compute(hyp)

    def ungraded_tasks(self, current: Dict[str, int]) -> List[AssessmentDef]:
        """Return assessments where current score == 0 (not yet submitted)."""
        n = self._normalise(current)
        return [a for a in self.cfg.assessments if n.get(a.name, 0) == 0]

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _normalise(self, scores: Dict[str, int]) -> Dict[str, int]:
        """Ensure every known assessment has a score (default 0)."""
        return {a.name: max(0, min(scores.get(a.name, 0), MAX_GRADE))
                for a in self.cfg.assessments}

    def _compute(self, scores: Dict[str, int]) -> PortfolioResult:
        cfg = self.cfg

        # ── Step 1: per-task eligibility ─────────────────────────────────
        task_elig: Dict[str, int] = {
            a.name: a.eligibility(scores.get(a.name, 0))
            for a in cfg.assessments
        }

        # ── Step 2: raw base (no freespin) ───────────────────────────────
        raw_base_elig = min(task_elig.values()) if task_elig else 0

        # ── Step 3: freespin base ─────────────────────────────────────────
        # Mirrors the Excel formula:
        #   =IF(MIN(all)>0, MIN(SMALL(freespin_pool, 2), MIN(protected)), 0)
        #
        # "freespin_pool" = tasks with freespin_eligible=True (labs, orals, tests)
        # "protected"     = tasks with freespin_eligible=False (project, presentation)
        #
        # Effect: drop the ONE worst task from the freespin-eligible pool only.
        # Project and Presentation can never be freespun.
        # If any task has eligibility=0 (never submitted), freespin_base=0.
        freespin_elig = raw_base_elig
        freespin_task: Optional[str] = None

        if cfg.freespin_enabled:
            all_eligs = list(task_elig.values())
            if min(all_eligs) == 0:
                # Any elig=0 → outright fail, freespin doesn't apply
                freespin_elig = 0
            else:
                fs_pool = {k: v for k, v in task_elig.items()
                           if self._by_name[k].freespin_eligible}
                protected = {k: v for k, v in task_elig.items()
                             if not self._by_name[k].freespin_eligible}

                if fs_pool:
                    sorted_fs = sorted(fs_pool.items(), key=lambda kv: kv[1])
                    freespin_task = sorted_fs[0][0]  # worst eligible task
                    # SMALL(pool, 2) = 2nd smallest
                    fs_values = sorted(fs_pool.values())
                    fs_result = fs_values[1] if len(fs_values) >= 2 else fs_values[0]
                else:
                    fs_result = 4  # no freespin pool → no constraint from it

                protected_min = (min(protected.values()) if protected else fs_result)
                freespin_elig = min(fs_result, protected_min)

        effective_elig = freespin_elig
        freespin_used = (freespin_elig > raw_base_elig)

        # ── Step 4: base mark ─────────────────────────────────────────────
        base_mark, grade_lbl = self._elig_to_mark(effective_elig, scores)

        # ── Step 5: bonus mark ────────────────────────────────────────────
        band_key = self._elig_to_band_key(effective_elig)
        bonus_pts = sum(
            a.bonus(band_key, scores.get(a.name, 0))
            for a in cfg.assessments
        ) if band_key else 0

        bonus_mark = self._scale_bonus(bonus_pts, band_key)

        # ── Step 6: summary string ────────────────────────────────────────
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

    def _elig_to_mark(
        self, eligibility: int, scores: Dict[str, int]
    ) -> Tuple[int, str]:
        """Convert eligibility level to (base_mark, grade_label)."""
        cfg = self.cfg
        if eligibility <= 0:
            # Fail path: compute from fail_points
            fail_pts = sum(
                a.fail_pts(scores.get(a.name, 0))
                for a in cfg.assessments
            )
            mark = 0
            for band in sorted(cfg.fail_mark_bands):
                if fail_pts >= band:
                    mark = band
            return mark, cfg.eligibility_labels[0]  # "N"

        # Pass or better
        idx = max(0, min(eligibility, len(cfg.eligibility_marks) - 1))
        return cfg.eligibility_marks[idx], cfg.eligibility_labels[idx]

    def _elig_to_band_key(self, eligibility: int) -> Optional[str]:
        """Map eligibility level to bonus band key."""
        return {0: None, 1: "pass", 2: "credit", 3: "distinction", 4: "hd"}.get(
            eligibility
        )

    @staticmethod
    def _round_half_up(x: float) -> int:
        """
        Excel-style ROUND: 0.5 rounds UP (not banker's rounding).
        Python's built-in round() uses banker's rounding (round-half-to-even).
        """
        import math
        return math.floor(x + 0.5)

    def _scale_bonus(self, pts: int, band_key: Optional[str]) -> int:
        """
        Apply the exact Excel bonus formula:
          if pts > threshold:
              MIN(max, 10 + ROUND(scaling × (pts - threshold) / threshold))
          else:
              MAX(0,  ROUND(scaling × pts / threshold))

        For HD band: direct sum, clamped to [0, max] (no scaling).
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
            scaled = 10 + rhu(cfg.bonus_scaling * (pts - threshold) / threshold)
            return min(cfg.bonus_max, scaled)
        else:
            scaled = rhu(cfg.bonus_scaling * pts / threshold)
            return max(0, min(cfg.bonus_max, scaled))

    def _make_summary(self, scores: Dict[str, int]) -> str:
        """Build the graded-tasks summary string, e.g. 'Oral1-3(C) Test1(D)'."""
        parts = []
        for a in self.cfg.assessments:
            if not a.in_summary:
                continue
            lbl = grade_label(scores.get(a.name, 0))
            parts.append(f"{a.display}({lbl})")
        return " ".join(parts)


# ─────────────────────────────────────────────────────────────────────────────
# Canvas REST client
# ─────────────────────────────────────────────────────────────────────────────

class CanvasAPIError(Exception):
    """Non-2xx Canvas API response."""

class RateLimitError(CanvasAPIError):
    """Canvas returned HTTP 429."""


@dataclass
class CanvasStudent:
    canvas_id: int
    name: str           # sortable "Last, First"
    sis_user_id: str
    sis_login_id: str
    email: str = ""

    @property
    def student_id(self) -> str:
        return self.sis_user_id or self.sis_login_id


class CanvasClient:
    """
    Paginated Canvas LMS REST API client.

    Parameters
    ----------
    base_url  : str   Canvas institution URL
    api_token : str   Personal access token
    per_page  : int   Items per page (Canvas max = 100)
    """

    def __init__(self, base_url: str, api_token: str, per_page: int = 100):
        self.base_url = base_url.rstrip("/")
        self.per_page = per_page
        self._session = requests.Session()
        self._session.headers.update(
            {"Authorization": f"Bearer {api_token}", "Accept": "application/json"}
        )

    # ── helpers ──────────────────────────────────────────────────────────────

    def _url(self, path: str) -> str:
        return f"{self.base_url}/api/v1{path}"

    def _check(self, resp: requests.Response) -> requests.Response:
        if resp.status_code == 429:
            raise RateLimitError("Canvas rate limit. Wait 60 s then retry.")
        if not resp.ok:
            raise CanvasAPIError(f"HTTP {resp.status_code}: {resp.url}\n{resp.text[:400]}")
        return resp

    def _paginate(self, url: str, params: Optional[Dict] = None) -> Iterator[Any]:
        params = dict(params or {})
        params.setdefault("per_page", self.per_page)
        next_url: Optional[str] = url
        while next_url:
            resp = self._check(self._session.get(next_url, params=params))
            yield from resp.json()
            next_url = None
            params = {}
            for part in resp.headers.get("Link", "").split(","):
                if 'rel="next"' in part:
                    next_url = part.split(";")[0].strip().strip("<>")

    def _paginate_url(self, raw_url: str) -> Iterator[Any]:
        next_url: Optional[str] = raw_url
        while next_url:
            resp = self._check(self._session.get(next_url))
            yield from resp.json()
            next_url = None
            for part in resp.headers.get("Link", "").split(","):
                if 'rel="next"' in part:
                    next_url = part.split(";")[0].strip().strip("<>")

    # ── public ───────────────────────────────────────────────────────────────

    def whoami(self) -> Dict[str, Any]:
        """Return the /users/self profile of the token owner."""
        return self._check(self._session.get(self._url("/users/self"))).json()

    def get_course(self, course_id: int) -> Dict[str, Any]:
        return self._check(
            self._session.get(self._url(f"/courses/{course_id}"))
        ).json()

    def get_students(self, course_id: int) -> List[CanvasStudent]:
        """All active enrolled students, sorted by sortable name."""
        params = {
            "enrollment_type[]": "student",
            "enrollment_state[]": "active",
            "include[]":         ["email", "sis_user_id", "sis_login_id"],
        }
        students = []
        for u in self._paginate(self._url(f"/courses/{course_id}/users"), params):
            students.append(CanvasStudent(
                canvas_id=u["id"],
                name=u.get("sortable_name") or u.get("name", ""),
                sis_user_id=str(u.get("sis_user_id") or ""),
                sis_login_id=str(u.get("sis_login_id") or ""),
                email=u.get("email", ""),
            ))
        return sorted(students, key=lambda s: s.name.lower())

    def get_all_submissions(
        self,
        course_id: int,
        assignment_ids: List[int],
    ) -> List[Dict[str, Any]]:
        """
        Bulk-fetch all students' submissions for the given assignment IDs.
        Uses a single paginated call (far cheaper than per-assignment loops).
        Returns raw submission dicts from Canvas.
        """
        if not assignment_ids:
            return []
        qs = [("student_ids[]", "all"), ("workflow_state", "any"),
              ("per_page", self.per_page)]
        for aid in assignment_ids:
            qs.append(("assignment_ids[]", aid))
        url = f"{self._url(f'/courses/{course_id}/students/submissions')}?{urlencode(qs)}"
        return list(self._paginate_url(url))

    def get_student_submissions(
        self,
        course_id: int,
        user_id: str,
        assignment_ids: List[int],
    ) -> List[Dict[str, Any]]:
        """Submissions for a single student identified by Canvas user_id or SIS ID."""
        if not assignment_ids:
            return []
        qs = [("student_ids[]", user_id), ("workflow_state", "any"),
              ("per_page", self.per_page)]
        for aid in assignment_ids:
            qs.append(("assignment_ids[]", aid))
        url = f"{self._url(f'/courses/{course_id}/students/submissions')}?{urlencode(qs)}"
        return list(self._paginate_url(url))

    def get_assignments(self, course_id: int) -> List[Dict[str, Any]]:
        """All assignments in the course (name, id, points_possible)."""
        return list(self._paginate(
            self._url(f"/courses/{course_id}/assignments"),
            {"per_page": self.per_page}
        ))

    def put_grade(
        self,
        course_id: int,
        assignment_id: int,
        student_canvas_id: int,
        posted_grade: float,
    ) -> Dict[str, Any]:
        """Write one grade for one student on one assignment."""
        url = self._url(
            f"/courses/{course_id}/assignments/{assignment_id}"
            f"/submissions/{student_canvas_id}"
        )
        return self._check(
            self._session.put(url, json={"submission": {"posted_grade": posted_grade}})
        ).json()


# ─────────────────────────────────────────────────────────────────────────────
# Canvas column → assessment score mapper
# ─────────────────────────────────────────────────────────────────────────────

class CanvasGradeMapper:
    """
    Maps a downloaded Canvas gradebook row (column_name → raw_value) to
    a {assessment_name: grade_score} dict understood by PortfolioCalculator.

    The Canvas gradebook export includes column names like
    "Lab 1 - P (685679)".  The TOML stores "Lab 1 - P".  This class
    strips the ID suffix and matches columns to assessments.
    """

    def __init__(self, config: PortfolioConfig):
        self.cfg = config
        self._strip_re = re.compile(config.canvas_strip_id_pattern)

    def normalise_col(self, col: str) -> str:
        """Strip trailing ' (12345)' from a Canvas column header."""
        return self._strip_re.sub("", str(col)).strip()

    def build_column_map(self, headers: List[str]) -> Dict[str, str]:
        """
        Return {canvas_col_original → assessment_name} for all assessments
        that can be matched in the provided headers.
        """
        normalised = {h: self.normalise_col(h) for h in headers}
        wanted = {a.canvas_column: a.name for a in self.cfg.assessments}
        result = {}
        for orig, norm in normalised.items():
            if norm in wanted:
                result[orig] = wanted[norm]
        return result

    def row_to_scores(
        self,
        row: Dict[str, Any],
        col_map: Dict[str, str],
    ) -> Dict[str, int]:
        """
        Convert one gradebook row to {assessment_name: grade_score}.
        Missing / None values → 0.
        """
        scores: Dict[str, int] = {}
        for col, name in col_map.items():
            raw = row.get(col)
            if raw is None or raw == "":
                scores[name] = 0
            else:
                try:
                    scores[name] = max(0, min(MAX_GRADE, round(float(raw))))
                except (TypeError, ValueError):
                    scores[name] = 0
        return scores
