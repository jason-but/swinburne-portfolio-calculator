"""
Provides the ValidGrade type that Pydantic can use to validate a grade level. For Portfolios, all grades are in range 0-MAX-GRADE
"""
# Import System Libraries
from typing import Annotated
from pydantic import Field

MAX_GRADE = 6
"""Maximum grade that can be allocated to a Portfolio assessment in Canvas"""

ValidGrade = Annotated[int, Field(ge=0, le=MAX_GRADE)]
"""Range of allowed grades - used by Pydantic to validate grade numbers provided in TOML Configuration file"""
