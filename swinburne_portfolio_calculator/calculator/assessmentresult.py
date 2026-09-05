"""
Provides the AssessmentRubric class. A Pydantic model that can parse an assessment portion of the PortfolioConfig TOML file and store the rubric for later use
"""
# Import System Libraries
from typing import Annotated
from enum import Enum, auto
from unittest import case

from pydantic import BaseModel, StringConstraints, computed_field, ConfigDict

# Import swinburne_portfolio_calculator.calculator sub-module classes
from swinburne_portfolio_calculator.configs import ValidGrade, AssessmentRubric
from . import MarkType


class AssessmentResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    """Validate a single "assessment.label" part of the TOML file"""
    display_name: Annotated[str, StringConstraints(min_length=1)]
    """The display name of the assessment"""
    canvas_name: Annotated[str, StringConstraints(min_length=1)]
    """The name of the assessment within Canvas"""
    mark: int | None
    """The score achieved by the student for this assessment"""
    rubric: AssessmentRubric

    def _rubric_index(self, mark_type: MarkType) -> int:
        match mark_type:
            case MarkType.ACTUAL:
                # All non submitted assessments are treated as having a mark of 0 so return a mark value of 0
                return 0 if self.mark is None else self.mark
            case MarkType.BARE_MINIMUM:
                # All non submitted assessments are treated as submitted with the lowest non-zero base eligibility
                return min(mark for mark, eligibility in self.rubric.base_eligibility.items() if eligibility != 0) if self.mark is None else self.mark
            case MarkType.BEST_POSSIBLE:
                # All non submitted assessments are treated as having the highest grade so return the maximum key in the rubric base_eligibility dictionary
                return max(self.rubric.base_eligibility) if self.mark is None else self.mark
            case _:
                # All other values are invalid
                raise ValueError('Invalid mark type provided')

    def base_band(self, mark_type: MarkType) -> ValidGrade:
        """:return: The computed base grade band for this assessment given the student grade. Provided ``mark_type`` can modify the result if the student has not submitted"""
        return self.rubric.base_eligibility[self._rubric_index(mark_type)]

    def fail_points(self, mark_type: MarkType) -> int:
        return self.rubric.fail_points[self._rubric_index(mark_type)]

    def bonus_points(self, base_band: ValidGrade, mark_type: MarkType) -> int:
        """:return: The number of Bonus points achieved for this assessment"""
        return self.rubric.bonus_points[base_band][self._rubric_index(mark_type)]

    def summary(self, mark_type: MarkType) -> str:
        """:return: String representation of the assessment result. Provided ``mark_type`` can modify the result if the student has not submitted"""
        return f'{self.rubric.display_name}({self.mark if mark_type == MarkType.ACTUAL else self._rubric_index(mark_type)})'
