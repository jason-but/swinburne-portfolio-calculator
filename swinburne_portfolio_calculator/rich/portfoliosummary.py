"""
Provides the PortfolioSummary class. A rich renderable that renders summary information of a Portfolio Configuration file
"""
# Import System Libraries
from rich.table import Table
from rich import box

# Import swinburne_portfolio_calculator.configs sub-module classes
from swinburne_portfolio_calculator.configs import Unit, Grading, FreeSpin


class PortfolioSummary(Table):
    """
    Subclass of Table to auto-construct and populate a summary table with the Portfolio configuration provided at the constructor
    """
    COLUMN_HEADERS: list[str] = ['', 'Property', 'Configuration']
    """Column headers for the table. First column is for the icon/emoji"""

    def __init__(self, unit: Unit, freespin: FreeSpin, grading: Grading, **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param unit: Pydantic ``Unit`` Model containing ``[unit]`` configuration from the TOML configuration file
        :param freespin: Pydantic ``FreeSpin`` Model containing ``[freespin]`` configuration from the TOML configuration file
        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'📝 Portfolio Summary Information', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS:  self.add_column(column_name, no_wrap=True)

        # ── Add data as rows to table ─────────────────────────────────────────
        self.add_row('🏷', '[bold blue]Unit Information', f'{unit.code} — {unit.name}')
        self.add_row('⭐', '[bold blue]Available Portfolio Base Grades', ', '.join(f'{grade}({label})' for grade, label in zip(grading.grade_bands, grading.portfolio_grade_labels) if grade > 0))
        self.add_row('[red]▼[/]', '[bold blue]Minimum Portfolio Bonus Marks', f'{grading.min_bonus_marks}')
        self.add_row('[green]▲[/]', '[bold blue]Maximum Portfolio Bonus Marks', f'{grading.max_bonus_marks}')
        self.add_row('❌', '[bold red]FAILED[/] [bold blue]Portfolio — Available Portfolio Base Grades', ', '.join(f'{m}' for m in grading.fail_mark_bands))
        if freespin.enabled: self.add_row('🎁', '[bold blue]Free Spin:', '[green]Available[/] - if not already used')
