"""
Provides the AssessmentResult class. A Pydantic model that manages and provides data on student result for a single assessment
"""
# Import System Libraries
from pydantic import BaseModel, computed_field

# Import required swinburne_portfolio_calculator classes
from swinburne_portfolio_calculator.configs import ValidGrade, AssessmentRubric
from . import MarkType


class AssessmentResult(BaseModel):
    """
    Manage student results for a single assessment

    Model is constructed using the assessments rubric (as type ``AssessmentRubric``) and the student grade for the assessment. If the assessment has yet to be
    submitted, the mark should be ``None``
    """
    rubric: AssessmentRubric
    """The rubric to use to calculate base band, bonus, and fail points from. This rubric is parsed from the Portfolio TOML configuration file"""
    grade: int | None
    """The score achieved by the student for this assessment"""
    labels: list[str]

    def _rubric_index(self, mark_type: MarkType) -> int:
        """
        Private method to get the rubric index for the given mark type. This value is used to convert the actual grade into a new grade to determine base/bonus
        marks. In all cases, if this assessment has an actual grade, then that grade is returned. If the assessment has no grade, then the value returned
        depends on ``mark_type``

         - ``ACTUAL``: Signifies actual student result - An assessment with no grade is a failed assessment, return 0
         - ``BARE_MINIMUM``: Signifies student result if student did the bare minimum to pass the portfolio at this point - If not completing this assessment
           would result in a fail, then return the lowest non-failing grade for this assessment
         - ``BEST_POSSIBLE``: Signifies student result if student achieves maximum grades for all missing assessments - Return the maximum available grade for
           this assessment

        :param mark_type: Mark type to calculate assessment grade for
        :return: The calculated grade for this assessment given ``mark_type``
        """
        if self.grade is not None: return self.grade

        match mark_type:
            case MarkType.ACTUAL: return 0
            case MarkType.BARE_MINIMUM: return min(mark for mark, eligibility in self.rubric.base_eligibility.items() if eligibility != 0)
            case MarkType.BEST_POSSIBLE: return max(self.rubric.base_eligibility)
            case _: raise ValueError('Invalid mark type provided')

    def base_band(self, mark_type: MarkType) -> ValidGrade:
        """
        :param mark_type: Mark type to calculate base grade band for this assessment
        :return: The computed base grade band for this assessment given the student grade
        """
        return self.rubric.base_eligibility[self._rubric_index(mark_type)]

    def fail_points(self, mark_type: MarkType) -> int:
        """
        :param mark_type: Mark type to calculate Portfolio Fail marks for this assessment
        :return: The computed marks a student will earn for this assessment if they fail the Portfolio
        """
        return self.rubric.fail_points[self._rubric_index(mark_type)]

    def bonus_weight(self, base_band: ValidGrade, mark_type: MarkType) -> int:
        """
        :param base_band: Achieved Portfolio Base Grade Band. Bonus points are calculated for this Portfolio level
        :param mark_type: Mark type to calculate Bonus Points for this assessment
        :return: The computed Bonus Points for this assessment given the student Portfolio level and assessment grade
        """
        return self.rubric.bonus_weights[base_band][self._rubric_index(mark_type)]

    @computed_field
    @property
    def passed(self) -> bool:
        """:return: True if this particular assessment has received a passing grade"""
        return isinstance(self.grade, int) and self.grade > 0

    @computed_field
    @property
    def label(self) -> str:
        """:return: The name of the assessment for display purposes"""
        return self.rubric.display_name

    def result(self, mark_type: MarkType) -> str:
        """
        :param assessment_grade_labels: Dictionary mapping assessment grade to string label (from configuration TOML file)
        :param mark_type: Mark type to determine correct result string for this assessment
        :return: The assessment grade for this assessment as a string label or empty string if there is no submission
        """
        # Reflecting actual student submission, return empty string if not submitted
        if mark_type == MarkType.ACTUAL and self.grade is None: return '─'

        # For all other scenarios, look up result string based on _rubric_index()
        return self.labels[self._rubric_index(mark_type)]

    def summary(self, mark_type: MarkType) -> str:
        """
        :param mark_type: Mark type to determine correct result string for this assessment
        :return: Summary description for this assessment, including the assessment label and results in brackets
        """
        return f'{self.label}({self.result(mark_type)})'