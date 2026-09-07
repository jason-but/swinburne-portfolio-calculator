"""
Provides the PortfolioConfig class. A Pydantic model that can parse and validate a PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
import logging
from typing import Self, ClassVar
import pathlib
import tomllib
from pydantic import BaseModel, ConfigDict, ValidationError, Field, model_validator, validate_call


class CanvasAPIConfig(BaseModel):
    """
    Validate a Portfolio configuration TOML file

    The TOML file contains multiple sections, each parsed and validated by its own Pydantic Model

    Post validation is used to:
     - Calculate bonus thresholds from the assessments and update the Grading sub-model
     - Log parsed information

    A class method is provided to directly load the model from a TOML file on disk
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    canvas_token: str = Field(min_length=20)
    """The Token when to use to access the Canvas API. This is very loosely validated as needing to be a string of at least 20 characters"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Construct from file ───────────────────────────────────────────────────
    @classmethod
    @validate_call
    def from_file(cls, path: pathlib.Path) -> Self:
        """
        Directly construct a CanvasAPIConfig from a TOML file

        :param path: Path to the Canvas API Token configuration file to load and validate

        :return: A CanvasAPIConfig instance of the parsed and validated TOML file
        """
        try:
            with open(path, "rb") as fh:
                raw = tomllib.load(fh)
                return CanvasAPIConfig.model_validate(raw)

        except ValidationError as e:
            print(e)
            print(repr(e))
            cls._log.error(f'Parsing {path}: {e.error_count()} validation error{'s' if e.error_count() > 1 else ''}')

            for i, error in enumerate(e.errors(), start=1):
                section = f'{'.'.join(x for x in error['loc'] if not (isinstance(x, str) and x.startswith('function-')))}'
                cls._log.error(f' {i}) Section \\[{section}]:')
                cls._log.error(f'      TOML data: {error['input']}')
                cls._log.error(f'      Error message: {error['msg']}')

            # Re-raise exception to cause program to fail
            raise Exception(f'TOML validation errors: {path}')
