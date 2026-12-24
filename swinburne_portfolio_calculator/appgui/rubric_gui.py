"""
Create and display GUI for the ``portfolio_rubric`` application
"""
# Import System Libraries
import pathlib
from collections.abc import Callable

# Import submodule defining the Portfolio Configuration classes
from nicegui import ui

from ..configs import PortfolioConfig, Grading

# Import submodule HTML formatting functions
from .native import load_stylesheet
from .common_widgets import quit_button, title_block
from .rubric_tab_canvas import build_canvas_tab
from .rubric_tab_fail import build_fail_tab
from .rubric_tab_grade_band import build_grade_band_tab
from .rubric_tab_overview import build_overview_tab
from .rubric_tab_special_cases import build_special_cases_tab

TabSpec = tuple[str, str, Callable[[], None]]
"""Tab definition: (tab label/name, Material icon name, function to generate the tab content)"""


class _HeaderGUI:
    """Construct the Header Bar for the ``portfolio_rubric`` application"""
    def __init__(self, title: str, subtitle: str, config_file_name: str) -> None:
        """
        Add the fixed header bar at the top of the window: title block (logo, title, subtitle), the configuration filename and a Quit button

        :param title: Application title
        :param subtitle: Subtitle displayed underneath the title
        :param config_file: Path of the configuration file being displayed (only the filename is shown)
        """
        with ui.header().classes('rubric-header bg-white text-black items-center no-wrap px-4 py-2'):
            title_block(title, subtitle)
            with ui.grid(columns='auto auto').classes('gap-x-3 gap-y-0 ml-8 text-body2'):
                ui.label('Filename:').classes('font-bold text-grey-8')
                ui.label(config_file_name)
            ui.space()
            quit_button(props='color=negative unelevated')


class RubricGUI:
    """Primary User Interface for the ``portfolio_rubric`` application"""
    def __init__(self, title: str, config_file: pathlib.Path, portfolio: PortfolioConfig) -> None:
        """
        Build the primary user interface to display the loaded Portfolio Configuration

        :param title: Application title
        :param config_file: Path of the configuration file that failed to load
        :param title: Application title displayed in the title block
        :raises ValueError: If ``data`` contains no student results
        """
        if portfolio is None: raise ValueError('Must provide a Portfolio configuration')

        self._portfolio: PortfolioConfig = portfolio

        load_stylesheet()
        _ = _HeaderGUI(title=title, subtitle=f'{self._portfolio.unit.code} — {self._portfolio.unit.name}', config_file_name=config_file.name)
        self._build_tabbed_viewer()

    # ── HTML Building Methods ───────────────────────────────────────────────────────────
    # Callback functions to call when user selects an option in dropdown grade boxes
    # ────────────────────────────────────────────────────────────────────────────────────
    def _tab_specs(self) -> list[TabSpec]:
        """
        Define the tabs to display for a Portfolio configuration

        Tabs are: Overview, Canvas, one tab per passing grade band (highest first), Fail, and Special Cases (only if configured).

        :return: Tab definitions in display order
        """
        grading: Grading = self._portfolio.grading

        # List of all the tabs containing grading information for all grade levels
        grade_band_tabs: list[TabSpec] = [
            (f'{grading.portfolio_grade_labels[band]} Portfolio', 'grade', lambda band=band: build_grade_band_tab(self._portfolio, band))
            for band in reversed(range(1, len(grading.grade_bands)))
            ]

        # If the Portfolio supports special cases, create a list with a single special case tab
        special_cases_tabs: list[TabSpec] = ([('Special Cases', 'auto_awesome', lambda: build_special_cases_tab(self._portfolio))]
                                             if grading.special_cases is not None else [])

        return [('Overview', 'summarize', lambda: build_overview_tab(self._portfolio)),
                ('Canvas', 'language', lambda: build_canvas_tab(self._portfolio)),
                *grade_band_tabs,
                ('Fail Portfolio', 'cancel', lambda: build_fail_tab(self._portfolio)),
                *special_cases_tabs]

    def _build_tabbed_viewer(self) -> None:
        """
        Add a tabbed display of the Portfolio configuration to the current NiceGUI context. The first tab is selected initially
        """
        tab_specs = self._tab_specs()

        with ui.tabs().props('align=left inline-label no-caps active-color=negative indicator-color=negative').classes('w-full text-grey-8') as tabs:
            tab_items = [ui.tab(label, icon=icon) for label, icon, _ in tab_specs]
        ui.separator()

        with ui.tab_panels(tabs, value=tab_items[0]).props('animated=false').classes('w-full'):
            for tab, (_, _, build_content) in zip(tab_items, tab_specs):
                with ui.tab_panel(tab).classes('gap-2'):
                    build_content()


class ErrorGUI:
    """Error Message User Interface for the ``portfolio_rubric`` application"""
    def __init__(self, title: str, config_file: pathlib.Path, error: Exception) -> None:
        """
        Build the primary user interface to display errors detected whilst loading the Portfolio Configuration

        :param title: Application title
        :param config_file: Path of the configuration file that failed to load
        :param error: Exception raised while loading/validating the configuration file
        """
        if error is None: raise ValueError('Must provide an Exception')

        load_stylesheet()
        _ = _HeaderGUI(title=title, subtitle='', config_file_name=config_file.name)

        with ui.card().classes('w-full max-w-4xl mx-auto mt-6 gap-3'):
            with ui.row().classes('items-center gap-3'):
                ui.icon('error', size='2.5rem', color='negative')
                ui.label('Portfolio configuration is not valid').classes('text-h6 text-negative')
            ui.label(f'{config_file.name} could not be loaded. Re-run application with Portfolio TOML file as provided by the Unit Convenor.')
            ui.code(str(error), language='text').classes('w-full')
