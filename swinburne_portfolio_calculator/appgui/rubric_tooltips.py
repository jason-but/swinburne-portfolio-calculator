"""
Constant tooltip strings to be displayed by the ``portfolio_rubric`` application
"""
# Import submodule HTML formatting functions
from .rubric_html import tip_highlight, tip_positive

FREESPIN_NOTE = 'The Free Spin can be used to boost your base mark by allowing one non-fail result to be excluded from the calculation process'
"""Used on Overview tab: note describing the Free Spin (plain text)"""

TIP_FREESPIN_COLUMN = f'This column indicates whether this assessment is {tip_positive("eligible")} to be considered when applying the {tip_highlight("Free Spin")}'
"""Used on Canvas tab: explains the Free Spin column of the Portfolio Assessments table"""

TIP_FREESPIN_REQUIREMENTS = (f'Assuming you have {tip_highlight("not used")} your {tip_highlight("Free Spin")} during semester, {tip_highlight("one")} '
                             f'{tip_positive("eligible")} Free Spin Assessment (see {tip_highlight("Canvas")} tab) may be {tip_highlight("excluded")} from '
                             f'the requirements listed in this table')
"""Used on Grade tabs: explains how the Free Spin affects the Minimum Requirements table"""

TIP_SPECIAL_CASES = (f'If a student gets the {tip_highlight("exact grades")} for each assessment as listed in the {tip_highlight("Required Assessment Grades")} '
                     f'table, the final {tip_highlight("Portfolio Base/Bonus marks")} will be awarded as per the {tip_highlight("Allocated Portfolio Grades")} '
                     f'table')
"""Used on Special Cases tab: explains how special cases are applied"""

