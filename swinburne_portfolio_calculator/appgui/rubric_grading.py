"""
Code to check Rubric information and generate output to be used when displaying the rubric
"""
# Import System Libraries
from itertools import zip_longest

# Import swinburne-portfolio-calculator Portfolio definitions
from ..configs import AssessmentRubric, Grading

# Import swinburne-portfolio-calculator HTML formatting functions
from .rubric_html import muted, negative, positive


def is_binary_assessment(rubric: AssessmentRubric) -> bool:
    """
    Whether an assessment is binary (pass/fail), ie. has exactly two eligible results

    :param rubric: Assessment rubric
    :return: ``True`` for a binary assessment
    """
    return len(rubric.base_eligibility) == 2


def assessment_result_label(grading: Grading, rubric: AssessmentRubric, result: int) -> str:
    """
    Label of an assessment result. Binary assessments use the binary labels, otherwise the standard assessment labels are used

    :param grading: Grading configuration containing the label lists
    :param rubric: Rubric of the assessment
    :param result: Result value (index into the label list)
    :return: Result label (plain text)
    :raises IndexError: If ``result`` is outside the relevant label list
    """
    labels = grading.binary_assessment_labels if is_binary_assessment(rubric) else grading.assessment_grade_labels
    return labels[result]


def result_column_labels(grading: Grading) -> dict[int, str]:
    """
    Column header labels for each result value, combining the standard and binary labels for the same value (eg. ``P/✔``)

    If both labels are equal, or only one exists, a single label is used.

    :param grading: Grading configuration containing the label lists
    :return: Mapping of result value -> column label (plain text)
    """
    labels: dict[int, str] = {}
    for result, (standard, binary) in enumerate(zip_longest(grading.assessment_grade_labels, grading.binary_assessment_labels)):
        if standard == binary or not (standard and binary):
            labels[result] = standard or binary
        else:
            labels[result] = f'{standard}/{binary}'
    return labels


def format_bonus_points(points: int) -> str:
    """
    Format bonus points earnt for an assessment result

    :param points: Bonus points
    :return: HTML fragment: green ``+n`` for positive, red ``-n`` for negative, grey dash for zero
    """
    if points > 0:
        return positive(f'+{points}')
    if points < 0:
        return negative(points)
    return muted('—')
