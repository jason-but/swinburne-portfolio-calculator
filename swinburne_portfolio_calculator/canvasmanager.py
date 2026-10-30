import logging
from enum import IntEnum, auto
from collections.abc import Iterator

import canvasapi
import canvasapi.course
import canvasapi.user
import canvasapi.assignment
from canvasapi.exceptions import CanvasException, BadRequest, InvalidAccessToken, Unauthorized, ResourceDoesNotExist, RequiredFieldMissing, Forbidden, RateLimitExceeded, Conflict, UnprocessableEntity

from pydantic import ConfigDict, validate_call

from .configs import NonEmptyStr

from swinburne_portfolio_calculator.configs import PortfolioConfig


class CanvasManager:
    class CanvasError(Exception):
        """
        Re-raise all CanvasException types in a cleaner way with a better decoded error message
        """
        def __init__(self, exception: CanvasException):
            match exception:
                case InvalidAccessToken():
                    super().__init__(f'Unable to access Canvas: {exception.message[0]['message']}')
                case ResourceDoesNotExist():
                    super().__init__(f'Requested resource unavailable: {exception.message}')
                case _:
                    super().__init__(f'Unspecified Canvas error({exception.__class__.__name__}): {exception.message}')

    class MissingAssignmentError(KeyError):
        def __init__(self, assignment: str):
            super().__init__(f'Unable to locate required assignment in Canvas shell: {assignment}')
            self.assignment = assignment

    class _State(IntEnum):
        Initial = auto()
        UnitList = auto()
        UnitSet = auto()
        AssessmentsValidated = auto()
        StudentsSelected = auto()

        def __str__(self):
            return self.name

    _NONE_RESETS = {_State.Initial: ('_unit', '_base_assignment', '_bonus_assignment', '_freespin_assignment'),
                    _State.UnitList: ('_unit', '_base_assignment', '_bonus_assignment', '_freespin_assignment'),
                    _State.UnitSet: ('_base_assignment', '_bonus_assignment', '_freespin_assignment'),
                    _State.AssessmentsValidated: (),
                    _State.StudentsSelected: ()
                    }
    """Variables that should be set to None when in this state"""

    _DICT_RESETS = {_State.Initial: ('_portfolio_assignments', '_students', '_freespin_gradebook', '_portfolio_gradebook'),
                    _State.UnitList: ('_portfolio_assignments', '_students', '_freespin_gradebook', '_portfolio_gradebook'),
                    _State.UnitSet: ('_portfolio_assignments', '_students', '_freespin_gradebook', '_portfolio_gradebook'),
                    _State.AssessmentsValidated: ('_students', '_freespin_gradebook', '_portfolio_gradebook'),
                    _State.StudentsSelected: ('_freespin_gradebook', '_portfolio_gradebook')
                    }
    """Variables that should be set to an empty dictionary when in this state"""

    def __init__(self, canvas_url: str, token: str):
        self._log = logging.getLogger('swinburne_portfolio_calculator.{self.__class__.__name__}')

        self._log.info(f'Connecting to Canvas at {canvas_url} with provided token')
        try:
            self._canvas = canvasapi.Canvas(canvas_url, token)
            self._user: canvasapi.user.User = self._canvas.get_current_user()
            self._log.info(f'Connected to Canvas as {self._user.name}')
        except InvalidAccessToken as e:
            raise CanvasManager.CanvasError(e) from None

        # Create internal variables to store downloaded information from Canvas
        self._units: list[canvasapi.course.Course] | None = None
        self._unit: canvasapi.course.Course | None = None
        self._portfolio_assignments: dict[int, canvasapi.assignment.Assignment] = {}
        self._base_assignment: canvasapi.assignment.Assignment | None = None
        self._bonus_assignment: canvasapi.assignment.Assignment | None = None
        self._freespin_assignment: canvasapi.assignment.Assignment | None = None
        self._students: dict[int, canvasapi.user.User] = {}
        self._freespin_gradebook: dict[int, bool] = {}
        self._portfolio_gradebook: dict[int, dict[str, int]] = {}

        self._set_state(CanvasManager._State.Initial)

    def _set_state(self, state: CanvasManager._State) -> None:
        """
        Change the internal state of the CanvasManager, resetting all internal variables based on State

        :param state: CanvasManager._State indicating new state
        """
        self._log.debug(f'Setting state to {state}')
        self._log.debug(f'  Resetting variables to None: {self._NONE_RESETS[state]}')
        self._log.debug(f'  Resetting variables to {{}}: {self._DICT_RESETS[state]}')
        for var in self._NONE_RESETS[state]: setattr(self, var, None)
        for var in self._DICT_RESETS[state]: setattr(self, var, {})
        self._state = state

    def find_user_units(self, unit_filter: str = '') -> list[canvasapi.course.Course]:
        """
        Find all Units accessible via this Token whose names match the given filter

        The filters Units is stored as a list of ``canvasapi.course.Course`` and is accessible via ``CanvasManager.units``

        :param unit_filter: String containing a partial match to the Canvas Course name. Should be the Unit Code
        :return: List of Units in Canvas that match the given filter
        :raise CanvasManager.CanvasError: If no Canvas Courses can be found that match the filter
        """
        self._log.info(f'Retrieving Canvas Unit Shells that match: {unit_filter}')
        self._units: list[canvasapi.course.Course] = sorted([u for u in self._canvas.get_courses() if unit_filter in u.name], key=lambda u: u.created_at, reverse=True)
        if len(self._units) == 0: raise CanvasManager.CanvasError(ResourceDoesNotExist(f'Canvas Unit Shell(s) matching "{unit_filter}" not found'))

        self._log.info(f'  Found: {', '.join([u.name for u in self._units])}')
        self._set_state(CanvasManager._State.UnitList)
        return self._units

    @validate_call(config=ConfigDict(arbitrary_types_allowed=True))
    def select_unit(self, unit: canvasapi.course.Course):
        """
        Specify which Unit in the previously retrieved unit list ``find_user_units()`` all future operations will use

        The selected Unit is stored as a ``canvasapi.course.Course`` and is accessible via ``CanvasManager.unit``

        :param unit: Canvas Course to select - **MUST** match one of the Units returned by ``find_user_units()``
        :raise RuntimeError: If method is called when internal state is not valid to call this method
        :raise KeyError: If selected Canvas Courses was not retrieved via earlier call to ``find_user_units()``
        """
        if self._state < CanvasManager._State.UnitList: raise RuntimeError(f'Attempting to select a Unit without first calling {self.__class__.__name__}.find_user_units()')

        if unit not in self._units: raise KeyError(f'{self.__class__.__name__}.select_unit(): Unit "{unit.name}" not in list of filtered Units')

        self._log.info(f'Setting Unit to: {unit.name}')
        self._unit = unit
        self._set_state(CanvasManager._State.UnitSet)

    @validate_call()
    def validate_portfolio_assessments(self, assessment_names: list[str], base_assessment_name: NonEmptyStr, bonus_assessment_name: NonEmptyStr, freespin_assessment_name: str | None = None) -> None:
        """
        Validate that this Canvas Shell has all the required assessments as defined in the Portfolio Configuration.

        The special assessments are stored respectively in ``_base_assignment``, ``_bonus_assignment`` and `` _freespin_assignment``. The Portfolio assessments
        are stored in ``_portfolio_assignments``. All assignments are stored as type ``canvasapi.assignment.Assignment``

        :param assessment_names: List containing Canvas Assignment names that we need to match in order to use the Portfolio
        :param base_assessment_name: String containing Canvas Assignment name designating where Portfolio Base Marks should be uploaded to after calculation
        :param bonus_assessment_name: String containing Canvas Assignment name designating where Portfolio Bonus Marks should be uploaded to after calculation
        :param freespin_assessment_name: String containing Canvas Assignment name designating if the Free Spin has been used (``None`` if this Portfolio does
                                         not support a Free Spin)
        :raise RuntimeError: If method is called when internal state is not valid to call this method
        :raise MissingAssignmentError: If not all required assessments were found in the Canvas Shell
        """
        if self._state < CanvasManager._State.UnitSet: raise RuntimeError(f'Attempting to validate Unit Portfolio Assessments without first calling {self.__class__.__name__}.select_unit()')

        debug_msg_format_width = len(str(len(assessment_names)))

        found: set[str] = set()
        required = set(assessment_names + [base_assessment_name] + [bonus_assessment_name])
        if freespin_assessment_name: required.add(freespin_assessment_name)
        self._log.info(f'Checking that Canvas Shell contains all required Assignments({required})')

        # Download all assessment in this Unit Shell from Canvas
        for a in self._unit.get_assignments():
            # This is not one of the assessments we are validating, move to the next
            if a.name not in required: continue

            # Add a found required assessment to the list
            found.add(a.name)

            if a.name == base_assessment_name:
                # Found the Portfolio Base assignment. Store and move to the next assignment
                self._base_assignment = a
                self._log.debug(f'  ✅ Found Portfolio Base Assignment: {a.name}')
                continue

            if a.name == bonus_assessment_name:
                # Found the Portfolio Bonus assignment. Store and move to the next assignment
                self._bonus_assignment = a
                self._log.debug(f'  ✅ Found Portfolio Bonus Assignment: {a.name}')
                continue

            if a.name == freespin_assessment_name:
                # Found the Freespin assignment. Store and move to the next assignment (if not required will never be matched)
                self._freespin_assignment = a
                self._log.debug(f'  ✅ Found Freespin Assignment: {a.name}')

            # Found a Portfolio assessment, add to internal list of assignments and add to set of found assessments
            self._portfolio_assignments[a.id] = a
            self._log.debug(f'  ✅ Found Assignment ({len(self._portfolio_assignments):>{debug_msg_format_width}}/{len(assessment_names)}): {a.name}')

        # Check we found all the required assessments and raise an exception if not
        missing = sorted(required - found)
        if missing: raise CanvasManager.MissingAssignmentError(', '.join(missing))

        self._set_state(CanvasManager._State.AssessmentsValidated)

    def select_students(self, student_filter: list[str] | None = None, section_filter: list[str] | None = None) -> None:
        """
        Select students from the Canvas Shell to eventually calculate Portfolio Results for. Students can be filtered to not extract the entire list of
        enrolled students

        Student information is stored as a dictionary mapping Canvas Student ID to the ``canvasapi.user.User`` representing that student and is accessible via
        ``CanvasManager.students``

        :param student_filter: List of strings containing student IDs or ``None`` for all students - Filter students to only include selected students
        :param section_filter: List of strings containing section IDs or ``None`` for all Sections - Filter sections to only include selected Sections in Canvas.
                               **NOTE:** If both ``student_filter`` and ``section_filter`` are selected will filter to selected ``student_filter`` **only** if
                               those students are also in ``section_filter``
        :raise RuntimeError: If method is called when internal state is not valid to call this method
        """
        if self._state < CanvasManager._State.AssessmentsValidated: raise RuntimeError(f'Attempting to select students without first calling {self.__class__.__name__}.validate_portfolio_assessments()')

        self._log.info(f'Downloading selected students records from {self.unit.name}')

        if any(enrollment.type == "StudentEnrollment" for enrollment in self._unit.get_enrollments(user_id=self._user.id)):
            self._log.info(f'  🧑‍🎓 Current user ({self._user}) is enrolled in {self._unit.name} as a Student')

            self._students = {self._user.id: self._user}
        else:
            self._log.info(f'  🧑‍🏫 Current user ({self._user}) is enrolled in course as a Teacher')

            selected_ids: set[str] = set(student_filter) if student_filter else None

            if student_filter: self._log.debug(f'  Filtering to student IDs: {selected_ids}')

            if section_filter:
                self._log.debug(f'  Filtering for students enrolled in section(s): {section_filter}')
                section_students = {enrollment.sis_user_id
                                    for section in self._unit.get_sections()
                                    if any(sf in section.name for sf in section_filter)
                                    for enrollment in section.get_enrollments(type='StudentEnrollment')
                                    }

                selected_ids = (section_students if selected_ids is None else selected_ids & section_students)
                self._log.debug(f'  IDs matching all filters: {selected_ids}')

            self._students = {u.id: u
                              for u in self._unit.get_users(enrollment_type=["student"], enrollment_state=["active"])
                              if selected_ids is None or u.sis_user_id in selected_ids
                              }
            if len(self._students) == 0: raise LookupError(f'No students match provided filters: student_filter({', '.join(student_filter)}) section_filter({', '.join(section_filter)})')

        self._log.info(f'  ✅ Selected {len(self._students)} enrolled students')
        self._set_state(CanvasManager._State.StudentsSelected)

    def update_freespin_gradebook(self) -> None:
        """
        Update the internal gradebook for the Free Spin assessment for previously selected students

        The gradebook is stored as a dictionary mapping Canvas Student ID to a boolean value indicating whether the student has already used their Free Spin.
        The gradebook is accessing via ``CanvasManager.freespin_gradebook``

        :raise RuntimeError: If method is called when internal state is not valid OR when there is no Freespin Assignment
        """
        if self._state < CanvasManager._State.StudentsSelected: raise RuntimeError(f'Attempting to update Free Spin Gradebook without first calling {self.__class__.__name__}.select_students()')

        if self._freespin_gradebook is None: raise RuntimeError(f'Attempting to update Free Spin Gradebook when there is no Free Spin Assignment set')

        self._log.info(f'Downloading Free Spin Assessment results from {self.unit.name}')

        # Manual testing seems to indicate that 158 students is the limit at which there are too many students, so to be safe if we have >150 we need to get all students and skip any we don't want
        for free_spin_sub in self._unit.get_multiple_submissions(student_ids=list(self._students.keys()) if len(self._students) <= 100 else 'all', assignment_ids=self._freespin_assignment.id):
            # User ID for submission not a valid student, likely "Test Student" in Canvas, ignore and move onto next
            if free_spin_sub.user_id not in self._students: continue

            raw = getattr(free_spin_sub, "score", None)
            self._freespin_gradebook[free_spin_sub.user_id] = (raw is not None and round(float(raw)) == 1)

        for student in self._students.keys(): self._log.debug(f'Student({self._students[student].sis_user_id}) Result({self._freespin_gradebook[student]})')

    def update_portfolio_gradebook(self) -> Iterator[int]:
        """
        Update the internal gradebook for the Portfolio assessments for previously selected students

        The gradebook is stored as a dictionary mapping Canvas Student ID to a dictionary mapping the Canvas Assignment Name to the allocated score/grade
        The gradebook is accessing via ``CanvasManager.portfolio_gradebook``

        :raise RuntimeError: If method is called when internal state is not valid
        """
        if self._state < CanvasManager._State.StudentsSelected: raise RuntimeError(f'Attempting to update Portfolio Gradebook without first calling {self.__class__.__name__}.select_students()')

        self._log.info(f'Downloading Portfolio Assessment results from {self.unit.name}')

        # Manual testing seems to indicate that 158 students is the limit at which there are too many students, so to be safe if we have >150 we need to get all students and skip any we don't want
        for sub in self._unit.get_multiple_submissions(student_ids=list(self._students.keys()) if len(self._students) <= 100 else 'all', assignment_ids=self._portfolio_assignments.keys()):
            # User ID for submission not a valid student, likely "Test Student" in Canvas, ignore and move onto next
            if sub.user_id not in self._students: continue

            # Calculate score as an integer value (or None if not submitted)
            raw = getattr(sub, "score", None)
            val = None if raw is None else round(float(raw))

            self._portfolio_gradebook.setdefault(sub.user_id, {})[self._portfolio_assignments[sub.assignment_id].name] = val

            # Yield back one student result to manage progress update
            yield 1

        for student in self._students.keys(): self._log.debug(f'Student({self._students[student].sis_user_id}) Results({self._portfolio_gradebook[student]})')

    @property
    def user(self) -> canvasapi.user.User:
        """Return the user attached with this API Token"""
        return self._user

    @property
    def units(self) -> list[canvasapi.course.Course]:
        """:return: List of Units matching Unit Code filter"""
        if self._units is None: raise RuntimeError(f'Attempting to retrieve CanvasManager.units without first calling {self.__class__.__name__}.find_user_units()')
        return self._units

    @property
    def unit(self) -> canvasapi.course.Course:
        """:return: Selected Canvas unit"""
        if self._unit is None: raise RuntimeError(f'Attempting to retrieve CanvasManager.unit without first calling {self.__class__.__name__}.select_unit()')
        return self._unit

    @property
    def students(self) -> dict[int, canvasapi.user.User]:
        """:return: Selected students as a dictionary mapping Canvas Student ID to Canvas User"""
        if len(self._students) == 0: raise RuntimeError(f'Attempting to retrieve CanvasManager.students without first calling {self.__class__.__name__}.select_students()')
        return self._students

    @property
    def result_count(self) -> int:
        """:return: Calculated number of Portfolio Results that exist or need to be downloaded"""
        if len(self._students) == 0: raise RuntimeError(f'Attempting to retrieve CanvasManager.students without first calling {self.__class__.__name__}.select_students()')
        return len(self._portfolio_assignments) * len(self._students)

    @property
    def freespin_gradebook(self) -> dict[int, bool]:
        """:return: Dictionary mapping Canvas Student ID to ta boolean value indicating whether the student has already used their Free Spin"""
        if len(self._freespin_gradebook) == 0: raise RuntimeError(f'Attempting to retrieve CanvasManager.freespin_gradebook without first calling {self.__class__.__name__}.update_freespin_gradebook()')
        return self._freespin_gradebook

    @property
    def freespin_gradebook_str(self) -> str:
        """:return: String representation of the Free Spin Gradebook for display purposes"""
        return f'Downloaded {len(self._freespin_gradebook)} Free Spin Gradebook results: (❌: {sum(self._freespin_gradebook.values())}, ✅: {len(self._freespin_gradebook) - sum(self._freespin_gradebook.values())})'

    @property
    def portfolio_gradebook(self) -> dict[int, dict[str, int]]:
        """:return: Dictionary mapping Canvas Student ID to a dictionary mapping the Canvas Assignment Name to the allocated score/grade for that student"""
        if len(self._portfolio_gradebook) == 0: raise RuntimeError(f'Attempting to retrieve CanvasManager.portfolio_gradebook without first calling {self.__class__.__name__}.update_portfolio_gradebook()')
        return self._portfolio_gradebook

    @property
    def portfolio_gradebook_str(self) -> str:
        """:return: String representation of the Portfolio Gradebook for display purposes"""
        return f'Downloaded {self.result_count} ({len(self._students)} students x {len(self._portfolio_assignments)} assessments) Portfolio Gradebook results'

# Sample code to delete an existing canvas comment
# def update_automated_result(canvas, course, assignment, user_id, new_grade, new_comment):
#     # 1. Fetch submission and explicitly include existing comments
#     submission = assignment.get_submission(user_id, include=["submission_comments"])
#
#     # 2. Check if a comment already exists
#     comments = getattr(submission, 'submission_comments', [])
#     if comments:
#         # Assuming you only expect one comment, target the first one
#         existing_comment_id = comments[0]['id']
#
#         # 3. Construct the exact Canvas REST API endpoint path for that specific comment
#         comment_endpoint = (
#             f"courses/{course.id}/assignments/{assignment.id}/"
#             f"submissions/{user_id}/comments/{existing_comment_id}"
#         )
#
#         # 4. Fire a raw DELETE request via the canvasapi internal requester
#         # This completely strips out the old automated message from the timeline
#         canvas._requester.request("DELETE", comment_endpoint, clean_url=True)
#
#     # 5. Push the new grade and the fresh automated text comment cleanly
#     submission.edit(
#         submission={"posted_grade": new_grade},
#         comment={"text_comment": new_comment}
#     )
