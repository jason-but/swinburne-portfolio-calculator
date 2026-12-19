"""
Create and display a tab for a passing grade band for the ``portfolio_rubric`` application

This includes the minimum requirements to achieve this grade and the bonus mark rules
"""
# Import System Libraries
from nicegui import ui

# Import submodule defining the Portfolio Configuration classes
from ..configs import PortfolioConfig, Grading

# Import submodule HTML formatting functions
from .rubric_grading import assessment_result_label, format_bonus_points, result_column_labels
from .rubric_html import BulletItem, bold, escape_html, positive, primary, show_html, show_table
from .rubric_tooltips import TIP_FREESPIN_REQUIREMENTS
from .rubric_widgets import HeadingStyle, bullet_section, section_title, tab_heading


def _build_base_grade_section(portfolio: PortfolioConfig, grade_band: int, label: str) -> None:
    """
    Add the Base Grade rules and the Minimum Requirements table (minimum non-zero result of each assessment required for the grade band)

    :param portfolio: Validated Portfolio configuration
    :param grade_band: Index of the passing grade band
    :param label: Portfolio grade label of the grade band
    :raises ValueError: If an assessment has no eligible result reaching ``grade_band``
    """
    grading: Grading = portfolio.grading
    bullet_section(icon='📊', text='Portfolio Base Grade Information',
                   items=[f'A {positive(f"{label} Portfolio")} will be awarded if {primary("ALL")} the requirements as set out in the '
                          f'{primary("Minimum Requirements Table")} below are met',
                          f'A {positive(f"{label} Portfolio")} will result in a {primary("Portfolio Base Grade")} of {bold(grading.grade_bands[grade_band])}'
                          ]
                   )

    # Free Spin hover only above the lowest passing grade (band 1) - Fail is a separate tab
    show_tip = portfolio.freespin.enabled and grade_band > 1
    section_title(icon='✅', text=f'{label} Portfolio — Minimum Requirements Table', tip_html=TIP_FREESPIN_REQUIREMENTS if show_tip else None)

    rows = []
    for name, rubric in portfolio.assessments.items():
        min_result = min(result for result, band in rubric.base_eligibility.items() if band >= grade_band)
        if min_result > 0:
            rows.append([bold(name), escape_html(rubric.display_name), escape_html(assessment_result_label(grading, rubric, min_result))])

    show_table(headers=['Assessment', 'Display Name', 'Assessment Result'], rows=rows, centre=[2])


def _bonus_rules(portfolio: PortfolioConfig, grade_band: int) -> list[BulletItem]:
    """
    Return the bullet-point items for indicating the rules associated with bonus point for this grade band

    :param portfolio: Validated Portfolio configuration
    :param grade_band: Index of the passing grade band
    :return: Bullet list items (safe HTML)
    """
    grading = portfolio.grading
    summed_weight, bonus_marks = primary('summed weight'), primary('Bonus Marks')
    items: list[BulletItem]
    if grade_band in grading.bonus_thresholds:
        threshold, jump = grading.bonus_thresholds[grade_band], grading.grade_jumps[grade_band]
        max_non_jump = grading.max_non_jump_bonus[grade_band]
        items = [f'Weightings will be allocated as per the {primary("Bonus Weights Table")} below',
                 f'These weightings will be summed to determine a {summed_weight}',
                 f'{bold("Bonus Threshold:")} The {summed_weight} must {bold(f"exceed {threshold}")} to earn a grade jump of {positive(f"+{jump}")} marks',
                 (f'Mapping of {summed_weight} to {bonus_marks}',
                  [f'A {summed_weight} ≤ {escape_html(threshold)} is scaled linearly such that a {summed_weight} of 0 maps to 0 {bonus_marks} '
                   f'and a {summed_weight} of {escape_html(threshold)} maps to {escape_html(max_non_jump)} {bonus_marks}',
                   f'A {summed_weight} &gt; {escape_html(threshold)} is scaled using the same linear scale, where a {summed_weight} of '
                   f'{escape_html(threshold + 1)} maps to {escape_html(jump)} {bonus_marks}'
                   ]
                  )
                 ]
    else:
        items = [f'Marks will be allocated as per the {primary("Bonus Weights Table")} below',
                 f'These marks will be summed to determine a {primary("raw Bonus mark")}']

    items.append(f'Bonus Marks will be capped/restricted to the range [{escape_html(grading.min_bonus_marks)}, {escape_html(grading.max_bonus_marks)}]')

    return items


def _build_bonus_marks_section(portfolio: PortfolioConfig, grade_band: int, label: str) -> None:
    """
    Add the Bonus Marks rules and the Bonus Weights table (points earnt per assessment result at this grade band)

    Only assessments where at least one result earns/loses bonus points at this grade band are listed.

    :param portfolio: Validated Portfolio configuration
    :param grade_band: Index of the passing grade band
    :param label: Portfolio grade label of the grade band
    """
    bullet_section(icon='📊', text='Portfolio Bonus Marks Information', items=_bonus_rules(portfolio, grade_band))

    with_bonus = {name: rubric for name, rubric in portfolio.assessments.items() if any(points != 0 for points in rubric.bonus_weights.get(grade_band, {}).values())}

    section_title(icon='💰', text=f'Bonus Weights Table ({label} Portfolio) — Points earnt per Assessment Result')

    if not with_bonus:
        show_html(f'<div class="muted">No assessments earn bonus points for a {escape_html(label)} Portfolio</div>')
        return

    results = sorted({result for rubric in with_bonus.values() for result in rubric.bonus_weights.get(grade_band, {})})
    column_labels = result_column_labels(portfolio.grading)
    rows = [[bold(name), escape_html(rubric.display_name), *[format_bonus_points(rubric.bonus_weights[grade_band].get(result, 0)) for result in results]] for name, rubric in with_bonus.items()]

    show_table(headers=['Assessment', 'Display Name'] + [column_labels[result] for result in results], rows=rows, centre=range(2, 2 + len(results)), group=(2, 'Assessment Result'))


def build_grade_band_tab(portfolio: PortfolioConfig, grade_band: int) -> None:
    """
    Add the content of the tab for one passing grade band to the current NiceGUI context

    :param portfolio: Validated Portfolio configuration
    :param grade_band: Index of the passing grade band (1 or higher - band 0 is Fail, see :mod:`.rubric_tab_fail`)
    :raises ValueError: If an assessment has no eligible result reaching ``grade_band``
    """
    grading = portfolio.grading
    label = grading.portfolio_grade_labels[grade_band]
    tab_heading(f'{label} (≥ {grading.grade_bands[grade_band]} marks) Portfolio Configuration', HeadingStyle.PASS)

    with ui.row().classes('w-full gap-8 items-start'):
        with ui.column().classes('gap-2 flex-1 bases-0 min-w-[28rem]'):
            _build_base_grade_section(portfolio, grade_band, label)
        with ui.column().classes('gap-2 flex-1 bases-0 min-w-[28rem]'):
            _build_bonus_marks_section(portfolio, grade_band, label)
