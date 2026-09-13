"""Native Textual viewer for a Swinburne PortfolioConfig."""

import pathlib

from rich.table import Table
from rich.pretty import Pretty

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import TabbedContent, TabPane, Footer, Static

from swinburne_portfolio_calculator import PortfolioConfig
from . import SwinburnePanel, PortfolioSummary, CanvasSummary, FailGradeSummary, PortfolioGradesSummary


# ── Module-level widget factories ─────────────────────────────────────────────
def _create_banner_panel(filename: pathlib.Path, unit_code: str, unit_name: str) -> SwinburnePanel:
    """
    Create a SwinburnePanel instance to use as a banner at the top of the application

    :param filename: Path pointing to the actual configuration file parsed
    :param unit_code: Unit Code for which this Portfolio Configuration applies
    :param unit_name: Unit Name for which this Portfolio Configuration applies
    :return: Formatted SwinburnePanel instance ready to display
    """
    table = Table(title='Swinburne Portfolio Configuration Validation', title_style='bold blue not italic', title_justify='left', box=None,
                  padding=(0, 1, 0, 0))
    table.add_column('')
    table.add_column('')
    table.add_row('[bold yellow]Filename:[/]', filename.name)
    table.add_row('', '')
    table.add_row('[bold yellow]Unit:[/]', f'{unit_code} — {unit_name}')

    return SwinburnePanel(table)


class _StaticTab(Static):
    """Subclass of Textual Static() to encapsulate a Static() instance inside a VerticalScroll widget in case the screen is too short to display the content"""
    def compose(self) -> ComposeResult:
        """Construct the Widget for textual to render - Yield the static content inside a ``VerticalScroll`` widget"""
        with VerticalScroll():
            yield Static(self.content)


def run_portfolio_viewer_app(config_file: pathlib.Path, portfolio: PortfolioConfig) -> None:
    """
    Create a Swinburne PortfolioApp based on a YAML configuration file.
    Create a Group object containing all renderables necessary to display the Portfolio configuration

    :param config_file: Path pointing to the actual configuration file parsed
    :param portfolio: Pydantic ``PortfolioConfig`` Model containing all the configuration from the TOML configuration file
    """
    # Determine the list of Tab Labels to be created by the app
    tab_names: list[str] = (['Summary', 'Canvas'] +
                            [f'{portfolio.grading.portfolio_grade_labels[grade_band]} Portfolio' for grade_band in
                             reversed(range(1, len(portfolio.grading.grade_bands)))] +
                            ['Fail Portfolio', 'Model'])

    # Create the Rich Renderables to display within each Tab
    tab_contents: list[_StaticTab] = ([_StaticTab(PortfolioSummary(unit=portfolio.unit, grading=portfolio.grading, freespin=portfolio.freespin)),
                                       _StaticTab(CanvasSummary(canvas=portfolio.canvas, freespin=portfolio.freespin, grading=portfolio.grading, assessments=portfolio.assessments))
                                       ] +
                                      [_StaticTab(PortfolioGradesSummary(grading=portfolio.grading, assessments=portfolio.assessments, grade_band=grade_band))
                                       for grade_band in reversed(range(1, len(portfolio.grading.grade_bands)))
                                       ] +
                                      [_StaticTab(FailGradeSummary(grading=portfolio.grading, assessments=portfolio.assessments)),
                                       _StaticTab(Pretty(portfolio))
                                       ])

    # Combine the Tab names and Tab contents into a single list
    tab_details: list[tuple[str, _StaticTab]] = list(zip(tab_names, tab_contents))

    # Create a list containing the key bindings for the application
    bindings: list[Binding] = [Binding(key='v' if name == 'Canvas' else name[0].lower(), action=f"select_tab('{i}')", description=f'{name} Tab') for i, name in
                               enumerate(tab_names)]
    bindings.extend([Binding(key='q', action='quit', description='Quit'),
                     Binding(key='f1', action='show_help_panel', description=f'Show Help'),
                     Binding(key='f2', action='app.change_theme', description='Change Theme'),
                     Binding(key='f3', action='app.screenshot', description=f'Save SVG Screenshot')
                     ])

    # ── PortfolioConfigViewerApp Class to implement Textual App ───────────────────
    class PortfolioConfigViewerApp(App[None]):
        """
        Textual application to enable viewing of a loaded Portfolio Configuration

        The application presents a Tabbed interface to segment the display for ease of reading
        """

        CSS = """
        Screen  { layout: vertical; }

        #banner { height: 9; min-height: 9; padding: 0; }

        #tabs   { height: 1fr; }

        TabPane {
            height: 1fr;
            padding: 1 2;
            overflow-y: auto;
        }

        Tabs > Tab {
            background: $panel;
            color: $text-muted;
        }

        Tabs > Tab.-active {
            background: $accent;
            color: $text;
            text-style: none;
        }

        Tabs:focus > Tab.-active {
            background: $primary;
        }

        .heading {
            width: 100%;
            height: auto;
            margin-top: 1;
            border-bottom: solid $accent;
        }

        .info {
            width: 100%;
            height: auto;
            padding: 1 0;
        }

        .data     { width: 100%; margin: 0 0 1 0; }

        #model-ta { width: 100%; height: 1fr; }
        """

        BINDINGS = bindings
        """Install the key-bindings for the application"""

        # ── Construction ──────────────────────────────────────────────────────────
        def __init__(self, panel: SwinburnePanel, tab_details: list[tuple[str, _StaticTab]], **kwargs) -> None:
            """
            Create Textual application instance to run the Configuration Viewer

            :param panel: Instance of SwinburnePanel to display as the banner at the top of the application
            :param tab_details: List of tuples containing Tab names and Tab contents (as ``StaticTab``) to render as the application content
            """
            super().__init__(**kwargs)
            self._panel: SwinburnePanel = panel
            self._tab_details: list[tuple[str, _StaticTab]] = tab_details

        def on_mount(self) -> None:
            """
            Initial population of the display. The constructed tab contents are passed to the class constructor and stored in ``self._tab_details``. Pull the
            information out and add a Tab Pane to the application ``TabbedContent`` widget containing the fixed content
            """
            # Get the TabbedContent widget in the Textual App
            tabbed_content = self.query_one('#tabs', TabbedContent)

            for i, (name, content) in enumerate(self._tab_details):
                tabbed_content.add_pane(TabPane(name, content, id=f'tab_{i}'))

        # ── Composition ───────────────────────────────────────────────────────────
        def compose(self) -> ComposeResult:
            """
            Construct the Tabbed Display for textual to render

            Display consists of the configured SwinburnePanel as a banner, A TabbedContent display for each Tab, and a Footer to display instructions

            :return: A ComposeResult iterable that will yield the sub-widgets for the application.
            """
            yield Static(self._panel, id="banner")
            yield TabbedContent(id="tabs")
            yield Footer()

        # ── Keyboard navigation ───────────────────────────────────────────────────
        def action_select_tab(self, index: str) -> None:
            """
            Activated when selects the key-binding to select one of the Tabs for display - set the current tab to the selected tab

            :param index: String representing the index number of the tab to select
            """
            # All tabs have ID "tab_X", get the TabbedContent Widget and set the active tab
            self.query_one('#tabs', TabbedContent).active = f'tab_{index}'

    # ── End of PortfolioConfigViewerApp Class ─────────────────────────────────────

    # Create and run the instance of the PortfolioConfigViewerApp
    PortfolioConfigViewerApp(panel=_create_banner_panel(filename=config_file, unit_code=portfolio.unit.code, unit_name=portfolio.unit.name), tab_details=tab_details).run()
