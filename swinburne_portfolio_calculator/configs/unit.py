"""
Provides the Unit class. A Pydantic model that can parse and validate the [unit] portion of the PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
from typing import Annotated
from pydantic import BaseModel, StringConstraints, ConfigDict


class Unit(BaseModel):
    """
    Validate the [unit] part of the TOML file

    Contains general information about the Unit that supports this Portfolio
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z]{3}\d{5}$")]
    """The Unit code - Validation will fail if not provided as three uppercase characters followed by five digits"""
    name: str = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    """The Unit name"""
