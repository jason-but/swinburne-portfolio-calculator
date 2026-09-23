"""
Provides the AssessmentRubric class. A Pydantic model that can parse and validate a single assessment in the [assessments] portion of the PortfolioConfig TOML
file and store the information for later use
"""
# Import System Libraries
import logging
from typing import Optional, ClassVar
from pydantic import BaseModel, Field, NonNegativeInt, ConfigDict, model_validator

# Import swinburne_portfolio_calculator.configs sub-module classes
from .pydantictypes import ValidGrade


class AssessmentRubric(BaseModel):
    """
    Validate a single assessment in the [assessments] part of the TOML file

    Stores rubric information about a single assessment including eligibility for a base mark band and bonus points
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    display_name: str = Field(min_length=1)
    """The display name of the assessment"""
    freespin_eligible: Optional[bool] = None
    """True if this assessment is eligible to be applied to a Free Spin - **NOTE** Invalid if the Portfolio does not support a Free Spin (validation to be performed at outer Pydantic model)"""
    base_eligibility: dict[ValidGrade, NonNegativeInt]
    """Dictionary mapping the grade for this assessment to the maximum Portfolio Base Grade band that the student is eligible for"""
    fail_points: dict[ValidGrade, NonNegativeInt]
    """Dictionary mapping the grade for this assessment to the marks allocated to a failing calculator grade"""
    bonus_weights: dict[ValidGrade, dict[ValidGrade, int]]
    """Multi-level dictionary. Primary index maps Portfolio base grade to bonus weights rubric. Secondary index maps assessment grade to bonus weighting allocated"""
    special_cases: dict[str, NonNegativeInt] | None = None
    """Optional dictionary of special cases where grades are allocated differently to default rubric. Key represents case name, value is grade for this assessment to match this special case"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Model Validators ──────────────────────────────────────────────────────
    @model_validator(mode='after')
    def _check_special_cases(self) -> AssessmentRubric:
        """Validate that `special_cases` is either None or that the value for each entry matches a key from `base_eligibility`"""
        if self.special_cases is None: return self

        self._log.debug(f'Validating "special_cases" target grades match allowed values in "base_eligibility"({list(self.base_eligibility.values())})')

        invalid = {k: v for k, v in self.special_cases.items() if v not in self.base_eligibility}

        if invalid:
            raise ValueError(f'special_cases values must match keys in base_eligibility {list(self.base_eligibility)}')

        return self

