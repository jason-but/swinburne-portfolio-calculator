"""
Provides the Grading class. A Pydantic model that can parse and validate the [grading] portion of the PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
import logging
from typing import ClassVar
from itertools import pairwise
from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt, ConfigDict, ValidationInfo, ValidationError, field_validator, model_validator
from pydantic_core import PydanticCustomError, InitErrorDetails

# Import swinburne_portfolio_calculator.configs sub-module classes
from .pydantictypes import ValidGrade


class Grading(BaseModel):
    """
    Validate the [grading] part of the TOML file

    Contains information about how the overall Portfolio is Graded, including base marks for each Portfolio Level, limitations on base marks for a failing
    Portfolio, and values used to calculate the final Portfolio Bonus marks from the accumulated bonus points from individual assessments
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    grade_bands: list[NonNegativeInt]
    """List of integers mapping grade bands to Portfolio Base Mark values (eg grade_bands[1] -> Base Mark for Pass Portfolio)"""
    grade_jumps: dict[ValidGrade, PositiveInt] = Field(default_factory=dict)
    """Dictionary mapping each grade band to the number of marks to the next band - calculated in model_validator method"""
    max_non_jump_bonus: dict[ValidGrade, PositiveInt] = Field(default_factory=dict)
    """Dictionary mapping each grade band to the maximum number of bonus marks achieved if Bonus Points do not exceed the threshold"""
    portfolio_grade_labels: list[str]
    """List of strings mapping grade bands to a string label (eg grade_bands[2] -> Label for Credit Portfolio = "C")"""
    assessment_grade_labels: list[str]
    """List of strings mapping grade bands to a string label (eg grade_bands[2] -> Label for Credit Portfolio = "C")"""
    binary_assessment_labels: list[str] = Field(min_length=2, max_length=2)
    """List of strings mapping grade bands to a string label for binary assessments. Only two values allowed - pass and fail"""
    fail_mark_bands: list[NonNegativeInt]
    """Allowed Portfolio Base Marks for a Failed Portfolio. A raw failing mark is calculated, then the final grade is set to the highest band less than or equal to the calculated grade"""
    min_bonus_marks: NonNegativeInt
    """Minimum bonus marks that can be attained"""
    max_bonus_marks: PositiveInt
    """Maximum bonus marks that can be attained"""
    special_cases: dict[str, dict[str, NonNegativeInt]] | None = None
    """Optional dictionary of special cases where grades are allocated differently to default rubric. Outer key represents case name, inner dictionary MUST contain two keys, matching `base` and `bonus` exactly"""
    bonus_thresholds: dict[ValidGrade, NonNegativeInt] = Field(default_factory=dict)
    """Dictionary mapping base eligibility grade to the number of points to exceed to earn ``grade_jumps`` bonus marks - calculated from assessment information in model_validator method of outer Pydantic model"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Field Validators ──────────────────────────────────────────────────────
    @field_validator('max_non_jump_bonus')
    @classmethod
    def _check_max_non_jump_bonus(cls, field: dict[int, int], info: ValidationInfo) -> dict[int, int]:
        """
        Validate keys of optional ``max_non_jump_bonus`` field. Only called if field was provided in TOML file

        :param field: Value of ``max_non_jump_bonus`` field provided to model
        :param info: ValidationInfo instance to allow access to previously validated fields
        """
        expected_keys = list(range(1, len(info.data.get('grade_bands')) - 1))
        cls._log.debug(f'Validating "max_non_jump_bonus" has expected keys ({expected_keys})')
        if set(expected_keys) != set(field):
            raise ValueError(f'Dictionary keys must be equal to {expected_keys}')

        return field

    # ── Model Validators ──────────────────────────────────────────────────────
    @model_validator(mode='after')
    def _check_list_len_equal(self) -> Grading:
        """Validate that the provided grade_bands and portfolio_grade_labels lists are of equal length"""
        self._log.debug(f'Validating "grade_bands" and "grade_labels" lists have equal length')
        if len(self.grade_bands) != len(self.portfolio_grade_labels): raise ValueError("Grade bands and labels lists must have the same length")

        return self

    @model_validator(mode='after')
    def _calculate_grade_jumps(self) -> Grading:
        """Calculate the grade_jumps field as a dictionary mapping each grade band to the difference between the grade mark at that band and the next band"""
        self.grade_jumps = {base: b - a for base, (a, b) in enumerate(pairwise(self.grade_bands[1:]), start=1)}
        self._log.debug(f'Calculated "grade_jumps" field as {self.grade_jumps}')

        return self

    @model_validator(mode='after')
    def _check_special_cases(self) -> Grading:
        """
        Validate that the special_cases field is either None or a dictionary that meets the following requirements:
         - ``dict[str, dict[str, NonNegativeInt]]``
         - Outer key is a string mapping the Special Case name
         - Inner key MUST contain two keys, matching ``base`` and ``bonus`` exactly
         - Inner value ``{'base': value}`` MUST map to a value within ``grade_bands``
         - Inner value ``{'bonus': value}`` MUST be within range ``min_bonus_marks`` and ``max_bonus_marks``
        """
        if self.special_cases is None: return self

        self._log.debug(f'Validating "special_cases" field with {len(self.special_cases)} entries')
        # List of Pydantic errors to populate and raise
        errors: list[InitErrorDetails] = []

        for case_name, case_values in self.special_cases.items():
            case_errors: list[InitErrorDetails] = []

            # Each value must contain ONLY 'base' and 'bonus' keys in the dictionary
            if set(case_values.keys()) != {'base', 'bonus'}:
                case_errors.append({'type': PydanticCustomError('invalid_value',
                                                                'Provided keys ({keys}) must contain exactly "base" and "bonus"',
                                                                {'case_name': case_name, 'keys': str(set(case_values.keys()))}
                                                                ),
                                    'loc': (case_name,),
                                    'input': case_values
                                    })

            # Validate 'base' value matches one of the grade_bands values
            if 'base' in case_values and case_values['base'] not in self.grade_bands:
                case_errors.append({'type': PydanticCustomError('invalid_value',
                                                                'Provided value for "base" ({base_value}) must be one of grade_bands values {allowed}',
                                                                {'base_value': case_values['base'], 'allowed': str(self.grade_bands)}
                                                                ),
                                    'loc': (case_name,),
                                    'input': case_values
                                    })

            # Validate 'bonus' value is within [min_bonus_marks, max_bonus_marks] inclusive
            if 'bonus' in case_values and not (self.min_bonus_marks <= case_values['bonus'] <= self.max_bonus_marks):
                case_errors.append({'type': PydanticCustomError('invalid_value',
                                                                'Provided value for "bonus" ({bonus_value}) must be in the range [{allowed}]',
                                                                {'bonus_value': case_values['bonus'], 'allowed': f'{self.min_bonus_marks}, {self.max_bonus_marks}'}
                                                                ),
                                    'loc': (case_name,),
                                    'input': case_values
                                    })

            if not case_errors: self._log.debug(f'  Validated special case {case_name}(base={case_values["base"]}, bonus={case_values["bonus"]})')

            errors.extend(case_errors)

        if errors: raise ValidationError.from_exception_data(self.__class__.__name__, errors)

        return self
