"""
Provides the PortfolioConfig class. A Pydantic model that can parse and validate a PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
import logging
from typing import Self, ClassVar
import pathlib
import tomllib
from collections import defaultdict
from pydantic import BaseModel, ConfigDict, ValidationError, PrivateAttr, model_validator, validate_call
from pydantic_core import PydanticCustomError, InitErrorDetails

# Import swinburne_portfolio_calculator.configs sub-module classes
from . import Unit, Canvas, Grading, FreeSpin, AssessmentRubric


class PortfolioConfig(BaseModel):
    """
    Validate a Portfolio configuration TOML file

    The TOML file contains multiple sections, each parsed and validated by its own Pydantic Model

    Post validation is used to:
     - Calculate bonus thresholds from the assessments and update the Grading sub-model
     - Log parsed information

    A class method is provided to directly load the model from a TOML file on disk
    """
    model_config = ConfigDict(extra="forbid", revalidate_instances="never")
    """Define model to validate such that no extra field names are allowed"""

    unit: Unit
    """Unit Information for this Portfolio"""
    canvas: Canvas
    """Canvas Information tied to this Unit"""
    grading: Grading
    """Grading Information for the Portfolio"""
    freespin: FreeSpin
    """FreeSpin Information for the Portfolio"""
    assessments: dict[str, AssessmentRubric]
    """Dictionary mapping assessment names in Canvas to the AssessmentRubric model containing rubric information for that assessment"""

    _validated: bool = PrivateAttr(False)
    """Private internal variable to define if validation has already occurred - PortfolioConfig instances are copied so this can be used to avoid re-validation"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Model Validators ──────────────────────────────────────────────────────
    @model_validator(mode='after')
    def _calculate_bonus(self) -> PortfolioConfig:
        """
        Calculate non-specified bonus marks numbers from the configured assessments and update the ``self.grading`` (Grading model) instance with the calculated
        values

        ``grading.bonus_thresholds`` specifies the number of bonus points equivalent of next grade level and can be calculated from bonus points of all assessments

        :return: The validated and updated PortfolioConfig instance
        """
        # As Model instanced are copied around, the validator may be re-run. Return immediately to save re-calculations and any repeat logging
        if self._validated: return self

        # Calculate threshold points values that a student would actually get to advance to the next grade
        self._log.debug('Calculating Portfolio bonus thresholds')

        # thresholds is a dictionary that maps a base grade to a list of tuples. Each tuple contains an assessment contributing to bonus points to the threshold
        thresholds: defaultdict[int, list[tuple[str, int]]] = defaultdict(list)

        for assessment in self.assessments.values():
            # For each assessment
            for base in range(1, len(self.grading.grade_bands) - 1):
                # For each grade eligibility level EXCEPT the highest (there is no mark above the highest that a threshold and/or scaling is relevant for
                if len(assessment.base_eligibility) > 2:
                    # This is a graded task, there may be bonus points for a credit at points[base][base + 1]
                    if assessment.bonus_weights.get(base, ()).get(base + 1, 0):
                        thresholds[base].append((assessment.display_name, assessment.bonus_weights.get(base, ()).get(base + 1, 0)))
                if assessment.base_eligibility.get(0) == base and len(assessment.base_eligibility) == 2:
                    # This is a binary task (pass/fail) at level being checked so bonus points at points[base][1]
                    if assessment.bonus_weights.get(base, ()).get(1, 0):
                        thresholds[base].append((assessment.display_name, assessment.bonus_weights.get(base, ()).get(1, 0)))

        # Sum the contributing bonus points and update self.grading
        self.grading.bonus_thresholds = {base: sum(v for _, v in points) for base, points in thresholds.items()}

        for base, points in thresholds.items():
            self._log.debug(f'  {self.grading.portfolio_grade_labels[base]} Portfolio - {self.grading.bonus_thresholds[base]} bonus points from: {', '.join([f'{name}({val} point{'s' if val > 1 else ''})' for name, val in points])}')

        return self

    @model_validator(mode='after')
    def _calculate_non_grade_jumps(self) -> PortfolioConfig:
        """
        **IF** the ``grading.max_non_jump_bonus`` dictionary was not provided in the TOML file, calculate and set it here

        This maps each grade level to the maximum achievable bonus marks when the Bonus Points **DO NOT** exceed the threshold

        ``grading.max_non_jump_bonus`` specifies the maximum achievable bonus marks at each grade level when the Bonus Points **DO NOT** exceed the threshold

        :return: The validated and updated PortfolioConfig instance
        """
        if not self.grading.max_non_jump_bonus:
            self._log.debug('Calculating maximum bonus marks when Bonus does not exceed threshold')
            self.grading.max_non_jump_bonus = {base: threshold - 1 for base, threshold in self.grading.grade_jumps.items()}

        return self

    @model_validator(mode='after')
    def _validate_assessment_freespin(self) -> PortfolioConfig:
        """
        Validate that the optional ``freespin_eligible`` field in each AssessmentRubric is correctly provided
         - **REQUIRED** if ``self.freespin.enabled`` is True
         - **INVALID** if ``self.freespin.enabled`` is False

        :return: The validated and updated PortfolioConfig instance
        """
        # As Model instanced are copied around, the validator may be re-run. Return immediately to save re-calculations and any repeat logging
        if self._validated: return self

        self._log.debug(f"Validating freespin for {self.unit.code}({self.unit.name})")
        # List of Pydantic errors to populate and raise
        errors: list[InitErrorDetails] = []

        if self.freespin.enabled:
            self._log.debug('Portfolio has FreeSpin enabled, checking all assessments specify "freespin_eligible"')
        else:
            self._log.debug('Portfolio has FreeSpin disabled, checking all assessments DO NOT specify "freespin_eligible"')
        self._log.debug(f'  "freespin_eligible" values: {', '.join([f'{a.display_name}({a.freespin_eligible})' for a in self.assessments.values()])}')

        for index, assessment in self.assessments.items():
            if self.freespin.enabled and assessment.freespin_eligible is None:
                errors.append({'type': PydanticCustomError('missing', 'Field is required when freespin has been enabled for the Portfolio'),
                               'loc': ('assessments', index, 'freespin_eligible',),
                               'input': assessment.freespin_eligible
                               })

            if not self.freespin.enabled and assessment.freespin_eligible is not None:
                errors.append({'type': PydanticCustomError('invalid_value', 'Field is invalid when freespin has not been enabled for the Portfolio'),
                               'loc': ('assessments', index, 'freespin_eligible',),
                               'input': assessment.freespin_eligible
                               })

        if errors: raise ValidationError.from_exception_data(self.__class__.__name__, errors)

        return self

    @model_validator(mode='after')
    def _validate_special_cases(self) -> 'PortfolioConfig':
        """
        Validate consistency of ``special_cases`` between ``grading`` and each ``AssessmentRubric``:

         a) If ``grading.special_cases`` is ``None``, no ``AssessmentRubric`` may define ``special_cases``
         b) If ``grading.special_cases`` is defined, **all** ``AssessmentRubric`` instances **must** define ``special_cases``
         c) If both are defined, each ``AssessmentRubric.special_cases`` must have exactly the same keys as ``grading.special_cases``

        :return: The validated and updated PortfolioConfig instance
        """
        # As Model instances are copied around, the validator may be re-run. Return immediately to save re-calculations and any repeat logging
        if self._validated: return self

        if self.grading.special_cases is None:
            # Portfolio does NOT support Special Cases, validate all assessments are similarly configured
            self._log.debug('Portfolio does not support special cases: Validating no assessments are configured for special cases')

            errors: list[InitErrorDetails] = [{'type': PydanticCustomError('invalid_value', 'Portfolio not configured to support Special Cases - "special_cases" field is invalid'),
                                               'loc': ('assessments', index, 'special_cases',),
                                               'input': assessment
                                               } for index, assessment in self.assessments.items() if assessment.special_cases is not None]

            if errors: raise ValidationError.from_exception_data(self.__class__.__name__, errors)

            self._log.debug('  OK - No assessments configured with "special_cases"')
            return self

        # Portfolio supports Special Cases, validate all assessments are properly configured
        portfolio_case_names = set(self.grading.special_cases.keys())
        self._log.debug(f'Portfolio supports special_cases: Validating all assessments have special_cases fields with all keys in {list(portfolio_case_names)}')
        errors: list[InitErrorDetails] = []

        for special_case_name, assessment in self.assessments.items():
            if assessment.special_cases is None:
                # This assessment does not have the special_cases field defined when it should
                errors.append({'type': PydanticCustomError('missing', 'Portfolio configured to support Special Cases - "special_cases" field is required'),
                               'loc': ('assessments', special_case_name, 'special_cases'),
                               'input': assessment,
                               })

            else:
                # This assessment has special_cases defined, need to ensure special case names match exactly
                assessment_case_names = set(assessment.special_cases.keys())

                if assessment_case_names != portfolio_case_names:
                    missing_names = portfolio_case_names - assessment_case_names
                    extra_names = assessment_case_names - portfolio_case_names
                    detail = ' | '.join(filter(None, [f'Missing "special_names" keys: {missing_names}' if missing_names else '',
                                                      f'Unexpected "special_names" keys: {extra_names}' if extra_names else '']))

                    errors.append({'type': PydanticCustomError('invalid_value',
                                                               'Portfolio defines Special Case names as {expected_names} - all names must be provided for assessment ({error_str})',
                                                               {'expected_names': list(portfolio_case_names), 'error_str': detail}
                                                               ),
                                   'loc': ('assessments', special_case_name, 'special_cases'),
                                   'input': assessment.special_cases
                                   })

        if errors:
            raise ValidationError.from_exception_data(self.__class__.__name__, errors)

        self._log.debug('  OK - All assessments properly configured with "special_cases"')

        return self

    @model_validator(mode='after')
    def _logger(self) -> PortfolioConfig:
        """Does not perform any validation, logs the validated information"""
        # As Model instanced are copied around, the validator may be re-run. Return immediately to save re-calculations and any repeat logging
        if self._validated: return self

        self._log.info(f'Portfolio Configuration for {self.unit.code}({self.unit.name})')
        self._log.info(f'  Canvas({self.canvas})')
        self._log.info(f'  Grading({self.grading})')
        self._log.info(f'  FreeSpin({self.freespin})')
        self._log.info('  Assessments()')
        [self._log.info(f'    {index}: {assessment}') for index, assessment in self.assessments.items()]

        self._validated = True

        return self

    # ── Construct from file ───────────────────────────────────────────────────
    @classmethod
    @validate_call
    def from_file(cls, path: pathlib.Path) -> Self:
        """
        Directly construct a PortfolioConfig from a TOML file

        :param path: Path to the calculator configuration file to load and validate

        :return: A PortfolioConfig instance of the parsed and validated TOML file
        """
        try:
            with open(path, "rb") as fh:
                raw = tomllib.load(fh)
                return PortfolioConfig.model_validate(raw)

        except ValidationError as e:
            cls._log.error(f'Parsing {path}: {e.error_count()} validation error{'s' if e.error_count() > 1 else ''}')

            for i, error in enumerate(e.errors(), start=1):
                section = f'{'.'.join(x for x in error['loc'] if not (isinstance(x, str) and x.startswith('function-')))}'
                cls._log.error(f' {i}) Section \\[{section}]:')
                cls._log.error(f'      TOML data: {error['input']}')
                cls._log.error(f'      Error message: {error['msg']}')

            # Re-raise exception to cause program to fail
            raise Exception(f'TOML validation errors: {path}')
