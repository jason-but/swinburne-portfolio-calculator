"""
Provides the AssessmentRubric class. A Pydantic model that can parse and validate a single assessment in the [assessments] portion of the PortfolioConfig TOML
file and store the information for later use
"""
# Import System Libraries
from typing import Optional
from pydantic import BaseModel, Field, NonNegativeInt, ConfigDict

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
