"""
Provides the MarkType Enum class. A simple enum that specifies the three different types of marking
"""
# Import System Libraries
from enum import StrEnum, auto


class MarkType(StrEnum):
    """
    Enum to specify how to calculate and/or access calculated grades
     - ACTUAL: The actual/final Portfolio Grades
     - BARE_MINIMUM: The Base/Bonus marks the student would receive if all remaining required assessments were completed at minimum level
     - BEST_POSSIBLE: The Base/Bonus marks the student would receive if all remaining required assessments were completed at highest level
    """
    ACTUAL = auto()
    """Portfolio Base and Bonus Marks calculated using actual submitted student assessments"""
    BARE_MINIMUM = auto()
    """Portfolio Base and Bonus Marks calculated where any mandatory missing tasks are marked at lowest passing grade (signifies lowest passing grade a student can achieve)"""
    BEST_POSSIBLE = auto()
    """Portfolio Base and Bonus Marks calculated where **ALL** missing tasks are marked at highest possible level (signifies max possible grade a student can achieve)"""
