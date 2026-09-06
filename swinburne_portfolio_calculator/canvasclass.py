import logging
from enum import Enum, auto

import canvasapi
import canvasapi.course
import canvasapi.user
import canvasapi.assignment

from pydantic import ConfigDict, validate_call

from swinburne_portfolio_calculator.configs import PortfolioConfig


class CanvasProgress(Enum):
    STUDENT = auto()
    ASSESSMENTS = auto()
    PORTFOLIO = auto()
    GRADES = auto()


class MissingAssignmentError(KeyError):
    def __init__(self, assignment: str):
        super().__init__(f'Unable to locate required assignment in Canvas shell: {assignment}')
        self.assignment = assignment


class CanvasManager:
    def __init__(self, canvas_url: str, token: str, rubric: PortfolioConfig):
        self._log = logging.getLogger('swinburne_portfolio_calculator.{self.__class__.__name__}')
        self._canvas = canvasapi.Canvas(canvas_url, token)
        self._rubric = rubric

        self._user: canvasapi.user.User = self._canvas.get_current_user()
        self._log.info(f'Connected to Canvas as {self._user.name}')

        self._log.info(f'Looking for Canvas Unit Shells that match Unit Code: {rubric.unit.code}')
        self._units: list[canvasapi.course.Course] = sorted([u for u in self._canvas.get_courses() if self._rubric.unit.code in u.name], key=lambda u: u.created_at, reverse=True)
        self._log.info(f'Found: {', '.join([u.name for u in self._units])}')

        self._unit: canvasapi.course.Course | None = None
        self._students: dict[int, canvasapi.user.User] = {}
        self._freespin_assignment: canvasapi.assignment.Assignment | None = None
        self._assignments: dict[int, canvasapi.assignment.Assignment] = {}
        self._portfolio_assessments = []
        self._freespin_used: dict[int, bool] = {}
        self._grades: dict[int, dict[str, int]] = {}

    @property
    def user(self) -> canvasapi.user.User:
        """Return the user attached with this API Token"""
        return self._user

    @property
    def units(self) -> list[canvasapi.course.Course]:
        """Return a list of all units accessible to the user that match the Unit Code in the PortfolioRubric"""
        return self._units

    @property
    def unit(self) -> canvasapi.course.Course:
        return self._unit

    def get_status_message(self, status: CanvasProgress) -> str:
        match status:
            case CanvasProgress.STUDENT:
                return f'Found {len(self._students)} enrolled students in {self._unit.name}'
            case CanvasProgress.ASSESSMENTS:
                return f'Validated {len(self._assignments)} / {len(self._rubric.assessments)} assessments in Canvas'
            case CanvasProgress.GRADES:
                return f'Downloaded grades for {len(self._grades)} students across {len(self._assignments)} assignments'

    @property
    def assignment_names(self) -> str:
        return ', '.join([a.name for a in self._portfolio_assessments])

    @validate_call(config=ConfigDict(arbitrary_types_allowed=True))
    def select_unit(self, unit: canvasapi.course.Course):
        """Set the selected Unit for future operations"""
        if unit not in self._units: raise ValueError(f'Unit {unit.name} not found. Please try again.')
        self._log.info(f'Selected Unit: {unit.name}')
        self._unit = unit

    def fetch_students(self) -> None:
        """Fetch all enrolled students in self._unit and store in self._students"""
        self._log.info(f'Downloading all students enrolled in {self.unit.name}')
        self._students = {u.id: u for u in self._unit.get_users( enrollment_type=["student"], enrollment_state=["active"])}
        self._log.debug(f'Found {len(self._students)} enrolled students')

    def find_portfolio_assessments(self) -> None:
        """Find all Canvas Assignment that map to the Portfolio Rubric assessments and store in self._assignments"""
        self._log.info(f'Checking that Canvas Shell contains {f'Free Spin({self._rubric.freespin.canvas_name}) AND' if self._rubric.freespin.enabled else ''} all Portfolio assignments({', '.join(self._rubric.assessments.keys())})')
        debug_msg_format_width = len(str(len(self._rubric.assessments)))

        for a in self._unit.get_assignments():
            if self._rubric.freespin.enabled and a.name == self._rubric.freespin.canvas_name:
                self._freespin_assignment = a
                self._log.debug(f'  ✅ Found Freespin Assignment: {a.name}')

            elif a.name in self._rubric.assessments:
                self._assignments[a.id] = a
                self._log.debug(f'  ✅ Found Assignment ({len(self._assignments):>{debug_msg_format_width}}/{len(self._rubric.assessments)}): {a.name}')

        if len(self._assignments) < len(self._rubric.assessments):
            # Found fewer assignments than expected, raise Exception
            found = [a.name for a in self._assignments.values()]
            missing = [r for r in self._rubric.assessments.keys() if r not in found]
            raise MissingAssignmentError(', '.join(missing))

    def fetch_grades(self):
        """
        Bulk-fetch every active student's submission scores for all assignments in ``assignment_map``.

        Uses ``Course.get_multiple_submissions`` (one paginated request) — far more efficient than per-assignment loops.

        Returns
        -------
        ``{canvas_student_id: {assessment_name: grade_score (0-6)}}``
        """
        freespin_subs = self._unit.get_multiple_submissions(student_ids=['all'], assignment_ids=self._freespin_assignment.id)
        for free_spin_sub in freespin_subs:
            # User ID for submission not a valid student, likely "Test Student" in Canvas, ignore and move onto next
            if free_spin_sub.user_id not in self._students: continue

            raw = getattr(free_spin_sub, "score", None)
            val = 0 if raw is None else round(float(raw))
            self._freespin_used[free_spin_sub.user_id] = True if val == 1 else False

        subs = self._unit.get_multiple_submissions(student_ids=['all'], assignment_ids=self._assignments.keys())
        # Testing, first five students only
        # subs = self._unit.get_multiple_submissions(student_ids=list(self._students.keys())[:5], assignment_ids=self._assignments.keys())

        # Map student ID to dictionary of assessment name mapped to score
        for sub in subs:
            # User ID for submission not a valid student, likely "Test Student" in Canvas, ignore and move onto next
            if sub.user_id not in self._students: continue
            # Assignment ID is invalid, should not occur as have already filtered the search to only include assignments in self._assignments
            if sub.assignment_id not in self._assignments: raise RuntimeError(f'Unexpected assignment {sub.assignment_id} in list of results')

            raw = getattr(sub, "score", None)
            val = None if raw is None else round(float(raw))

            self._grades.setdefault(sub.user_id, {})[self._assignments[sub.assignment_id].name] = val
            self._log.debug(f'Student ({self._students[sub.user_id].sis_user_id}) Assignment({self._assignments[sub.assignment_id].name}) Score: {val}')
            yield 1

    def result_count(self) -> int:
        return len(self._assignments) * len(self._students)

    @property
    def students(self) -> dict[int, canvasapi.user.User]:
        return self._students

    @property
    def freespin_used(self) -> dict[int, bool]:
        return self._freespin_used

    @property
    def grades(self) -> dict[int, dict[str, int]]:
        return self._grades
