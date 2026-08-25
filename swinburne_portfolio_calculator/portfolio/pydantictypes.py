from typing import Annotated

from pydantic import StringConstraints, Field

MAX_GRADE = 6

ValidGrade = Annotated[int, Field(ge=0, le=MAX_GRADE)]
