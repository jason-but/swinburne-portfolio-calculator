"""
Provides the StudentResult class. A Pydantic model that manages and provides data on a student result for the Portfolio
"""
# Import System Libraries
import logging
from typing import ClassVar
import math
import bisect
from pydantic import BaseModel, Field, PrivateAttr, model_validator

# Import required swinburne_portfolio_calculator classes
from swinburne_portfolio_calculator import ValidGrade, FreeSpin, Grading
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
    total: dict[MarkType, int] = Field(default_factory=dict)
    """Dictionary containing the Sum of Base and Bonus Marks the student has achieved for all three ``MarkType`` values"""
    missing: str = Field(default_factory=str)
    """String summary of all missing assessments still required to pass the Portfolio"""
    summary: dict[MarkType, str] = Field(default_factory=dict)
    """Dictionary containing a summary list of student results"""
    reason: dict[MarkType, str] = Field(default_factory=dict)
    """Dictionary containing a list of all assessments that have resulted in the Portfolio Base Grade being capped for all three ``MarkType`` values"""
    special_case: dict[MarkType, str | None] = Field(default_factory=dict)
    """Dictionary mapping each ``MarkType`` to the name of the first matching Special Case that applies, or ``None`` if no Special Case applies"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Private Methods ───────────────────────────────────────────────────────
    def _find_special_case(self, mark_type: MarkType) -> str | None:
        """
        Find the first Special Case name (as defined in ``self.grading.special_cases``) that applies to this student for the given mark type.

        A Special Case applies when **ALL** assessments qualify for it, (every ``AssessmentResult.special_case()`` returns ``True`` for the given ``mark_type``
        and ``case_name``)

        Only the **first** matching special case is returned; subsequent matches are ignored.

        :param mark_type: The ``MarkType`` to evaluate special case eligibility against
        :return: The name of the first matching special case, or ``None`` if no special cases are configured or none apply
        """
        if self.grading.special_cases is None: return None

        # generator returns a list/set of all case_names where all assessments match that special case. next() returns first of these, or None if none exist
        return next((case_name for case_name in self.grading.special_cases if all(a.special_case(mark_type, case_name) for a in self.assessments)), None)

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
            self._log.debug(f'  Passed Portfolio (with grade {self.grading.portfolio_grade_labels[result]} - {result}) without using their Free Spin')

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
        self._log.debug(f'{self.student_id} - {mark_type}: Calculating Portfolio Base Grade for Portfolio band {self.grading.portfolio_grade_labels[band]}({band})')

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
        self._log.debug(f'{self.student_id} - {mark_type}: Calculating Portfolio Bonus Marks for Portfolio band {self.grading.portfolio_grade_labels[band]}({band})')

        # A failing portfolio has no bonus marks
        if band == 0: return 0

        # Calculate the student bonus weight
        bonus_weight_sum = sum(a.bonus_weight(band, mark_type) for a in self.assessments)
        self._log.debug(f'  Total Bonus Weight: {bonus_weight_sum}')

        # Extract the bonus weight threshold value for the student Portfolio
        threshold = self.grading.bonus_thresholds.get(band, 0)
        self._log.debug(f'  Calculated Bonus Threshold: {threshold}')

        # Threshold of zero means no scaling, Portfolio Bonus is equal to the sum of bonus weight
        if threshold > 0:
            def scale(n: int) -> int:
                return math.floor(0.5 + n * (self.grading.max_non_jump_bonus[band]) / threshold)

            self._log.debug(f'  Need weight of {threshold + 1} for grade jump of {self.grading.grade_jumps[band]} points to next grade ({self.grading.portfolio_grade_labels[band + 1]})')

            # Bonus points calculation
            # If the threshold is not exceeded, need to scale range 0 <--> threshold to 0 <--> (max_non_jump_bonus - 1)
            # If the threshold is exceeded, use the same scaling factor but with a bottom mapping of threshold + 1 --> grade_jump
            bonus_weight_sum = scale(bonus_weight_sum) if bonus_weight_sum <= threshold else self.grading.grade_jumps[band] + scale(bonus_weight_sum - (threshold + 1))
            self._log.debug(f'  Scaled Bonus Points: {bonus_weight_sum}')

        return max(self.grading.min_bonus_marks, min(bonus_weight_sum, self.grading.max_bonus_marks))

    # ── Model Validators ──────────────────────────────────────────────────────
    @model_validator(mode='after')
    def _calculate_results(self) -> StudentResult:
        """
        Calculate the results and store in other Model fields

        Once the provided data has been validated, determine the student scores and results, along with other useful information and store for later retrieval
        """
        # Calculate the Base Grade Bands achieved by the student for all values of MarkType
        self._base_grade_bands = {mark_type: self._calc_base_grade_band(mark_type) for mark_type in MarkType}

        # Determine the first matching Special Case (or None) for each MarkType
        self.special_case = {mark_type: self._find_special_case(mark_type) for mark_type in MarkType}

        # Calculate Portfolio Base marks - use Special Case value if one applies, otherwise use standard calculator
        self.base = {mark_type: self.grading.special_cases[case_name]['base'] if (case_name := self.special_case[mark_type]) is not None else self._calc_base_grade(mark_type) for mark_type in MarkType}

        # Calculate Portfolio Bonus marks - use Special Case value if one applies, otherwise use standard calculator
        self.bonus = {mark_type: self.grading.special_cases[case_name]['bonus'] if (case_name := self.special_case[mark_type]) is not None else self._calc_bonus(mark_type) for mark_type in MarkType}

        # Calculate Total marks for all values of MarkType
        self.total = {mark_type: self.base[mark_type] + self.bonus[mark_type] for mark_type in MarkType}

        # Generate string of all assessments resulting in this student Failing the portfolio
        self.missing = ', '.join(a.label for a in self.assessments if a.base_band(MarkType.ACTUAL) == 0)

        # Generate summary strings of all assessments and their results for this student for all values of MarkType
        self.summary = {mark_type: ', '.join([f'{a.label}({a.result(mark_type)})' for a in self.assessments]) for mark_type in MarkType}

        # Generate summary strings indicating all assessments that contributed to the students calculated Portfolio Base Mark for all values of MarkType
        # - If a Special Case applies, string provides special case name
        # - If the maximum base grade is achieved, string is 'Maximum Base Grade Achived'
        # - Otherwise string is a list of all assessments that resulted in the capped base mark
        self.reason = {
            mark_type: (
                f'Special Case: {case_name}'
                if (case_name := self.special_case[mark_type]) is not None
                else (
                    'Maximum Base Grade Achieved' if self._base_grade_bands[mark_type] == len(self.grading.grade_bands) - 1
                    else ', '.join(a.summary(mark_type) for a in self.assessments if a.base_band(mark_type) == self._base_grade_bands[mark_type])
                )
            ) for mark_type in MarkType
        }

        self._log.info(f'StudentResult({self})')

        return self

    def find_assessment(self, display_name: str) -> AssessmentResult:
        """
        :param display_name: Name of the assessment to find
        :return: The ``AssessmentResult`` instance for this student where the assessment label matches the provided display name
        """
        return next((a for a in self.assessments if a.label == display_name))
