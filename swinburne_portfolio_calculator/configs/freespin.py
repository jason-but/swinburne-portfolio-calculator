"""
Provides the Freespin class. A Pydantic model that can parse and validate the [freespin] portion of the PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
import logging
from typing import Optional, ClassVar
from pydantic import BaseModel, ConfigDict, PrivateAttr, ValidationError, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError


class FreeSpin(BaseModel):
    """
    Validate the [freespin] part of the TOML file

    Contains information about whether a Freespin policy applies to this Portfolio or not. If it applies, then there is further information about which Canvas
    Assessment contains information about Freespin utilisation

    :return: The validated and updated FreeSpin instance
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    enabled: bool
    """Defines whether or not the Freespin rule is applied to this Portfolio or not"""
    canvas_name: Optional[str] = None
    """Canvas assessment name containing whether or not a student has used their freespin - **REQUIRED** if ``freespin`` is true, **INVALID** if ``freespin`` is false"""
    display_name: Optional[str] = None
    """Display name containing whether or not a student has used their freespin - **REQUIRED** if ``freespin`` is true, **INVALID** if ``freespin`` is false"""

    # Class Logger
    _log: ClassVar[logging.Logger] = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__qualname__}')
    """Private field containing the Class logger"""

    # ── Model Validators ──────────────────────────────────────────────────────
    @model_validator(mode='after')
    def _check_conditional_fields(self) -> FreeSpin:
        """Validate that required and invalid fields have been specified correctly"""
        # List of Pydantic errors to populate and raise
        errors: list[InitErrorDetails] = []

        if self.enabled:
            self._log.debug('Freespin is enabled - Validating freespin assessment details are present')
            if self.canvas_name is None:
                errors.append({'type': PydanticCustomError('missing', 'Field is required when enabled is True'), 'loc': ('canvas_name',), 'input': self.canvas_name})
            if self.display_name is None:
                errors.append({'type': PydanticCustomError('missing', 'Field is required when enabled is True'), 'loc': ('display_name',), 'input': self.display_name})
        else:
            self._log.debug('Freespin is not enabled - Validating freespin assessment details are not present')
            if self.canvas_name is not None:
                errors.append({'type': PydanticCustomError('invalid_value', 'Field is invalid when enabled is False'), 'loc': ('canvas_name',), 'input': self.canvas_name})
            if self.display_name is not None:
                errors.append({'type': PydanticCustomError('invalid_value', 'Field is invalid when enabled is False'), 'loc': ('display_name',), 'input': self.display_name})

        if errors: raise ValidationError.from_exception_data(self.__class__.__name__, errors)

        return self
