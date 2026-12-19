"""
Create and display the Overview Tab for the ``portfolio_rubric`` application
"""
# Import submodule defining the Portfolio Configuration classes
from ..configs import PortfolioConfig, Unit, Grading

# Import submodule HTML formatting functions
from .rubric_html import escape_html, negative, positive, primary, show_table
from .rubric_tooltips import FREESPIN_NOTE
from .rubric_widgets import tab_heading


def build_overview_tab(portfolio: PortfolioConfig) -> None:
    """
    Add the Overview tab content to the current NiceGUI context

    :param portfolio: Validated Portfolio configuration
    """
    unit: Unit = portfolio.unit
    grading: Grading = portfolio.grading

    tab_heading(text='Portfolio Summary Information')

    base_grades = ', '.join(f'{mark} ({label})' for mark, label in zip(grading.grade_bands, grading.portfolio_grade_labels) if mark > 0)

    rows = [['🏷', primary('Unit Information'), escape_html(f'{unit.code} — {unit.name}')],
            ['⭐', primary('Available Portfolio Base Grades'), escape_html(base_grades)],
            [negative('▼'), primary('Minimum Portfolio Bonus Marks'), escape_html(grading.min_bonus_marks)],
            [positive('▲'), primary('Maximum Portfolio Bonus Marks'), escape_html(grading.max_bonus_marks)],
            ['❌', f'{negative("FAILED")} {primary("Portfolio — Available Portfolio Base Grades")}',
             escape_html(', '.join(str(mark) for mark in grading.fail_mark_bands))]]
    if portfolio.freespin.enabled:
        rows.append(['🎁', primary('Free Spin'), f'{positive("Available")} — if not already used<br><span class="cfg-note">{escape_html(FREESPIN_NOTE)}</span>'])

    show_table(['', 'Property', 'Configuration'], rows, icon_column=True)
