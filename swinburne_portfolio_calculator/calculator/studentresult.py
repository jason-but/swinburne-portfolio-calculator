"""
Provides the AssessmentRubric class. A Pydantic model that can parse an assessment portion of the PortfolioConfig TOML file and store the rubric for later use
"""
# Import System Libraries
import logging
import math
import bisect
from pydantic import BaseModel, Field, computed_field, PrivateAttr, model_validator

# Import swinburne_portfolio_calculator.calculator sub-module classes
from swinburne_portfolio_calculator.configs import ValidGrade, FreeSpin, Grading
from . import MarkType, AssessmentResult


class StudentResult(BaseModel):
    name: str
    student_id: str
    sid: int
    freespin_used: bool
    """Had this student used their Free Spin or not"""
    assessments: list[AssessmentResult] = Field(repr=False)
    """List of AssessmentResults containing student results for each assessment in the Portfolio"""

    # Portfolio Configuration Fields
    freespin_config: FreeSpin = Field(repr=False)
    """The Portfolio Free Spin configuration information (not displayed when printing StudentResult)"""
    grading: Grading = Field(repr=False)
    """The Portfolio Grading configuration information (not displayed when printing StudentResult)"""

    # Calculated fields
    _base_grade_bands: dict[MarkType, ValidGrade] = PrivateAttr(default_factory=dict)
    """Private field containing the Portfolio Base Grade Band the student has achieved for all three ``MarkType`` values"""
    base: dict[MarkType, int] = Field(default_factory=dict)
    """Dictionary containing the Portfolio Base Grade the student has achieved for all three ``MarkType`` values"""
    bonus: dict[MarkType, int] = Field(default_factory=dict)
    """Dictionary containing the Portfolio Bonus Marks the student has achieved for all three ``MarkType`` values"""
    missing: str = Field(default_factory=str)
    """String summary of all missing assessments still required to pass the Portfolio"""
    summary: dict[MarkType, str] = Field(default_factory=dict)
    """Dictionary containing a summary list of student results"""
    reason: dict[MarkType, str] = Field(default_factory=dict)
    """Dictionary containing a list of all assessments that have resulted in the Porfolio Base Grade being capped for all three ``MarkType`` values"""

    # Class Internal member variables
    _log: logging.Logger = PrivateAttr()

    def model_post_init(self, __context) -> None:
        """

        """
        self._log = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{self.__class__.__name__}')

    def _calc_base_grade_band(self, mark_type: MarkType) -> ValidGrade:
        """
        Calculates the base grade band for a given mark type

        The Base Grade Band is the minimum base grade band achieved across all assessments with the proviso that if the Portfolio supports a **Free Spin**,
        then the worst performing assessment that is **eligible** for Free Spin consideration is ignored

        Each individual assessment correctly returns the correct value for its base grade band based on the value of ``mark_type``

        :param mark_type: Mark type to calculate base grade band for
        :return: The calculated base grade band for this student given the ``mark_type``
        """
        self._log.debug(f'{self.student_id} - {mark_type}: Calculating base grade band')
        # Set the Base Grade Band to the default value (lowest eligible base)
        result = min(a.base_band(mark_type) for a in self.assessments)

        if self.freespin_config.enabled and not self.freespin_used and result > 0:
            # Free Spin only applies IF 1) Portfolio supports it; 2) Student has not used it; and 3) Student has passed
            self._log.debug(f'  Passed Portfolio (with grade {self.grading.grade_labels[result]} - {result}) without using their Free Spin')

            # List of all base grade bands achieved for all items eligible for FreeSpin
            freespin_pool = [a.base_band(mark_type) for a in self.assessments if a.rubric.freespin_eligible]
            self._log.debug(f'  Sorted base eligibility grades for Free Spin eligible assessments: {', '.join([str(x) for x in sorted(freespin_pool)])}')
            # List of all base grade bands achieved for all items NOT eligible for FreeSpin
            protected_pool = [a.base_band(mark_type) for a in self.assessments if not a.rubric.freespin_eligible]
            self._log.debug(f'  Sorted base eligibility grades for NON Free Spin eligible assessments: {', '.join([str(x) for x in sorted(protected_pool)])}')

            match len(freespin_pool):
                case 0:  # No items eligible for free spin, actual_base is unchanged
                    return result
                case 1:  # Only one item eligible for free spin so its result has no impact, actual_base is the minimum score from the non-eligible scores
                    return min(protected_pool)
                case _:  # Remove the lowest grade from freespin_pool and use along with protected_pool to calculate the actual base score
                    return min(sorted(freespin_pool)[1], min(protected_pool))

        return result

    def _calc_base_grade(self, mark_type: MarkType) -> int:
        """
        Calculates the base grade band for a given mark type

        :param mark_type: Mark type to calculate Portfolio Base Grade for
        :return: The calculated Portfolio Base Grade for this student given the ``mark_type``
        """
        band = self._base_grade_bands[mark_type]
        self._log.debug(f'{self.student_id} - {mark_type}: Calculating Portfolio Base Grade for Portfolio band {self.grading.grade_labels[band]}({band})')

        # If student has passed, result is a simple lookup
        if band > 0: return self.grading.grade_bands[band]

        # Student has failed, sum up all points earnt for completed tasks
        raw_fail_mark = sum(a.fail_points(mark_type) for a in self.assessments)
        self._log.debug(f'  Raw Fail Mark: {raw_fail_mark} ')

        # Map the raw_mark to the Portfolio fail mark bands as a final Base Mark
        return self.grading.fail_mark_bands[bisect.bisect_right(self.grading.fail_mark_bands, raw_fail_mark) - 1]

    def _calc_bonus(self, mark_type: MarkType) -> int:
        """
        Calculate the bonus marks for this student result assuming the base grade is ``base``

        :param mark_type: Mark type to calculate Portfolio Bonus Marks for
        :return: The calculated Portfolio Bonus Marks for this student given the ``mark_type``
        """
        band = self._base_grade_bands[mark_type]
        self._log.debug(f'{self.student_id} - {mark_type}: Calculating Portfolio Bonus Marks for Portfolio band {self.grading.grade_labels[band]}({band})')

        # A failing portfolio has no bonus marks
        if band == 0: return 0

        # Calculate the student bonus points
        bonus_points = sum(a.bonus_points(band, mark_type) for a in self.assessments)
        self._log.debug(f'  Total Bonus Points: {bonus_points}')

        # Extract the bonus points threshold value for the student Portfolio
        threshold = self.grading.bonus_thresholds.get(band, 0)
        self._log.debug(f'  Calculated Bonus Threshold: {threshold}')

        # Threshold of zero means no scaling, Portfolio Bonus is equal to the sum of bonus points
        if threshold > 0:
            def scale(n: int) -> int:
                return math.floor(0.5 + n * (self.grading.grade_jumps[band] - 1) / threshold)

            self._log.debug(f'  Need {threshold + 1} points for grade jump of {self.grading.grade_jumps[band]} points to next grade ({self.grading.grade_labels[band + 1]})')

            # Bonus points calculation
            # If the threshold is not exceeded, need to scale range 0 <--> threshold to 0 <--> (grade_jump - 1)
            # If the threshold is exceeded, use the same scaling factor but with a bottom mapping of threshold + 1 --> grade_jump
            bonus_points = scale(bonus_points) if bonus_points <= threshold else self.grading.grade_jumps[band] + scale(bonus_points - (threshold + 1))
            self._log.debug(f'  Scaled Bonus Points: {bonus_points}')

        return max(self.grading.min_bonus_marks, min(bonus_points, self.grading.max_bonus_marks))

    @model_validator(mode='after')
    def _calculate_results(self) -> StudentResult:
        self._base_grade_bands = {mark_type: self._calc_base_grade_band(mark_type) for mark_type in MarkType}

        self.base = {mark_type: self._calc_base_grade(mark_type) for mark_type in MarkType}

        self.bonus = {mark_type: self._calc_bonus(mark_type) for mark_type in MarkType}

        self.missing = ', '.join(a.rubric.display_name for a in self.assessments if a.base_band(MarkType.ACTUAL) == 0)
        self.summary = {mark_type: ', '.join([a.summary(mark_type) for a in self.assessments]) for mark_type in MarkType}
        self.reason = {mark_type: ', '.join([a.rubric.display_name for a in self.assessments if a.base_band(mark_type) == self._base_grade_bands[mark_type]]) for mark_type in MarkType}

        self._log.info(f'StudentResult({self})')

        return self
