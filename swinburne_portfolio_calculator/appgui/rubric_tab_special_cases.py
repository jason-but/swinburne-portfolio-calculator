"""
Create and display a tab containing any Portfolio special cases for the ``portfolio_rubric`` application
"""
# Import System Libraries
from nicegui import ui

# Import submodule defining the Portfolio Configuration classes
from ..configs import PortfolioConfig, Grading

# Import submodule HTML formatting functions"""Portfolio Rubric Viewer: Special Cases tab - exact assessment grade combinations that are allocated fixed Portfolio marks"""
from .rubric_grading import assessment_result_label
from .rubric_html import bold, escape_html, negative, positive, show_html, show_table
from .rubric_tooltips import TIP_SPECIAL_CASES
from .rubric_widgets import HeadingStyle, section_title, tab_heading


def _build_required_grades_table(portfolio: PortfolioConfig, case_name: str) -> None:
    """
    Add the table of grades each assessment requires to achieve a special case

    :param portfolio: Validated Portfolio configuration
    :param case_name: Name of the special case
    :raises KeyError: If an assessment has no required grade for ``case_name``
    """
    with ui.column().classes('gap-1'):
        show_html('<div class="b">✅ Required Assessment Grades to achieve this Special Case</div>')
        rows = []
        for name, rubric in portfolio.assessments.items():
            grade = rubric.special_cases[case_name]
            grade_label = assessment_result_label(portfolio.grading, rubric, grade)
            rows.append([bold(name), escape_html(rubric.display_name), negative(grade_label) if grade == 0 else positive(grade_label)])

        show_table(headers=['Assessment Name', 'Display Name', 'Required Grade'], rows=rows, centre=[2])


def _build_allocated_marks_table(grading: Grading, allocated: dict) -> None:
    """
    Add the table of Portfolio marks allocated for a special case

    :param grading: Grading configuration (used to label the Base Mark with its grade)
    :param allocated: Allocated marks with keys ``'base'`` and ``'bonus'``
    :raises KeyError: If ``allocated`` is missing the ``'base'`` or ``'bonus'`` key
    """
    with ui.column().classes('gap-1'):
        show_html('<div class="b">💯 Allocated Portfolio Grades</div>')
        base = allocated['base']
        base_label = f' ({grading.portfolio_grade_labels[grading.grade_bands.index(base)]})' if base in grading.grade_bands else ''

        show_table(headers=['', 'Portfolio Assessment', 'Allocated Marks'],
                   rows=[['📊', 'Portfolio Base Mark', escape_html(f'{base}{base_label}')],
                         ['💰', 'Portfolio Bonus Marks', escape_html(allocated['bonus'])]],
                   icon_column=True,
                   centre=[2]
                   )


def build_special_cases_tab(portfolio: PortfolioConfig) -> None:
    """
    Add the Special Cases tab content to the current NiceGUI context: one card per special case

    :param portfolio: Validated Portfolio configuration. ``grading.special_cases`` must not be ``None``
    :raises AttributeError: If ``grading.special_cases`` is ``None``
    """
    tab_heading('Special Cases Configuration', HeadingStyle.SPECIAL, tip_html=TIP_SPECIAL_CASES)

    for case_name, allocated in portfolio.grading.special_cases.items():
        with ui.card().classes('w-full'):
            section_title('🏷', f'Special Case: {case_name}')
            with ui.row().classes('w-full gap-8 items-start'):
                _build_required_grades_table(portfolio=portfolio, case_name=case_name)
                _build_allocated_marks_table(grading=portfolio.grading, allocated=allocated)
