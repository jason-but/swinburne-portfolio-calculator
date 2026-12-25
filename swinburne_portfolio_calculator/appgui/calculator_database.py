"""
Manage the current state of the ``portfolio_calculator`` application. In particular, store all calculated portfolio results to be used and displayed by
the ``ResultsPanel``
"""
from dataclasses import dataclass, field
import bisect

from .. import StudentResult, PortfolioConfig
from ..configs import Grading
# from .explorer_models import LoadedData


@dataclass
class LoadStatus:
    """
    Manages progress information shared between the download thread and the loading dialog

    The download thread updates the fields, the loading dialog polls them and updates the display.
    """
    text: str = 'Starting...'
    """Description of the step currently in progress"""
    progress: float | None = None
    """Download progress (0.0 - 1.0), or ``None`` when no progress bar should be shown"""
    log: list[str] = field(default_factory=list)
    """Completed steps, displayed underneath the spinner"""

    def complete_step(self, message: str) -> None:
        """
        Record a completed step so it is displayed in the loading dialog

        :param message: Description of the completed step
        """
        self.log.append(message)


@dataclass
class LoadedData:
    """Everything the Portfolio Explorer needs to display results, as produced by the Canvas download"""
    portfolio: PortfolioConfig
    """Validated Portfolio configuration"""
    course_name: str
    """Full Canvas course name, displayed as the page subtitle"""
    gradebook: dict[str, StudentResult]
    """Calculated Portfolio result for each student, keyed by Student ID"""
    warnings: list[str] = field(default_factory=list)
    """Non-fatal problems found while loading (eg. students whose result could not be calculated), displayed once the results are shown"""


class CalculatorDB:
    """Selected student and per-student Explore selections"""

    def __init__(self, data: LoadedData) -> None:
        """
        Create the Database and select the current student as the first student (sorted by name)

        :param data: Loaded Portfolio configuration, course name and student results
        :raises ValueError: If ``data`` contains no student results
        """
        if not data.gradebook: raise ValueError('No student results to display')

        self.portfolio: PortfolioConfig = data.portfolio
        self.course_name: str = data.course_name
        self.gradebook: dict[str, StudentResult] = data.gradebook
        self.student_options: dict[str, str] = {student_id: result.name for student_id, result
                                                in sorted(data.gradebook.items(), key=lambda item: (item[1].name.casefold(), item[0]))}
        """Student selector options (Student ID -> name), sorted by name. The ID is the key so duplicate names remain distinct"""
        self.student_id: str = next(iter(self.student_options))
        """Student ID of the currently selected student"""
        self.reasons_expanded: bool = False
        """Whether the Base Mark reasons section is expanded (retained when the marks panel is rebuilt)"""
        self._explore_grades: dict[str, dict[int, int]] = {}
        """Student ID -> {assessment index -> selected Explore grade}. Only unsubmitted assessments appear"""
        self._explore_freespin: dict[str, bool] = {}
        """Student ID -> whether the Free Spin is treated as used in the Explore result"""

    @property
    def grading(self) -> Grading:
        """
        Grading configuration of the Portfolio

        :return: The ``Grading`` section of the Portfolio configuration
        """
        return self.portfolio.grading

    @property
    def freespin_enabled(self) -> bool:
        """
        Whether the Portfolio uses a Free Spin

        :return: ``True`` if the Free Spin is enabled in the Portfolio configuration
        """
        return self.portfolio.freespin.enabled

    def current_result(self) -> StudentResult:
        """
        Portfolio result of the currently selected student, as calculated from the Canvas grades

        :return: The selected student's ``StudentResult``
        """
        return self.gradebook[self.student_id]

    def select_student(self, student_id: str) -> bool:
        """
        Change the selected student

        :param student_id: Student ID of the student to select
        :return: ``True`` if the student was selected, ``False`` if the Student ID is unknown (selection unchanged)
        """
        if student_id not in self.gradebook: return False

        self.student_id = student_id
        return True

    def _initialise_explore(self) -> None:
        """
        Create the default Explore selections for the selected student if they do not already exist

        Unsubmitted assessments default to their lowest possible grade (normally 0), and the Free Spin defaults to its actual state.
        """
        if self.student_id not in self._explore_grades:
            result = self.current_result()
            self._explore_grades[self.student_id] = {index: min(assessment.rubric.base_eligibility)
                                                     for index, assessment in enumerate(result.assessments) if assessment.grade is None
                                                     }
            self._explore_freespin[self.student_id] = result.freespin_used

    def explore_grades(self) -> dict[int, int]:
        """
        Explore grade selections for the selected student, creating the defaults if required

        :return: Mapping of assessment index -> selected grade for every unsubmitted assessment. The returned dictionary is the stored
                 state, not a copy
        """
        self._initialise_explore()
        return self._explore_grades[self.student_id]

    def explore_freespin_used(self) -> bool:
        """
        Whether the Free Spin is treated as used in the Explore result for the selected student, creating the defaults if required

        :return: ``True`` if the Free Spin is treated as used
        """
        self._initialise_explore()
        return self._explore_freespin[self.student_id]

    def set_explore_grade(self, assessment_index: int, grade: int) -> None:
        """
        Set the Explore grade of an unsubmitted assessment for the selected student

        :param assessment_index: Index of the assessment within the student's ``assessments`` list
        :param grade: Selected grade
        """
        self.explore_grades()[assessment_index] = grade

    def set_explore_freespin(self, used: bool) -> None:
        """
        Set whether the Free Spin is treated as used in the Explore result for the selected student

        :param used: ``True`` to treat the Free Spin as used
        """
        self._initialise_explore()
        self._explore_freespin[self.student_id] = used

    def reset_explore(self) -> None:
        """Discard all Explore selections for the selected student so the defaults are used again"""
        self._explore_grades.pop(self.student_id, None)
        self._explore_freespin.pop(self.student_id, None)

    def explore_result(self) -> StudentResult:
        """
        Calculate the Explore result for the selected student

        A separate ``StudentResult`` is created where every unsubmitted assessment is given the selected Explore grade. As all assessments
        now have grades, ``MarkType.ACTUAL`` of the returned instance is the Explore result.

        :return: ``StudentResult`` using the Explore selections
        :raises pydantic.ValidationError: If the Explore selections do not produce a valid ``StudentResult``
        """
        result, grades = self.current_result(), self.explore_grades()
        return StudentResult(name=result.name, student_id=result.student_id, sid=result.sid,
                             freespin_used=self.explore_freespin_used(),
                             freespin_config=result.freespin_config, grading=result.grading,
                             assessments=[assessment.model_copy(update={'grade': grades[index]}) if index in grades else assessment
                                          for index, assessment in enumerate(result.assessments)])

    def portfolio_grade_label(self, total: int) -> str:
        """
        Portfolio grade label (eg. N/P/C/D/HD) for a total mark

        :param total: Portfolio total mark
        :return: Label of the highest grade band not exceeding ``total`` (the lowest label if below every band)
        """
        band = max(0, bisect.bisect_right(self.grading.grade_bands, total) - 1)
        return self.grading.portfolio_grade_labels[band]
