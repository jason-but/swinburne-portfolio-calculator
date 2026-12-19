"""
Create and display the Canvas Tab for the ``portfolio_rubric`` application
"""
# Import System Libraries
from nicegui import ui

# Import submodule defining the Portfolio Configuration classes
from ..configs import PortfolioConfig, Canvas, FreeSpin, Grading, AssessmentRubric

# Import submodule HTML formatting functions
from .rubric_grading import is_binary_assessment
from .rubric_html import bold, escape_html, negative, positive, primary, show_html, show_table
from .rubric_tooltips import TIP_FREESPIN_COLUMN
from .rubric_widgets import tab_heading, section_title, vertical_spacer


def _build_portfolio_assessments_table(grading: Grading, assessments: dict[str, AssessmentRubric], freespin: FreeSpin) -> None:
    """
    Add the table of Portfolio assessments: Canvas name, display name, allowed results and (if enabled) Free Spin eligibility

    :param grading: Validated Grading configuration from the Portfolio configuration file
    :param assessments: Validated assessment rubrics from the Portfolio configuration file, keyed by Canvas assessment name
    :param freespin: Validated Free Spin configuration from the Portfolio configuration file
    """
    section_title('📊', 'Canvas — Portfolio Assessments')
    headers = ['Assessment Name', 'Display Name', 'Allowed Results'] + (['Free Spin?'] if freespin.enabled else [])
    rows: list[list[str]] = []

    for name, rubric in assessments.items():
        allowed: str = ', '.join(grading.binary_assessment_labels[x] if is_binary_assessment(rubric) else grading.assessment_grade_labels[x] for x in rubric.base_eligibility)
        row: list[str] = [bold(name), escape_html(rubric.display_name), escape_html(allowed)]
        if freespin.enabled: row.append(positive('✔') if rubric.freespin_eligible else negative('✖'))

        rows.append(row)

    show_table(headers, rows, centre=[3], header_tips={3: TIP_FREESPIN_COLUMN} if freespin.enabled else None)


def _build_other_assessments_table(canvas: Canvas, freespin: FreeSpin) -> None:
    """
    Add the table of other Canvas assessments used by the Portfolio: Free Spin (if enabled) and the Base/Bonus mark upload destinations

    :param canvas: Validated Canvas configuration from the Portfolio configuration file
    :param freespin: Validated Free Spin configuration from the Portfolio configuration file
    """
    section_title('📊', 'Canvas — Other Assessments')

    rows: list[list[str]] = [['Canvas assessment signifying whether Free Spin has been used', primary(freespin.canvas_name)]] if freespin.enabled else []

    rows.append([f'Canvas assessment storing uploaded Portfolio {bold("Base")} Marks', primary(canvas.portfolio_base_assignment)])
    rows.append([f'Canvas assessment storing uploaded Portfolio {bold("Bonus")} Marks', primary(canvas.portfolio_bonus_assignment)])

    show_table(['Purpose', 'Assessment Name'], rows)


def build_canvas_tab(portfolio: PortfolioConfig) -> None:
    """
    Add the Canvas tab content to the current NiceGUI context

    :param portfolio: Validated Portfolio configuration
    """
    tab_heading(text=f'Canvas Summary')

    url = escape_html(portfolio.canvas.base_url)
    with ui.row().classes('items-baseline gap-3'):
        section_title('🌎', 'Canvas URL —')
        show_html(f'<a class="cfg-url" href="{url}" target="_blank">{url}</a>')

    vertical_spacer()

    with ui.row().classes('w-full gap-8 items-start'):
        with ui.column().classes('gap-2 flex-none'):
            _build_portfolio_assessments_table(grading=portfolio.grading, assessments=portfolio.assessments, freespin=portfolio.freespin)
        with ui.column().classes('gap-2 flex-1 basis-0 min-w-[20rem]'):
            _build_other_assessments_table(canvas=portfolio.canvas, freespin=portfolio.freespin)
