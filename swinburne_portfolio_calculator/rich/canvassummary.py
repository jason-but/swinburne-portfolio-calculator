"""
Provides the CanvasSummary class. A rich renderable that renders the Canvas Configuration information of a Portfolio Configuration file
"""
# Import System Libraries
from rich.console import Group
from rich.table import Table
from rich.tree import Tree
from rich import box

# Import swinburne_portfolio_calculator sub-module classes
from ..configs import Canvas, FreeSpin, Grading, AssessmentRubric


class _CanvasOtherAssessmentTable(Table):
    """
    Subclass of Table to auto-construct and populate a summary table with the Canvas freespin/portfolio-grade Assessment configuration provided at the constructor
    """
    COLUMN_HEADERS: list[str] = ['', 'Purpose', 'Assessment Name']
    """Column headers for the table. First column is for the icon/emoji"""

    def __init__(self, canvas: Canvas, freespin: FreeSpin, **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param canvas: Pydantic ``Canvas`` Model containing ``[canvas]`` configuration from the TOML configuration file
        :param freespin: Pydantic ``FreeSpin`` Model containing ``[freespin]`` configuration from the TOML configuration file
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'📊 Canvas — Other Assessments', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS:  self.add_column(column_name, no_wrap=True)
        self.columns[-1].style = 'bold'

        # ── Add data as rows to table ─────────────────────────────────────────
        if freespin.enabled:
            self.add_row('🎁', 'Canvas assessment signifying whether student has used their Free Spin', f'[bold blue]{freespin.canvas_name}[/]')

        self.add_row('💯', 'Canvas assessment as destination to upload Portfolio [bold]Base[/] Marks', f'[bold blue]{canvas.portfolio_base_assignment}[/]')
        self.add_row('💯', 'Canvas assessment as destination to upload Portfolio [bold]Bonus[/] Marks', f'[bold blue]{canvas.portfolio_bonus_assignment}[/]')


class _CanvasPortfolioAssessmentTable(Table):
    """
    Subclass of Table to auto-construct and populate a summary table with the Canvas Portfolio Assessment configuration provided at the constructor
    """
    COLUMN_HEADERS: list[str] = ['Assessment Name', 'Display Name', 'Allowed Results']
    """Column headers for the table. An extra column may be added if Free Spin is enabled for this Portfolio"""

    FREESPIN_ICON: dict[bool, str] = {False: '[red]✖[/]', True: '[green]✔[/]'}
    """Dictionary mapping Free Spin eligibility to a string icon for display purposes"""

    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric], freespin_enabled: bool = False, **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        :param freespin_enabled: True if this Portfolio supports the Free Spin, and therefore we need to add a column to the Table to show the Free Spin Eligibility
                                 for each assessment
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'📊 Canvas — Portfolio Assessments', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS:  self.add_column(column_name, no_wrap=True)
        if freespin_enabled: self.add_column('Freespin?', justify='center', no_wrap=True)

        # ── Add data as rows to table ─────────────────────────────────────────
        # Allowed grades includes all assessment grades possible for the listed assessment
        for name, rubric in assessments.items():
            row = [name, rubric.display_name, ', '.join(grading.binary_assessment_labels[x] if len(rubric.base_eligibility) == 2 else grading.assessment_grade_labels[x] for x in rubric.base_eligibility),
                   *([self.FREESPIN_ICON[rubric.freespin_eligible]] if freespin_enabled else []),
                   ]
            self.add_row(*row)


class CanvasSummary(Tree):
    """
    Subclass of Tree to auto-construct a Rich Renderable to display the Portfolio Canvas Configuration as provided at the constructor
    Rich Renderable to render a Bullet Point list
    """
    def __init__(self, canvas: Canvas, freespin: FreeSpin, grading: Grading, assessments: dict[str, AssessmentRubric], **kwargs):
        """
        Create a Group object containing all renderables necessary to display a summary of the Canvas Configuration

        :param canvas: Pydantic ``Canvas`` Model containing ``[canvas]`` configuration from the TOML configuration file
        :param freespin: Pydantic ``FreeSpin`` Model containing ``[freespin]`` configuration from the TOML configuration file
        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        """
        super().__init__(Group('🎨 [bold blue]Portfolio Canvas Configuration[/]', ''), **kwargs)

        self.add(Group(f'🌎 [bold blue]Canvas URL —[/] {canvas.base_url}', ''))
        self.add(Group(_CanvasPortfolioAssessmentTable(grading, assessments, freespin_enabled=freespin.enabled), ''))
        self.add(_CanvasOtherAssessmentTable(canvas=canvas, freespin=freespin))
