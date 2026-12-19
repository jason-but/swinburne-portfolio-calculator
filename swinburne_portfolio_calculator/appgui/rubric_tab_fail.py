"""
Create and display a tab for marks for a failing portfolio for the ``portfolio_rubric`` application
"""
# Import System Libraries
from nicegui import ui

# Import submodule defining the Portfolio Configuration classes
from ..configs import PortfolioConfig, Grading, AssessmentRubric

# Import submodule HTML formatting functions
from .rubric_grading import result_column_labels
from .rubric_html import bold, escape_html, negative, positive, primary, show_table
from .rubric_widgets import HeadingStyle, bullet_section, section_title, tab_heading


def build_fail_tab(portfolio: PortfolioConfig) -> None:
    """
    Add the Fail tab content to the current NiceGUI context: calculation rules and the Fail Portfolio Base Grade table

    :param portfolio: Validated Portfolio configuration
    """
    grading: Grading = portfolio.grading
    assessments: dict[str, AssessmentRubric] = portfolio.assessments

    tab_heading(text=f'Fail ({grading.portfolio_grade_labels[0]}) Portfolio Configuration', style=HeadingStyle.FAIL)
    fail_mark_bands = ', '.join(str(band) for band in grading.fail_mark_bands)
    bullet_section(icon='❌', text='Fail Portfolio Base Mark Calculation Rules',
                   items=[f'A Portfolio {negative("FAIL")} occurs when not {positive("ALL")} mandatory assessments are passed',
                          (f'The {primary("Portfolio Base Mark")} will be calculated as per the following rules',
                           [f'Marks will be allocated as per the {negative("Fail Portfolio Base Grade Table")} below',
                            f'These marks will be summed to determine a {negative("raw Fail mark")}',
                            (f'The {primary("Portfolio Base Mark")} will be set to the {primary("highest")} value in the {primary("Fail Mark Bands")} list '
                             f'that does {negative("NOT exceed")} the {negative("raw Fail mark")}',
                             [f'Fail Mark Bands: {bold(fail_mark_bands)}']
                             ),
                            ]
                           ),
                          ]
                   )

    section_title(icon='❌', text='Fail Portfolio Base Grade Table — Marks earnt per Assessment Result')
    results = sorted({result for rubric in assessments.values() for result in rubric.fail_points})
    column_labels = result_column_labels(grading)
    rows = [[bold(name), escape_html(rubric.display_name), *[escape_html(rubric.fail_points.get(result, '')) for result in results]] for name, rubric in assessments.items()]

    show_table(headers=['Assessment', 'Display Name'] + [column_labels[result] for result in results], rows=rows, centre=range(2, 2 + len(results)), group=(2, 'Assessment Result'))
