"""
Provides the PortfolioRenderable class. A rich renderable that renders the full Portfolio Configuration of a Portfolio Configuration file
"""
# Import System Libraries
import pathlib
from rich.console import Group
from rich.table import Table

# Import swinburne_portfolio_calculator sub-module classes
from swinburne_portfolio_calculator import PortfolioConfig
from . import SwinburnePanel, SectionRule, PortfolioSummary, CanvasSummary, PortfolioGradesSummary, FailGradeSummary


class PortfolioRenderable(Group):
    """
    Rich Renderable to display full Portfolio Configuration information of a Portfolio Configuration file
    """
    def __init__(self, config_file: pathlib.Path, portfolio: PortfolioConfig, **kwargs):
        """
        Create a Group object containing all renderables necessary to display the Portfolio configuration

        :param config_file: Path pointing to the actual configuration file parsed
        :param portfolio: Pydantic ``PortfolioConfig`` Model containing all the configuration from the TOML configuration file
        """
        # Create a table to fit inside the Swinburne Panel header
        # - Table title is set to match default rich [bold] configuration and aligned to left so it is aligned with table contents
        # - Table has no borders and padding is set to one character on right of each cell only - ensures table text is aligned equally with title
        # - Table has no column headers but headers are displays - ensures empty line between title and table contents
        panel_table = Table(title='Swinburne Portfolio Configuration Validation', title_style="bold blue not italic", title_justify='left', box=None, padding=(0, 1, 0, 0))
        panel_table.add_column('')
        panel_table.add_column('')
        panel_table.add_row('[bold yellow]Filename:[/]', config_file.name)
        panel_table.add_row('', '')
        panel_table.add_row('[bold yellow]Unit:[/]', f'{portfolio.unit.code} — {portfolio.unit.name}')

        super().__init__(SwinburnePanel(panel_table),                                                                                            # Panel at top of screen
                         SectionRule(''),                                                                                                                   # A horizontal rule
                         PortfolioSummary(unit=portfolio.unit, freespin=portfolio.freespin, grading=portfolio.grading, **kwargs),                           # The PortfolioSummary section
                         SectionRule(''),                                                                                                                   # A horizontal rule
                         CanvasSummary(canvas=portfolio.canvas, freespin=portfolio.freespin, grading=portfolio.grading, assessments=portfolio.assessments)  # The CanvasSummary section
                         )

        # Append an instance of PortfolioGradesSummary in reverse order from highest to lowest grade to the renderable
        for grade_band in reversed(range(1, len(portfolio.grading.grade_bands))):
            self.renderables.append(PortfolioGradesSummary(grading=portfolio.grading, assessments=portfolio.assessments, grade_band=grade_band))

        # Append an instance of FailGradeSummary followed by a horizontal rule to finalise the renderable
        self.renderables.extend([FailGradeSummary(portfolio.grading, portfolio.assessments), SectionRule('')])
