# ONLY works with Python 3.11 due to import typing.Self and import tomllib
from typing import Any, Self
import pathlib

import tomllib

from typing_extensions import Annotated
from pydantic import BaseModel, RootModel, HttpUrl, PositiveInt, StringConstraints, NonNegativeInt, model_validator, ConfigDict, validate_call

from .pydantictypes import ValidGrade

GRADE_LABELS: dict[int, str] = {0: "X", 1: "✔", 2: "C", 3: "D", 4: "HD", 5: "HD+", 6: "HD++",}


class Unit(BaseModel):
    """Validate the "unit" part of the TOML file"""
    name: str
    code: str
    semester: str


class Canvas(BaseModel):
    """Validate the "canvas" part of the TOML file"""
    base_url: HttpUrl
    course_id: NonNegativeInt
    portfolio_base_assignment: str
    portfolio_bonus_assignment: str
    strip_id_pattern: str


class Grading(BaseModel):
    """Validate the "grading" part of the TOML file"""
    max_base_mark: PositiveInt
    max_bonus_marks: PositiveInt
    eligibility_marks: list[NonNegativeInt]
    eligibility_labels: list[str]
    fail_mark_bands: list[NonNegativeInt]

    @model_validator(mode='after')
    def check_list_len_equal(self) -> "Grading":
        """Validate that the provided eligibility_marks and eligibility_labels lists are of equal length"""
        if len(self.eligibility_marks) != len(self.eligibility_labels): raise ValueError("Eligibility marks and labels lists must have the same length")

        return self


class FreeSpin(BaseModel):
    """Validate the "freespin" part of the TOML file"""
    enabled: bool
    drop_count: NonNegativeInt


class BonusThreshold(RootModel[dict[str, PositiveInt]]):
    """
    Validate the bonus threshold part of the TOML file, must have a key called threshold mapping to integer
    """
    pass


class Bonus(BaseModel):
    model_config = ConfigDict(extra='allow')

    # Maximum bonus marks that can be attained
    max: PositiveInt
    # Scaling factor to convert bonus points to bonus marks. Also, points == threshold results in bonus marks equal to scaling
    scaling: PositiveInt
    # Dictionary mapping bonus thresholds for each base mark eligibility level
    thresholds: dict[str, BonusThreshold]

    @model_validator(mode='before')
    def validate_thresholds(cls, data: Any) -> Any:
        """Executed before validating data, change basic data to be loaded into Model"""
        # If data is not a dictionary, just return it and let it fail elsewhere
        if not isinstance(data, dict): return data

        # Extract all keys that are not 'max' or 'scaling' and validate into the thresholds dictionary
        data['thresholds'] = {k: BonusThreshold.model_validate(v) for k, v in data.items() if k not in ['max', 'scaling'] and isinstance(v, dict)}

        data = {k: v for k, v in data.items() if k not in data['thresholds']}

        return data


class Assessment(BaseModel):
    """Validate a single "assessment.label" part of the TOML file"""
    display_name: Annotated[str, StringConstraints(min_length=1)]
    """The """
    canvas_name: Annotated[str, StringConstraints(min_length=1)]
    in_summary: bool
    freespin_eligible: bool
    # Maps assessment grade to base grade
    base_eligibility: dict[ValidGrade, NonNegativeInt]
    # Maps assessment grade to final marks if student fails
    fail_points: dict[ValidGrade, NonNegativeInt]
    # Maps assessment grade to bonus marks for a Pass Portfolio
    pass_bonus: dict[ValidGrade, int]
    # Maps assessment grade to bonus marks for a Credit Portfolio
    credit_bonus: dict[ValidGrade, int]
    # Maps assessment grade to bonus marks for a Distinction Portfolio
    distinction_bonus: dict[ValidGrade, int]
    # Maps assessment grade to bonus marks for a High Distinction Portfolio
    high_distinction_bonus: dict[ValidGrade, int]


class PortfolioRubric(BaseModel):
    """Validate the TOML file"""
    unit: Unit
    """Unit Information"""
    canvas: Canvas
    """Canvas Information tied to this Unit"""
    grading: Grading
    """Grading Information"""
    freespin: FreeSpin
    """FreeSpin Information"""
    bonus: Bonus
    """Bonus mark calculation information"""
    grade_labels: dict[ValidGrade, str]
    assessments: dict[str, Assessment]

    @classmethod
    @validate_call
    def load(cls, path: pathlib.Path) -> Self:
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)

        return PortfolioRubric.model_validate(raw)
