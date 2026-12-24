"""
Style formatting for results to be displayed in the ``portfolio_calculator`` application
"""
# Import submodules containing the AssessmentResult and MarkType classes
from .. import AssessmentResult
from .. import MarkType

STYLE_SUBMITTED = 'font-bold'
"""Result recorded in Canvas"""
STYLE_PROJECTED = 'italic text-grey-7'
"""Projected result for an unsubmitted assessment"""
STYLE_MISSING = 'font-bold text-negative'
"""Failed, or not submitted"""
EXPLORE_FAIL_CLASS = 'explore-fail'
"""CSS class showing the selected value of an Explore selector in red (see ``assets/appgui.css``)"""


def result_text_style(assessment: AssessmentResult, mark_type: MarkType) -> str:
    """
    Return the CSS Text style to format an assessment based on the assessment result and mark type

    :param assessment: Assessment result being displayed
    :param mark_type: Column (mark type) the result is displayed in
    :return: Space separated CSS classes
    """
    if assessment.grade is None:
        return STYLE_MISSING if mark_type == MarkType.ACTUAL or assessment.adjusted_grade(mark_type) == 0 else STYLE_PROJECTED
    return STYLE_MISSING if assessment.grade == 0 else STYLE_SUBMITTED
